#!/usr/bin/env python3
"""Blind replication of REPLICATION_SPEC.md; no network or external data access."""

import os

# Set before importing numerical libraries for stable, inexpensive serial fits.
for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
              "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[_name] = "1"

import argparse
from pathlib import Path
import time
import warnings

import numpy as np
import pandas as pd
from scipy.optimize import brentq, minimize_scalar
from scipy.special import expit, logit
from scipy.stats import chi2
import sklearn
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import RepeatedStratifiedKFold


ERAS = ("2000-2016", "2017-2021", "2022-2026")
POSITIONS = ("QB", "RB", "WR", "TE", "OL", "DL", "LB", "DB")
BODY = ("z_height_in", "z_weight_lb")
TEST_NAMES = ("forty_yd_dash", "vertical_jump", "bench_press", "broad_jump",
              "three_cone_drill", "shuttle_20yd")
TESTS = tuple("z_" + name + "_fb" for name in TEST_NAMES)
FLAGS = tuple("dnp_" + name for name in TEST_NAMES)
M2_FEATURES = BODY + TESTS + FLAGS
CV_SEED = 20261102
BOOTSTRAP_SEED = 20261103
N_BOOTSTRAP = 2000
BOOTSTRAP_BATCH = 64
LOGIT_EPS = np.finfo(float).eps

SEGMENT_COLUMNS = ["era", "position_primary", "model", "n", "n_drafted",
                   "n_undrafted", "auc", "auc_lo", "auc_hi", "auc_repeat_sd",
                   "auc_logit_se", "fog"]
POOLED_COLUMNS = ["era", "model", "n", "n_drafted", "n_undrafted", "auc",
                  "auc_lo", "auc_hi", "auc_repeat_sd"]
CHANGE_COLUMNS = ["era_from", "era_to", "auc_from", "auc_to", "auc_diff",
                  "auc_diff_lo", "auc_diff_hi"]
POOLING_COLUMNS = ["era", "position_primary", "auc", "auc_logit_se", "tau2",
                   "tau2_lo", "tau2_hi", "mu", "shrink_factor", "auc_shrunk",
                   "auc_shrunk_lo", "auc_shrunk_hi", "fog_shrunk",
                   "rank_fog_shrunk"]


def safe_logit(values):
    """Keep reported AUCs unchanged; clip only inputs to logit."""
    return logit(np.clip(values, LOGIT_EPS, 1.0 - LOGIT_EPS))


def read_sample(input_path):
    # Read boolean fields as text so malformed or missing flags cannot silently
    # become truthy values. No sorting, deduplication, or complete-case filtering.
    boolean_columns = ("exclude_any", "is_specialist") + FLAGS
    frame = pd.read_csv(input_path, dtype={c: "string" for c in boolean_columns})
    required = {"source_row", "year", "era", "position_primary", "drafted_raw",
                *boolean_columns, *BODY, *TESTS}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(sorted(missing)))
    for column in ("exclude_any", "is_specialist"):
        if not frame[column].isin(["True", "False"]).all():
            raise ValueError(f"{column} must contain only True or False")
    sample = frame.loc[(frame["exclude_any"] == "False") &
                       (frame["is_specialist"] == "False")].copy()
    for column in FLAGS:
        if not sample[column].isin(["True", "False"]).all():
            raise ValueError(f"{column} must contain only True or False in the sample")
        sample[column] = (sample[column] == "True").astype(float)
    if not sample["drafted_raw"].isin(["Y", "N"]).all():
        raise ValueError("drafted_raw must be Y or N in the sample")
    if not sample["era"].isin(ERAS).all():
        raise ValueError("Unexpected era in the sample")
    if not sample["position_primary"].isin(POSITIONS).all():
        raise ValueError("Unexpected position group in the sample")
    for column in BODY + TESTS:
        sample[column] = pd.to_numeric(sample[column], errors="raise").fillna(0.0)
        if not np.isfinite(sample[column].to_numpy(dtype=float)).all():
            raise ValueError(f"Nonfinite feature: {column}")
    sample["y"] = (sample["drafted_raw"] == "Y").astype(int)
    # All 24 segments are necessary to produce the specified row counts and df.
    for era in ERAS:
        for position in POSITIONS:
            y = sample.loc[(sample["era"] == era) &
                           (sample["position_primary"] == position), "y"]
            if min(int((y == 0).sum()), int((y == 1).sum())) < 5:
                raise ValueError(f"{era}/{position}: need at least 5 rows per class "
                                 "for the specified stratified five-fold analysis")
    return sample, len(frame)


def oof_predictions(x, y):
    cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=5, random_state=CV_SEED)
    predictions = np.full((5, len(y)), np.nan)
    major_minor = tuple(int(part) for part in sklearn.__version__.split(".")[:2])
    penalty = {"l1_ratio": 0.0} if major_minor >= (1, 8) else {"penalty": "l2"}
    for fold, (train, test) in enumerate(cv.split(x, y)):
        model = LogisticRegression(C=1.0, solver="lbfgs", max_iter=2000,
                                   class_weight=None, **penalty)
        # An unconverged fit must not silently supply the replication results.
        with warnings.catch_warnings():
            warnings.simplefilter("error", ConvergenceWarning)
            model.fit(x[train], y[train])
        predictions[fold // 5, test] = model.predict_proba(x[test])[:, 1]
    if not np.isfinite(predictions).all():
        raise RuntimeError("Missing or nonfinite out-of-fold predictions")
    repeat_aucs = np.array([roc_auc_score(y, p) for p in predictions])
    return predictions.mean(axis=0), float(repeat_aucs.std(ddof=1))


def bootstrap_auc(y, scores, rng, n_bootstrap=N_BOOTSTRAP):
    """Stratified row bootstrap, using score multiplicities to compute exact AUC.

    Each tied positive/negative pair contributes one half, as in roc_auc_score.
    Batching limits memory without changing the bootstrap sampling design.
    """
    unique_scores, score_id = np.unique(scores, return_inverse=True)
    positive_ids = score_id[y == 1]
    negative_ids = score_id[y == 0]
    n_positive, n_negative = len(positive_ids), len(negative_ids)
    n_scores = len(unique_scores)
    draws = np.empty(n_bootstrap)
    for start in range(0, n_bootstrap, BOOTSTRAP_BATCH):
        size = min(BOOTSTRAP_BATCH, n_bootstrap - start)
        offset = np.arange(size)[:, None] * n_scores
        pos = positive_ids[rng.integers(n_positive, size=(size, n_positive))]
        neg = negative_ids[rng.integers(n_negative, size=(size, n_negative))]
        pos_counts = np.bincount((pos + offset).ravel(),
                                 minlength=size * n_scores).reshape(size, n_scores)
        neg_counts = np.bincount((neg + offset).ravel(),
                                 minlength=size * n_scores).reshape(size, n_scores)
        negative_credit = np.cumsum(neg_counts, axis=1) - 0.5 * neg_counts
        draws[start:start + size] = np.sum(pos_counts * negative_credit, axis=1) / (
            n_positive * n_negative)
    return draws


def estimate(x, y, seed):
    scores, repeat_sd = oof_predictions(x, y)
    auc = float(roc_auc_score(y, scores))
    draws = bootstrap_auc(y, scores, np.random.default_rng(seed))
    lo, hi = np.quantile(draws, [0.025, 0.975], method="linear")
    return {"n": len(y), "n_drafted": int(y.sum()),
            "n_undrafted": int(len(y) - y.sum()), "auc": auc,
            "auc_lo": float(lo), "auc_hi": float(hi), "auc_repeat_sd": repeat_sd,
            "auc_logit_se": float(safe_logit(draws).std(ddof=1)),
            "fog": 2.0 * (1.0 - auc)}, draws


def reml_and_q_profile(effects, variances):
    """Fit a normal-normal intercept-only model and invert generalized Q."""
    effects = np.asarray(effects, dtype=float)
    variances = np.asarray(variances, dtype=float)
    if (len(effects) < 2 or effects.shape != variances.shape or
            not np.isfinite(effects).all() or not np.isfinite(variances).all() or
            np.any(variances <= 0)):
        raise ValueError("REML requires at least two effects with finite positive variances")

    def moments(tau2):
        weights = 1.0 / (tau2 + variances)
        mu = np.sum(weights * effects) / weights.sum()
        q = np.sum(weights * (effects - mu) ** 2)
        return weights, float(mu), float(q)

    def objective(tau2):
        weights, _, q = moments(tau2)
        return 0.5 * (np.log(tau2 + variances).sum() +
                      np.log(weights.sum()) + q)

    # Beyond max(2*SSE, max(variances)), the objective is increasing:
    # sum(w)-sum(w^2)/sum(w) >= (k-1)/(2*t), whereas the residual term in
    # its derivative is <= SSE/t^2. Here SSE uses the unweighted mean.
    upper = max(float(np.sum((effects - effects.mean()) ** 2)),
                float(variances.max()), 1e-6) * 2.0

    def derivative(tau2):
        weights, mu, _ = moments(tau2)
        return 0.5 * (weights.sum() - np.sum(weights ** 2) / weights.sum() -
                      np.sum(weights ** 2 * (effects - mu) ** 2))

    while derivative(upper) <= 0:
        upper *= 2.0
    fit = minimize_scalar(objective, bounds=(0.0, upper), method="bounded",
                          options={"xatol": 1e-12, "maxiter": 2000})
    if not fit.success:
        raise RuntimeError("REML optimization failed")
    # Heterogeneous variances can give more than one stationary point. Supplement
    # the bounded search with score roots across the relevant variance scales.
    grid = np.r_[0.0, np.geomspace(min(float(variances.min()), upper) * 1e-8,
                                  upper, 512)]
    derivatives = [derivative(t) for t in grid]
    candidates = [0.0, float(fit.x)]
    for left, right, dleft, dright in zip(grid[:-1], grid[1:],
                                        derivatives[:-1], derivatives[1:]):
        if dleft < 0 < dright:
            candidates.append(float(brentq(derivative, left, right,
                                            xtol=1e-14, rtol=1e-12)))
    tau2 = min(candidates, key=objective)
    q0 = moments(0.0)[2]

    def q_bound(target):
        if q0 <= target:
            return 0.0
        bracket_hi = upper
        while moments(bracket_hi)[2] > target:
            bracket_hi *= 2.0
        return float(brentq(lambda t: moments(t)[2] - target, 0.0, bracket_hi,
                            xtol=1e-14, rtol=1e-12))

    df = len(effects) - 1
    tau2_lo = q_bound(chi2.ppf(0.975, df))
    tau2_hi = q_bound(chi2.ppf(0.025, df))
    mu = moments(tau2)[1]
    return tau2, tau2_lo, tau2_hi, mu


def pool_segments(segment_rows):
    result = []
    for era in ERAS:
        rows = [r for r in segment_rows if r["era"] == era and r["model"] == "M2"]
        effects = safe_logit(np.array([r["auc"] for r in rows]))
        ses = np.array([r["auc_logit_se"] for r in rows])
        tau2, tau2_lo, tau2_hi, mu = reml_and_q_profile(effects, ses ** 2)
        factors = tau2 / (tau2 + ses ** 2)
        shrunk = mu + factors * (effects - mu)
        posterior_sd = np.sqrt(factors) * ses
        auc_shrunk = expit(shrunk)
        lower = expit(shrunk - 1.96 * posterior_sd)
        upper = expit(shrunk + 1.96 * posterior_sd)
        fog = 2.0 * (1.0 - auc_shrunk)
        ranks = pd.Series(fog).rank(ascending=False, method="min").astype(int)
        for i, row in enumerate(rows):
            result.append({"era": era, "position_primary": row["position_primary"],
                           "auc": row["auc"], "auc_logit_se": ses[i],
                           "tau2": tau2, "tau2_lo": tau2_lo, "tau2_hi": tau2_hi,
                           "mu": mu, "shrink_factor": factors[i],
                           "auc_shrunk": auc_shrunk[i], "auc_shrunk_lo": lower[i],
                           "auc_shrunk_hi": upper[i], "fog_shrunk": fog[i],
                           "rank_fog_shrunk": int(ranks.iloc[i])})
    return result


def run(input_path, output_dir):
    start = time.perf_counter()
    sample, n_input = read_sample(input_path)
    print(f"Input rows: {n_input}; analysis rows: {len(sample)}; segments: 24", flush=True)
    seeds = iter(np.random.SeedSequence(BOOTSTRAP_SEED).spawn(51))
    segment_rows = []
    for era in ERAS:
        for position in POSITIONS:
            segment = sample.loc[(sample["era"] == era) &
                                 (sample["position_primary"] == position)]
            y = segment["y"].to_numpy(dtype=int)
            for model, features in (("M0", BODY), ("M2", M2_FEATURES)):
                x = segment[list(features)].to_numpy(dtype=float)
                stats, _ = estimate(x, y, next(seeds))
                segment_rows.append({"era": era, "position_primary": position,
                                     "model": model, **stats})
        print(f"Completed segment models for {era}: 16 fits of repeated CV", flush=True)

    pooled_rows, pooled_draws = [], {}
    for era in ERAS:
        era_sample = sample.loc[sample["era"] == era]
        x = era_sample[list(M2_FEATURES)].to_numpy(dtype=float)
        dummies = np.column_stack([(era_sample["position_primary"] == position)
                                   .to_numpy(dtype=float) for position in POSITIONS])
        x = np.column_stack([x, dummies])
        stats, draws = estimate(x, era_sample["y"].to_numpy(dtype=int), next(seeds))
        pooled_rows.append({"era": era, "model": "M2", **stats})
        pooled_draws[era] = draws
    diff_draws = pooled_draws[ERAS[-1]] - pooled_draws[ERAS[0]]
    diff_lo, diff_hi = np.quantile(diff_draws, [0.025, 0.975], method="linear")
    auc_from, auc_to = pooled_rows[0]["auc"], pooled_rows[-1]["auc"]
    change_rows = [{"era_from": ERAS[0], "era_to": ERAS[-1], "auc_from": auc_from,
                    "auc_to": auc_to, "auc_diff": auc_to - auc_from,
                    "auc_diff_lo": diff_lo, "auc_diff_hi": diff_hi}]
    pooling_rows = pool_segments(segment_rows)

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    outputs = (
        ("replicated_segment_auc.csv", segment_rows, SEGMENT_COLUMNS),
        ("replicated_pooled_era.csv", pooled_rows, POOLED_COLUMNS),
        ("replicated_era_change.csv", change_rows, CHANGE_COLUMNS),
        ("replicated_pooling.csv", pooling_rows, POOLING_COLUMNS),
    )
    for name, rows, columns in outputs:
        pd.DataFrame(rows, columns=columns).to_csv(output_dir / name, index=False)
    print("Wrote four CSV files: 48 segment, 3 pooled-era, 1 era-change, 24 pooling rows")
    print(f"Elapsed seconds: {time.perf_counter() - start:.3f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_csv", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    run(args.input_csv, args.output_dir)


if __name__ == "__main__":
    main()
