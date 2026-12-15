"""Step 06: export the analysis-ready dataset and the recode/exclusion log.

Input: data/interim/05_derived.parquet. Outputs:
- data/processed/nfl_combine_analysis_ready.csv and .xlsx (all 8,968 rows; models filter on
  `exclude_any`; missing values are empty cells, see the codebook for what each one means)
- outputs/tables/recode_log.csv (every recode, flag and exclusion rule with its row count, R-B7)
- outputs/tables/draft_reconciliation_by_year.csv (raw vs corrected draft field by year)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402

from src.utils.config import EXPECTED_ROWS, SOURCE_TO_BASE, TEST_BASES, Z_MIN_CELL_N  # noqa: E402
from src.utils.io import write_xlsx  # noqa: E402
from src.utils.paths import INTERIM_DIR, PROCESSED_DIR, TABLES_DIR  # noqa: E402

INPUT = INTERIM_DIR / "05_derived.parquet"
DATASET_CSV = PROCESSED_DIR / "nfl_combine_analysis_ready.csv"
DATASET_XLSX = PROCESSED_DIR / "nfl_combine_analysis_ready.xlsx"
RECODE_LOG = TABLES_DIR / "recode_log.csv"
DRAFT_BY_YEAR = TABLES_DIR / "draft_reconciliation_by_year.csv"

ID_COLUMNS = ["player_id", "source_row", "year"]
RAW_COLUMNS = [f"{base}_raw" for base in SOURCE_TO_BASE.values()]
LABEL_COLUMNS = [
    "position_fine", "position_primary", "position_coarse", "school_clean", "school_recode_reason",
    "school_tier_high", "era", "era_fine", "is_proday_2021", "is_specialist",
]
MEASURE_COLUMNS = ["height_in", "weight_lb"] + [
    column for base in TEST_BASES for column in (base, f"dnp_{base}")
] + ["n_tests_completed", "has_common_battery"]
DRAFT_COLUMNS = [
    "drafted", "team", "round", "pick", "round_slot", "in_client_band", "franchise_current",
    "franchise_abbr", "draft_match_tier", "draft_recode_type", "flag_draft_recoded",
    "flag_name_merge_copy", "flag_raw_pick_wrong", "flag_school_disagrees_external",
]
FLAG_COLUMNS = [
    "flag_all_dnp", "flag_forty_only_pre2017", "flag_implausible_body", "flag_implausible_three_cone",
    "flag_two_way", "flag_reentry", "flag_duplicate_row",
    "exclude_duplicate_row", "exclude_implausible_body", "exclude_any",
]
FLAG_RULES = {
    "flag_all_dnp": "n_tests_completed == 0",
    "flag_forty_only_pre2017": "year <= 2016 and only the 40-yd dash recorded (other five tests DNP)",
    "flag_implausible_body": 'position_primary == "OL" and weight_lb < 260',
    "flag_implausible_three_cone": "three_cone_drill - shuttle_20yd < 2.0 s",
    "flag_two_way": 'position_raw == "CB/WR"',
    "flag_reentry": "same name key and position group in another year <= 3 years apart, and same school "
    "or same height with weight within 5 lb",
    "flag_duplicate_row": "same year, name key and identical measurements (>= 2 tests observed); the row "
    "without a draft-record match when its twin has one",
}
Z_COLUMNS = [f"z_{base}" for base in TEST_BASES] + ["z_height_in", "z_weight_lb"] + [
    column for base in TEST_BASES for column in (f"z_{base}_era", f"z_{base}_fb", f"z_source_{base}")
]
EXPORT_COLUMNS = ID_COLUMNS + RAW_COLUMNS + LABEL_COLUMNS + MEASURE_COLUMNS + DRAFT_COLUMNS + FLAG_COLUMNS + Z_COLUMNS


def build_recode_log(player_year_df):
    """One row per rule: what it does, which variables, how many rows it touches."""
    n = len(player_year_df)
    rules = []

    def add(rule_id, variables, rule, handling, rows):
        rules.append({"rule_id": rule_id, "variables": variables, "rule": rule,
                      "handling": handling, "rows_affected": int(rows)})

    for base in TEST_BASES:
        add(f"M-DNP-{base}", f"{base}, dnp_{base}", f'{base}_raw == "DNP"',
            "value missing (never 0), indicator True, row kept", player_year_df[f"dnp_{base}"].sum())
    add("M-NA", "team, round, pick", 'team_raw/round_raw/pick_raw == "NA" (asserted: exactly when drafted_raw == "N")',
        "not applicable (undrafted); converted to missing only after the assertion",
        (player_year_df["drafted_raw"] == "N").sum())
    for scheme in ["position_fine", "position_primary", "position_coarse"]:
        add(f"C-POS-{scheme.split('_')[1].upper()}", scheme,
            f"data/reference/position_crosswalk.csv (25 raw labels): {scheme} != position_raw",
            "raw label kept in position_raw",
            (player_year_df[scheme] != player_year_df["position_raw"]).sum())
    add("C-SCHOOL", "school_clean", "data/reference/school_crosswalk.csv (358 raw -> 302 cleaned)",
        "abbreviations, aliases, renames, one encoding error; raw kept in school_raw",
        player_year_df["school_recode_reason"].notna().sum())
    add("C-FRANCHISE", "franchise_current, franchise_abbr", "data/reference/franchise_crosswalk.csv (37 -> 32)",
        "historical team label -> current franchise; team keeps the label of the draft year",
        ((player_year_df["drafted"] == "Y") & (player_year_df["team"] != player_year_df["franchise_current"])).sum())
    for recode_type in ["N_to_Y", "Y_to_N", "pick_team_or_round_changed"]:
        add(f"D-{recode_type}", "drafted, team, round, pick", f'draft_recode_type == "{recode_type}"',
            "corrected from nflverse draft_picks (X-01); raw kept in *_raw",
            (player_year_df["draft_recode_type"] == recode_type).sum())
    for tier, count in player_year_df["draft_match_tier"].value_counts().sort_index().items():
        add(f"D-TIER-{tier}", "draft_match_tier", f'draft_match_tier == "{tier}"',
            "match evidence for the draft fields (see codebook)", count)
    add("F-NAME-MERGE-COPY", "flag_name_merge_copy",
        "coded Y and raw team/round/pick equal a pick (any year) made by a player with the same name (DQ-02)",
        "flag; draft fields corrected (undrafted unless an own pick is found)", player_year_df["flag_name_merge_copy"].sum())
    add("F-RAW-PICK-WRONG", "flag_raw_pick_wrong",
        "coded Y, raw pick belongs to another player, not a namesake copy (DQ-03)",
        "flag; re-matched to the own pick", player_year_df["flag_raw_pick_wrong"].sum())
    add("F-DRAFT-RECODED", "flag_draft_recoded", 'draft_recode_type != "none"',
        "flag; raw values kept in *_raw", player_year_df["flag_draft_recoded"].sum())
    add("F-SCHOOL-EXT", "flag_school_disagrees_external",
        "matched draft record lists a different college than school_clean", "flag only, school not recoded",
        player_year_df["flag_school_disagrees_external"].sum())
    for flag in FLAG_COLUMNS[:7]:
        add(f"F-{flag}", flag, FLAG_RULES[flag], "flag only, row kept", player_year_df[flag].sum())
    add("Z-THREE-CONE", "z_three_cone_drill", "flag_implausible_three_cone",
        "value kept in three_cone_drill, left out of the z-score", player_year_df["flag_implausible_three_cone"].sum())
    # Missing z-scores for observed, non-excluded values, by reason (the same reference as step 05).
    cell = player_year_df["position_primary"] + "_" + player_year_df["year"].astype(str)
    for base in TEST_BASES:
        reference = player_year_df[base].where(~player_year_df["exclude_any"])
        masked = pd.Series(False, index=player_year_df.index)
        if base == "three_cone_drill":
            masked = player_year_df["flag_implausible_three_cone"]
        reference = reference.where(~masked)
        cell_n = reference.groupby(cell).transform("count")
        cell_sd = reference.groupby(cell).transform("std")
        lost = player_year_df[base].notna() & ~player_year_df["exclude_any"] & player_year_df[f"z_{base}"].isna()
        add(f"Z-SMALL-{base}", f"z_{base}", "position_primary x year cell has < Z_MIN_CELL_N observed values",
            "z-score missing; raw value kept", (lost & ~masked & (cell_n < Z_MIN_CELL_N)).sum())
        add(f"Z-ZERO-SD-{base}", f"z_{base}", "cell has >= Z_MIN_CELL_N values but zero spread",
            "z-score missing; raw value kept", (lost & ~masked & (cell_n >= Z_MIN_CELL_N) & (cell_sd <= 0)).sum())
        unexplained = lost & ~masked & (cell_n >= Z_MIN_CELL_N) & (cell_sd > 0)
        assert not unexplained.any(), f"z_{base}: missing z-score without a documented reason"
        add(f"Z-FALLBACK-{base}", f"z_{base}_fb, z_source_{base}",
            f"all rows incl. specialists: taken, plausible result in a row with exclude_any == False, z_{base} "
            "missing, and the position_primary x era cell (2021: its own cell, D-040) has >= Z_MIN_CELL_N values with SD > 0",
            "z-score against position x era (D-034); z_source = 'era'",
            (player_year_df[f"z_source_{base}"] == "era").sum())
        add(f"Z-NONE-{base}", f"z_{base}_fb",
            "all rows incl. specialists: taken result, row not excluded, value plausible, but no z-score at "
            "year or era level",
            "z-score missing; models use 0 (the reference mean) without a DNP flag",
            (lost & ~masked & player_year_df[f"z_{base}_fb"].isna()).sum())
    add("X-DUPLICATE", "exclude_duplicate_row", "flag_duplicate_row (DQ-05)", "excluded from all analyses, row kept",
        player_year_df["exclude_duplicate_row"].sum())
    add("X-IMPLAUSIBLE-BODY", "exclude_implausible_body", "flag_implausible_body (DQ-11)",
        "excluded from all analyses (position group not trustworthy), row kept",
        player_year_df["exclude_implausible_body"].sum())
    add("X-ANY", "exclude_any", "exclude_duplicate_row | exclude_implausible_body",
        "rows used by the analysis: exclude_any == False", player_year_df["exclude_any"].sum())
    add("X-SPECIALIST-ANALYSIS", "is_specialist", 'position_primary == "ST" in a row with exclude_any == False',
        "kept in the dataset; not in the analysis sample of the fog models (method spec section 2)",
        (player_year_df["is_specialist"] & ~player_year_df["exclude_any"]).sum())
    log_df = pd.DataFrame(rules).assign(share_of_rows=lambda d: (d["rows_affected"] / n).round(4))
    return log_df


def build_draft_by_year(player_year_df):
    return (
        player_year_df.assign(
            drafted_raw_flag=player_year_df["drafted_raw"] == "Y",
            drafted_corrected=player_year_df["drafted"] == "Y",
            n_to_y=player_year_df["draft_recode_type"] == "N_to_Y",
            y_to_n=player_year_df["draft_recode_type"] == "Y_to_N",
            pick_changed=player_year_df["draft_recode_type"] == "pick_team_or_round_changed",
        )
        .groupby("year")
        .agg(
            n_rows=("source_row", "size"),
            drafted_raw_n=("drafted_raw_flag", "sum"),
            drafted_corrected_n=("drafted_corrected", "sum"),
            recoded_n_to_y=("n_to_y", "sum"),
            recoded_y_to_n=("y_to_n", "sum"),
            pick_changed=("pick_changed", "sum"),
        )
        .assign(
            drafted_rate_raw=lambda d: (d["drafted_raw_n"] / d["n_rows"]).round(4),
            drafted_rate_corrected=lambda d: (d["drafted_corrected_n"] / d["n_rows"]).round(4),
            difference_pts=lambda d: (100 * (d["drafted_rate_corrected"] - d["drafted_rate_raw"])).round(2),
        )
        .reset_index()
    )


def main():
    player_year_df = pd.read_parquet(INPUT)
    assert len(player_year_df) == EXPECTED_ROWS
    missing = set(EXPORT_COLUMNS) - set(player_year_df.columns)
    assert not missing, f"export columns not built: {missing}"
    dropped = sorted(set(player_year_df.columns) - set(EXPORT_COLUMNS))
    print(f"Internal columns not exported (matching keys): {dropped}")

    analysis_ready_df = player_year_df[EXPORT_COLUMNS].sort_values("source_row").reset_index(drop=True)
    analysis_ready_df = analysis_ready_df.astype(
        {c: bool for c in analysis_ready_df.columns if str(analysis_ready_df[c].dtype).startswith("bool")}
    )
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    analysis_ready_df.to_csv(DATASET_CSV, index=False, na_rep="")
    write_xlsx(DATASET_XLSX, {"analysis_ready": analysis_ready_df})
    print(f"Wrote {DATASET_CSV.name} and {DATASET_XLSX.name}: {analysis_ready_df.shape}")
    print(f"Rows used by analyses (exclude_any == False): {int((~analysis_ready_df['exclude_any']).sum())}")

    recode_log_df = build_recode_log(player_year_df)
    recode_log_df.to_csv(RECODE_LOG, index=False)
    print(f"Wrote {RECODE_LOG.name}: {len(recode_log_df)} rules")
    draft_by_year_df = build_draft_by_year(player_year_df)
    draft_by_year_df.to_csv(DRAFT_BY_YEAR, index=False)
    print(draft_by_year_df[["year", "drafted_rate_raw", "drafted_rate_corrected", "difference_pts"]]
          .query("difference_pts != 0").to_string(index=False))


if __name__ == "__main__":
    main()
