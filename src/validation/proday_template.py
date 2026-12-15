"""Pro-day hand check (D-085 item 7, X-07): write or refresh the check sheet data/reference/validation/proday_check.csv.

Not part of run_all.py. The design columns (KEY, position_primary, missing_tests, check_order, second_check) come from
src/analysis/proday_sample.py; the hand-filled columns are kept when the script runs again, and the script stops if a
filled row would leave the design. Tests the file already records are pre-filled with "n/a". The rules for filling the
sheet are in docs/methods/proday_check_protocol.md. Step 27 (src/analysis/27_proday_check.py) reads the sheet.

Usage: python -I src/validation/proday_template.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.analysis.proday_sample import KEY, NOT_NEEDED, draw_sample  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import REFERENCE_DIR  # noqa: E402

SHEET = REFERENCE_DIR / "validation" / "proday_check.csv"
TEST_COLUMNS = [f"{t}_public" for t in cfg.PRODAY_TESTS]
FILL_COLUMNS = TEST_COLUMNS + ["public_report", "source_url", "checked_by", "checked_on", "second_check_by",
                               "second_check_result", "note"]


def template(design_df):
    sheet_df = design_df.sort_values("check_order").reset_index(drop=True)
    for test, column in zip(cfg.PRODAY_TESTS, TEST_COLUMNS):
        needed = sheet_df["missing_tests"].str.split("; ").map(lambda tests, t=test: t in tests)
        sheet_df[column] = needed.map({True: "", False: NOT_NEEDED})
    for column in FILL_COLUMNS[len(TEST_COLUMNS):]:
        sheet_df[column] = ""
    return sheet_df


def main():
    design_df, population_df = draw_sample(fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS))
    print(f"Population: {len(population_df)} rows {population_df['year'].value_counts().sort_index().to_dict()}; "
          f"sample: {len(design_df)} rows {design_df['year'].value_counts().sort_index().to_dict()}")
    new_df = template(design_df)
    if SHEET.exists():
        old_df = pd.read_csv(SHEET, dtype=str, keep_default_na=False).astype({"year": int})
        touched = ~old_df[FILL_COLUMNS].isin(["", NOT_NEEDED]).all(axis=1)
        kept_df = old_df.loc[touched, KEY + FILL_COLUMNS]
        kept_keys = kept_df[KEY].merge(new_df[KEY], on=KEY, how="left", validate="one_to_one", indicator=True)
        assert (kept_keys["_merge"] == "both").all(), "a filled row is no longer in the seeded design"
        design_columns = [c for c in new_df.columns if c not in FILL_COLUMNS]
        refreshed_df = new_df[design_columns].merge(kept_df, on=KEY, how="inner", validate="one_to_one")
        untouched_df = (new_df.merge(kept_df[KEY], on=KEY, how="left", validate="one_to_one", indicator=True)
                        .query("_merge == 'left_only'").drop(columns="_merge"))
        new_df = (pd.concat([untouched_df, refreshed_df], ignore_index=True)
                  .sort_values("check_order").reset_index(drop=True)[list(new_df.columns)])
        print(f"Kept {len(kept_df)} filled rows")
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    new_df.to_csv(SHEET, index=False)
    print(f"Wrote {SHEET.relative_to(SHEET.parents[3])} ({len(new_df)} rows)")


if __name__ == "__main__":
    main()
