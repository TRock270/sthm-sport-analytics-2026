"""Derived flags follow their stated rules; z-scores never fill a DNP."""

import numpy as np
import pandas as pd
import pytest

from conftest import load_step
from src.utils.config import TEST_BASES
from src.utils.paths import INTERIM_DIR

step05 = load_step("05_derived_variables.py")
DERIVED = INTERIM_DIR / "05_derived.parquet"


def test_flag_reentry_separates_transfer_from_namesake():
    player_year_df = pd.DataFrame(
        {
            "source_row": [1, 2, 3, 4, 5, 6],
            "name_key": ["a", "a", "b", "b", "c", "c"],
            "position_primary": ["ST", "ST", "DL", "DL", "OL", "OL"],
            "year": [2020, 2023, 2013, 2016, 2004, 2020],
            "school_key": ["x", "y", "x", "y", "z", "z"],
            "height_in": [72.0, 72.0, 74.0, 78.0, 75.0, 75.0],
            "weight_lb": [226.0, 227.0, 302.0, 310.0, 300.0, 300.0],
        }
    )
    # a: transfer with same body -> re-entry; b: different body -> namesakes; c: gap of 16 years
    assert step05.flag_reentry(player_year_df).tolist() == [True, True, False, False, False, False]


def test_label_era_uses_signed_boundaries():
    years = pd.Series([2000, 2016, 2017, 2021, 2022, 2026])
    labels = step05.label_era(years, step05.ERAS).tolist()
    assert labels == ["2000-2016", "2000-2016", "2017-2021", "2017-2021", "2022-2026", "2022-2026"]


def test_era_fallback_fills_only_small_year_cells():
    # Era "e1": year cell 2001 has 10 values (year-level z), 2002 has 2 (fallback to the era cell of 12).
    values = pd.Series([float(v) for v in range(10)] + [20.0, 30.0, np.nan])
    year_cell = pd.Series(["2001"] * 10 + ["2002"] * 3)
    era_cell = pd.Series(["e1"] * 13)
    year_z = step05.zscore_within(values, year_cell, 10)
    z_era, z_fallback, z_source = step05.era_fallback_z(values, year_z, era_cell, -1, 10)
    era_mean, era_sd = values.mean(), values.std()
    assert np.allclose(z_fallback[:10], year_z[:10])
    assert np.allclose(z_fallback[10:12], -(values[10:12] - era_mean) / era_sd)  # sign-aligned
    assert np.allclose(z_era[:12], -(values[:12] - era_mean) / era_sd)
    assert np.isnan(z_fallback[12])  # a DNP stays missing
    assert z_source.tolist()[:12] == ["year"] * 10 + ["era"] * 2
    assert pd.isna(z_source[12])


def test_era_fallback_reference_stays_inside_its_era():
    # Appending a value from another era leaves this era's fallback unchanged (no cross-window use).
    values = pd.Series([float(v) for v in range(12)])
    era_cell = pd.Series(["e1"] * 12)
    no_year_z = pd.Series(np.nan, index=values.index)
    _, alone, _ = step05.era_fallback_z(values, no_year_z, era_cell, 1, 10)
    values_plus = pd.concat([values, pd.Series([500.0])], ignore_index=True)
    era_plus = pd.concat([era_cell, pd.Series(["e2"])], ignore_index=True)
    no_year_plus = pd.Series(np.nan, index=values_plus.index)
    _, with_other_era, _ = step05.era_fallback_z(values_plus, no_year_plus, era_plus, 1, 10)
    assert np.allclose(alone, with_other_era[:12])
    assert np.isnan(with_other_era[12])  # the lone e2 value has no era cell of 10


def test_school_tier_includes_ties():
    player_year_df = pd.DataFrame(
        {"era": ["e1"] * 9, "school_clean": ["a", "a", "a", "b", "b", "c", "c", "d", "e"]}
    )
    in_sample = pd.Series([True] * 9)
    tier = step05.flag_school_tier_high(player_year_df, in_sample, top_n=2)
    assert tier.tolist() == [True] * 7 + [False, False]  # b and c tie at rank 2


@pytest.fixture(scope="module")
def derived_df():
    if not DERIVED.exists():
        pytest.skip("run python run_all.py first")
    return pd.read_parquet(DERIVED)


def test_z_scores_missing_wherever_dnp(derived_df):
    for base in TEST_BASES:
        assert derived_df.loc[derived_df[f"dnp_{base}"], f"z_{base}"].isna().all()


def test_counts_match_phase0_audit(derived_df):
    assert int(derived_df["flag_all_dnp"].sum()) == 520
    assert int(derived_df["flag_forty_only_pre2017"].sum()) == 664
    assert int(derived_df["is_specialist"].sum()) == 308
    assert int(derived_df["is_proday_2021"].sum()) == 464


def test_player_id_unique_after_documented_duplicate(derived_df):
    assert derived_df.loc[~derived_df["exclude_duplicate_row"], "player_id"].is_unique


def test_fallback_z_matches_year_z_and_never_fills_dnp(derived_df):
    for base in TEST_BASES:
        year_z, fallback_z = derived_df[f"z_{base}"], derived_df[f"z_{base}_fb"]
        assert (fallback_z[year_z.notna()] == year_z[year_z.notna()]).all()
        assert fallback_z[derived_df[f"dnp_{base}"]].isna().all()
        source = derived_df[f"z_source_{base}"]
        assert (source[year_z.notna()] == "year").all()
        assert (source.notna() == fallback_z.notna()).all()


def test_fallback_counts_2022_26_match_precheck(derived_df):
    # Counts from the read-only precheck before the fallback was built (D-036).
    sample = derived_df[~derived_df["exclude_any"] & ~derived_df["is_specialist"]]
    recent = sample[sample["era"] == "2022-2026"]
    counts = {base: int((recent[f"z_source_{base}"] == "era").sum()) for base in TEST_BASES}
    assert counts == {
        "forty_yd_dash": 29,
        "vertical_jump": 33,
        "bench_press": 96,
        "broad_jump": 32,
        "three_cone_drill": 148,
        "shuttle_20yd": 138,
    }
    assert recent.loc[recent["position_primary"] == "QB", [f"z_{b}" for b in TEST_BASES]].isna().all().all()


def test_common_battery_flag_and_2021_reference(derived_df):
    # D-038: has_common_battery = none of the three common-battery tests is DNP.
    dnp_any = derived_df[["dnp_forty_yd_dash", "dnp_vertical_jump", "dnp_broad_jump"]].any(axis=1)
    assert (derived_df["has_common_battery"] == ~dnp_any).all()
    # D-040: 2021 era z-scores are standardized within 2021, so their reference mean is 0 per position.
    pro_day = derived_df[(derived_df["year"] == 2021) & derived_df["z_forty_yd_dash_era"].notna()]
    reference = derived_df["year"].eq(2021) & ~derived_df["exclude_any"] & derived_df["z_forty_yd_dash_era"].notna()
    means = derived_df[reference].groupby("position_primary")["z_forty_yd_dash_era"].mean()
    assert len(pro_day) > 0 and np.allclose(means, 0, atol=1e-9)
    # 2017-20 values stay out of the 2021 cell (and vice versa): 2017-20 era z-scores also average 0.
    early = derived_df["year"].between(2017, 2020) & ~derived_df["exclude_any"] & derived_df["z_forty_yd_dash_era"].notna()
    assert np.allclose(derived_df[early].groupby("position_primary")["z_forty_yd_dash_era"].mean(), 0, atol=1e-9)


def reentry_frame():
    return pd.DataFrame(
        {
            "source_row": [1, 2, 3, 4],
            "name_key": ["a", "a", "b", "c"],
            "position_primary": ["WR", "WR", "DL", "OL"],
            "year": [2018, 2019, 2018, 2018],
            "school_key": ["x", "x", "y", "z"],
            "height_in": [72.0, 72.0, 75.0, 76.0],
            "weight_lb": [200.0, 201.0, 300.0, 310.0],
        }
    )


def test_flag_reentry_does_not_depend_on_row_order():
    player_year_df = reentry_frame()
    expected = dict(zip(player_year_df["source_row"], step05.flag_reentry(player_year_df)))
    shuffled_df = player_year_df.sample(frac=1, random_state=3)
    assert dict(zip(shuffled_df["source_row"], step05.flag_reentry(shuffled_df))) == expected
    assert expected == {1: True, 2: True, 3: False, 4: False}


def test_flag_reentry_is_retrospective_by_design():
    # Documented behavior (Codex review, D-030): a later record can flag an earlier one, because both members of a
    # pair are flagged. The flag is diagnostic only and feeds no exclusion or z-score reference.
    player_year_df = reentry_frame()
    later_df = pd.concat([player_year_df, pd.DataFrame(
        {"source_row": [5], "name_key": ["b"], "position_primary": ["DL"], "year": [2020], "school_key": ["y"],
         "height_in": [75.0], "weight_lb": [302.0]})], ignore_index=True)
    assert not step05.flag_reentry(player_year_df)[player_year_df["source_row"] == 3].item()
    assert step05.flag_reentry(later_df)[later_df["source_row"] == 3].item()


def test_year_z_scores_do_not_change_when_a_later_year_is_appended():
    # Position x year z-scores (z_<test>, D-022) use only their own year; era z-scores (z_<test>_era) use the whole
    # era, so a later year inside the same era changes them by design, and a later era leaves them unchanged.
    rng = np.random.default_rng(20261102)
    early_df = pd.DataFrame({"year": np.repeat([2018, 2019], 30), "position_primary": "WR",
                             "era": "2017-2021", "value": rng.normal(4.5, 0.1, 60)})
    late_df = pd.DataFrame({"year": 2020, "position_primary": "WR", "era": "2017-2021",
                            "value": rng.normal(4.9, 0.3, 30)})
    next_era_df = pd.DataFrame({"year": 2022, "position_primary": "WR", "era": "2022-2026",
                                "value": rng.normal(5.2, 0.3, 30)})

    def z(frame, cell):
        return step05.zscore_within(frame["value"], frame[cell].astype(str).agg("_".join, axis=1), 5)

    year_cell, era_cell = ["position_primary", "year"], ["position_primary", "era"]
    base_year, base_era = z(early_df, year_cell), z(early_df, era_cell)
    same_era_df = pd.concat([early_df, late_df], ignore_index=True)
    later_era_df = pd.concat([early_df, next_era_df], ignore_index=True)
    assert np.allclose(z(same_era_df, year_cell)[:60], base_year)
    assert np.allclose(z(later_era_df, year_cell)[:60], base_year)
    assert np.allclose(z(later_era_df, era_cell)[:60], base_era)
    assert not np.allclose(z(same_era_df, era_cell)[:60], base_era)
