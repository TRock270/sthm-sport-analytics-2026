"""Shared cleaning helpers (unit-tested in tests/test_cleaning.py).

Name and school keys are only used to match the supplied rows to external draft records and to
build player_id; they never replace the source labels.
"""

import re
import unicodedata

import numpy as np
import pandas as pd

from src.utils.paths import REFERENCE_DIR

SUFFIX_PATTERN = re.compile(r"\b(jr|sr|ii|iii|iv|v)\b")
SCHOOL_PREFIXES = {
    "east": "eastern",
    "west": "western",
    "nw": "northwestern",
    "ne": "northeastern",
    "se": "southeastern",
    "sw": "southwestern",
}


def to_ascii_lower(text):
    return unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()


def strip_suffix(text):
    """'Byron Murphy II' -> 'byron murphy'; suffixes appear in the source only from 2014 (DQ-19)."""
    cleaned = re.sub(r"[^a-z ]", " ", to_ascii_lower(text).replace("-", " "))
    return re.sub(r"\s+", " ", SUFFIX_PATTERN.sub(" ", cleaned)).strip()


def name_key(text):
    """Letters only, lower case, suffix removed: "D'Ante Smith" and 'DAnte Smith' -> 'dantesmith'."""
    return strip_suffix(text).replace(" ", "")


def school_key(text):
    """Comparable school key: 'Ohio St.' and 'Ohio State' -> 'ohiostate'; 'East. Michigan' -> 'easternmichigan'."""
    words = re.sub(r"[^a-z0-9 ]", " ", to_ascii_lower(text).replace("&", " and ")).split()
    if not words:
        return ""
    words[0] = SCHOOL_PREFIXES.get(words[0], words[0])
    if words[-1] in {"st", "state"} and len(words) > 1:
        words[-1] = "state"
    return "".join(words)


def load_nicknames():
    nickname_df = pd.read_csv(REFERENCE_DIR / "nicknames.csv", dtype=str, keep_default_na=False)
    nicknames = dict(zip(nickname_df["nickname"], nickname_df["canonical"]))
    # One lookup must reach the canonical name: no duplicate keys, no chains (johnny -> john -> ...).
    assert nickname_df["nickname"].is_unique, "duplicate nickname"
    chained = {k: v for k, v in nicknames.items() if v in nicknames}
    assert not chained, f"nickname chains: {chained}"
    return nicknames


def first_names_equivalent(first_a, first_b, nicknames):
    """True if two first-name keys are equal, map to the same canonical name, or one is a prefix
    of the other with at least 3 letters ('dez'/'dezmin', 'theo'/'theodore')."""
    if not first_a or not first_b:
        return False
    if first_a == first_b:
        return True
    if nicknames.get(first_a, first_a) == nicknames.get(first_b, first_b):
        return True
    shorter, longer = sorted([first_a, first_b], key=len)
    return len(shorter) >= 3 and longer.startswith(shorter)


def zscore_within(values, groups, min_n):
    """Standardize values within groups using available cases; NaN stays NaN.

    Cells with fewer than min_n observed values get NaN (too small for a stable mean and SD).
    """
    grouped = values.groupby(groups)
    mean = grouped.transform("mean")
    sd = grouped.transform("std")
    count = grouped.transform("count")
    z_values = (values - mean) / sd
    return z_values.where((count >= min_n) & (sd > 0), np.nan)
