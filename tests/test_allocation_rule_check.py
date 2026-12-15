"""Step 29 (D-087): proportional rule on small inputs with known answers, and checks of its output table."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.utils.paths import TABLES_DIR

STEP29 = Path(__file__).resolve().parents[1] / "src" / "analysis" / "29_allocation_rule_check.py"
spec = importlib.util.spec_from_file_location("step29", STEP29)
step29 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step29)


def test_proportional_matches_hand_count():
    # weights 5, 3, 2 and 10 days: quotas 5, 3, 2 exactly
    days, _ = step29.proportional(np.array([5.0, 3.0, 2.0]), np.array([True, True, True]), 10)
    assert days[0].tolist() == [5, 3, 2]


def test_largest_remainder_and_ineligible_group():
    # weights 1, 1, 1 over 10 days: quotas 3.33 each, one day left; the ineligible group gets none
    days, quota = step29.proportional(np.array([1.0, 1.0, 1.0, 9.0]), np.array([True, True, True, False]), 10)
    assert days[0].tolist() == [4, 3, 3, 0]
    assert step29.remainder_ties(quota[0], days[0], np.array([True, True, True, False])).tolist() == [
        True, True, True, False]


def test_equal_remainders_rounded_the_same_way_are_no_tie():
    # quotas 1.6, 2.6, 3.4, 0.4 over 8 days: two days left go to the two 0.6 remainders; equal remainders rounded
    # the same way do not rest on the group order
    eligible = np.array([True, True, True, True])
    days, quota = step29.proportional(np.array([1.6, 2.6, 3.4, 0.4]), eligible, 8)
    assert days[0].tolist() == [2, 3, 3, 0]
    assert not step29.remainder_ties(quota[0], days[0], eligible).any()


def test_remainder_ties_follow_group_order_on_draws():
    draws = np.array([[2.0, 2.0], [1.0, 3.0]])
    days, _ = step29.proportional(draws, np.array([True, True]), 3)
    assert days.tolist() == [[2, 1], [1, 2]]


def test_can_change_rule():
    top3 = {"OL", "DL", "DB"}
    assert not step29.can_change("n_days", "50", top3)
    assert not step29.can_change("coverage_per_cost_OL", "1.35", top3)
    assert step29.can_change("coverage_per_cost_OL", "0.75", top3)
    assert step29.can_change("coverage_per_cost_WR", "1.35", top3)
    assert not step29.can_change("coverage_per_cost_WR", "0.75", top3)
    assert step29.can_change("weight_era", "2017-2021", top3)


@pytest.fixture(scope="module")
def check_df():
    path = TABLES_DIR / "allocation_rule_check.csv"
    if not path.exists():
        pytest.skip("run python run_all.py first")
    return pd.read_csv(path)


def test_table_sums_and_floor(check_df):
    sums = check_df.groupby("tornado_row")[["days_prop", "days_greedy"]].sum()
    n_days = check_df.groupby("tornado_row")["n_days"].first()
    assert (sums["days_prop"] == n_days).all() and (sums["days_greedy"] == n_days).all()
    assert check_df.query("~eligible")[["days_prop", "days_greedy"]].eq(0).all().all()
    assert "r" not in set(check_df["parameter"])


def test_baseline_and_stability_counts(check_df):
    base = check_df.query("tornado_row == 0").set_index("position_primary")
    assert base["days_prop"].to_dict() == step29.EXPECTED_BASELINE
    assert base["prop_inside_greedy_interval"].all()
    assert set(base.index[base["remainder_tie_prop"]]) == {"OL", "DB"}
    rows = check_df.drop_duplicates("tornado_row").query("tornado_row != 0")
    can = rows[rows["can_change_top3"]]
    assert len(rows) == 22 and len(can) == 13
    assert can["top3_same_as_baseline_greedy"].sum() == 10 == can["top3_same_as_baseline_prop"].sum()


def test_greedy_columns_match_step24(check_df):
    tornado_df = pd.read_csv(TABLES_DIR / "allocation_tornado.csv").query("parameter != 'r'")
    merged_df = check_df.merge(tornado_df, on=["tornado_row", "position_primary"], how="outer", validate="one_to_one",
                               indicator=True, suffixes=("", "_tornado"))
    assert (merged_df["_merge"] == "both").all()
    assert (merged_df["days_greedy"] == merged_df["days"]).all()
    assert np.allclose(merged_df["days_greedy_lo"], merged_df["days_lo"])
    assert np.allclose(merged_df["days_greedy_hi"], merged_df["days_hi"])
    assert np.allclose(merged_df["p_top3_greedy"], merged_df["p_top3"])
    assert np.allclose(merged_df["weight"], merged_df["weight_tornado"])
    assert (merged_df["eligible"] == merged_df["eligible_tornado"]).all()
    # same draws as step 24: the top-three probability does not depend on the rule
    assert np.allclose(check_df["p_top3_prop"], check_df["p_top3_greedy"])
