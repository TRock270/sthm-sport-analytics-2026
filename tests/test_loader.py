"""Loader rules: DNP is never zero and never a reason to drop a row; NA only for undrafted; raw kept."""

import pandas as pd
import pytest

from conftest import load_step
from src.utils.config import EXPECTED_ROWS, SOURCE_TO_BASE, TEST_BASES, TEST_COLUMNS

loader = load_step("02_load_and_type.py")


def test_type_test_column_turns_dnp_into_nan_not_zero():
    values, is_dnp = loader.type_test_column(pd.Series([4.5, "DNP", 5, 4.41], dtype=object))
    assert values.isna().tolist() == [False, True, False, False]
    assert is_dnp.tolist() == [False, True, False, False]
    assert values.dropna().tolist() == [4.5, 5.0, 4.41]


def test_type_test_column_rejects_other_text():
    with pytest.raises(ValueError):
        loader.type_test_column(pd.Series([4.5, "dnp", 5], dtype=object))


def test_to_raw_text_keeps_source_spelling():
    assert [loader.to_raw_text(v) for v in ["NA", 5, 4.55, 7.0]] == ["NA", "5", "4.55", "7.0"]


def test_na_assertion_fails_on_inconsistent_draft_fields(raw_player_year_df):
    broken = raw_player_year_df.copy()
    broken.loc[broken.index[0], "Drafted"] = (
        "N" if broken.loc[broken.index[0], "Drafted"] == "Y" else "Y"
    )
    with pytest.raises(AssertionError):
        loader.assert_na_matches_undrafted(broken)


def test_typed_keeps_every_row_and_every_raw_value(typed_df, raw_player_year_df):
    assert len(typed_df) == EXPECTED_ROWS
    for source_column, base in SOURCE_TO_BASE.items():
        expected = raw_player_year_df[source_column].map(loader.to_raw_text)
        assert (typed_df[f"{base}_raw"].astype(str).values == expected.values).all(), base


def test_dnp_flags_match_raw_strings_and_values_are_never_zero(typed_df, raw_player_year_df):
    for source_column, base in zip(TEST_COLUMNS, TEST_BASES):
        assert (
            typed_df[f"dnp_{base}"].values == (raw_player_year_df[source_column] == "DNP").values
        ).all()
        assert (typed_df[base].isna() == typed_df[f"dnp_{base}"]).all()
        assert not (typed_df[base] == 0).any()


def test_source_row_is_unique_excel_row(typed_df):
    assert typed_df["source_row"].is_unique
    assert typed_df["source_row"].min() == 2


@pytest.mark.parametrize("column, value", [("Year", 2000.5), ("School", " Alabama"), ("Last", "")])
def test_raw_checks_flag_fractional_years_whitespace_and_blanks(raw_player_year_df, column, value):
    from src.build.raw_checks import find_raw_problems

    broken = raw_player_year_df.copy()
    broken.loc[broken.index[0], column] = value
    assert find_raw_problems(broken)
