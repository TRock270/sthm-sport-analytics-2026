"""P1: proportional allocation vs the step-24 greedy rule, read-only on outputs/tables."""
import sys
import numpy as np
import pandas as pd

ROOT = sys.argv[1]
T = f"{ROOT}/outputs/tables"
ORDER = ["QB", "RB", "WR", "TE", "OL", "DL", "LB", "DB"]


def prop(w, n=100):
    """Largest-remainder rounding of n * w / sum(w)."""
    w = pd.Series(w, dtype=float)
    q = w / w.sum() * n
    f = np.floor(q).astype(int)
    rem = int(n - f.sum())
    f[(q - f).sort_values(ascending=False).index[:rem]] += 1
    return f


def top3(days, value):
    d = pd.DataFrame({"d": days, "v": value}).sort_values(["d", "v"], ascending=False)
    return "+".join(sorted(d.index[:3], key=ORDER.index)), bool(d["d"].iloc[2] == d["d"].iloc[3])


tor = pd.read_csv(f"{T}/allocation_tornado.csv")
rows = []
for rid, g in tor.groupby("tornado_row"):
    g = g.set_index("position_primary")
    p = g["parameter"].iloc[0]
    ratio = pd.Series(1.0, index=g.index)
    if p.startswith("coverage_per_cost_"):
        ratio[p.replace("coverage_per_cost_", "")] = float(g["setting"].iloc[0])
    val = g["weight"] * ratio
    el = g["eligible"]
    n = int(g["n_days"].iloc[0])
    d = prop(val[el], n).reindex(g.index).fillna(0).astype(int)
    t3, tie = top3(d[el], val[el])
    rows.append({"row": rid, "parameter": p, "setting": g["setting"].iloc[0], "n_days": n,
                 "greedy_top3": g["top3_set"].iloc[0], "prop_top3": t3, "prop_tie_3rd_4th": tie,
                 "prop_days": " ".join(f"{k}{d[k]}" for k in ORDER),
                 "greedy_days": " ".join(f"{k}{int(g.loc[k, 'days'])}" for k in ORDER),
                 "mean_abs_diff": round((d - g["days"]).abs().mean(), 2)})
out = pd.DataFrame(rows)
base_t3 = out.loc[out.parameter == "baseline", "prop_top3"].iloc[0]
out["prop_same_as_baseline"] = out["prop_top3"] == base_t3
pd.set_option("display.width", 250)
print(out.to_string(index=False))
nonr = out[out.parameter != "r"]
print("\nrows other than baseline:", len(out) - 1, "| non-r alternatives:", len(nonr) - 1)
print("greedy: same top3 in", int((out.greedy_top3 == out.greedy_top3.iloc[0]).sum()) - 1, "of", len(out) - 1)
print("prop (non-r rows): same top3 in", int(nonr.prop_same_as_baseline.sum()) - 1, "of", len(nonr) - 1,
      "| ties 3rd/4th:", int(nonr.prop_tie_3rd_4th.sum()))

# Posterior intervals for the proportional baseline (gamma posterior of the client-band pick rate).
s = pd.read_csv(f"{T}/stakes_by_segment.csv")
rng = np.random.default_rng(20261102)
for fld in ["drafted", "drafted_raw"]:
    b = s[(s.era == "2022-2026") & (s.outcome_field == fld)].set_index("position_primary")
    e = b[b.eligible]
    lam = rng.gamma(e.prior_shape.values + e.client_band_picks.values, 1 / (e.prior_rate.values + e.years.values),
                    size=(2000, len(e)))
    D = pd.DataFrame([prop(pd.Series(x, index=e.index)) for x in lam])
    rk = D.rank(axis=1, ascending=False, method="first")
    alloc = pd.read_csv(f"{T}/allocation.csv")
    gb = alloc[alloc.is_baseline].set_index("position_primary") if fld == "drafted" else \
        tor[(tor.parameter == "outcome_field")].set_index("position_primary")
    res = pd.DataFrame({"prop_point": prop(e.stakes_shrunk), "prop_lo": D.quantile(.025), "prop_hi": D.quantile(.975),
                        "prop_width": D.quantile(.975) - D.quantile(.025), "prop_p_top3": (rk <= 3).mean(),
                        "greedy": gb.days, "greedy_lo": gb.days_lo, "greedy_hi": gb.days_hi,
                        "greedy_width": gb.days_hi - gb.days_lo, "greedy_p_top3": gb.p_top3}).reindex(ORDER)
    res["prop_inside_greedy_95"] = (res.prop_point >= res.greedy_lo) & (res.prop_point <= res.greedy_hi)
    print(f"\n[{fld}] baseline, proportional on stakes_shrunk (step-24 weights)")
    print(res.round(3).to_string())
    print("mean width prop", round(res.prop_width[e.index].mean(), 2), "greedy", round(res.greedy_width[e.index].mean(), 2))

# Fine scheme: proportional on the fine-group weights, summed to primary groups.
c = pd.read_csv(f"{T}/allocation_scheme_check.csv")
f = c[c.level == "fine_group"].set_index("group")
f["eligible"] = f["eligible"].astype(str).eq("True")
pf = prop(f.loc[f.eligible, "stakes_shrunk"]).reindex(f.index).fillna(0).astype(int)
summed = pf.groupby(f["position_primary"]).sum().reindex(ORDER)
ps = c[c.level == "primary_sum"].set_index("position_primary")
print("\n[fine scheme] proportional summed to primary vs greedy fine summed vs greedy primary")
print(pd.DataFrame({"prop_fine_sum": summed, "greedy_fine_sum": ps["days"].reindex(ORDER),
                    "greedy_primary": ps["days_primary_scheme"].reindex(ORDER)}).to_string())
print("fine groups prop:", " ".join(f"{g}{pf[g]}" for g in f.index))

# Grid: the 96 step-24 scenarios collapse to 24 under the proportional rule (r drops out).
a = pd.read_csv(f"{T}/allocation.csv")
keys = ["n_days", "outcome_field", "weight_era", "weight_variant"]
base_set = a.loc[a.is_baseline, "top3_set"].iloc[0]
g_rows = []
for k, g in a[a.r == 0.9].groupby(keys):
    g = g.set_index("position_primary")
    el = g["eligible"]
    d = prop(g.loc[el, "weight"], int(k[0]))
    t3, tie = top3(d, g.loc[el, "weight"])
    g_rows.append(dict(zip(keys, k), prop_top3=t3, tie=tie))
G = pd.DataFrame(g_rows)
print("\n[grid] proportional scenarios:", len(G), "| same top3 as baseline:", int((G.prop_top3 == base_set).sum()),
      "| ties 3rd/4th:", int(G.tie.sum()))
print(G.to_string(index=False))
print("greedy grid: scenarios", a.scenario.nunique(), "| same top3 (excl. baseline):",
      int(a.groupby("scenario").top3_same_as_baseline.first().sum()) - 1, "of", a.scenario.nunique() - 1,
      "| ties:", int(a.groupby("scenario").days_tie_3rd_4th.first().sum()))
