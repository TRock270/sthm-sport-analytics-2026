"""Step 29 (Phase 6, D-087): does the allocation order depend on the greedy rule with r = 0.9 (A-07)?

A check of the rule, not a new allocation. Step 24 stays the signed split (D-064). This step re-runs every
tornado setting of step 24 except the r rows under a proportional rule: each eligible group gets n_days x its
share of the value weight x coverage per cost, rounded by largest remainder (remainder ties follow
config.POSITION_GROUPS order, like the greedy tie-break). The proportional split maximizes the sum of
w ln(days), so it is the member eta = 1 of the family days proportional to w^(1/eta); eta = 1 is a convention.
Posterior intervals reuse the step 24 draws: step24.weight_sets() seeds its own generator, so the draws here are
the step 24 draws and nothing in step 24 shifts.

can_change_top3 marks the alternatives that can move the top three at all. Under both rules the top three by days
equal the top three by value (asserted below), so the r and n_days rows, a higher coverage per cost for a top-three
group and a lower one for any other group cannot change the top three by construction.

Inputs: outputs/tables/stakes_by_segment.csv, allocation_tornado.csv (step 24) and the analysis sample.
Output: outputs/tables/allocation_rule_check.csv, one row per tornado setting (without r rows) x position group.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import importlib.util  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import TABLES_DIR  # noqa: E402

_spec = importlib.util.spec_from_file_location("step24", Path(__file__).with_name("24_allocation.py"))
step24 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(step24)

TABLE = TABLES_DIR / "allocation_rule_check.csv"
GROUPS = cfg.POSITION_GROUPS
EXPECTED_BASELINE = {"QB": 0, "RB": 10, "WR": 14, "TE": 8, "OL": 21, "DL": 19, "LB": 8, "DB": 20}


def proportional(value, eligible, n_days):
    """Largest-remainder split of n_days in proportion to value over the eligible groups. Works on one row
    (shape (groups,)) or on draws (shape (draws, groups)); remainder ties go to the earlier group."""
    value = np.atleast_2d(np.where(eligible, value, 0.0)).astype(float)
    quota = n_days * value / value.sum(axis=1, keepdims=True)
    days = np.floor(quota).astype(int)
    frac = np.where(eligible, quota - days, -np.inf)
    order = np.argsort(-frac, axis=1, kind="stable")
    rank = order.argsort(axis=1)
    days += rank < (n_days - days.sum(axis=1, keepdims=True))
    return days, np.where(eligible, quota, np.nan)


def remainder_ties(quota, days, eligible):
    """True for an eligible group whose remainder equals another eligible group's remainder while one was rounded
    up and the other down, so their day counts rest on the group-order tie-break."""
    frac, rounded_up = quota - np.floor(quota), days - np.floor(quota)
    out = np.zeros(len(quota), dtype=bool)
    for i in np.flatnonzero(eligible):
        for j in np.flatnonzero(eligible):
            if i != j and np.isclose(frac[i], frac[j]) and rounded_up[i] != rounded_up[j]:
                out[i] = True
    return out


def setting_key(parameter, setting):
    """(field, era, variant, n_days, ratio) of a tornado row, starting from the step 24 baseline."""
    base = step24.BASE
    field, era, variant, n_days = base["outcome_field"], base["weight_era"], base["weight_variant"], base["n_days"]
    ratio = np.ones(len(GROUPS))
    if parameter == "n_days":
        n_days = int(setting)
    elif parameter == "outcome_field":
        field = setting
    elif parameter == "weight_era":
        era = setting
    elif parameter == "weight_variant":
        variant = setting
    elif parameter.startswith("coverage_per_cost_"):
        ratio[GROUPS.index(parameter.removeprefix("coverage_per_cost_"))] = float(setting)
    else:
        assert parameter == "baseline", parameter
    return field, era, variant, n_days, ratio


def can_change(parameter, setting, base_top3):
    """False where the setting cannot move the top three by construction (see the module docstring)."""
    if parameter in ("baseline", "r", "n_days"):
        return False
    if parameter.startswith("coverage_per_cost_"):
        raised = float(setting) > 1
        return (parameter.removeprefix("coverage_per_cost_") in base_top3) != raised
    return True


def top3_by_value(value, eligible):
    ranked = pd.Series(np.where(eligible, value, -np.inf), index=GROUPS).sort_values(ascending=False, kind="stable")
    return set(ranked.index[:cfg.K_TOP])


def main():
    sample_df = fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS)
    stakes_df = pd.read_csv(TABLES_DIR / "stakes_by_segment.csv")
    counts_df = step24.segment_counts(sample_df)
    sets = step24.weight_sets(stakes_df, counts_df, sample_df)
    tornado_df = pd.read_csv(TABLES_DIR / "allocation_tornado.csv")
    base_top3 = set(tornado_df.query("tornado_row == 0")["top3_set"].iloc[0].split("+"))
    # one row per group in every tornado setting, so the per-setting alignment below is complete
    assert tornado_df.groupby("tornado_row").size().eq(len(GROUPS)).all(), "allocation_tornado.csv: groups per row"
    # the r rows are left out because r cannot move the order of the values; check that they keep the top three
    assert tornado_df.query("parameter == 'r'")["top3_same_as_baseline"].all(), "an r row changes the top three"

    rows = []
    for row_id, row_df in tornado_df.query("parameter != 'r'").groupby("tornado_row", sort=True):
        row_df = row_df.set_index("position_primary").loc[GROUPS]
        parameter, setting = row_df["parameter"].iloc[0], str(row_df["setting"].iloc[0])
        field, era, variant, n_days, ratio = setting_key(parameter, setting)
        weights = sets[(field, era, variant)]
        eligible = weights["eligible"]
        assert np.allclose(weights["weight"], row_df["weight"]), (row_id, "weights differ from step 24")
        assert (eligible == row_df["eligible"].astype(bool).to_numpy()).all(), (row_id, "eligibility differs")
        greedy = step24.allocate(weights["weight"], eligible, n_days, cfg.ALLOC_R_BASE, ratio)
        assert (greedy == row_df["days"].to_numpy()).all(), (row_id, "greedy days differ from step 24")

        value = np.where(eligible, weights["weight"] * ratio, -np.inf)
        days, quota = proportional(weights["weight"] * ratio, eligible, n_days)
        days = days[0]
        draw_value = np.where(eligible[None, :], weights["draws"] * ratio, -np.inf)
        draw_days, _ = proportional(weights["draws"] * ratio, eligible, n_days)
        lo, hi = np.percentile(draw_days, [2.5, 97.5], axis=0)
        in_top3 = step24.top3_mask(days, value)[0]
        p_top3 = step24.top3_mask(draw_days, draw_value).mean(axis=0)
        tie = bool(step24.tie_3rd_4th(days, value)[0])
        top3_set = "+".join(g for g, m in zip(GROUPS, in_top3) if m)
        rem_tie = remainder_ties(quota[0], days, eligible)

        assert days.sum() == n_days and (draw_days.sum(axis=1) == n_days).all(), row_id
        assert (days[~eligible] == 0).all() and (draw_days[:, ~eligible] == 0).all(), row_id
        assert set(top3_set.split("+")) == top3_by_value(value, eligible), (row_id, "proportional top 3")
        assert set(row_df["top3_set"].iloc[0].split("+")) == top3_by_value(value, eligible), (row_id, "greedy top 3")
        for i, group in enumerate(GROUPS):
            rows.append({
                "tornado_row": row_id, "parameter": parameter, "setting": setting, "n_days": n_days,
                "position_primary": group, "eligible": bool(eligible[i]), "weight": weights["weight"][i],
                "value": weights["weight"][i] * ratio[i] if eligible[i] else 0.0,
                "days_greedy": int(greedy[i]), "days_greedy_lo": row_df["days_lo"].iloc[i],
                "days_greedy_hi": row_df["days_hi"].iloc[i], "p_top3_greedy": row_df["p_top3"].iloc[i],
                "top3_set_greedy": row_df["top3_set"].iloc[0],
                "top3_same_as_baseline_greedy": bool(row_df["top3_same_as_baseline"].iloc[0]),
                "days_prop": int(days[i]), "days_prop_lo": lo[i], "days_prop_hi": hi[i], "p_top3_prop": p_top3[i],
                "in_top3_prop": bool(in_top3[i]), "top3_set_prop": top3_set, "tie_3rd_4th_prop": tie,
                "remainder_tie_prop": bool(rem_tie[i]),
                "prop_inside_greedy_interval": bool(row_df["days_lo"].iloc[i] <= days[i] <= row_df["days_hi"].iloc[i]),
                "can_change_top3": can_change(parameter, setting, base_top3),
            })
    out = pd.DataFrame(rows)
    n_settings = tornado_df.query("parameter != 'r'")["tornado_row"].nunique()
    assert len(out) == n_settings * len(GROUPS), (len(out), n_settings)
    base_prop = out.query("tornado_row == 0").set_index("position_primary")
    out.insert(out.columns.get_loc("top3_set_prop") + 1, "top3_same_as_baseline_prop",
               out["top3_set_prop"] == base_prop["top3_set_prop"].iloc[0])
    base_prop = out.query("tornado_row == 0").set_index("position_primary")

    # Checks against the numbers quoted in the storyline and the simplification review (D-087).
    assert base_prop["days_prop"].to_dict() == EXPECTED_BASELINE, base_prop["days_prop"].to_dict()
    assert base_prop.loc[["OL", "DB"], "remainder_tie_prop"].all(), "OL = DB remainder tie expected"
    assert base_prop["prop_inside_greedy_interval"].all(), "a proportional baseline group lies outside greedy"
    per_row = out.drop_duplicates("tornado_row").set_index("tornado_row")
    alternatives = per_row.drop(index=0)
    can_df = alternatives[alternatives["can_change_top3"]]
    assert len(alternatives) == 22 and len(can_df) == 13, (len(alternatives), len(can_df))
    assert can_df["top3_same_as_baseline_greedy"].sum() == 10 and can_df["top3_same_as_baseline_prop"].sum() == 10
    assert alternatives.loc[~alternatives["can_change_top3"], "top3_same_as_baseline_greedy"].all()
    assert alternatives.loc[~alternatives["can_change_top3"], "top3_same_as_baseline_prop"].all()

    out.round(6).to_csv(TABLE, index=False)
    print(f"Wrote {TABLE.name} ({len(out)} rows)")
    print(base_prop[["eligible", "weight", "days_greedy", "days_greedy_lo", "days_greedy_hi", "days_prop",
                     "days_prop_lo", "days_prop_hi", "p_top3_greedy", "p_top3_prop", "remainder_tie_prop",
                     "prop_inside_greedy_interval"]].round(3).to_string())
    print(per_row[["parameter", "setting", "top3_set_greedy", "top3_set_prop", "tie_3rd_4th_prop",
                   "can_change_top3"]].to_string())
    print(f"alternatives: {len(alternatives)}; same top 3 greedy {alternatives['top3_same_as_baseline_greedy'].sum()},"
          f" proportional {alternatives['top3_same_as_baseline_prop'].sum()}; can change: {len(can_df)}, of those "
          f"same top 3 greedy {can_df['top3_same_as_baseline_greedy'].sum()}, "
          f"proportional {can_df['top3_same_as_baseline_prop'].sum()}")


if __name__ == "__main__":
    main()
