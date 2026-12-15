"""Unit tests for the shared cleaning helpers on tiny inputs with known answers."""

import numpy as np
import pandas as pd

from src.build.cleaning import (
    first_names_equivalent,
    load_nicknames,
    name_key,
    school_key,
    strip_suffix,
    zscore_within,
)


def test_name_key_strips_suffix_punctuation_and_accents():
    assert name_key("Byron Murphy II") == "byronmurphy"
    assert name_key("D'Ante Smith") == name_key("DAnte Smith") == "dantesmith"
    assert name_key("Asante Samuel Jr.") == "asantesamuel"
    assert name_key("D.J. Moore") == name_key("DJ Moore") == "djmoore"
    assert name_key("Amon-Ra St. Brown") == "amonrastbrown"
    assert strip_suffix("Will McDonald IV") == "will mcdonald"


def test_name_key_keeps_letters_v_inside_names():
    assert name_key("Vic Beasley") == "vicbeasley"


def test_school_key_aligns_abbreviations():
    assert school_key("Ohio St.") == school_key("Ohio State") == "ohiostate"
    assert school_key("East. Michigan") == school_key("Eastern Michigan")
    assert school_key("NW State (LA)") == "northwesternstatela"
    assert school_key("Texas A&M") == school_key("Texas A & M") == "texasaandm"
    assert school_key("St. Augustine's") == "staugustines"


def test_first_names_equivalent():
    nicknames = load_nicknames()
    assert first_names_equivalent("mike", "michael", nicknames)
    assert first_names_equivalent("dez", "dezmin", nicknames)
    assert first_names_equivalent("theo", "theodore", nicknames)
    assert not first_names_equivalent("jarvis", "abry", nicknames)
    assert not first_names_equivalent("al", "alvin", nicknames)  # prefix needs 3+ letters
    assert not first_names_equivalent("", "mike", nicknames)


def test_zscore_within_groups_and_small_cells():
    values = pd.Series([1.0, 2.0, 3.0, np.nan, 10.0, 20.0])
    groups = pd.Series(["a", "a", "a", "a", "b", "b"])
    z_values = zscore_within(values, groups, min_n=3)
    assert np.allclose(z_values[:3], [-1.0, 0.0, 1.0])
    assert np.isnan(z_values[3])  # DNP stays missing
    assert z_values[4:].isna().all()  # group b has only 2 observed values


def test_nickname_table_has_no_chains():
    nicknames = load_nicknames()  # the loader asserts one-hop canonical names
    assert not any(canonical in nicknames for canonical in nicknames.values())
    assert "john" not in nicknames  # John and Jonathan are different names
