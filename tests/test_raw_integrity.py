"""The raw file must stay byte-identical and keep the codebook conventions the pipeline relies on."""

import pytest

from src.build.raw_checks import (
    find_raw_problems,
    get_expected_sha256,
    get_file_sha256,
    load_raw_as_strings,
)
from src.utils.paths import RAW_XLSX

RAW_MISSING = pytest.mark.skipif(
    not RAW_XLSX.exists(),
    reason="NFL_Combine_Since_2000.xlsx is not published in this repo; see README",
)


@RAW_MISSING
def test_raw_checksum_unchanged():
    assert get_file_sha256(RAW_XLSX) == get_expected_sha256()


@RAW_MISSING
def test_raw_conventions_hold():
    assert find_raw_problems(load_raw_as_strings()) == []
