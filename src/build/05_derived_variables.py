"""Step 05: derived variables, quality flags, exclusion flags and within-cell z-scores.

Input: data/interim/04_reconciled.parquet. Output: data/interim/05_derived.parquet (8,968 rows).
Every flag is a rule on substantive variables; thresholds live in src/utils/config.py.
Exclusion flags (`exclude_<reason>`) mark rows that no analysis uses; all rows stay in the file
(Tom, 2026-11-02: keep and flag). DNP never excludes a row: test models use available cases.
Test z-scores: `z_<test>` within position x year (D-022), `z_<test>_era` within position x era and
`z_<test>_fb` = year-level where it exists, else era-level (small-cell fallback, D-034).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402

from src.build.cleaning import zscore_within  # noqa: E402
from src.utils.config import (  # noqa: E402
    COMMON_BATTERY,
    ERAS,
    ERAS_FINE,
    EXPECTED_ROWS,
    FORTY_BACKFILL_LAST_YEAR,
    OL_MIN_PLAUSIBLE_WEIGHT,
    PRO_DAY_YEAR,
    REENTRY_MAX_GAP,
    REENTRY_MAX_WEIGHT_DIFF,
    SCHOOL_TIER_TOP,
    TEST_BASES,
    TEST_DIRECTION,
    THREE_CONE_MIN_GAP,
    Z_MIN_CELL_N,
)
from src.utils.paths import INTERIM_DIR, REFERENCE_DIR  # noqa: E402

INPUT = INTERIM_DIR / "04_reconciled.parquet"
OUTPUT = INTERIM_DIR / "05_derived.parquet"
MEASURES = ["height_in", "weight_lb"] + TEST_BASES


def label_era(years, eras):
    labels = pd.Series(pd.NA, index=years.index, dtype="string")
    for label, (first, last) in eras.items():
        labels = labels.mask(years.between(first, last), label)
    assert labels.notna().all()
    return labels


def flag_reentry(player_year_df):
    """Same person recorded in two years (DQ-20): same normalized name and position group at most
    REENTRY_MAX_GAP years apart, and either the same school or, after a transfer, the same height
    and nearly the same weight. Same-name rows that fail this are treated as namesakes."""
    keyed_df = player_year_df[
        ["source_row", "name_key", "position_primary", "year", "school_key", "height_in", "weight_lb"]
    ]
    pairs_df = keyed_df.merge(keyed_df, on=["name_key", "position_primary"], suffixes=("", "_other"))
    gap = (pairs_df["year"] - pairs_df["year_other"]).abs()
    same_school = pairs_df["school_key"] == pairs_df["school_key_other"]
    same_body = (pairs_df["height_in"] == pairs_df["height_in_other"]) & (
        (pairs_df["weight_lb"] - pairs_df["weight_lb_other"]).abs() <= REENTRY_MAX_WEIGHT_DIFF
    )
    is_reentry = (gap > 0) & (gap <= REENTRY_MAX_GAP) & (same_school | same_body)
    return player_year_df["source_row"].isin(pairs_df.loc[is_reentry, "source_row"])


def flag_duplicate_row(player_year_df):
    """DQ-05: same year, same name key and identical recorded measurements (at least two tests
    observed). The copy is the row without a draft-record match when its twin has one."""
    observed_tests = player_year_df[TEST_BASES].notna().sum(axis=1)
    keys = ["year", "name_key"] + MEASURES
    candidates_df = player_year_df[observed_tests >= 2].assign(
        **{m: player_year_df[m].fillna(-1.0) for m in MEASURES}
    )
    group_size = candidates_df.groupby(keys)["source_row"].transform("size")
    any_drafted = candidates_df.groupby(keys)["drafted"].transform(lambda s: (s == "Y").any())
    copies = candidates_df[(group_size > 1) & any_drafted & (candidates_df["drafted"] == "N")]
    return player_year_df["source_row"].isin(copies["source_row"])


def era_fallback_z(values, year_z, era_cell, direction, min_n):
    """Small-cell fallback (D-034, method spec section 4). `values` are the reference values (excluded
    rows and implausible values already missing); `year_z` is the position x year z-score. Returns the
    sign-aligned z-score against position x era for every value, the fallback z-score (year-level where
    it exists, else era-level) and its source label ("year", "era" or missing)."""
    z_era = direction * zscore_within(values, era_cell, min_n)
    z_fallback = year_z.fillna(z_era)
    z_source = (
        pd.Series(pd.NA, index=values.index, dtype="string")
        .mask(z_fallback.notna(), "era")
        .mask(year_z.notna(), "year")
    )
    return z_era, z_fallback, z_source


def flag_school_tier_high(player_year_df, in_sample, top_n):
    """Check C14: school_clean is among the top_n schools by rows of the analysis sample in the same
    era; schools tied with the top_n-th count are included. No outcome is used."""
    counts = (
        player_year_df[in_sample].groupby(["era", "school_clean"]).size().rename("school_rows").reset_index()
    )
    cutoff = counts.groupby("era")["school_rows"].transform(lambda s: s.nlargest(top_n).min())
    tier_df = counts.loc[counts["school_rows"] >= cutoff, ["era", "school_clean"]].assign(tier=True)
    print("school_tier_high schools per era:", tier_df.groupby("era").size().to_dict())
    flagged_df = player_year_df[["era", "school_clean"]].merge(
        tier_df, on=["era", "school_clean"], how="left", validate="many_to_one", indicator=True
    )
    print(f"school_tier_high: {len(player_year_df)} -> {len(flagged_df)} rows, "
          f"merge {flagged_df['_merge'].value_counts().to_dict()}")
    assert len(flagged_df) == len(player_year_df) and set(flagged_df["_merge"]) <= {"both", "left_only"}
    return flagged_df["tier"].fillna(False).astype(bool).to_numpy()


def add_franchise(player_year_df):
    """DQ-21: historical team labels -> current franchise (only for drafted rows)."""
    franchise_df = pd.read_csv(REFERENCE_DIR / "franchise_crosswalk.csv", dtype=str, keep_default_na=False)[
        ["team_raw", "franchise_current", "franchise_abbr"]
    ].rename(columns={"team_raw": "team"})
    with_franchise_df = player_year_df.merge(
        franchise_df, on="team", how="left", validate="many_to_one", indicator=True
    )
    print(f"franchise: {len(player_year_df)} -> {len(with_franchise_df)} rows, "
          f"merge {with_franchise_df['_merge'].value_counts().to_dict()}")
    drafted = with_franchise_df["drafted"] == "Y"
    assert (with_franchise_df.loc[drafted, "_merge"] == "both").all(), "team label without franchise"
    return with_franchise_df.drop(columns="_merge")


def main():
    player_year_df = pd.read_parquet(INPUT).pipe(add_franchise)
    dnp_columns = [f"dnp_{base}" for base in TEST_BASES]
    other_than_forty = [f"dnp_{base}" for base in TEST_BASES if base != "forty_yd_dash"]

    player_year_df = player_year_df.assign(
        era=label_era(player_year_df["year"], ERAS),
        era_fine=label_era(player_year_df["year"], ERAS_FINE),
        is_proday_2021=player_year_df["year"] == PRO_DAY_YEAR,
        n_tests_completed=len(TEST_BASES) - player_year_df[dnp_columns].sum(axis=1),
        # D-038: all three common-battery results recorded (40, vertical, broad); no reason is implied.
        has_common_battery=~player_year_df[[f"dnp_{base}" for base in COMMON_BATTERY]].any(axis=1),
        is_specialist=player_year_df["position_primary"] == "ST",
        flag_two_way=player_year_df["position_raw"] == "CB/WR",
        flag_forty_only_pre2017=(player_year_df["year"] <= FORTY_BACKFILL_LAST_YEAR)
        & ~player_year_df["dnp_forty_yd_dash"]
        & player_year_df[other_than_forty].all(axis=1),
        flag_implausible_body=(player_year_df["position_primary"] == "OL")
        & (player_year_df["weight_lb"] < OL_MIN_PLAUSIBLE_WEIGHT),
        flag_implausible_three_cone=(
            player_year_df["three_cone_drill"] - player_year_df["shuttle_20yd"] < THREE_CONE_MIN_GAP
        ),
        player_id=(
            player_year_df["year"].astype(str) + "_" + player_year_df["name_key"] + "_"
            + player_year_df["school_key"] + "_" + player_year_df["position_primary"].str.lower()
        ),
    )
    player_year_df = player_year_df.assign(
        flag_all_dnp=player_year_df["n_tests_completed"] == 0,
        flag_reentry=flag_reentry(player_year_df),
        flag_duplicate_row=flag_duplicate_row(player_year_df),
    )
    # Exclusions: a duplicated person (DQ-05) and records whose position cannot be trusted (DQ-11:
    # "OL" below the lightest plausible OL weight, including the 2021 Patterson mis-entry).
    player_year_df = player_year_df.assign(
        exclude_duplicate_row=player_year_df["flag_duplicate_row"],
        exclude_implausible_body=player_year_df["flag_implausible_body"],
    )
    player_year_df["exclude_any"] = player_year_df[["exclude_duplicate_row", "exclude_implausible_body"]].any(
        axis=1
    )

    # Sign-aligned z-scores within position_primary x year (higher = better), available cases,
    # excluded rows and implausible values left out of the reference. 2021 pro days are their own year.
    reference = ~player_year_df["exclude_any"]
    cell = player_year_df["position_primary"] + "_" + player_year_df["year"].astype(str)
    for base in TEST_BASES:
        values = player_year_df[base].where(reference)
        if base == "three_cone_drill":
            values = values.where(~player_year_df["flag_implausible_three_cone"])
        player_year_df[f"z_{base}"] = TEST_DIRECTION[base] * zscore_within(values, cell, Z_MIN_CELL_N)
    for base in ["height_in", "weight_lb"]:
        player_year_df[f"z_{base}"] = zscore_within(player_year_df[base].where(reference), cell, Z_MIN_CELL_N)

    # Small-cell fallback (D-034): taken results without a position x year z-score are standardized
    # against position x era. Eras equal the backtest windows, so no reference crosses a window.
    # The 2021 pro days form their own reference cell (D-040): pro-day and Combine results differ.
    era_reference = player_year_df["era"].where(player_year_df["year"] != PRO_DAY_YEAR, str(PRO_DAY_YEAR))
    era_cell = player_year_df["position_primary"] + "_" + era_reference
    for base in TEST_BASES:
        values = player_year_df[base].where(reference)
        if base == "three_cone_drill":
            values = values.where(~player_year_df["flag_implausible_three_cone"])
        z_era, z_fallback, z_source = era_fallback_z(
            values, player_year_df[f"z_{base}"], era_cell, TEST_DIRECTION[base], Z_MIN_CELL_N
        )
        player_year_df[f"z_{base}_era"] = z_era
        player_year_df[f"z_{base}_fb"] = z_fallback
        player_year_df[f"z_source_{base}"] = z_source
    in_sample = reference & ~player_year_df["is_specialist"]
    player_year_df["school_tier_high"] = flag_school_tier_high(player_year_df, in_sample, SCHOOL_TIER_TOP)

    # Checks
    assert len(player_year_df) == EXPECTED_ROWS
    assert player_year_df.loc[~player_year_df["exclude_duplicate_row"], "player_id"].is_unique
    for base in TEST_BASES:
        z_values = player_year_df[f"z_{base}"]
        assert z_values[player_year_df[f"dnp_{base}"]].isna().all(), f"z_{base} defined for a DNP"
        lost = int((player_year_df[base].notna() & reference & z_values.isna()).sum())
        print(f"z_{base}: {int(z_values.notna().sum())} values; observed but in cells < {Z_MIN_CELL_N}: {lost}")
        z_fallback = player_year_df[f"z_{base}_fb"]
        assert z_fallback[player_year_df[f"dnp_{base}"]].isna().all(), f"z_{base}_fb defined for a DNP"
        assert (z_fallback[z_values.notna()] == z_values[z_values.notna()]).all()
        assert (player_year_df[f"z_source_{base}"].notna() == z_fallback.notna()).all()
        by_era = (
            player_year_df[in_sample & (player_year_df[f"z_source_{base}"] == "era")].groupby("era").size()
        )
        print(f"  z_{base}_fb from the era reference (analysis sample): {by_era.to_dict()}")
    flag_columns = [c for c in player_year_df.columns if c.startswith(("flag_", "exclude_", "is_"))]
    print("Flag counts:", {c: int(player_year_df[c].sum()) for c in flag_columns})
    print("era:", player_year_df["era"].value_counts().sort_index().to_dict())
    print("has_common_battery by era:", player_year_df.groupby("era")["has_common_battery"].mean().round(3).to_dict())
    print("n_tests_completed:", player_year_df["n_tests_completed"].value_counts().sort_index().to_dict())
    print(player_year_df.loc[player_year_df["flag_reentry"] | player_year_df["exclude_any"],
                             ["source_row", "year", "first_raw", "last_raw", "position_raw", "school_raw",
                              "flag_reentry", "exclude_duplicate_row", "exclude_implausible_body"]].to_string())
    player_year_df.to_parquet(OUTPUT, index=False)
    print(f"Wrote {OUTPUT.name}: {player_year_df.shape}")


if __name__ == "__main__":
    main()
