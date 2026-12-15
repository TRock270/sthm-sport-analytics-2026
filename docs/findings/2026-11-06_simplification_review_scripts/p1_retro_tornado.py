"""P1 checks on step-24 outputs (read-only): retrospective check of the proportional rule on stakes_shrunk weights,
which tornado rows can change the top three at all, and the tie count by weight era."""
import sys, numpy as np, pandas as pd
from pathlib import Path
T = Path(sys.argv[1]) / "outputs/tables"
G = ["QB", "RB", "WR", "TE", "OL", "DL", "LB", "DB"]
def prop(w, n=100):
    w = np.asarray(w, float); s = n * w / w.sum(); d = np.floor(s).astype(int)
    d[np.argsort(-(s - d), kind="stable")[: n - d.sum()]] += 1; return d
a = pd.read_csv(T / "allocation.csv"); ret = pd.read_csv(T / "allocation_retro.csv")
print("== retro check, proportional rule (each rule scored against its own 2022-26 target)")
for f in ["drafted", "drafted_raw"]:
    b = a.query("outcome_field == @f and n_days == 100 and r == 0.9 and weight_variant == 'volume'")
    w = {e: b.query("weight_era == @e").set_index("position_primary").loc[G] for e in ["2017-2021", "2022-2026"]}
    def pr(x, el):
        out = np.zeros(len(G), int); out[el] = prop(np.asarray(x, float)[el]); return out
    el21 = w["2017-2021"].eligible.astype(bool).to_numpy(); el26 = w["2022-2026"].eligible.astype(bool).to_numpy()
    target = pr(w["2022-2026"].weight, el26)
    parts = ret.query("outcome_field == @f").set_index("position_primary").loc[G, "participants_2017_2021"]
    res = {nm: np.abs(pr(x, el21) - target).mean() for nm, x in
           [("rule", w["2017-2021"].weight), ("invite", parts), ("equal", np.ones(len(G)))]}
    g = ret.query("outcome_field == @f")[["abs_error_rule_2021", "abs_error_invite_mix", "abs_error_equal_split"]].mean()
    print(f, "prop", {k: round(v, 3) for k, v in res.items()}, "skill vs equal", round(1 - res["rule"] / res["equal"], 3),
          "| greedy", g.round(3).to_dict(), "skill vs equal", round(1 - g.iloc[0] / g.iloc[2], 3))
print("== ties at 3rd/4th by weight era (96-scenario grid)")
sc = a.drop_duplicates("scenario"); print(sc.groupby("weight_era").days_tie_3rd_4th.agg(["sum", "count"]).to_string())
print("== tornado rows that can change the top three (both rules rank by weight x cost ratio)")
t = pd.read_csv(T / "allocation_tornado.csv")
btop = set(t.query("tornado_row == 0").set_index("position_primary").loc[G].weight.nlargest(3).index)
rows = []
for r, g in t.groupby("tornado_row"):
    g = g.set_index("position_primary").loc[G]; p, s = g.parameter.iloc[0], g.setting.iloc[0]
    w = g.weight.copy()
    if str(p).startswith("coverage_per_cost_"): w[p.split("_")[-1]] *= float(s)
    wtop = set(w.where(g.eligible.astype(bool)).nlargest(3).index)
    cov = str(p).startswith("coverage_per_cost_")
    can = not (p in ("r", "n_days") or (cov and ((p.split("_")[-1] in btop) == (float(s) > 1))))
    rows.append(dict(row=r, can=can, same=bool(g.top3_same_as_baseline.iloc[0]), match=wtop == set(g.top3_set.iloc[0].split("+"))))
R = pd.DataFrame(rows).query("row != 0")
print("top3 by days == top3 by weight x cost in all rows:", bool(pd.DataFrame(rows).match.all()),
      "| alternatives", len(R), "| cannot change by construction", int((~R.can).sum()), "| could change", int(R.can.sum()),
      "| of those keep top3", int(R.query("can").same.sum()))
