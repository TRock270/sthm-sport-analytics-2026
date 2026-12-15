"""P2 revised: rolling five-year windows (corrected field), greedy r=0.9 and proportional, with and without a
two-update rule for floor entry/exit. Read-only on the repo. S_MIN fixed at the step-24 value 4.8125."""
import sys
sys.path.insert(0, sys.argv[1])
import numpy as np, pandas as pd
from src.analysis import fog
from src.utils import config as cfg
G = cfg.POSITION_GROUPS
def greedy(w, el, n=100, r=0.9):
    w = np.asarray(w, float); k = np.arange(n); v = w[:, None] * r ** k[None, :]; v[~el] = -np.inf
    gi = np.repeat(np.arange(len(w)), n); o = np.lexsort((np.tile(k, len(w)), gi, -v.ravel()))
    return np.bincount(gi[o[:n]], minlength=len(w))
def prop(w, el, n=100):
    w = np.where(el, np.asarray(w, float), 0.0); q = w / w.sum() * n; f = np.floor(q).astype(int)
    f[np.argsort(-(q - f), kind="stable")[: n - f.sum()]] += 1; return f
df = fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS); df = df.assign(band=fog.client_band(df, "drafted"))
yearly = df.groupby(["year", "position_primary"])["band"].sum().unstack(fill_value=0).reindex(columns=G, fill_value=0)
S_MIN = 4.8125
W, E = {}, {}
for end in range(2008, 2027):
    post = fog.gamma_poisson_shrink(yearly.loc[end - 4:end].sum().to_numpy(float), np.full(len(G), 5.0))[0]
    W[end], E[end] = post, post >= S_MIN
assert np.allclose(W[2026], pd.read_csv(f"{sys.argv[1]}/outputs/tables/stakes_by_segment.csv")
                   .query("outcome_field=='drafted' and era=='2022-2026'").set_index("position_primary").loc[G, "stakes_shrunk"])
def run(rule, start, hyst):
    state = E[start].copy(); days = {start: rule(W[start], state)}
    for t in range(start + 1, 2027):
        if hyst:   # flip only when the last two windows agree on the new status
            flip = (E[t] != state) & (E[t - 1] != state) if t - 1 > start else np.zeros(len(G), bool)
            state = np.where(flip, E[t], state)
        else:
            state = E[t].copy()
        days[t] = rule(W[t], state)
    D = pd.DataFrame(days, index=G).T
    ch = D.diff().abs().iloc[1:]
    return D, ch
for start in [2008, 2016, 2021]:
    for rn, rule in [("greedy", greedy), ("prop", prop)]:
        for h in [False, True]:
            D, ch = run(rule, start, h)
            late = ch.loc[2022:]
            print(f"start {start} {rn:6s} hyst={h!s:5s} | all updates: mean {ch.to_numpy().mean():.2f} max {int(ch.to_numpy().max())} "
                  f"| 2022-26: mean {late.to_numpy().mean():.2f} max {int(late.to_numpy().max())} | 2026 split:",
                  " ".join(f"{g}{d}" for g, d in zip(G, D.loc[2026])))
D, _ = run(greedy, 2016, True); print("\ngreedy with floor rule, start 2016:\n", D.loc[2017:].to_string())
# rule-independent stability facts per window
Wd = pd.DataFrame(W, index=G).T; Ed = pd.DataFrame(E, index=G).T
top = Wd.where(Ed).apply(lambda r: "+".join(sorted(r.nlargest(3).index, key=G.index)), axis=1)
print("\ntop 3 by weight per window end:", top.loc[2020:].to_dict())
print("top-3 changes in the 2022-2026 updates:", int((top != top.shift()).loc[2022:].sum()), "of 5")
print("floor crossings 2019-2026 updates:", {g: int((Ed[g] != Ed[g].shift()).loc[2019:].sum()) for g in G})
print("TE stakes_shrunk by window end:", Wd["TE"].loc[2018:].round(2).to_dict())
