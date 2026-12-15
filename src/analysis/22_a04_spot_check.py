"""Step 22 (Phase 4, D-051, D-053): error share of the corrected draft fields in the A-04 hand spot-check.

Reads the signed check sheet data/reference/validation/a04_spot_check.csv (written by src/validation/a04_fetch_wikipedia.py and
completed by hand: claude_verdict for every row, tom_check for the rows Tom checks). The sample is drawn again from the
dataset and must have exactly the keys of the sheet, so the sheet cannot drift from the seeded design. Error rule
(D-053, Tom): a drafted row is wrong if Wikipedia lists another person at (year, pick); an undrafted row is wrong if
the player is listed in that year's draft; a school difference alone is a flag, not an error.

Input: data/processed/nfl_combine_analysis_ready.csv, data/interim/10_oof_scores.parquet, the sheet.
Reading (Tom, D-056): per stratum is primary; one extra row pools the recoded strata without weights (the
dl_top_undrafted rows are not recoded rows and stay out of it). Unweighted means T2 counts by its sample share
(15 of 37), not by its population share (158 of 208); the row says so in its name.

Output: outputs/tables/a04_spot_check.csv (one row per stratum, the unweighted pooled row and, D-060, the
population-weighted conservative bound).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402
from statsmodels.stats.proportion import proportion_confint  # noqa: E402

from src.analysis.a04_sample import KEY, draw_sample  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import INTERIM_DIR, PROCESSED_DIR, REFERENCE_DIR, TABLES_DIR  # noqa: E402

SHEET = REFERENCE_DIR / "validation" / "a04_spot_check.csv"  # not hashed by the step 04 fingerprint
TABLE = TABLES_DIR / "a04_spot_check.csv"
VERDICTS = {"correct", "error"}
POOLED = "all_recoded_unweighted"
WEIGHTED = "all_recoded_weighted_bound"  # D-060: population-weighted sum of the per-stratum Wilson bounds
TOM_CHECKS = {"agree", "disagree"}


def read_sheet(sample_df):
    sheet_df = pd.read_csv(SHEET, dtype=str, keep_default_na=False).astype({"year": int})
    # Keys, stratum and Tom's selection must equal the redrawn design (data audit, Phase 4 gate).
    design_df = sample_df[KEY + ["stratum", "tom_checks"]].assign(tom_checks=lambda d: d["tom_checks"].astype(str))
    keys = sheet_df.merge(design_df, on=KEY + ["stratum", "tom_checks"], how="outer", validate="one_to_one",
                          indicator=True)
    print(f"Sheet vs seeded sample: {keys['_merge'].value_counts().to_dict()}")
    assert (keys["_merge"] == "both").all(), "the sheet does not match the seeded sample"
    assert sheet_df["claude_verdict"].isin(VERDICTS).all(), "every row needs claude_verdict correct or error"
    tom_rows = sheet_df["tom_checks"] == "True"
    assert sheet_df.loc[tom_rows, "tom_check"].isin(TOM_CHECKS).all(), "a row Tom checks has no tom_check"
    assert (sheet_df.loc[~tom_rows, "tom_check"] == "").all()
    unresolved = tom_rows & (sheet_df["tom_check"] == "disagree") & (sheet_df["note"] == "")
    assert not unresolved.any(), "a disagreement between Tom and Claude needs a note with its resolution"
    return sheet_df


def assert_current(sheet_df, dataset_df):
    """The verdicts refer to the dataset as it is now: our_drafted and our_pick equal the current values."""
    current_df = dataset_df.assign(year=dataset_df["year"].astype(int))[KEY + ["drafted", "pick"]]
    joined_df = sheet_df.merge(current_df, on=KEY, how="left", validate="one_to_one", indicator=True)
    assert (joined_df["_merge"] == "both").all()
    assert (joined_df["our_drafted"] == joined_df["drafted"]).all(), "a sampled row changed its draft status"
    assert (joined_df["our_pick"] == joined_df["pick"]).all(), "a sampled row changed its pick"


def stratum_rows(sheet_df, recoded_counts):
    recoded_df = sheet_df[sheet_df["stratum"].isin(recoded_counts)]
    groups = list(sheet_df.groupby("stratum", sort=False)) + [(POOLED, recoded_df)]
    rows = []
    for stratum, stratum_df in groups:
        population = (sum(recoded_counts.values()) if stratum == POOLED
                      else recoded_counts.get(stratum, cfg.A04_DL_TOP_N))
        n, errors = len(stratum_df), int((stratum_df["claude_verdict"] == "error").sum())
        lo, hi = proportion_confint(errors, n, method="wilson")
        drafted = stratum_df["our_drafted"] == "Y"
        rows.append({
            "stratum": stratum, "n_population": population, "n_checked": n,
            "n_errors": errors, "error_share": errors / n, "error_share_lo": lo, "error_share_hi": hi,
            "n_school_flag": int((drafted & (stratum_df["college_agrees"] == "False")).sum()),
            "n_tom_checked": int((stratum_df["tom_checks"] == "True").sum()),
            "n_tom_disagree": int((stratum_df["tom_check"] == "disagree").sum()),
        })
    table_df = pd.DataFrame(rows)
    strata_df = table_df.set_index("stratum").loc[list(cfg.A04_STRATA)]
    weights = strata_df["n_population"] / strata_df["n_population"].sum()
    errors = int(strata_df["n_errors"].sum())
    weighted = {"stratum": WEIGHTED, "n_population": int(strata_df["n_population"].sum()),
                "n_checked": int(strata_df["n_checked"].sum()), "n_errors": errors,
                "error_share": float((weights * strata_df["error_share"]).sum()),
                "error_share_lo": float((weights * strata_df["error_share_lo"]).sum()),
                "error_share_hi": float((weights * strata_df["error_share_hi"]).sum())}
    weighted |= {k: int(strata_df[k].sum()) for k in ["n_school_flag", "n_tom_checked", "n_tom_disagree"]}
    return pd.concat([table_df, pd.DataFrame([weighted])], ignore_index=True)


def main():
    dataset_df = pd.read_csv(PROCESSED_DIR / "nfl_combine_analysis_ready.csv", dtype=str, keep_default_na=False)
    dataset_df = dataset_df.assign(source_row=dataset_df["source_row"].astype(int))
    sample_df = draw_sample(dataset_df, pd.read_parquet(INTERIM_DIR / "10_oof_scores.parquet"))
    sheet_df = read_sheet(sample_df)
    assert_current(sheet_df, dataset_df)
    recoded_df = dataset_df[dataset_df["flag_draft_recoded"] == "True"]
    recoded_counts = recoded_df["draft_match_tier"].value_counts().to_dict()
    # The pooled rows describe the sampled tiers only; a new recoded tier must enter the design first.
    assert set(recoded_counts) == set(cfg.A04_STRATA), recoded_counts
    assert recoded_counts["undrafted_copy"] == cfg.A04_STRATA["undrafted_copy"], "undrafted_copy is a full census"
    table_df = stratum_rows(sheet_df, recoded_counts)
    print(table_df.to_string())
    table_df.round(6).to_csv(TABLE, index=False)
    print(f"Wrote {TABLE.name} ({len(table_df)} rows)")


if __name__ == "__main__":
    main()
