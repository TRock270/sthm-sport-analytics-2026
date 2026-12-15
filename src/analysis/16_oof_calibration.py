"""Step 16 (post hoc sensitivity, D-039): calibration of the segment out-of-fold AUCs.

Inputs: data/processed/nfl_combine_analysis_ready.csv, outputs/tables/fog_by_segment.csv and
priority_ranking.csv. Outputs:
- outputs/tables/oof_calibration.csv: per era x position group and model (M0, M2, MD; corrected field) the
  primary out-of-fold AUC, the mean and range of the per-repeat AUCs, the apparent AUC and the Harrell
  optimism-corrected AUC
- outputs/tables/oof_calibration_ranking.csv: the top-3-eligible 2022-26 groups ranked by each AUC version
Out-of-fold AUCs dip below 0.5 when features carry no signal, and averaging scores over repeats deepens
the dip. Harrell's correction estimates the in-sample optimism instead, so it is not affected by that dip.
The primary estimator, the rules and the rankings of steps 10-14 are unchanged.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import TABLES_DIR  # noqa: E402

CALIBRATION_TABLE = TABLES_DIR / "oof_calibration.csv"
RANKING_TABLE = TABLES_DIR / "oof_calibration_ranking.csv"
AUC_VERSIONS = ["auc", "auc_repeat_mean", "auc_harrell"]


def calibrate(sample_df):
    labeled_df = sample_df.assign(y=fog.outcome(sample_df, "drafted"))
    rows = []
    for era in cfg.ERAS:
        for group in cfg.POSITION_GROUPS:
            segment_df = labeled_df[(labeled_df["era"] == era) & (labeled_df["position_primary"] == group)]
            y = segment_df["y"].to_numpy(dtype=bool)
            for model in cfg.CALIBRATION_MODELS:
                X = fog.feature_matrix(segment_df, cfg.FOG_MODELS[model])
                scores, repeat_aucs = fog.oof_scores(X, y, cfg.C_RIDGE, cfg.CV_SPLITS, cfg.CV_REPEATS,
                                                     cfg.SEED_MODEL)
                apparent, corrected = fog.harrell_corrected_auc(X, y, cfg.C_RIDGE, cfg.N_BOOT_HARRELL,
                                                                fog.segment_seed(era, group))
                rows.append({"era": era, "position_primary": group, "model": model, "outcome_field": "drafted",
                             "n": len(y), "n_drafted": int(y.sum()), "n_undrafted": int((~y).sum()),
                             "auc": fog.auc_rank(y, scores), "auc_repeat_mean": repeat_aucs.mean(),
                             "auc_repeat_min": repeat_aucs.min(), "auc_repeat_max": repeat_aucs.max(),
                             "auc_apparent": apparent, "auc_harrell": corrected, "optimism": apparent - corrected})
    return pd.DataFrame(rows)


def rank_versions(calibration_df):
    """Rank 1 = lowest AUC (highest fog) among the top-3-eligible 2022-26 groups, per AUC version."""
    ranking_df = pd.read_csv(TABLES_DIR / "priority_ranking.csv").query("outcome_field == 'drafted' and top3_eligible")
    m2_df = calibration_df.query("era == @cfg.PRIORITY_ERA and model == 'M2'")
    ranked_df = ranking_df[["position_primary", "rank_priority", "fog_shrunk"]].merge(
        m2_df[["position_primary"] + AUC_VERSIONS], on="position_primary", how="left", validate="one_to_one",
        indicator=True)
    assert (ranked_df.pop("_merge") == "both").all()
    for version in AUC_VERSIONS:
        ranked_df[f"rank_{version}"] = ranked_df[version].rank(method="min").astype(int)
        ranked_df[f"in_top3_{version}"] = ranked_df[f"rank_{version}"] <= cfg.K_TOP
        ranked_df[f"spearman_{version}_vs_priority"] = fog.spearman(-ranked_df[version], ranked_df["fog_shrunk"])
    return ranked_df.sort_values("rank_priority")


def main():
    sample_df = fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS)
    calibration_df = calibrate(sample_df)
    # The recomputed out-of-fold AUC must equal the step 10 value (same folds and seed).
    primary_df = pd.read_csv(TABLES_DIR / "fog_by_segment.csv").query("outcome_field == 'drafted'")
    check_df = calibration_df.merge(primary_df[["era", "position_primary", "model", "auc"]],
                                    on=["era", "position_primary", "model"], suffixes=("", "_step10"),
                                    validate="one_to_one")
    assert np.allclose(check_df["auc"], check_df["auc_step10"], atol=1e-6)
    assert len(calibration_df) == len(cfg.ERAS) * len(cfg.POSITION_GROUPS) * len(cfg.CALIBRATION_MODELS)
    ranking_df = rank_versions(calibration_df)

    calibration_df.round(6).to_csv(CALIBRATION_TABLE, index=False)
    ranking_df.round(6).to_csv(RANKING_TABLE, index=False)
    print(f"Wrote {CALIBRATION_TABLE.name} ({len(calibration_df)} rows), {RANKING_TABLE.name}")
    print(calibration_df.query("era == @cfg.PRIORITY_ERA").round(3).to_string(index=False))
    print(ranking_df.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
