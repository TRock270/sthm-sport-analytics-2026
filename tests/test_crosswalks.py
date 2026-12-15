"""Every raw position, school and team label maps exactly once to a consolidated label."""

import pandas as pd
import pytest

from conftest import load_step
from src.utils.config import NA_CODE

step03 = load_step("03_crosswalks.py")
PRIMARY_GROUPS = {"QB", "RB", "WR", "TE", "OL", "DL", "LB", "DB", "ST"}


@pytest.mark.parametrize(
    "name, key, raw_column",
    [
        ("position_crosswalk.csv", "position_raw", "Position"),
        ("school_crosswalk.csv", "school_raw", "School"),
        ("franchise_crosswalk.csv", "team_raw", "Team"),
    ],
)
def test_crosswalk_keys_unique_and_cover_raw(name, key, raw_column, raw_player_year_df):
    crosswalk_df = step03.read_reference(name)
    assert crosswalk_df[key].is_unique
    raw_labels = set(raw_player_year_df[raw_column]) - {NA_CODE}
    assert raw_labels <= set(crosswalk_df[key])


def test_position_groups_are_the_signed_scheme():
    position_df = step03.read_reference("position_crosswalk.csv")
    assert set(position_df["position_primary"]) == PRIMARY_GROUPS
    assert (position_df["position_fine"] != "").all() and (
        position_df["position_coarse"] != ""
    ).all()


def test_apply_crosswalk_fails_on_unmapped_label():
    player_year_df = pd.DataFrame({"position_raw": ["QB", "XX"]})
    crosswalk_df = pd.DataFrame({"position_raw": ["QB"], "position_primary": ["QB"]})
    with pytest.raises(AssertionError):
        step03.apply_crosswalk(player_year_df, crosswalk_df, "position_raw", "position")


def test_franchise_years_do_not_overlap_within_nflverse_code():
    franchise_df = step03.read_reference("franchise_crosswalk.csv").astype(
        {"first_draft_year": int, "last_draft_year": int}
    )
    for _, group in franchise_df.groupby("nflverse_team"):
        years = [
            y for r in group.itertuples() for y in range(r.first_draft_year, r.last_draft_year + 1)
        ]
        assert len(years) == len(set(years))
