"""Step 02: load the raw sheet as strings and add typed columns without losing any source value.

Output: data/interim/02_typed.parquet, one row per raw row (8,968).
- Every source column is kept unchanged as text in `<base>_raw` (names in config.SOURCE_TO_BASE).
- Tests: "DNP" -> NaN in a float column plus `dnp_<test>` (True = result unavailable). Never 0.
- Height/Weight -> float `height_in` / `weight_lb`.
- Team/Round/Pick: "NA" is converted to missing only after asserting it appears exactly when
  Drafted == "N". The typed draft columns are built in step 04 (reconciliation), not here.
- `source_row` is the Excel row number (header = row 1). It is an identifier for tracing, never a
  selection rule.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402

from src.build.raw_checks import find_raw_problems, load_raw_as_strings  # noqa: E402
from src.utils.config import (  # noqa: E402
    DNP_CODE,
    DRAFT_COLUMNS,
    EXPECTED_ROWS,
    NA_CODE,
    SOURCE_TO_BASE,
    TEST_COLUMNS,
)
from src.utils.paths import INTERIM_DIR  # noqa: E402

OUTPUT = INTERIM_DIR / "02_typed.parquet"


def to_raw_text(value):
    """Exact source value as text: ints stay '5', floats use Python's shortest repr ('4.55')."""
    return value if isinstance(value, str) else repr(value)


def type_test_column(raw_values):
    """Return (float values with DNP as NaN, DNP indicator). Fails on any other text."""
    is_dnp = raw_values == DNP_CODE
    other_text = raw_values[~is_dnp].map(lambda value: isinstance(value, str))
    if other_text.any():
        raise ValueError(f"unexpected text in test column: {raw_values[~is_dnp][other_text].unique()}")
    return raw_values.where(~is_dnp).astype(float), is_dnp


def assert_na_matches_undrafted(raw_player_year_df):
    undrafted = raw_player_year_df["Drafted"] == "N"
    for column in DRAFT_COLUMNS:
        is_na = raw_player_year_df[column] == NA_CODE
        assert (is_na == undrafted).all(), f"{column}: 'NA' does not match Drafted == 'N'"
    for column in ["Round", "Pick"]:
        values = raw_player_year_df.loc[~undrafted, column]
        assert values.map(lambda value: isinstance(value, int)).all(), f"{column}: non-integer pick data"


def build_typed(raw_player_year_df):
    problems = find_raw_problems(raw_player_year_df)
    assert not problems, problems
    assert_na_matches_undrafted(raw_player_year_df)

    typed_df = pd.DataFrame({"source_row": raw_player_year_df.index + 2})
    for source_column, base in SOURCE_TO_BASE.items():
        typed_df[f"{base}_raw"] = raw_player_year_df[source_column].map(to_raw_text).astype("string")

    typed_df = typed_df.assign(
        year=raw_player_year_df["Year"].astype(int),
        height_in=raw_player_year_df["Height"].astype(float),
        weight_lb=raw_player_year_df["Weight"].astype(float),
    )
    for source_column in TEST_COLUMNS:
        base = SOURCE_TO_BASE[source_column]
        values, is_dnp = type_test_column(raw_player_year_df[source_column])
        typed_df[base] = values
        typed_df[f"dnp_{base}"] = is_dnp.astype(bool)
    return typed_df


def main():
    raw_player_year_df = load_raw_as_strings()
    typed_df = build_typed(raw_player_year_df)

    assert len(typed_df) == EXPECTED_ROWS
    for source_column in TEST_COLUMNS:
        base = SOURCE_TO_BASE[source_column]
        n_dnp_raw = int((raw_player_year_df[source_column] == DNP_CODE).sum())
        assert int(typed_df[f"dnp_{base}"].sum()) == n_dnp_raw
        assert (typed_df[base].isna() == typed_df[f"dnp_{base}"]).all()  # NaN only where DNP
        assert not (typed_df[base] == 0).any(), f"{base}: zero value found"

    print(f"Shape: {typed_df.shape}")
    print("DNP counts:", {b: int(typed_df[f"dnp_{b}"].sum()) for b in map(SOURCE_TO_BASE.get, TEST_COLUMNS)})
    print(typed_df[["height_in", "weight_lb"] + [SOURCE_TO_BASE[c] for c in TEST_COLUMNS]].describe().round(2).T)
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    typed_df.to_parquet(OUTPUT, index=False)
    print(f"Wrote {OUTPUT.relative_to(INTERIM_DIR.parents[1])}")


if __name__ == "__main__":
    main()
