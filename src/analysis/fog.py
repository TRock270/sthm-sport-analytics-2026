"""Shared functions for the fog analysis (method spec v2, docs/methods/method_spec.md).

Statistical functions take every number (seed, folds, resamples) as an argument and are tested on
synthetic data in tests/test_fog.py. The segment helpers at the end apply them with the constants
from src/utils/config.py and are shared by src/analysis/10-14.
"""

import numpy as np
import pandas as pd
from scipy import optimize, stats
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import RepeatedStratifiedKFold

from src.utils import config as cfg
from src.utils.paths import PROCESSED_DIR

DATASET_CSV = PROCESSED_DIR / "nfl_combine_analysis_ready.csv"
BOOT_CHUNK = 250  # resamples ranked at once; bounds memory for the pooled era models


# Data ------------------------------------------------------------------------------------------


def load_analysis_sample(expected_rows):
    """Analysis sample of the method spec (section 2): exclude_any == False and is_specialist ==
    False. *_raw columns stay text so that source codes such as "NA" survive."""
    header = pd.read_csv(DATASET_CSV, nrows=0).columns
    text_columns = {c: str for c in header if c.endswith("_raw") or c.startswith("z_source_")}
    player_year_df = pd.read_csv(
        DATASET_CSV, dtype=text_columns, keep_default_na=False, na_values=[""], low_memory=False
    )
    for column in text_columns:
        player_year_df[column] = player_year_df[column].replace("", pd.NA)
    sample_df = player_year_df.query("~exclude_any and ~is_specialist").reset_index(drop=True)
    assert len(sample_df) == expected_rows, f"analysis sample has {len(sample_df)} rows"
    assert sample_df[["z_height_in", "z_weight_lb"]].notna().all().all(), "body z-score missing"
    return sample_df


def outcome(sample_df, outcome_field):
    """Drafted indicator from the corrected (drafted) or the supplied (drafted_raw) field."""
    return (sample_df[outcome_field] == "Y").to_numpy()


def client_band(sample_df, outcome_field):
    """Client-band pick. The supplied coding has no within-round slot, so its version is a hybrid
    (D-036): coded drafted in the supplied field and corrected round_slot 20-32."""
    band = sample_df["in_client_band"].to_numpy(dtype=bool)
    return band if outcome_field == "drafted" else band & outcome(sample_df, "drafted_raw")


def feature_matrix(sample_df, features, position_groups=None):
    """Model features as floats. An unavailable z-score is 0, the reference mean (method spec
    section 4); DNP flags carry the participation information. Pooled models add one dummy per
    position group: under the L2 penalty a full set needs no reference group."""
    features_df = sample_df[features].astype(float).fillna(0.0)
    if position_groups is not None:
        dummies_df = pd.get_dummies(sample_df["position_primary"]).reindex(
            columns=position_groups, fill_value=False
        )
        features_df = pd.concat([features_df, dummies_df.astype(float)], axis=1)
    return features_df.to_numpy()


# AUC and fog -----------------------------------------------------------------------------------


def auc_rank(y, score):
    """ROC AUC as the Mann-Whitney statistic (ties count one half); equals sklearn roc_auc_score."""
    y = np.asarray(y, dtype=bool)
    n_pos = int(y.sum())
    n_neg = len(y) - n_pos
    ranks = stats.rankdata(score)
    return float((ranks[y].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def fog_from_auc(auc):
    """Fog = 1 - Gini = 2 x (1 - AUC) (D-013): 0 = perfect separation, 1 = coin flip."""
    return 2 * (1 - np.asarray(auc, dtype=float))


def logit(p):
    return np.log(p / (1 - p))


def inv_logit(x):
    return 1 / (1 + np.exp(-x))


# Models ----------------------------------------------------------------------------------------


def fit_logit(X, y, C):
    """L2-penalized logistic regression (method spec section 5). l1_ratio=0 is the L2 penalty;
    scikit-learn 1.8+ deprecates penalty="l2", which fits the same model."""
    return LogisticRegression(C=C, l1_ratio=0.0, solver="lbfgs", max_iter=2000).fit(X, y)


def oof_scores(X, y, C, n_splits, n_repeats, seed, fit=None):
    """Repeated stratified k-fold: each row is scored only by models that did not see it; its score
    is the mean of its n_repeats out-of-fold probabilities. Returns (scores, per-repeat AUCs).
    `fit(X, y)` replaces the L2 logit (the GBM ceiling check, method spec 10.3); same folds either way."""
    y = np.asarray(y, dtype=bool)
    folds = RepeatedStratifiedKFold(n_splits=n_splits, n_repeats=n_repeats, random_state=seed)
    per_repeat = np.full((n_repeats, len(y)), np.nan)
    for fold, (train, test) in enumerate(folds.split(X, y)):
        model = fit(X[train], y[train]) if fit else fit_logit(X[train], y[train], C)
        per_repeat[fold // n_splits, test] = model.predict_proba(X[test])[:, 1]
    assert not np.isnan(per_repeat).any()
    repeat_aucs = np.array([auc_rank(y, scores) for scores in per_repeat])
    return per_repeat.mean(axis=0), repeat_aucs


def stratified_resamples(y, n_boot, rng):
    """Row indices of n_boot resamples drawn with replacement within each outcome class; every
    resample lists the positives first, so its labels are known without lookup."""
    y = np.asarray(y, dtype=bool)
    positives, negatives = np.flatnonzero(y), np.flatnonzero(~y)
    return np.hstack(
        [rng.choice(positives, (n_boot, len(positives))), rng.choice(negatives, (n_boot, len(negatives)))]
    )


def bootstrap_auc(y, scores, n_boot, seed):
    """AUCs of n_boot outcome-stratified resamples with the scores held fixed (out-of-fold-score
    bootstrap, method spec section 6). `scores` is one array or a list of arrays; a list is paired
    (the same resampled rows for every score). Returns an array of shape (n_boot, n_scores)."""
    y = np.asarray(y, dtype=bool)
    score_list = [np.asarray(scores, dtype=float)] if np.ndim(scores) == 1 else [np.asarray(s) for s in scores]
    resamples = stratified_resamples(y, n_boot, np.random.default_rng(seed))
    n_pos, n_neg = int(y.sum()), int((~y).sum())
    aucs = np.empty((n_boot, len(score_list)))
    for start in range(0, n_boot, BOOT_CHUNK):
        rows = resamples[start : start + BOOT_CHUNK]
        for j, score in enumerate(score_list):
            ranks = stats.rankdata(score[rows], axis=1)
            aucs[start : start + len(rows), j] = (
                ranks[:, :n_pos].sum(axis=1) - n_pos * (n_pos + 1) / 2
            ) / (n_pos * n_neg)
    return aucs


def refit_oob_auc(X, y, C, n_boot, seed):
    """Refit bootstrap (D-033): fit the model on each outcome-stratified resample and score the
    rows left out of it (out-of-bag). Returns the out-of-bag AUC per resample."""
    y = np.asarray(y, dtype=bool)
    resamples = stratified_resamples(y, n_boot, np.random.default_rng(seed))
    aucs = np.full(n_boot, np.nan)
    for b, in_bag in enumerate(resamples):
        out_of_bag = np.setdiff1d(np.arange(len(y)), in_bag)
        if y[out_of_bag].all() or not y[out_of_bag].any():
            continue
        model = fit_logit(X[in_bag], y[in_bag], C)
        aucs[b] = auc_rank(y[out_of_bag], model.predict_proba(X[out_of_bag])[:, 1])
    return aucs


def harrell_corrected_auc(X, y, C, n_boot, seed):
    """Optimism-corrected AUC (Harrell's bootstrap, D-039): apparent AUC of the model fit on all rows
    minus the mean optimism, where optimism = AUC of a resample's model on its resample minus its AUC
    on the original rows. Returns (apparent, corrected)."""
    y = np.asarray(y, dtype=bool)
    apparent = auc_rank(y, fit_logit(X, y, C).predict_proba(X)[:, 1])
    optimism = []
    for in_bag in stratified_resamples(y, n_boot, np.random.default_rng(seed)):
        model = fit_logit(X[in_bag], y[in_bag], C)
        optimism.append(auc_rank(y[in_bag], model.predict_proba(X[in_bag])[:, 1])
                        - auc_rank(y, model.predict_proba(X)[:, 1]))
    return apparent, apparent - float(np.mean(optimism))


def percentile_interval(draws, level=0.95):
    draws = np.asarray(draws, dtype=float)
    draws = draws[~np.isnan(draws)]
    tail = 100 * (1 - level) / 2
    return float(np.percentile(draws, tail)), float(np.percentile(draws, 100 - tail))


# Partial pooling within era (method spec section 6) ---------------------------------------------


def _neg_restricted_loglik(tau2, y, v):
    weights = 1 / (v + tau2)
    mu = np.sum(weights * y) / np.sum(weights)
    return 0.5 * (np.sum(np.log(v + tau2)) + np.log(np.sum(weights)) + np.sum(weights * (y - mu) ** 2))


def reml_tau2(y, v):
    """Restricted maximum likelihood estimate of the between-segment variance tau2 for estimates y
    with sampling variances v (normal-normal model). Grid search, then a bounded refinement."""
    y, v = np.asarray(y, dtype=float), np.asarray(v, dtype=float)
    upper = 10 * max(np.var(y, ddof=1), v.max())
    grid = np.concatenate([[0.0], np.geomspace(upper * 1e-8, upper, 400)])
    values = np.array([_neg_restricted_loglik(t, y, v) for t in grid])
    best = int(values.argmin())
    if best == 0 and values[0] <= values[1]:
        return 0.0
    low, high = grid[max(best - 1, 0)], grid[min(best + 1, len(grid) - 1)]
    result = optimize.minimize_scalar(
        _neg_restricted_loglik, bounds=(low, high), args=(y, v), method="bounded", options={"xatol": 1e-12}
    )
    return float(result.x) if result.fun < values[best] else float(grid[best])


def generalized_q(tau2, y, v):
    weights = 1 / (v + tau2)
    mu = np.sum(weights * y) / np.sum(weights)
    return float(np.sum(weights * (y - mu) ** 2))


def q_profile_tau2_ci(y, v, level=0.95):
    """Q-profile interval for tau2 (Viechtbauer 2007; recommended by Veroniki et al. 2016): the
    tau2 values at which the generalized Q statistic equals the chi-square quantiles with k - 1 df."""
    y, v = np.asarray(y, dtype=float), np.asarray(v, dtype=float)
    df = len(y) - 1
    q_upper, q_lower = stats.chi2.ppf([1 - (1 - level) / 2, (1 - level) / 2], df)
    big = 1e3 * max(np.var(y, ddof=1), v.max()) + 1.0

    def solve(target):
        if generalized_q(0.0, y, v) <= target:
            return 0.0
        return float(optimize.brentq(lambda t: generalized_q(t, y, v) - target, 0.0, big, xtol=1e-12))

    return solve(q_upper), solve(q_lower)


def dl_tau2(y, v):
    """DerSimonian-Laird moment estimate of tau2 (sensitivity, D-033)."""
    y, v = np.asarray(y, dtype=float), np.asarray(v, dtype=float)
    weights = 1 / v
    q = generalized_q(0.0, y, v)
    denominator = weights.sum() - (weights**2).sum() / weights.sum()
    return float(max(0.0, (q - (len(y) - 1)) / denominator))


def shrink_normal(y, se, tau2):
    """Normal-normal empirical Bayes: precision-weighted mean mu, shrinkage factor
    B = tau2 / (tau2 + se^2), shrunk estimate mu + B (y - mu), posterior SD sqrt(B) x se."""
    y, se = np.asarray(y, dtype=float), np.asarray(se, dtype=float)
    weights = 1 / (se**2 + tau2)
    mu = float(np.sum(weights * y) / np.sum(weights))
    factor = tau2 / (tau2 + se**2)
    return mu, mu + factor * (y - mu), np.sqrt(factor) * se, factor


def rank_draws(mean, sd, n_draws, top_k, seed, interval=0.8):
    """Rank uncertainty: draw from independent normals; rank 1 = the lowest value (on the AUC scale
    the lowest AUC is the highest fog). Returns p_topk and the central rank interval."""
    rng = np.random.default_rng(seed)
    draws = rng.normal(np.asarray(mean, dtype=float), np.asarray(sd, dtype=float), (n_draws, len(mean)))
    ranks = draws.argsort(axis=1).argsort(axis=1) + 1
    tail = (1 - interval) / 2
    rank_lo = np.quantile(ranks, tail, axis=0, method="inverted_cdf")
    rank_hi = np.quantile(ranks, 1 - tail, axis=0, method="inverted_cdf")
    return (ranks <= top_k).mean(axis=0), rank_lo.astype(int), rank_hi.astype(int)


# Stakes (method spec section 7) ----------------------------------------------------------------


def gamma_poisson_shrink(counts, exposure, level=0.95):
    """Gamma-Poisson empirical Bayes for rates counts / exposure with a method-of-moments prior.
    Returns posterior mean and interval per segment and the prior (shape, rate); with no spread
    beyond Poisson noise every segment gets the pooled rate."""
    counts, exposure = np.asarray(counts, dtype=float), np.asarray(exposure, dtype=float)
    rates = counts / exposure
    prior_mean = rates.mean()
    between_var = rates.var(ddof=1) - np.mean(rates / exposure)
    tail = (1 - level) / 2
    if between_var <= 0:
        pooled = counts.sum() / exposure.sum()
        lo, hi = stats.gamma.ppf([tail, 1 - tail], a=counts.sum(), scale=1 / exposure.sum())
        n = len(counts)
        return np.full(n, pooled), np.full(n, lo), np.full(n, hi), (np.inf, np.inf)
    shape, rate = prior_mean**2 / between_var, prior_mean / between_var
    post_shape, post_rate = shape + counts, rate + exposure
    lo = stats.gamma.ppf(tail, a=post_shape, scale=1 / post_rate)
    hi = stats.gamma.ppf(1 - tail, a=post_shape, scale=1 / post_rate)
    return post_shape / post_rate, lo, hi, (shape, rate)


# Segment helpers (use src/utils/config.py) -------------------------------------------------------


def segment_seed(era, group):
    """Bootstrap seed of a segment: SEED_MODEL plus the era and group positions. Segments draw
    independent resamples; all models of one segment use the same resampled rows (paired)."""
    return [cfg.SEED_MODEL, 1 + list(cfg.ERAS).index(era), 1 + cfg.POSITION_GROUPS.index(group)]


def era_seed(era):
    return [cfg.SEED_MODEL, 100 + list(cfg.ERAS).index(era)]


def auc_columns(y, scores, repeat_aucs, seed, n_boot=None):
    """AUC, out-of-fold-score bootstrap interval, refit spread and logit-scale SE, plus fog."""
    draws = bootstrap_auc(y, scores, n_boot or cfg.N_BOOT, seed)[:, 0]
    auc = auc_rank(y, scores)
    auc_lo, auc_hi = percentile_interval(draws)
    assert ((draws > 0) & (draws < 1)).all(), "bootstrap AUC at 0 or 1: logit scale undefined"
    return {
        "n": len(y),
        "n_drafted": int(np.sum(y)),
        "n_undrafted": int(np.sum(~np.asarray(y, dtype=bool))),
        "auc": auc,
        "auc_lo": auc_lo,
        "auc_hi": auc_hi,
        "auc_repeat_sd": float(np.std(repeat_aucs, ddof=1)),
        "auc_logit_se": float(np.std(logit(draws), ddof=1)),
        "fog": float(fog_from_auc(auc)),
        "fog_lo": float(fog_from_auc(auc_hi)),
        "fog_hi": float(fog_from_auc(auc_lo)),
    }


def fit_and_score(model_df, features, seed, position_groups=None, fit=None):
    """Out-of-fold scores of one model on one sample (label column `y`) and its AUC columns."""
    y = model_df["y"].to_numpy(dtype=bool)
    X = feature_matrix(model_df, features, position_groups)
    scores, repeat_aucs = oof_scores(X, y, cfg.C_RIDGE, cfg.CV_SPLITS, cfg.CV_REPEATS, cfg.SEED_MODEL, fit=fit)
    return auc_columns(y, scores, repeat_aucs, seed), scores


def fog_by_segment(labeled_df, models, eras=None):
    """Fit every model in every era x position segment of `labeled_df` (label column `y`).
    Returns one row per segment x model and the out-of-fold scores per row and model."""
    rows, score_frames = [], []
    for era in eras or list(cfg.ERAS):
        for group in cfg.POSITION_GROUPS:
            segment_df = labeled_df[(labeled_df["era"] == era) & (labeled_df["position_primary"] == group)]
            for model_id, features in models.items():
                columns, scores = fit_and_score(segment_df, features, segment_seed(era, group))
                rows.append({"era": era, "position_primary": group, "model": model_id, **columns})
                score_frames.append(
                    pd.DataFrame(
                        {"source_row": segment_df["source_row"].to_numpy(), "era": era,
                         "position_primary": group, "model": model_id, "y": segment_df["y"].to_numpy(),
                         "score": scores}
                    )
                )
    return pd.DataFrame(rows), pd.concat(score_frames, ignore_index=True)


def rank_by_fog(fog_values):
    """Rank 1 = highest fog (ties share the better rank)."""
    return pd.Series(fog_values).rank(ascending=False, method="min").astype(int).to_numpy()


def pool_within_era(fog_df):
    """Partial pooling of the segment AUCs within each era (method spec section 6), separately for
    every combination of the other key columns (model, outcome field, variant). Adds shrunk AUC and
    fog with 95 % intervals, the rank by shrunk fog, p_top3 and the 80 % rank interval; returns the
    table and one row per pool with tau2 (REML, Q-profile interval, DerSimonian-Laird) and mu."""
    keys = [c for c in ["variant", "outcome_field", "model", "era"] if c in fog_df.columns]
    pooled_frames, pool_rows = [], []
    for key_values, pool_df in fog_df.groupby(keys, sort=False):
        y, se = logit(pool_df["auc"].to_numpy()), pool_df["auc_logit_se"].to_numpy()
        tau2 = reml_tau2(y, se**2)
        tau2_lo, tau2_hi = q_profile_tau2_ci(y, se**2)
        tau2_dl = dl_tau2(y, se**2)
        mu, shrunk, post_sd, factor = shrink_normal(y, se, tau2)
        _, shrunk_dl, _, _ = shrink_normal(y, se, tau2_dl)
        auc_shrunk_lo, auc_shrunk_hi = inv_logit(shrunk - 1.96 * post_sd), inv_logit(shrunk + 1.96 * post_sd)
        era = dict(zip(keys, key_values if isinstance(key_values, tuple) else (key_values,)))["era"]
        if tau2 > 0:
            p_top3, rank_lo, rank_hi = rank_draws(shrunk, post_sd, cfg.N_RANK_DRAWS, cfg.K_TOP, era_seed(era))
        else:  # no detectable spread: every segment sits at mu, ranks are not defined (section 9 fallback)
            p_top3, rank_lo, rank_hi = (np.full(len(y), np.nan),) * 3
        pooled_frames.append(
            pool_df.assign(
                shrink_factor=factor,
                auc_shrunk_logit_sd=post_sd,
                auc_shrunk=inv_logit(shrunk),
                auc_shrunk_lo=auc_shrunk_lo,
                auc_shrunk_hi=auc_shrunk_hi,
                fog_shrunk=fog_from_auc(inv_logit(shrunk)),
                fog_shrunk_lo=fog_from_auc(auc_shrunk_hi),
                fog_shrunk_hi=fog_from_auc(auc_shrunk_lo),
                fog_shrunk_dl=fog_from_auc(inv_logit(shrunk_dl)),
                rank_fog=rank_by_fog(fog_from_auc(inv_logit(shrunk))),
                p_top3=p_top3,
                rank_lo80=rank_lo,
                rank_hi80=rank_hi,
            )
        )
        pool_rows.append(
            {
                **dict(zip(keys, key_values if isinstance(key_values, tuple) else (key_values,))),
                "segments": len(y),
                "mu_auc": float(inv_logit(mu)),
                "tau2": tau2,
                "tau2_lo": tau2_lo,
                "tau2_hi": tau2_hi,
                "tau2_dl": tau2_dl,
                "no_detectable_spread": tau2 == 0,
            }
        )
    return pd.concat(pooled_frames, ignore_index=True), pd.DataFrame(pool_rows)


def segment_profile(sample_df):
    """Per era x position group: observed results per test (n_obs_<test>) and the share of test
    z-scores that come from the era fallback (share_z_fallback, method spec section 8)."""
    profile_df = sample_df.assign(
        **{f"n_obs_{base}": ~sample_df[f"dnp_{base}"] for base in cfg.TEST_BASES},
        z_from_era=sum((sample_df[f"z_source_{base}"] == "era").astype(int) for base in cfg.TEST_BASES),
        z_any=sum(sample_df[f"z_source_{base}"].notna().astype(int) for base in cfg.TEST_BASES),
    )
    columns = [f"n_obs_{base}" for base in cfg.TEST_BASES] + ["z_from_era", "z_any"]
    profile_df = profile_df.groupby(["era", "position_primary"])[columns].sum().reset_index()
    return profile_df.assign(
        share_z_fallback=lambda d: d["z_from_era"] / d["z_any"].where(d["z_any"] > 0)
    ).drop(columns=["z_from_era", "z_any"])


def stakes_by_segment(sample_df, outcome_field, training_era=None):
    """Stakes (method spec section 7): client-band picks per year per era x position group,
    gamma-Poisson shrunk within each era; S_MIN from the training era, applied to every era."""
    training_era = training_era or cfg.TRAINING_ERA
    counted_df = sample_df.assign(client_band=client_band(sample_df, outcome_field))
    years = counted_df.groupby("era")["year"].nunique()
    counts_df = (
        counted_df.groupby(["era", "position_primary"])["client_band"].sum().rename("client_band_picks")
        .reindex(pd.MultiIndex.from_product([[e for e in cfg.ERAS if e in years.index], cfg.POSITION_GROUPS],
                                            names=["era", "position_primary"]), fill_value=0)
        .reset_index()
        .assign(years=lambda d: d["era"].map(years).astype(int))
        .assign(stakes=lambda d: d["client_band_picks"] / d["years"])
    )
    frames = []
    for _, era_df in counts_df.groupby("era", sort=False):
        mean, lo, hi, (shape, rate) = gamma_poisson_shrink(era_df["client_band_picks"], era_df["years"])
        frames.append(era_df.assign(stakes_shrunk=mean, stakes_lo=lo, stakes_hi=hi, prior_shape=shape,
                                    prior_rate=rate))
    stakes_df = pd.concat(frames, ignore_index=True)
    training_df = stakes_df[stakes_df["era"] == training_era]
    s_min = cfg.S_MIN_SHARE * training_df["stakes"].sum() / len(cfg.POSITION_GROUPS)
    return stakes_df.assign(
        outcome_field=outcome_field,
        s_min=s_min,
        eligible=lambda d: d["stakes_shrunk"] >= s_min,
        volume_rank=lambda d: d.groupby("era")["stakes_shrunk"].rank(ascending=False, method="min").astype(int),
    )


def priority_flags(fog_df, stakes_df, outcome_field, era=None):
    """Decision flags of each segment in the era (method spec sections 1 and 8), from the primary
    model M2: eligible = stakes floor; top3_eligible = eligible, not small, fallback share <= max."""
    era = era or cfg.PRIORITY_ERA
    primary_df = fog_df[(fog_df["model"] == "M2") & (fog_df["outcome_field"] == outcome_field) & (fog_df["era"] == era)]
    stakes_era_df = stakes_df[(stakes_df["outcome_field"] == outcome_field) & (stakes_df["era"] == era)]
    flags_df = primary_df.merge(
        stakes_era_df[["position_primary", "client_band_picks", "stakes", "stakes_shrunk", "stakes_lo", "stakes_hi",
                       "s_min", "eligible", "volume_rank"]],
        on="position_primary", how="inner", validate="one_to_one",
    )
    assert len(flags_df) == len(cfg.POSITION_GROUPS)
    flags_df = flags_df.assign(flag_fallback_heavy=flags_df["share_z_fallback"] > cfg.MAX_FALLBACK_SHARE)
    flags_df["top3_eligible"] = flags_df["eligible"] & ~flags_df["flag_small_segment"] & ~flags_df["flag_fallback_heavy"]
    reasons = [
        ("below stakes floor", ~flags_df["eligible"]),
        (f"fewer than {cfg.MIN_SEGMENT_N} drafted or undrafted", flags_df["flag_small_segment"]),
        (f"more than {cfg.MAX_FALLBACK_SHARE:.0%} era-fallback z-scores", flags_df["flag_fallback_heavy"]),
    ]
    flags_df["demotion_reason"] = [
        "; ".join(text for text, mask in reasons if mask.iloc[i]) for i in range(len(flags_df))
    ]
    return flags_df


def top_k(values_df, value_column, mask, k=None):
    """The k segments with the highest value among those where mask is True."""
    chosen_df = values_df[mask].nlargest(k or cfg.K_TOP, value_column)
    return set(chosen_df["position_primary"])


def spearman(a, b):
    return float(stats.spearmanr(a, b).statistic)
