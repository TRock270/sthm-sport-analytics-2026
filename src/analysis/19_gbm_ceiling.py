"""Step 19: pre-registered flexible-model ceiling check (method spec v2 section 10.3, D-015, D-034; readings D-047).

Competing explanation tested: "fog is a misspecified linear model, not a property of the measurements". A
HistGradientBoostingClassifier gets the M2 feature matrix (z-scores with unavailable values at 0, DNP flags) and the
same repeated stratified folds as M2; its out-of-fold AUC is compared with M2 on the same bootstrap resamples.

Input: data/processed/nfl_combine_analysis_ready.csv (analysis sample). Outputs:
- outputs/tables/gbm_ceiling_segments.csv: per outcome field and position group (2022-26), M2 and GBM AUC and fog
  with intervals and the paired GBM - M2 difference
- outputs/tables/gbm_ceiling_pooled.csv: the same for the pooled models per era (position dummies; reported only)
- outputs/tables/gbm_ceiling_summary.csv: per outcome field, Spearman of unshrunk M2 and GBM fog over the 8 segments,
  segments whose GBM AUC exceeds the M2 interval upper bound, the verdict (corrected field decides), and the pooled
  era change 2000-16 -> 2022-26 under both models
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402
from threadpoolctl import threadpool_limits  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import TABLES_DIR  # noqa: E402

SEGMENT_TABLE = TABLES_DIR / "gbm_ceiling_segments.csv"
POOLED_TABLE = TABLES_DIR / "gbm_ceiling_pooled.csv"
SUMMARY_TABLE = TABLES_DIR / "gbm_ceiling_summary.csv"
FEATURES = cfg.FOG_MODELS["M2"]


def fit_gbm(X, y):
    # One OpenMP thread: on samples this small it is about 6x faster than the default thread pool, and a test fit
    # gave identical predictions; it also keeps the result independent of the machine's core count.
    with threadpool_limits(limits=1, user_api="openmp"):
        return HistGradientBoostingClassifier(**cfg.GBM_PARAMS, random_state=cfg.SEED_MODEL).fit(X, y)


def compare(model_df, seed, position_groups=None):
    """M2 and GBM on one sample with the same folds; AUC columns of both and the paired difference (both
    scored on the same outcome-stratified resamples). Returns the row and the bootstrap draws of both."""
    m2, m2_scores = fog.fit_and_score(model_df, FEATURES, seed, position_groups)
    gbm, gbm_scores = fog.fit_and_score(model_df, FEATURES, seed, position_groups, fit=fit_gbm)
    y = model_df["y"].to_numpy(dtype=bool)
    draws = fog.bootstrap_auc(y, [m2_scores, gbm_scores], cfg.N_BOOT, seed)
    diff_lo, diff_hi = fog.percentile_interval(draws[:, 1] - draws[:, 0])
    row = {"n": m2["n"], "n_drafted": m2["n_drafted"], "n_undrafted": m2["n_undrafted"],
           **{f"{k}_m2": m2[k] for k in ["auc", "auc_lo", "auc_hi", "fog"]},
           **{f"{k}_gbm": gbm[k] for k in ["auc", "auc_lo", "auc_hi", "auc_repeat_sd", "fog"]},
           "gbm_minus_m2": gbm["auc"] - m2["auc"], "gbm_minus_m2_lo": diff_lo, "gbm_minus_m2_hi": diff_hi,
           "gbm_exceeds_m2_hi": gbm["auc"] > m2["auc_hi"]}
    return row, draws


def segment_rows(sample_df, outcome_field):
    era_df = sample_df[sample_df["era"] == cfg.PRIORITY_ERA]
    rows = []
    for group in cfg.POSITION_GROUPS:
        segment_df = era_df[era_df["position_primary"] == group].assign(y=lambda d: fog.outcome(d, outcome_field))
        row, _ = compare(segment_df, fog.segment_seed(cfg.PRIORITY_ERA, group))
        rows.append({"era": cfg.PRIORITY_ERA, "position_primary": group, "outcome_field": outcome_field, **row})
        print(f"  {outcome_field} {group}: M2 {row['auc_m2']:.3f}, GBM {row['auc_gbm']:.3f}")
    return pd.DataFrame(rows)


def pooled_rows(sample_df, outcome_field):
    rows, draws = [], {}
    for era in cfg.ERAS:
        era_df = sample_df[sample_df["era"] == era].assign(y=lambda d: fog.outcome(d, outcome_field))
        row, draws[era] = compare(era_df, fog.era_seed(era), position_groups=cfg.POSITION_GROUPS)
        rows.append({"era": era, "position_primary": "ALL", "outcome_field": outcome_field, **row})
        print(f"  pooled {outcome_field} {era}: M2 {row['auc_m2']:.3f}, GBM {row['auc_gbm']:.3f}")
    return pd.DataFrame(rows), draws


def summary_row(segments_df, pooled_df, draws, outcome_field):
    rho = fog.spearman(segments_df["fog_m2"], segments_df["fog_gbm"])
    n_exceed = int(segments_df["gbm_exceeds_m2_hi"].sum())
    pooled = pooled_df.set_index("era")
    change = {}
    for j, model in enumerate(["m2", "gbm"]):
        diff = draws[cfg.PRIORITY_ERA][:, j] - draws[cfg.EARLY_ERA][:, j]  # eras are disjoint: independent draws
        lo, hi = fog.percentile_interval(diff)
        change |= {f"era_change_{model}": pooled.loc[cfg.PRIORITY_ERA, f"auc_{model}"] - pooled.loc[cfg.EARLY_ERA,
                                                                                                    f"auc_{model}"],
                   f"era_change_{model}_lo": lo, f"era_change_{model}_hi": hi}
    return {"outcome_field": outcome_field, "era": cfg.PRIORITY_ERA, "n_segments": len(segments_df),
            "spearman_fog_m2_gbm": rho, "n_gbm_exceeds_m2_hi": n_exceed,
            "segments_exceeding": ", ".join(segments_df.loc[segments_df["gbm_exceeds_m2_hi"], "position_primary"]),
            "model_stable": bool(rho >= cfg.GBM_RHO_MIN and n_exceed == 0),
            "decides_rule": outcome_field == "drafted", "era_from": cfg.EARLY_ERA, "era_to": cfg.PRIORITY_ERA,
            **change}


def main():
    sample_df = fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS)
    step10_df = pd.read_csv(TABLES_DIR / "fog_by_segment.csv").query("model == 'M2'")
    step11_df = pd.read_csv(TABLES_DIR / "fog_pooled_by_era.csv").query("model == 'M2'")
    segment_frames, pooled_frames, summary = [], [], []
    for outcome_field in cfg.OUTCOME_FIELDS:
        segments_df = segment_rows(sample_df, outcome_field)
        pooled_df, draws = pooled_rows(sample_df, outcome_field)
        summary.append(summary_row(segments_df, pooled_df, draws, outcome_field))
        segment_frames.append(segments_df)
        pooled_frames.append(pooled_df)
    segments_df, pooled_df = pd.concat(segment_frames, ignore_index=True), pd.concat(pooled_frames, ignore_index=True)
    summary_df = pd.DataFrame(summary)

    # The recomputed M2 values must equal steps 10 and 11 (same rows, folds and seeds).
    for table_df, ours_df, keys in [(step10_df, segments_df, ["era", "position_primary", "outcome_field"]),
                                    (step11_df, pooled_df, ["era", "outcome_field"])]:
        check_df = ours_df.merge(table_df[keys + ["auc", "auc_hi"]], on=keys, how="left", validate="one_to_one",
                                 indicator=True)
        assert (check_df["_merge"] == "both").all()
        assert np.allclose(check_df["auc_m2"], check_df["auc"], atol=1e-6)
        assert np.allclose(check_df["auc_hi_m2"], check_df["auc_hi"], atol=1e-6)

    segments_df.round(6).to_csv(SEGMENT_TABLE, index=False)
    pooled_df.round(6).to_csv(POOLED_TABLE, index=False)
    summary_df.round(6).to_csv(SUMMARY_TABLE, index=False)
    print(f"Wrote {SEGMENT_TABLE.name} ({len(segments_df)} rows), {POOLED_TABLE.name} ({len(pooled_df)} rows), "
          f"{SUMMARY_TABLE.name} ({len(summary_df)} rows)")
    print(summary_df.round(3).T.to_string())


if __name__ == "__main__":
    main()
