"""Integrity checks on the supplied raw file. Used by 00_check_raw.py and tests/test_raw_integrity.py.

The checks only read the file. They confirm the conventions from the case codebook that the
cleaning pipeline relies on (DNP only in test columns, NA in Team/Round/Pick exactly when
Drafted == "N") and that the raw file is byte-identical to the file we received.
"""
import hashlib

import pandas as pd

from src.utils.config import (
    DNP_CODE,
    DRAFT_COLUMNS,
    EXPECTED_ROWS,
    FIRST_YEAR,
    LAST_YEAR,
    NA_CODE,
    SOURCE_COLUMNS,
    TEST_COLUMNS,
)
from src.utils.paths import RAW_CHECKSUMS, RAW_XLSX


def get_file_sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def get_expected_sha256():
    for line in RAW_CHECKSUMS.read_text(encoding="utf-8").splitlines():
        if line.strip().endswith(RAW_XLSX.name):
            return line.split()[0]
    raise ValueError(f"No checksum for {RAW_XLSX.name} in {RAW_CHECKSUMS}")


def load_raw_as_strings():
    """Read the raw sheet without letting pandas turn 'NA' or 'DNP' into missing values."""
    return pd.read_excel(RAW_XLSX, dtype=object, keep_default_na=False, na_values=[])


def find_raw_problems(raw_player_year_df):
    """Return a list of human-readable problems; an empty list means all checks passed."""
    problems = []
    if len(raw_player_year_df) != EXPECTED_ROWS:
        problems.append(f"expected {EXPECTED_ROWS} rows, found {len(raw_player_year_df)}")
    if list(raw_player_year_df.columns) != SOURCE_COLUMNS:
        problems.append(f"unexpected columns: {list(raw_player_year_df.columns)}")
        return problems

    drafted_values = set(raw_player_year_df["Drafted"].unique())
    if not drafted_values <= {"Y", "N"}:
        problems.append(f"Drafted has values other than Y/N: {sorted(drafted_values)}")

    undrafted = raw_player_year_df["Drafted"] == "N"
    for column in DRAFT_COLUMNS:
        is_na = raw_player_year_df[column] == NA_CODE
        mismatches = int((is_na != undrafted).sum())
        if mismatches:
            problems.append(f"{column}: {mismatches} rows where 'NA' does not match Drafted == 'N'")

    for column in TEST_COLUMNS:
        values = raw_player_year_df[column]
        text_values = set(values[values.map(lambda value: isinstance(value, str))])
        if not text_values <= {DNP_CODE}:
            problems.append(f"{column}: unexpected text values {sorted(text_values - {DNP_CODE})}")

    years = pd.to_numeric(raw_player_year_df["Year"], errors="coerce")
    if years.isna().any() or years.min() < FIRST_YEAR or years.max() > LAST_YEAR:
        problems.append(f"Year outside {FIRST_YEAR}-{LAST_YEAR} or not numeric")
    elif (years % 1 != 0).any():
        problems.append("Year has fractional values")

    for column in SOURCE_COLUMNS:
        values = raw_player_year_df[column]
        text = values[values.map(lambda value: isinstance(value, str))]
        if (text.str.strip() == "").any():
            problems.append(f"{column}: blank cells")
        if (text != text.str.strip()).any():
            problems.append(f"{column}: leading or trailing whitespace")
    for column in ["Height", "Weight"]:
        if raw_player_year_df[column].map(lambda value: isinstance(value, str)).any():
            problems.append(f"{column}: text values")
    return problems
