"""Step 24: tiers and allocation of additional scout-days (docs/methods/allocation_spec.md, D-064).

Inputs: outputs/tables/stakes_by_segment.csv (step 12) and the analysis sample (for client-band picks
missing a recorded 40-yd dash, vertical jump or broad jump). Outputs in outputs/tables:
- priority_tiers.csv: tier per position group (2022-26, both outcome fields), baseline days with a
  posterior interval, information-gap share and gap-targeted days, pilot membership (D-072)
- allocation.csv: greedy allocation for every grid scenario (N x r x field x weight era x weights)
- allocation_tornado.csv: one-at-a-time changes from the baseline
- allocation_budget.csv: budget-to-days conversion from sourced cost components plus assumptions; the
  hired_full_role rows price whole roles (one per ALLOC_N_BASE days, A-11; judge re-score, D-074)
- allocation_retro.csv: out-of-time check of the volume rule (D-074): days set with 2017-21 weights and an
  equal split against the days from 2022-26 weights, and 2022-26 yearly band counts against a 90% binomial
  predictive interval from the 2017-21 band mix
- allocation_scheme_check.csv: the same rule on the fine position scheme (red team, D-068), per fine group
  and summed back to the primary groups
Under the section 9 fallback (D-037) days follow client-band volume; nothing here ranks positions by fog.
The k-th additional day in segment s is worth w_s x r^(k-1) x q_s / c_s; days are integers.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from statsmodels.stats.proportion import proportion_confint  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import CLIENT_BAND_SNAPSHOT, TABLES_DIR  # noqa: E402

TIERS_TABLE = TABLES_DIR / "priority_tiers.csv"
ALLOCATION_TABLE = TABLES_DIR / "allocation.csv"
TORNADO_TABLE = TABLES_DIR / "allocation_tornado.csv"
BUDGET_TABLE = TABLES_DIR / "allocation_budget.csv"
SCHEME_TABLE = TABLES_DIR / "allocation_scheme_check.csv"
RETRO_TABLE = TABLES_DIR / "allocation_retro.csv"
BREAK_EVEN_TABLE = TABLES_DIR / "allocation_break_even.csv"
GROUP_ORDER = {g: i for i, g in enumerate(cfg.POSITION_GROUPS)}
BASE = {"n_days": cfg.ALLOC_N_BASE, "r": cfg.ALLOC_R_BASE, "outcome_field": "drafted",
        "weight_era": cfg.PRIORITY_ERA, "weight_variant": "volume"}
DECISION_LINK = {
    "increase": "additional scout-days go here first, delivered to randomized school-years (resource priority; "
                "the pilot tests A-05, D-072)",
    "hold": "smaller greedy share, no extra priority, delivered to randomized school-years (resource priority; "
            "the pilot tests A-05, D-072)",
    "no additional days": "current coverage stays; below the stakes floor (resource priority)",
}


# Weights ------------------------------------------------------------------------------------------

def segment_counts(sample_df):
    """Client-band picks per era x group, all and missing a recorded 40-yd dash, vertical or broad jump."""
    rows = []
    for field in cfg.OUTCOME_FIELDS:
        band = fog.client_band(sample_df, field)
        counted_df = sample_df.assign(band=band, band_gap=band & ~sample_df["has_common_battery"].astype(bool))
        grouped = counted_df.groupby(["era", "position_primary"])[["band", "band_gap"]].sum()
        years = counted_df.groupby("era")["year"].nunique()
        participants = counted_df.groupby(["era", "position_primary"]).size()  # all recorded rows
        for (era, group), r in grouped.iterrows():
            rows.append({"era": era, "position_primary": group, "outcome_field": field,
                         "client_band_picks": int(r["band"]), "client_band_picks_without_battery": int(r["band_gap"]),
                         "years": int(years[era]), "participants": int(participants[(era, group)])})
    return pd.DataFrame(rows)


def pick_value_params(anchors):
    """lambda and beta of v(t) = exp(-lambda (t-1)^beta) through two anchors (A-14, D-076)."""
    (a, b), (t_a, t_b) = anchors, cfg.PICK_VALUE_ANCHOR_PICKS
    beta = np.log(np.log(b) / np.log(a)) / np.log((t_b - 1) / (t_a - 1))
    return -np.log(a) / (t_a - 1) ** beta, beta


def pick_value(pick, anchors):
    lam, beta = pick_value_params(anchors)
    return np.exp(-lam * (np.asarray(pick, dtype=float) - 1) ** beta)


def pick_value_factors(sample_df, anchors):
    """Mean pick value of a group's 2022-26 client-band picks (corrected field) over the mean of all band
    picks: a factor of 1.2 means the group's band picks sit earlier in the draft than the average."""
    band_df = sample_df[fog.client_band(sample_df, "drafted") & (sample_df["era"] == cfg.PRIORITY_ERA)]
    values = pd.Series(pick_value(band_df["pick"], anchors), index=band_df.index)
    per_group = values.groupby(band_df["position_primary"]).mean().reindex(cfg.POSITION_GROUPS)
    return (per_group / values.mean()).fillna(1.0).to_numpy()


def weight_sets(stakes_df, counts_df, sample_df=None):
    """Posterior weights per (field, era, variant): point weights, eligibility and gamma-posterior draws.
    The gap-volume variant uses its own gamma-Poisson shrinkage and the volume eligibility."""
    rng = np.random.default_rng([cfg.SEED_MODEL, 24])
    sets = {}
    for field in cfg.OUTCOME_FIELDS:
        for era in (cfg.PRIORITY_ERA, cfg.ALLOC_SENSITIVITY_ERA):
            stakes = (stakes_df.query("outcome_field == @field and era == @era").set_index("position_primary")
                      .loc[cfg.POSITION_GROUPS])
            counts = (counts_df.query("outcome_field == @field and era == @era").set_index("position_primary")
                      .loc[cfg.POSITION_GROUPS])
            assert (counts["client_band_picks"] == stakes["client_band_picks"]).all(), (field, era)
            for variant in cfg.ALLOC_WEIGHT_VARIANTS:
                if variant == "volume":
                    point = stakes["stakes_shrunk"].to_numpy()
                    shape = stakes["prior_shape"].to_numpy() + stakes["client_band_picks"].to_numpy()
                    rate = stakes["prior_rate"].to_numpy() + stakes["years"].to_numpy()
                else:
                    gap = counts["client_band_picks_without_battery"].to_numpy()
                    years = counts["years"].to_numpy()
                    point, _, _, (prior_shape, prior_rate) = fog.gamma_poisson_shrink(gap, years)
                    if np.isinf(prior_shape):  # no spread beyond Poisson noise: pooled rate for every group
                        shape, rate = np.full(len(gap), gap.sum()), np.full(len(gap), years.sum())
                    else:
                        shape, rate = prior_shape + gap, prior_rate + years
                draws = rng.gamma(shape, 1 / rate, size=(cfg.N_ALLOC_DRAWS, len(shape)))
                sets[(field, era, variant)] = {"weight": point, "eligible": stakes["eligible"].to_numpy(dtype=bool),
                                               "draws": draws}
    # Sensitivity (D-068): all drafted players in the client band, Combine participants or not, from the
    # shipped external aggregate (counts only). Same shrinkage and the same S_MIN as the volume weights.
    full_df = (pd.read_csv(CLIENT_BAND_SNAPSHOT).query("era == @cfg.PRIORITY_ERA")
               .set_index("position_group").loc[cfg.POSITION_GROUPS])
    primary = stakes_df.query("outcome_field == 'drafted' and era == @cfg.PRIORITY_ERA")
    years = np.full(len(cfg.POSITION_GROUPS), int(primary["years"].iloc[0]))
    counts = full_df["external_client_band_picks"].to_numpy()
    point, _, _, (prior_shape, prior_rate) = fog.gamma_poisson_shrink(counts, years)
    draws = rng.gamma(prior_shape + counts, 1 / (prior_rate + years), size=(cfg.N_ALLOC_DRAWS, len(counts)))
    sets[("drafted", cfg.PRIORITY_ERA, "full_draft")] = {"weight": point, "draws": draws,
                                                         "eligible": point >= primary["s_min"].iloc[0]}
    # Sensitivity (Tom, D-076): pick-value-weighted volume. The volume weight and its draws are scaled by the
    # group's mean pick value relative to the band average; eligibility stays the volume floor, because the
    # floor asks whether a segment has enough band picks to scout, not what they are worth.
    if sample_df is not None:
        base = sets[("drafted", cfg.PRIORITY_ERA, "volume")]
        for name, anchors in cfg.PICK_VALUE_CURVES.items():
            factor = pick_value_factors(sample_df, anchors)
            sets[("drafted", cfg.PRIORITY_ERA, f"pick_value_{name}")] = {
                "weight": base["weight"] * factor, "draws": base["draws"] * factor[None, :],
                "eligible": base["eligible"], "factor": factor}
    return sets


# Allocation ---------------------------------------------------------------------------------------

def allocate(weight, eligible, n_days, r, ratio=None):
    """Greedy allocation of n_days integer days; ties broken by config.POSITION_GROUPS order."""
    ratio = np.ones(len(weight)) if ratio is None else ratio
    k = np.arange(n_days)
    values = (weight * ratio)[:, None] * r ** k[None, :]
    values[~eligible] = -np.inf
    group_index = np.repeat(np.arange(len(weight)), n_days)
    order = np.lexsort((np.tile(k, len(weight)), group_index, -values.ravel()))
    chosen = group_index[order[:n_days]]
    return np.bincount(chosen, minlength=len(weight))


def allocate_draws(draws, eligible, n_days, r, ratio=None):
    """Greedy allocation per posterior draw (vectorized; ties have probability 0)."""
    ratio = np.ones(draws.shape[1]) if ratio is None else ratio
    values = (draws * ratio)[:, :, None] * r ** np.arange(n_days)[None, None, :]
    values[:, ~eligible, :] = -np.inf
    flat = values.reshape(len(draws), -1)
    top = np.argpartition(-flat, n_days - 1, axis=1)[:, :n_days] // n_days
    return np.stack([np.bincount(row, minlength=draws.shape[1]) for row in top])


def rank_order(days, value):
    """Segment order per row: by days, equal days by value = weight x coverage per cost, which orders the
    next day's worth when days are equal (D-068). Equal values fall back to config.POSITION_GROUPS order."""
    days = np.atleast_2d(days)
    value = np.broadcast_to(np.atleast_2d(value), days.shape)
    return days, np.lexsort((-value, -days), axis=-1)


def top3_mask(days, value):
    """Top-3 segments (the earlier group-order tie-break made WR look unstable; red team, D-068)."""
    days, order = rank_order(days, value)
    return order.argsort(axis=1) < cfg.K_TOP


def tie_3rd_4th(days, value):
    """True where the 3rd and 4th segments have equal days, so the top 3 rests on the tie-break."""
    days, order = rank_order(days, value)
    ranked = np.take_along_axis(days, order, axis=1)
    return ranked[:, cfg.K_TOP - 1] == ranked[:, cfg.K_TOP]


def scenario_rows(weights, scenario, ratio=None):
    days = allocate(weights["weight"], weights["eligible"], scenario["n_days"], scenario["r"], ratio)
    draw_days = allocate_draws(weights["draws"], weights["eligible"], scenario["n_days"], scenario["r"], ratio)
    lo, hi = np.percentile(draw_days, [2.5, 97.5], axis=0)
    ratio = np.ones(len(weights["weight"])) if ratio is None else ratio
    value = np.where(weights["eligible"], weights["weight"] * ratio, -np.inf)
    draw_value = np.where(weights["eligible"][None, :], weights["draws"] * ratio, -np.inf)
    in_top3, p_top3 = top3_mask(days, value)[0], top3_mask(draw_days, draw_value).mean(axis=0)
    tie = bool(tie_3rd_4th(days, value)[0])
    eligible_weights = weights["weight"][weights["eligible"]]
    rows = []
    for i, group in enumerate(cfg.POSITION_GROUPS):
        tied = weights["eligible"][i] and np.sum(np.isclose(eligible_weights, weights["weight"][i])) > 1
        rows.append({**scenario, "position_primary": group, "weight": weights["weight"][i],
                     "eligible": bool(weights["eligible"][i]), "days": int(days[i]),
                     "days_share": days[i] / scenario["n_days"], "days_lo": lo[i], "days_hi": hi[i],
                     "p_top3": p_top3[i], "in_top3": bool(in_top3[i]), "weight_tied": bool(tied),
                     "days_tie_3rd_4th": tie})
    return rows


def top3_sets(df, key):
    """'+'-joined top-3 groups per value of key, in config.POSITION_GROUPS order."""
    return df[df["in_top3"]].groupby(key)["position_primary"].apply(lambda s: "+".join(sorted(s, key=GROUP_ORDER.get)))


def grid(sets):
    rows = []
    for field in cfg.OUTCOME_FIELDS:
        for era in (cfg.PRIORITY_ERA, cfg.ALLOC_SENSITIVITY_ERA):
            for variant in cfg.ALLOC_WEIGHT_VARIANTS:
                for n_days in cfg.ALLOC_N_GRID:
                    for r in cfg.ALLOC_R_GRID:
                        scenario = {"n_days": n_days, "r": r, "outcome_field": field, "weight_era": era,
                                    "weight_variant": variant}
                        rows += scenario_rows(sets[(field, era, variant)], scenario)
    out = pd.DataFrame(rows)
    out.insert(0, "scenario", out.groupby(list(BASE), sort=False).ngroup() + 1)
    out["is_baseline"] = np.logical_and.reduce([out[k] == v for k, v in BASE.items()])
    out["top3_set"] = out["scenario"].map(top3_sets(out, "scenario"))
    out["top3_same_as_baseline"] = out["top3_set"] == out.loc[out["is_baseline"], "top3_set"].iloc[0]
    return out


def tornado(sets):
    settings = [("baseline", "-", {}, None)]
    settings += [("r", str(r), {"r": r}, None) for r in cfg.ALLOC_R_GRID if r != cfg.ALLOC_R_BASE]
    settings += [("n_days", str(n), {"n_days": n}, None) for n in cfg.ALLOC_N_GRID if n != cfg.ALLOC_N_BASE]
    settings += [("outcome_field", "drafted_raw", {"outcome_field": "drafted_raw"}, None),
                 ("weight_era", cfg.ALLOC_SENSITIVITY_ERA, {"weight_era": cfg.ALLOC_SENSITIVITY_ERA}, None),
                 ("weight_variant", "gap_volume", {"weight_variant": "gap_volume"}, None),
                 ("weight_variant", "full_draft", {"weight_variant": "full_draft"}, None)]
    settings += [("weight_variant", f"pick_value_{name}", {"weight_variant": f"pick_value_{name}"}, None)
                 for name in cfg.PICK_VALUE_CURVES if ("drafted", cfg.PRIORITY_ERA, f"pick_value_{name}") in sets]
    base_weights = sets[(BASE["outcome_field"], BASE["weight_era"], BASE["weight_variant"])]
    for i, group in enumerate(cfg.POSITION_GROUPS):
        if base_weights["eligible"][i]:
            for factor in cfg.ALLOC_COST_TORNADO:
                ratio = np.ones(len(cfg.POSITION_GROUPS))
                ratio[i] = factor
                settings.append((f"coverage_per_cost_{group}", str(factor), {}, ratio))
    rows = []
    for row_id, (parameter, setting, change, ratio) in enumerate(settings):
        scenario = {**BASE, **change}
        weights = sets[(scenario["outcome_field"], scenario["weight_era"], scenario["weight_variant"])]
        for r in scenario_rows(weights, scenario, ratio):
            rows.append({"tornado_row": row_id, "parameter": parameter, "setting": setting, **r})
    out = pd.DataFrame(rows)
    base = out.query("parameter == 'baseline'").set_index("position_primary")
    out["days_baseline"] = out["position_primary"].map(base["days"])
    out["days_change"] = out["days"] - out["days_baseline"]
    out["share_change"] = out["days_share"] - out["position_primary"].map(base["days_share"])
    sets_by_row = top3_sets(out, "tornado_row")
    out["top3_set"] = out["tornado_row"].map(sets_by_row)
    out["top3_same_as_baseline"] = out["top3_set"] == sets_by_row.loc[0]
    return out


# Tiers --------------------------------------------------------------------------------------------

def tiers(stakes_df, counts_df, grid_df, sets):
    rows = []
    for field in cfg.OUTCOME_FIELDS:
        floor_draws = sets[(field, cfg.PRIORITY_ERA, "volume")]["draws"]
        stakes = stakes_df.query("outcome_field == @field and era == @cfg.PRIORITY_ERA").set_index("position_primary")
        counts = counts_df.query("outcome_field == @field and era == @cfg.PRIORITY_ERA").set_index("position_primary")
        even_share = stakes["stakes"].sum() / len(cfg.POSITION_GROUPS)
        base = grid_df.query("outcome_field == @field and weight_era == @cfg.PRIORITY_ERA and weight_variant == "
                             "'volume' and n_days == @cfg.ALLOC_N_BASE and r == @cfg.ALLOC_R_BASE"
                             ).set_index("position_primary")
        for i, group in enumerate(cfg.POSITION_GROUPS):
            s, c, b = stakes.loc[group], counts.loc[group], base.loc[group]
            p_below_floor = float((floor_draws[:, i] < s["s_min"]).mean())
            if not s["eligible"]:
                tier, reason = "no additional days", f"stakes_shrunk {s['stakes_shrunk']:.2f} < S_MIN {s['s_min']:.2f}"
            elif s["stakes_lo"] > even_share:
                tier, reason = "increase", f"stakes_lo {s['stakes_lo']:.2f} > even share {even_share:.2f}"
            else:
                tier, reason = "hold", f"stakes_lo {s['stakes_lo']:.2f} <= even share {even_share:.2f}"
            gap_n, band_n = int(c["client_band_picks_without_battery"]), int(c["client_band_picks"])
            gap_lo, gap_hi = proportion_confint(gap_n, band_n, method="wilson") if band_n else (np.nan, np.nan)
            # the floor tier is stable when the rate stays below S_MIN in enough draws (D-068)
            stable_share = {"increase": b["p_top3"], "hold": 1 - b["p_top3"],
                            "no additional days": p_below_floor}[tier]
            row = {"outcome_field": field, "era": cfg.PRIORITY_ERA, "position_primary": group,
                   "client_band_picks": band_n, "years": int(s["years"]), "stakes": s["stakes"],
                   "stakes_shrunk": s["stakes_shrunk"], "stakes_lo": s["stakes_lo"], "stakes_hi": s["stakes_hi"],
                   "even_share": even_share, "s_min": s["s_min"], "eligible": bool(s["eligible"]), "tier": tier,
                   "tier_reason": reason, "days_baseline": int(b["days"]), "days_lo": b["days_lo"],
                   "days_hi": b["days_hi"], "days_share_baseline": b["days_share"], "p_top3": b["p_top3"],
                   "p_below_floor": p_below_floor,
                   "tier_interval_stable": bool(stable_share >= cfg.ALLOC_TIER_STABLE_SHARE),
                   "participants": int(c["participants"]),
                   "participant_share": c["participants"] / counts["participants"].sum(),
                   "client_band_share": band_n / counts["client_band_picks"].sum(),
                   "client_band_picks_without_battery": gap_n, "share_without_battery": gap_n / band_n,
                   "share_without_battery_lo": gap_lo, "share_without_battery_hi": gap_hi,
                   "gap_days_baseline": b["days"] * gap_n / band_n,
                   # every segment with baseline days is in the school-year pilot (D-072, D-073)
                   "in_pilot": bool(b["days"] > 0), "decision_link": DECISION_LINK[tier]}
            rows.append(row)
    return pd.DataFrame(rows)


# Fine position scheme (red team, D-068) -----------------------------------------------------------

def scheme_check(sample_df, stakes_df):
    """The tier rule and the greedy allocation on position_fine (DE merged into EDGE), corrected field,
    priority era, baseline N and r. S_MIN keeps its share of the total: primary S_MIN x 8 / fine groups.
    Days are summed back to the primary groups and compared with the primary-scheme baseline."""
    fine_df = (sample_df.query("era == @cfg.PRIORITY_ERA")
               .assign(band=lambda d: fog.client_band(d, "drafted"),
                       group=lambda d: d["position_fine"].replace(cfg.ALLOC_FINE_MERGE)))
    years = fine_df["year"].nunique()
    picks = fine_df.groupby(["group", "position_primary"])["band"].sum().reset_index()
    assert picks["group"].is_unique, "a fine group maps to two primary groups"
    picks = picks[picks["band"] > 0].reset_index(drop=True)
    counts = picks["band"].to_numpy()
    mean, lo, hi, _ = fog.gamma_poisson_shrink(counts, np.full(len(counts), years))
    primary = stakes_df.query("outcome_field == 'drafted' and era == @cfg.PRIORITY_ERA").set_index("position_primary")
    s_min = primary["s_min"].iloc[0] * len(cfg.POSITION_GROUPS) / len(counts)
    even_share = counts.sum() / years / len(counts)
    eligible = mean >= s_min
    tier = np.select([~eligible, lo > even_share], ["no additional days", "increase"], "hold")
    fine_out = picks.rename(columns={"band": "client_band_picks"}).assign(
        level="fine_group", years=years, stakes_shrunk=mean, stakes_lo=lo, stakes_hi=hi, s_min=s_min,
        even_share=even_share, eligible=eligible, tier=tier,
        days=allocate(mean, eligible, cfg.ALLOC_N_BASE, cfg.ALLOC_R_BASE))
    summed = (fine_out.groupby("position_primary")["days"].sum().reindex(cfg.POSITION_GROUPS, fill_value=0)
              .rename("days").reset_index())
    baseline_days = allocate(primary.loc[cfg.POSITION_GROUPS, "stakes_shrunk"].to_numpy(),
                             primary.loc[cfg.POSITION_GROUPS, "eligible"].to_numpy(dtype=bool),
                             cfg.ALLOC_N_BASE, cfg.ALLOC_R_BASE)
    primary_out = summed.assign(level="primary_sum", group=summed["position_primary"],
                                days_primary_scheme=baseline_days)
    return pd.concat([fine_out, primary_out], ignore_index=True)[
        ["level", "group", "position_primary", "client_band_picks", "years", "stakes_shrunk", "stakes_lo",
         "stakes_hi", "s_min", "even_share", "eligible", "tier", "days", "days_primary_scheme"]]


# Budget -------------------------------------------------------------------------------------------

def budget():
    lodging_meals = {"low": cfg.COST_LODGING + cfg.COST_MIE_LOW, "high": cfg.COST_LODGING + cfg.COST_MIE_HIGH}
    ground = {lvl: miles * cfg.COST_MILE for lvl, miles in zip(("low", "high"), cfg.MILES_PER_DAY)}
    air = {lvl: cfg.AIRFARE_ROUND_TRIP / d for lvl, d in zip(("low", "high"), cfg.TRIP_DAYS)}
    travel = {"low": min(ground["low"], air["low"]), "high": max(ground["high"], air["high"])}
    mode = {lvl: "ground" if travel[lvl] in (ground["low"], ground["high"]) else "air" for lvl in travel}
    # low rates with a flight (round-4 judge, D-076): a low-cost day that cannot be driven
    lodging_meals["low_air"], travel["low_air"], mode["low_air"] = lodging_meals["low"], air["low"], "air"
    salary = {lvl: pay / cfg.WORK_DAYS for lvl, pay in zip(("low", "high"), cfg.SALARY_RANGE)}
    salary["low_air"] = salary["low"]
    rows = []
    for staffing in ("reassigned", "hired", "hired_full_role"):
        for level in ("low", "low_air", "high"):
            for n_days in cfg.ALLOC_BUDGET_DAYS:
                if staffing == "hired_full_role":  # whole roles, one per ALLOC_N_BASE days (A-11)
                    roles = int(np.ceil(n_days / cfg.ALLOC_N_BASE))
                    salary_share = roles * cfg.SALARY_RANGE[level == "high"] / n_days
                else:
                    salary_share = salary[level] if staffing == "hired" else 0.0
                per_day = lodging_meals[level] + travel[level] + salary_share
                rows.append({"staffing": staffing, "level": level, "lodging_meals": lodging_meals[level],
                             "travel": travel[level], "travel_mode": mode[level], "salary_share": salary_share,
                             "cost_per_day": per_day, "n_days": n_days, "cost_total": per_day * n_days,
                             "share_of_context_budget": per_day * n_days / cfg.DEPARTMENT_BUDGET_CONTEXT,
                             # the pilot runs one to three cycles under the signed futility look (pilot design section 6, D-080)
                             "cost_2_cycles": 2 * per_day * n_days, "cost_3_cycles": 3 * per_day * n_days})
    return pd.DataFrame(rows)


def break_even(budget_df):
    """What a pilot effect could be worth on the client's own picks, and the dollar value of pick 1 at
    which one cycle of ALLOC_N_BASE days breaks even (round-4 judge J3, D-076). An effect of d SDs lowers
    the club's mean absolute log error by delta = d x sigma (sigma = outcome SD, A-14). Judgment: a read that
    is delta log points better is worth at most the trade-down from slot t to t x exp(delta) (the club waits
    and takes the same player later), valued with the pick-value curve. Upper bound: it assumes the gain on
    every one of the client's seven picks, slot 26 of each round."""
    picks = cfg.BREAK_EVEN_TEAMS * np.arange(cfg.BREAK_EVEN_ROUNDS) + cfg.BREAK_EVEN_SLOT_IN_ROUND
    cycle = budget_df.query("n_days == @cfg.ALLOC_N_BASE").set_index(["staffing", "level"])["cost_total"]
    rows = []
    for curve, anchors in cfg.PICK_VALUE_CURVES.items():
        late_first = float(pick_value(picks[0], anchors))
        for sigma in cfg.BREAK_EVEN_OUTCOME_SD:
            for effect in cfg.BREAK_EVEN_EFFECTS:
                delta = effect * sigma
                later = picks * np.exp(delta)
                gain = float((pick_value(picks, anchors) - pick_value(later, anchors)).sum())
                rows.append({"curve": curve, "outcome_sd_log": sigma, "effect_sd": effect, "delta_log": delta,
                             "slots_later_round1": later[0] - picks[0], "slots_later_round4": later[3] - picks[3],
                             "value_gain_per_draft": gain, "gain_in_late_first_picks": gain / late_first,
                             "break_even_usd_per_pick1_reassigned_low": cycle[("reassigned", "low")] / gain,
                             "break_even_usd_per_pick1_reassigned_high": cycle[("reassigned", "high")] / gain,
                             "break_even_usd_per_pick1_full_role_high": cycle[("hired_full_role", "high")] / gain,
                             # how far the X-04 reference lies above the bar (D-078): > 1 means the bound clears it
                             "anchor_ratio_reassigned_high": cfg.PICK1_CONTRACT_USD * gain / cycle[("reassigned", "high")],
                             "anchor_ratio_full_role_high": cfg.PICK1_CONTRACT_USD * gain / cycle[("hired_full_role", "high")]})
    return pd.DataFrame(rows)


# Out-of-time check of the volume rule (judge re-score 2026-11-05, D-074) ---------------------------

def retro(sample_df, grid_df):
    """Would a volume rule set after the 2021 draft have matched 2022-26? Per field and group: days from
    2017-21 weights, from an equal split over the groups eligible in 2017-21, from the 2017-21 participant
    mix (the invite mix, same eligible groups, so only the client-band filter differs; round-3 judge), and
    from 2022-26 weights (the target), all at the baseline N and r; plus how many of the five 2022-26 yearly band counts fall in the
    90% binomial predictive interval implied by the 2017-21 band mix. The target is itself the volume rule,
    so this checks how stable the weights are, not whether volume is the right objective."""
    from scipy import stats
    train_lo, train_hi = (int(y) for y in cfg.TRAINING_ERA.split("-"))
    test_lo, test_hi = (int(y) for y in cfg.PRIORITY_ERA.split("-"))
    base_df = grid_df.query("n_days == @cfg.ALLOC_N_BASE and r == @cfg.ALLOC_R_BASE and weight_variant == 'volume'")
    rows = []
    for field in cfg.OUTCOME_FIELDS:
        band = sample_df.assign(band=fog.client_band(sample_df, field))
        yearly = (band.query("@train_lo <= year <= @test_hi").groupby(["year", "position_primary"])["band"].sum()
                  .unstack(fill_value=0).reindex(columns=cfg.POSITION_GROUPS, fill_value=0))
        train_counts = yearly.loc[train_lo:train_hi].sum()
        participants = (sample_df.query("@train_lo <= year <= @train_hi")["position_primary"].value_counts()
                        .reindex(cfg.POSITION_GROUPS, fill_value=0))
        mix = train_counts / train_counts.sum()
        test = yearly.loc[test_lo:test_hi]
        lo = stats.binom.ppf(0.05, test.sum(axis=1).to_numpy()[:, None], mix.to_numpy()[None, :])
        hi = stats.binom.ppf(0.95, test.sum(axis=1).to_numpy()[:, None], mix.to_numpy()[None, :])
        inside = ((test.to_numpy() >= lo) & (test.to_numpy() <= hi)).sum(axis=0)
        field_df = base_df.query("outcome_field == @field").pivot(index="position_primary", columns="weight_era")
        train_eligible = field_df[("eligible", cfg.TRAINING_ERA)].loc[cfg.POSITION_GROUPS].to_numpy(dtype=bool)
        equal = allocate(np.ones(len(cfg.POSITION_GROUPS)), train_eligible, cfg.ALLOC_N_BASE, cfg.ALLOC_R_BASE)
        invite = allocate(participants.to_numpy(dtype=float),
                          train_eligible, cfg.ALLOC_N_BASE, cfg.ALLOC_R_BASE)
        for i, group in enumerate(cfg.POSITION_GROUPS):
            target = int(field_df.loc[group, ("days", cfg.PRIORITY_ERA)])
            rule_2021 = int(field_df.loc[group, ("days", cfg.TRAINING_ERA)])
            rows.append({"outcome_field": field, "position_primary": group,
                         "band_picks_2017_2021": int(train_counts[group]), "band_share_2017_2021": float(mix[group]),
                         "band_picks_2022_2026": int(test[group].sum()),
                         "band_share_2022_2026": float(test[group].sum() / test.to_numpy().sum()),
                         "years_inside_90_interval": int(inside[i]), "years_tested": len(test),
                         "participants_2017_2021": int(participants[group]),
                         "days_rule_2021": rule_2021, "days_equal_split_2021": int(equal[i]),
                         "days_invite_mix_2021": int(invite[i]),
                         "days_target_2022_2026": target, "abs_error_rule_2021": abs(rule_2021 - target),
                         "abs_error_equal_split": abs(int(equal[i]) - target),
                         "abs_error_invite_mix": abs(int(invite[i]) - target)})
    out = pd.DataFrame(rows)
    assert (out.groupby("outcome_field")[["days_rule_2021", "days_equal_split_2021", "days_invite_mix_2021",
                                          "days_target_2022_2026"]]
            .sum() == cfg.ALLOC_N_BASE).all().all()
    return out


def main():
    sample_df = fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS)
    stakes_df = pd.read_csv(TABLES_DIR / "stakes_by_segment.csv")
    counts_df = segment_counts(sample_df)
    takers = pd.read_csv(TABLES_DIR / "takers_share.csv").query("level == 'position_2022-2026'").set_index("key")
    check = counts_df.query("outcome_field == 'drafted' and era == @cfg.PRIORITY_ERA").set_index("position_primary")
    assert (check["client_band_picks_without_battery"] == takers.loc[check.index,
            "client_band_picks_without_battery"]).all(), "gap counts differ from takers_share.csv"

    sets = weight_sets(stakes_df, counts_df, sample_df)
    grid_df = grid(sets)
    tornado_df = tornado(sets)
    tiers_df = tiers(stakes_df, counts_df, grid_df, sets)
    budget_df = budget()
    scheme_df = scheme_check(sample_df, stakes_df)
    retro_df = retro(sample_df, grid_df)
    break_even_df = break_even(budget_df)
    assert scheme_df.query("level == 'fine_group'")["days"].sum() == cfg.ALLOC_N_BASE

    assert (grid_df.groupby("scenario")["days"].sum() == grid_df.groupby("scenario")["n_days"].first()).all()
    assert grid_df.query("~eligible")["days"].eq(0).all(), "ineligible segment got days"
    assert len(grid_df) == len(cfg.POSITION_GROUPS) * len(cfg.ALLOC_N_GRID) * len(cfg.ALLOC_R_GRID) * 8

    tiers_df.round(6).to_csv(TIERS_TABLE, index=False)
    grid_df.round(6).to_csv(ALLOCATION_TABLE, index=False)
    tornado_df.round(6).to_csv(TORNADO_TABLE, index=False)
    budget_df.round(6).to_csv(BUDGET_TABLE, index=False)
    scheme_df.round(6).to_csv(SCHEME_TABLE, index=False)
    retro_df.round(6).to_csv(RETRO_TABLE, index=False)
    break_even_df.round(6).to_csv(BREAK_EVEN_TABLE, index=False)
    for path, df in ((TIERS_TABLE, tiers_df), (ALLOCATION_TABLE, grid_df), (TORNADO_TABLE, tornado_df),
                     (BUDGET_TABLE, budget_df), (SCHEME_TABLE, scheme_df), (RETRO_TABLE, retro_df),
                     (BREAK_EVEN_TABLE, break_even_df)):
        print(f"Wrote {path.name} ({len(df)} rows)")
    print(tiers_df[["outcome_field", "position_primary", "stakes_shrunk", "stakes_lo", "tier", "days_baseline",
                    "days_lo", "days_hi", "p_top3", "p_below_floor", "tier_interval_stable", "share_without_battery",
                    "gap_days_baseline", "in_pilot"]].round(3).to_string(index=False))
    summary = tornado_df.drop_duplicates("tornado_row")[["parameter", "setting", "top3_set", "top3_same_as_baseline"]]
    print(summary.to_string(index=False))
    print(budget_df.query("n_days == @cfg.ALLOC_N_BASE").round(3).to_string(index=False))
    per_scenario = grid_df.drop_duplicates("scenario")
    print(f"grid: top 3 same as baseline in {per_scenario['top3_same_as_baseline'].sum()} of {len(per_scenario)} "
          f"scenarios; 3rd/4th tie in {per_scenario['days_tie_3rd_4th'].sum()}")
    print(scheme_df.round(2).to_string(index=False))
    print(break_even_df.round(3).to_string(index=False))
    print(retro_df.round(3).to_string(index=False))
    print(retro_df.groupby("outcome_field")[["abs_error_rule_2021", "abs_error_equal_split", "abs_error_invite_mix",
                                             "years_inside_90_interval", "years_tested"]].agg(
        {"abs_error_rule_2021": "mean", "abs_error_equal_split": "mean", "abs_error_invite_mix": "mean",
         "years_inside_90_interval": "sum",
         "years_tested": "sum"}).round(3).to_string())


if __name__ == "__main__":
    main()
