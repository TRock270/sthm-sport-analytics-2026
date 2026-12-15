"""Step 10: fog by segment (method spec v2, sections 4-6 and 8).

Input: data/processed/nfl_combine_analysis_ready.csv (analysis sample, 8,655 rows). Outputs:
- outputs/tables/fog_by_segment.csv: one row per era x position group x model x outcome field
- outputs/tables/fog_pooling.csv: between-segment variance tau2 per era x model x outcome field
- data/interim/10_oof_scores.parquet: out-of-fold score per row and model (reused by steps 11, 13, 14)
The segment fog values are associations between the public record and the league's selection;
they say nothing about player quality.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import INTERIM_DIR, TABLES_DIR  # noqa: E402

FOG_TABLE = TABLES_DIR / "fog_by_segment.csv"
POOLING_TABLE = TABLES_DIR / "fog_pooling.csv"
OOF_SCORES = INTERIM_DIR / "10_oof_scores.parquet"
COLUMNS = (
    ["era", "position_primary", "model", "outcome_field", "n", "n_drafted", "n_undrafted"]
    + [f"n_obs_{base}" for base in cfg.TEST_BASES]
    + ["share_z_fallback", "auc", "auc_lo", "auc_hi", "auc_repeat_sd", "auc_logit_se", "fog", "fog_lo",
       "fog_hi", "shrink_factor", "auc_shrunk_logit_sd", "auc_shrunk", "auc_shrunk_lo", "auc_shrunk_hi", "fog_shrunk",
       "fog_shrunk_lo", "fog_shrunk_hi", "fog_shrunk_dl", "rank_fog", "p_top3", "rank_lo80", "rank_hi80",
       "flag_small_segment"]
)


def main():
    sample_df = fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS)
    print(f"Analysis sample: {sample_df.shape}")
    fog_frames, score_frames = [], []
    for outcome_field in cfg.OUTCOME_FIELDS:
        labeled_df = sample_df.assign(y=fog.outcome(sample_df, outcome_field))
        fog_df, scores_df = fog.fog_by_segment(labeled_df, cfg.FOG_MODELS)
        fog_frames.append(fog_df.assign(outcome_field=outcome_field))
        score_frames.append(scores_df.assign(outcome_field=outcome_field))
        print(f"{outcome_field}: {len(fog_df)} segment x model fits")
    fog_df, pooling_df = fog.pool_within_era(pd.concat(fog_frames, ignore_index=True))

    fog_df = fog_df.merge(
        fog.segment_profile(sample_df), on=["era", "position_primary"], how="left", validate="many_to_one"
    ).assign(
        flag_small_segment=lambda d: (d["n_drafted"] < cfg.MIN_SEGMENT_N) | (d["n_undrafted"] < cfg.MIN_SEGMENT_N)
    )[COLUMNS]

    # Checks: every segment is fitted for every model and field, and counts add up to the sample.
    assert len(fog_df) == len(cfg.ERAS) * len(cfg.POSITION_GROUPS) * len(cfg.FOG_MODELS) * len(cfg.OUTCOME_FIELDS)
    per_model_n = fog_df.groupby(["model", "outcome_field"])["n"].sum()
    assert (per_model_n == cfg.ANALYSIS_SAMPLE_ROWS).all()
    assert fog_df[["auc", "auc_lo", "auc_hi", "auc_shrunk"]].notna().all().all()

    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    fog_df.round(6).to_csv(FOG_TABLE, index=False)
    pooling_df.round(6).to_csv(POOLING_TABLE, index=False)
    pd.concat(score_frames, ignore_index=True).to_parquet(OOF_SCORES, index=False)
    print(f"Wrote {FOG_TABLE.name} ({len(fog_df)} rows), {POOLING_TABLE.name}, {OOF_SCORES.name}")
    primary_df = fog_df.query("model == 'M2' and outcome_field == 'drafted'")
    print(primary_df[["era", "position_primary", "n", "n_undrafted", "auc", "auc_lo", "auc_hi", "fog_shrunk",
                      "p_top3", "share_z_fallback", "flag_small_segment"]].round(3).to_string(index=False))
    print(pooling_df.query("model == 'M2'").round(4).to_string(index=False))


if __name__ == "__main__":
    main()
