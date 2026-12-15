"""Step 03: add consolidated position and school labels from our reference crosswalks.

Inputs: data/interim/02_typed.parquet and the hand-curated tables in data/reference/
(position_crosswalk.csv, school_crosswalk.csv, franchise_crosswalk.csv; drafts from the Phase 0
audit, DQ-14, DQ-17, DQ-21). Output: data/interim/03_crosswalked.parquet.
Every raw label must map exactly once; raw labels stay in `position_raw` / `school_raw`.
Franchise labels are applied in step 04, after the draft fields are reconciled; here we only check
that every raw Team label is covered.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402

from src.utils.config import EXPECTED_ROWS, NA_CODE  # noqa: E402
from src.utils.paths import INTERIM_DIR, REFERENCE_DIR  # noqa: E402

INPUT = INTERIM_DIR / "02_typed.parquet"
OUTPUT = INTERIM_DIR / "03_crosswalked.parquet"


def read_reference(name):
    # keep_default_na=False: labels such as "NA" must stay text.
    return pd.read_csv(REFERENCE_DIR / name, dtype=str, keep_default_na=False)


def apply_crosswalk(player_year_df, crosswalk_df, key, label):
    """Left-join a crosswalk on its raw-label key and fail if any raw label is unmapped."""
    assert crosswalk_df[key].is_unique, f"{label}: duplicate keys in crosswalk"
    joined_df = player_year_df.merge(
        crosswalk_df, on=key, how="left", validate="many_to_one", indicator=True
    )
    counts = joined_df["_merge"].value_counts().to_dict()
    print(f"{label}: {len(player_year_df)} -> {len(joined_df)} rows, merge {counts}")
    unmapped = joined_df.loc[joined_df["_merge"] != "both", key].unique()
    assert len(unmapped) == 0, f"{label}: unmapped raw labels {list(unmapped)}"
    return joined_df.drop(columns="_merge")


def main():
    typed_df = pd.read_parquet(INPUT)
    position_df = read_reference("position_crosswalk.csv").drop(columns="rationale")
    school_df = read_reference("school_crosswalk.csv").drop(columns="school_recode_note").assign(
        school_recode_reason=lambda d: d["school_recode_reason"].replace("", pd.NA)
    )
    franchise_df = read_reference("franchise_crosswalk.csv")

    crosswalked_df = (
        typed_df.astype({"position_raw": str, "school_raw": str})
        .pipe(apply_crosswalk, position_df, "position_raw", "position")
        .pipe(apply_crosswalk, school_df, "school_raw", "school")
    )
    assert len(crosswalked_df) == EXPECTED_ROWS

    team_labels = set(typed_df["team_raw"].astype(str)) - {NA_CODE}
    missing_teams = team_labels - set(franchise_df["team_raw"])
    assert not missing_teams, f"franchise crosswalk misses {missing_teams}"
    unused_crosswalk_rows = {
        "position": set(position_df["position_raw"]) - set(typed_df["position_raw"].astype(str)),
        "school": set(school_df["school_raw"]) - set(typed_df["school_raw"].astype(str)),
    }
    assert not any(unused_crosswalk_rows.values()), unused_crosswalk_rows

    print("position_primary:", crosswalked_df["position_primary"].value_counts().to_dict())
    print("position_coarse:", crosswalked_df["position_coarse"].value_counts().to_dict())
    print(
        f"schools: {crosswalked_df['school_raw'].nunique()} raw labels -> "
        f"{crosswalked_df['school_clean'].nunique()} cleaned; "
        f"{int(crosswalked_df['school_recode_reason'].notna().sum())} rows recoded"
    )
    crosswalked_df.to_parquet(OUTPUT, index=False)
    print(f"Wrote {OUTPUT.name}: {crosswalked_df.shape}")


if __name__ == "__main__":
    main()
