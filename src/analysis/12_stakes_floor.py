"""Step 12: stakes and the eligibility floor (method spec v2, sections 1 and 7).

Input: data/processed/nfl_combine_analysis_ready.csv (analysis sample). Output:
- outputs/tables/stakes_by_segment.csv: client-band picks per year per era x position group,
  gamma-Poisson shrunk stakes with a 95 % interval, S_MIN and eligibility, both outcome fields
S_MIN comes from the training era only (half of an even share of its client-band picks per year)
and the same value applies to every era. Stakes mainly measures position volume in the client band.
The supplied-field version uses the hybrid client band of D-036 (drafted_raw == "Y" and corrected
round_slot 20-32), because the supplied file has no within-round slot.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import TABLES_DIR  # noqa: E402

STAKES_TABLE = TABLES_DIR / "stakes_by_segment.csv"


def main():
    sample_df = fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS)
    stakes_df = pd.concat(
        [fog.stakes_by_segment(sample_df, field) for field in cfg.OUTCOME_FIELDS], ignore_index=True
    )[["era", "position_primary", "outcome_field", "client_band_picks", "years", "stakes", "stakes_shrunk",
       "stakes_lo", "stakes_hi", "prior_shape", "prior_rate", "s_min", "eligible", "volume_rank"]]

    corrected_df = stakes_df[stakes_df["outcome_field"] == "drafted"]
    assert corrected_df["client_band_picks"].sum() == int(sample_df["in_client_band"].sum())
    print(f"S_MIN: {stakes_df.groupby('outcome_field')['s_min'].first().round(3).to_dict()}")
    stakes_df.round(6).to_csv(STAKES_TABLE, index=False)
    print(f"Wrote {STAKES_TABLE.name} ({len(stakes_df)} rows)")
    print(stakes_df.query("era != @cfg.EARLY_ERA").round(2).to_string(index=False))


if __name__ == "__main__":
    main()
