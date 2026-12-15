"""Step 27 (Phase 6, D-085 item 7, X-07): how often a public report gives the common tests the file is missing.

Population: the client-band picks of 2025-26 in the analysis sample without the full common battery in the file
(has_common_battery == False; 78 rows). Sample: cfg.PRODAY_N rows drawn by src/analysis/proday_sample.py. The sheet
data/reference/validation/proday_check.csv is written by src/validation/proday_template.py and filled by hand under
docs/methods/proday_check_protocol.md. It records, per missing test, whether a public page gives a number from the
draft-year pro day or Combine (flags only, never the values). The sample is drawn again here and must have exactly the
design of the sheet, so the sheet cannot drift from the seeded design.

Reading: the check asks whether the gap behind the S4 finding is a gap in the supplied file or in public information.
It says nothing about the players. Rows are checked in check_order, so a partial check is a simple random subsample;
status says whether all rows and all second checks are done. Wilson intervals ignore the finite population (40 of
78), so they are conservative.

Output: outputs/tables/proday_check.csv (one row per measure).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from statsmodels.stats.proportion import proportion_confint  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.analysis.proday_sample import FOUND, KEY, NOT_NEEDED, TEST_VALUES, draw_sample  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import REFERENCE_DIR, TABLES_DIR  # noqa: E402

SHEET = REFERENCE_DIR / "validation" / "proday_check.csv"
TABLE = TABLES_DIR / "proday_check.csv"
DESIGN = KEY + ["position_primary", "missing_tests", "check_order", "second_check"]
TEST_COLUMNS = {t: f"{t}_public" for t in cfg.PRODAY_TESTS}
REPORT_VALUES = {"yes", "no"}
SECOND_VALUES = {"agree", "disagree"}


def read_sheet(design_df):
    sheet_df = pd.read_csv(SHEET, dtype=str, keep_default_na=False).astype({"year": int, "check_order": int})
    keys = sheet_df[DESIGN].merge(design_df.astype({"second_check": str})[DESIGN], on=DESIGN, how="outer",
                                  validate="one_to_one", indicator=True)
    print(f"Sheet vs seeded sample: {keys['_merge'].value_counts().to_dict()}")
    assert (keys["_merge"] == "both").all(), "the sheet does not match the seeded design"
    checked = sheet_df["checked_by"] != ""
    # Protocol: rows are checked in check_order, so the checked rows are a random subsample.
    assert set(sheet_df.loc[checked, "check_order"]) == set(range(1, checked.sum() + 1)), "rows skipped in check_order"
    needed = {t: sheet_df["missing_tests"].str.split("; ").map(lambda tests, t=t: t in tests) for t in TEST_COLUMNS}
    for test, column in TEST_COLUMNS.items():
        assert (sheet_df.loc[~needed[test], column] == NOT_NEEDED).all(), f"{column}: the file records this test"
        assert sheet_df.loc[checked & needed[test], column].isin(TEST_VALUES).all(), f"{column}: invalid value"
        assert (sheet_df.loc[~checked & needed[test], column] == "").all(), f"{column}: filled but not checked_by"
    found = pd.concat([sheet_df[c].isin(FOUND) for c in TEST_COLUMNS.values()], axis=1).any(axis=1)
    assert sheet_df.loc[checked, "public_report"].isin(REPORT_VALUES).all(), "public_report must be yes or no"
    reported = sheet_df["public_report"] == "yes"
    assert not (found & ~reported).any(), "a test was found but public_report is no"
    assert sheet_df.loc[checked & reported, "source_url"].str.startswith("http").all(), "a found report needs its URL"
    assert (sheet_df.loc[~checked, ["public_report", "source_url", "second_check_result"]] == "").all().all()
    second = (sheet_df["second_check"] == "True") & (sheet_df["second_check_result"] != "")
    assert sheet_df.loc[second, "second_check_result"].isin(SECOND_VALUES).all()
    assert (sheet_df.loc[second, "second_check_by"] != sheet_df.loc[second, "checked_by"]).all(), \
        "the second check is done by the person who did not do the first pass"
    assert (sheet_df.loc[second & (sheet_df["second_check_result"] == "disagree"), "note"] != "").all(), \
        "a disagreement needs a note with its resolution"
    return sheet_df.assign(checked=checked, any_found=found, reported=reported, second_done=second,
                           **{f"needs_{t}": needed[t] for t in TEST_COLUMNS})


def share_row(measure, n_population, n_sample, denominator, yes):
    n, k = int(denominator.sum()), int((denominator & yes).sum())
    lo, hi = proportion_confint(k, n, method="wilson") if n else (np.nan, np.nan)
    return {"measure": measure, "n_population": n_population, "n_sample": n_sample, "n_checked": n, "n_yes": k,
            "share": k / n if n else np.nan, "share_lo": lo, "share_hi": hi}


def measures(sheet_df, population_df):
    checked = sheet_df["checked"]
    needed_found = pd.concat([~sheet_df[f"needs_{t}"] | sheet_df[c].isin(FOUND) for t, c in TEST_COLUMNS.items()],
                             axis=1)
    combine = pd.concat([sheet_df[c] == "combine" for c in TEST_COLUMNS.values()], axis=1).any(axis=1)
    n_pop, n_sample = len(population_df), len(sheet_df)
    rows = [
        share_row("public_report_found", n_pop, n_sample, checked, sheet_df["reported"]),
        share_row("any_missing_found", n_pop, n_sample, checked, sheet_df["any_found"]),
        share_row("all_missing_found", n_pop, n_sample, checked, needed_found.all(axis=1)),
    ]
    for test, column in TEST_COLUMNS.items():
        needs = sheet_df[f"needs_{test}"]
        rows.append(share_row(f"{test}_found", int(population_df[f"dnp_{test}"].astype(bool).sum()),
                              int(needs.sum()), checked & needs, sheet_df[column].isin(FOUND)))
    rows.append(share_row("combine_number_found", n_pop, n_sample, checked, combine))
    rows.append(share_row("second_check_agreement", n_sample, int((sheet_df["second_check"] == "True").sum()),
                          sheet_df["second_done"], sheet_df["second_check_result"] == "agree"))
    table_df = pd.DataFrame(rows)
    complete = checked.all() and sheet_df.loc[sheet_df["second_check"] == "True", "second_done"].all()
    return table_df.assign(status="complete" if complete else "pending")


def main():
    design_df, population_df = draw_sample(fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS))
    print(f"Population {len(population_df)} rows, sample {len(design_df)} rows")
    sheet_df = read_sheet(design_df)
    table_df = measures(sheet_df, population_df)
    print(table_df.to_string())
    table_df.round(6).to_csv(TABLE, index=False)
    print(f"Wrote {TABLE.name} ({len(table_df)} rows, status {table_df['status'].iloc[0]})")


if __name__ == "__main__":
    main()
