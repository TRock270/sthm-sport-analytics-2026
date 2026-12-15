"""Step 24 (allocation spec, D-064): greedy rule on small inputs with known answers, and output checks."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.utils.paths import TABLES_DIR

STEP24 = Path(__file__).resolve().parents[1] / "src" / "analysis" / "24_allocation.py"
spec = importlib.util.spec_from_file_location("step24", STEP24)
step24 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step24)
cfg = step24.cfg


def test_greedy_matches_hand_count():
    # weights 8, 4, 1 and r = 0.5: values 8 4 2 1 | 4 2 1 | 1 ... -> the top 5 are 8, 4, 4, 2, 2
    days = step24.allocate(np.array([8.0, 4.0, 1.0]), np.array([True, True, True]), 5, 0.5)
    assert days.tolist() == [3, 2, 0]


def test_ineligible_gets_nothing_and_ties_follow_group_order():
    days = step24.allocate(np.array([5.0, 5.0, 9.0]), np.array([True, True, False]), 3, 0.9)
    assert days.tolist() == [2, 1, 0]


def test_r_one_puts_every_day_in_the_largest_segment():
    days = step24.allocate(np.array([3.0, 2.0]), np.array([True, True]), 10, 1.0)
    assert days.tolist() == [10, 0]


def test_cost_ratio_equals_scaling_the_weight():
    w, e = np.array([6.0, 5.0, 2.0]), np.array([True, True, True])
    ratio = np.array([1.0, 1.35, 1.0])
    assert (step24.allocate(w, e, 20, 0.8, ratio) == step24.allocate(w * ratio, e, 20, 0.8)).all()


def test_draw_allocation_agrees_with_point_allocation():
    w, e = np.array([7.0, 3.0, 1.5]), np.array([True, True, True])
    draws = np.tile(w, (4, 1))
    assert (step24.allocate_draws(draws, e, 12, 0.85) == step24.allocate(w, e, 12, 0.85)).all()


def read(name):
    path = TABLES_DIR / f"{name}.csv"
    if not path.exists():
        pytest.skip("run python run_all.py first")
    return pd.read_csv(path)


def test_every_scenario_spends_exactly_n_days():
    grid_df = read("allocation")
    totals = grid_df.groupby("scenario").agg(days=("days", "sum"), n=("n_days", "first"))
    assert (totals["days"] == totals["n"]).all()
    assert grid_df.query("~eligible")["days"].eq(0).all()
    assert grid_df["is_baseline"].sum() == len(cfg.POSITION_GROUPS)


def test_tiers_follow_the_spec_rule():
    tiers_df = read("priority_tiers")
    for _, r in tiers_df.iterrows():
        if not r["eligible"]:
            assert r["tier"] == "no additional days"
        else:
            assert r["tier"] == ("increase" if r["stakes_lo"] > r["even_share"] else "hold")
    assert "reduce" not in set(tiers_df["tier"])
    assert "test" not in set(tiers_df["tier"])  # D-072: no segment-level test tier
    assert (tiers_df["in_pilot"] == (tiers_df["days_baseline"] > 0)).all()
    corrected = tiers_df.query("outcome_field == 'drafted'")
    assert corrected["even_share"].iloc[0] == pytest.approx(400 / 5 / 8)


def test_gap_counts_match_takers_share():
    tiers_df = read("priority_tiers").query("outcome_field == 'drafted'").set_index("position_primary")
    takers = read("takers_share").query("level == 'position_2022-2026'").set_index("key")
    assert (tiers_df["client_band_picks_without_battery"] == takers.loc[tiers_df.index,
            "client_band_picks_without_battery"]).all()


def test_budget_arithmetic():
    budget_df = read("allocation_budget")
    low = budget_df.query("staffing == 'reassigned' and level == 'low' and n_days == 100").iloc[0]
    assert low["cost_per_day"] == pytest.approx(113 + 68 + 100 * 0.76)
    high = budget_df.query("staffing == 'hired' and level == 'high' and n_days == 100").iloc[0]
    assert high["cost_per_day"] == pytest.approx(113 + 92 + 478 / 2 + 125000 / 250)


def test_top3_tie_is_broken_by_value_not_group_order():
    # groups 0 and 3 tie at 2 days for 3rd place; group 3 has the larger weight and must win (D-068)
    days = np.array([2, 5, 4, 2])
    value = np.array([1.0, 9.0, 8.0, 1.5])
    assert step24.top3_mask(days, value)[0].tolist() == [False, True, True, True]
    assert step24.tie_3rd_4th(days, value)[0]


def test_scheme_check_spends_n_days_and_sums_to_primary():
    scheme_df = read("allocation_scheme_check")
    fine = scheme_df.query("level == 'fine_group'")
    summed = scheme_df.query("level == 'primary_sum'").set_index("position_primary")["days"]
    assert fine["days"].sum() == cfg.ALLOC_N_BASE
    assert (fine.groupby("position_primary")["days"].sum().reindex(summed.index, fill_value=0) == summed).all()


def test_floor_tier_stability_uses_draws():
    tiers_df = read("priority_tiers")
    floor = tiers_df.query("tier == 'no additional days'")
    assert (floor["tier_interval_stable"] == (floor["p_below_floor"] >= cfg.ALLOC_TIER_STABLE_SHARE)).all()


def test_full_role_budget_prices_whole_roles():
    # judge re-score 2026-11-05 (D-074): one full salary per ALLOC_N_BASE days (A-11)
    budget_df = read("allocation_budget").set_index(["staffing", "level", "n_days"])
    for level, salary in zip(("low", "low_air", "high"), (cfg.SALARY_RANGE[0], *cfg.SALARY_RANGE)):
        for n_days in cfg.ALLOC_N_GRID:
            roles = int(np.ceil(n_days / cfg.ALLOC_N_BASE))
            travel = budget_df.loc[("reassigned", level, n_days), "cost_total"]
            assert budget_df.loc[("hired_full_role", level, n_days), "cost_total"] == pytest.approx(travel + roles * salary)


def test_retro_table_spends_n_days_and_reads_the_grid():
    retro = read("allocation_retro")
    grid = read("allocation")
    for field, f_df in retro.groupby("outcome_field"):
        for col in ("days_rule_2021", "days_equal_split_2021", "days_invite_mix_2021", "days_target_2022_2026"):
            assert f_df[col].sum() == cfg.ALLOC_N_BASE
        base = grid.query("outcome_field == @field and n_days == @cfg.ALLOC_N_BASE and r == @cfg.ALLOC_R_BASE "
                          "and weight_variant == 'volume' and weight_era == @cfg.TRAINING_ERA").set_index("position_primary")
        assert (f_df.set_index("position_primary")["days_rule_2021"] == base.loc[f_df["position_primary"], "days"]).all()
    assert (retro["years_inside_90_interval"] <= retro["years_tested"]).all()
    assert (retro["abs_error_rule_2021"] == (retro["days_rule_2021"] - retro["days_target_2022_2026"]).abs()).all()


def test_invite_mix_uses_participant_weights_and_rule_eligibility():
    # round-3 judge (D-075): same greedy rule and eligible groups, participant counts as weights
    retro = read("allocation_retro")
    for _, f_df in retro.groupby("outcome_field"):
        assert (f_df.query("days_rule_2021 == 0 and days_equal_split_2021 == 0")["days_invite_mix_2021"] == 0).all()
        eligible = f_df["days_equal_split_2021"] > 0
        expected = step24.allocate(f_df["participants_2017_2021"].to_numpy(dtype=float), eligible.to_numpy(),
                                  cfg.ALLOC_N_BASE, cfg.ALLOC_R_BASE)
        assert (f_df["days_invite_mix_2021"].to_numpy() == expected).all()
    assert (retro["abs_error_invite_mix"] == (retro["days_invite_mix_2021"] - retro["days_target_2022_2026"]).abs()).all()


def test_cycle_costs_multiply_the_cycle_total():
    budget_df = read("allocation_budget")
    assert np.allclose(budget_df["cost_2_cycles"], 2 * budget_df["cost_total"])
    assert np.allclose(budget_df["cost_3_cycles"], 3 * budget_df["cost_total"])


@pytest.mark.parametrize("name", sorted(cfg.PICK_VALUE_CURVES))
def test_pick_value_curve_passes_through_its_anchors(name):
    anchors = cfg.PICK_VALUE_CURVES[name]
    values = step24.pick_value([1, *cfg.PICK_VALUE_ANCHOR_PICKS], anchors)
    assert values == pytest.approx([1.0, *anchors], rel=1e-9)
    assert (np.diff(step24.pick_value(np.arange(1, 260), anchors)) < 0).all()


def test_pick_value_tornado_rows_exist_for_every_curve():
    tornado = pd.read_csv(TABLES_DIR / "allocation_tornado.csv")
    rows = tornado.query("parameter == 'weight_variant' and setting.str.startswith('pick_value_')", engine="python")
    assert set(rows["setting"]) == {f"pick_value_{name}" for name in cfg.PICK_VALUE_CURVES}
    assert rows.groupby("setting")["days"].sum().eq(cfg.ALLOC_N_BASE).all()


def test_break_even_divides_cycle_cost_by_the_pick_value_gain():
    table = read("allocation_break_even")
    budget_df = read("allocation_budget").set_index(["staffing", "level", "n_days"])
    cost = budget_df.loc[("reassigned", "low", cfg.ALLOC_N_BASE), "cost_total"]
    assert np.allclose(table["delta_log"], table["effect_sd"] * table["outcome_sd_log"])
    assert np.allclose(table["break_even_usd_per_pick1_reassigned_low"] * table["value_gain_per_draft"], cost, rtol=1e-3)
    row = table.iloc[0]
    picks = cfg.BREAK_EVEN_TEAMS * np.arange(cfg.BREAK_EVEN_ROUNDS) + cfg.BREAK_EVEN_SLOT_IN_ROUND
    anchors = cfg.PICK_VALUE_CURVES[row["curve"]]
    gain = (step24.pick_value(picks, anchors) - step24.pick_value(picks * np.exp(row["delta_log"]), anchors)).sum()
    assert row["value_gain_per_draft"] == pytest.approx(gain, abs=1e-6)


def test_anchor_ratio_is_reference_over_break_even():
    table = read("allocation_break_even")
    ratio = cfg.PICK1_CONTRACT_USD / table["break_even_usd_per_pick1_reassigned_high"]
    assert np.allclose(table["anchor_ratio_reassigned_high"], ratio, rtol=1e-4)
