"""Step 25: size and power of the randomized scout-day pilot (docs/methods/pilot_design.md, D-066).

The pilot is a recommendation, not a finding (rule 5). Primary design (D-072, D-073): all additional days
are randomized across every segment with baseline days, and the unit of randomization is the school-year
(one coin per school and year decides whether its listed prospects get their segment's days). This step
answers one planning question: how often does the two-look decision rule expand when the true gain in
projection accuracy is 0 to 0.40 SD? Inputs: the analysis sample (2022-26, corrected field) and
priority_tiers.csv (baseline days from step 24). Outputs in outputs/tables:
- pilot_cluster_oc.csv: primary design. Error rates of the two-look rule on the real 2022-26 school-year
  rosters, with list sampling, stratified school-year randomization, a grid of within-school-year
  correlations (ICC) and cluster-robust standard errors; one sensitivity block with a point mass of exact
  zeros in the outcome (zero_share, judge re-score, D-074)
- pilot_cluster_segments.csv: list size, baseline days and dose per treated prospect per segment, with the
  5th to 95th percentile of the dose across random assignments (red team, D-074)
- pilot_cluster_icc.csv: within-school-year ICC of the log actual pick, 2022-26, net of position x year
  means, for all participants and the simulated list, two estimators (red team, D-074): the observed
  reference for the ICC grid; it is the level of the pick, not the pilot outcome
- pilot_pool.csv: per year 2022-26 and the yearly mean: all-segment cluster structure (participants,
  school-years, share in school-years with two or more segments, listed prospects and listed school-years),
  plus the DL counts of the D-049 sensitivity: DL participants, DL client-band picks (DT and edge),
  school-years with more than one DL client-band pick, and two spillover counts (red team, D-068)
- pilot_power.csv (DL sensitivity, D-049 scope): minimum detectable effect (in standard deviations of the
  outcome) per pool size x drafts x covariate correlation x test x contrast, with a simulation check and the
  days per treated prospect
- pilot_decision_oc.csv (DL sensitivity): simulated error rates of the two-look decision rule for true
  effects of 0 to 0.40 SD at the DL pool, individual randomization
- pilot_scope_options.csv: the same error rates for three pilot scopes the judge panel asked to compare
  (D-070): DL with a random half treated (the D-049 baseline), DL with a random quarter treated (twice the
  dose per treated prospect) and all 100 days randomized across every segment. The effect is held fixed in
  SD units; whether a larger dose gives a larger effect is unknown (A-12)
- pilot_fall_load.csv: fall workload of the cross-checker per roster year 2022-26 and pooled, for three
  shares of pure travel days inside the 100 (A-15, D-083): treated school-years, planned days per treated
  school-year, dose per treated prospect and the lowest segment's 5th-percentile dose against the floor.
  Its own seed, so the other tables are unchanged
"""

import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import optimize, stats  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import TABLES_DIR  # noqa: E402

POOL_TABLE = TABLES_DIR / "pilot_pool.csv"
POWER_TABLE = TABLES_DIR / "pilot_power.csv"
OC_TABLE = TABLES_DIR / "pilot_decision_oc.csv"
SCOPE_TABLE = TABLES_DIR / "pilot_scope_options.csv"
CLUSTER_OC_TABLE = TABLES_DIR / "pilot_cluster_oc.csv"
CLUSTER_SEGMENT_TABLE = TABLES_DIR / "pilot_cluster_segments.csv"
CLUSTER_ICC_TABLE = TABLES_DIR / "pilot_cluster_icc.csv"
FALL_LOAD_TABLE = TABLES_DIR / "pilot_fall_load.csv"
FIELD = "drafted"  # corrected field, as the allocation baseline


def pool_counts(sample_df):
    """DL counts per year in the priority era. Edge = DE or EDGE labels (DQ-14)."""
    lo, hi = (int(y) for y in cfg.PRIORITY_ERA.split("-"))
    era_df = sample_df.query("@lo <= year <= @hi").assign(band=lambda d: fog.client_band(d, FIELD))
    dl_df = (era_df.query("position_primary == @cfg.PILOT_GROUP")
             .assign(is_edge=lambda d: d["position_fine"].isin(cfg.DL_EDGE_LABELS),
                     is_dt=lambda d: d["position_fine"].eq("DT")))
    # spillover (D-068): a visit to one prospect can also reach another DL prospect or a band pick of
    # another group at the same school in the same year
    dl_per_school = dl_df.groupby(["year", "school_clean"])["is_dt"].transform("size")
    dl_shared = (dl_df.assign(shared=dl_per_school > 1).groupby("year")["shared"].sum()
                 .rename("dl_participants_in_shared_school_years"))
    other_band = (era_df.query("band and position_primary != @cfg.PILOT_GROUP")
                  .groupby(["year", "school_clean"]).size().rename("other_band"))
    dl_band_sy = dl_df[dl_df["band"]].groupby(["year", "school_clean"]).size().rename("dl_band").to_frame()
    cross = (dl_band_sy.join(other_band, how="left").assign(cross=lambda d: d["other_band"].notna())
             .groupby("year")["cross"].sum().rename("dl_band_school_years_with_other_band_pick"))
    assert (dl_df["is_edge"] | dl_df["is_dt"]).all(), "DL row that is neither DT nor edge"
    band_df = dl_df[dl_df["band"]]
    shared = band_df.groupby(["year", "school_clean"]).size().gt(1).groupby("year").sum()
    pool_df = (dl_df.groupby("year")
               .agg(dl_participants=("is_dt", "size"), dt_participants=("is_dt", "sum"),
                    edge_participants=("is_edge", "sum"))
               .join(band_df.groupby("year").agg(dl_band_picks=("is_dt", "size"), dt_band_picks=("is_dt", "sum"),
                                                 edge_band_picks=("is_edge", "sum"),
                                                 band_schools=("school_clean", "nunique")))
               .join(shared.rename("schools_with_two_plus_band_picks"))
               .join(dl_shared).join(cross)
               .reset_index().astype({"year": str}))
    mean_row = pool_df.drop(columns="year").mean().to_frame().T.assign(year=f"mean {cfg.PRIORITY_ERA}")
    return pd.concat([pool_df, mean_row], ignore_index=True)


def mde(n_treat, n_control, alpha, sides, power, rho, cells=None):
    """Minimum detectable effect in outcome SDs: the effect at which a t-test on the treatment coefficient
    reaches the target power, solved exactly on the noncentral t distribution. cells (four group sizes)
    gives the interaction contrast: the SE of a difference of two treatment effects is the root of the sum
    of 1/n. A covariate with correlation rho shrinks the residual SD by sqrt(1 - rho^2) and costs one df."""
    inv = sum(1 / n for n in cells) if cells else 1 / n_treat + 1 / n_control
    n = sum(cells) if cells else n_treat + n_control
    df = n - (4 if cells else 2) - (1 if rho > 0 else 0)
    se = np.sqrt(inv) * np.sqrt(1 - rho**2)
    crit = stats.t.ppf(1 - alpha / sides, df)

    def gap(effect):
        nc = effect / se
        reject = stats.nct.sf(crit, df, nc) + (stats.nct.cdf(-crit, df, nc) if sides == 2 else 0.0)
        return reject - power

    return float(optimize.brentq(gap, 1e-6, se * (crit + 6)))


def simulated_power(effect, cells, alpha, sides, rho, contrast, rng):
    """Share of simulated pilots that reject at alpha, by OLS on [1, T, (G, T x G), (x)].
    cells = sizes (treated DT, control DT, treated edge, control edge); for the main contrast only the
    treated/control split matters and the true effect applies to every treated prospect."""
    t = np.concatenate([np.full(c, flag) for c, flag in zip(cells, (1, 0, 1, 0))])
    g = np.concatenate([np.full(c, flag) for c, flag in zip(cells, (1, 1, 0, 0))])
    n, sims = len(t), cfg.N_PILOT_SIMS
    x = rng.standard_normal((sims, n))
    y = rho * x + np.sqrt(1 - rho**2) * rng.standard_normal((sims, n))
    columns = [np.ones(n), t] if contrast == "main" else [np.ones(n), t, g, t * g]
    y = y + effect * (t if contrast == "main" else t * g)
    design = np.broadcast_to(np.column_stack(columns), (sims, n, len(columns)))
    if rho > 0:
        design = np.concatenate([design, x[:, :, None]], axis=2)
    xtx = np.einsum("snk,snl->skl", design, design)
    beta = np.linalg.solve(xtx, np.einsum("snk,sn->sk", design, y)[:, :, None])[:, :, 0]
    resid = y - np.einsum("snk,sk->sn", design, beta)
    df = n - design.shape[2]
    sigma2 = (resid**2).sum(axis=1) / df
    j = 1 if contrast == "main" else 3
    se = np.sqrt(sigma2 * np.linalg.inv(xtx)[:, j, j])
    tstat = beta[:, j] / se
    crit = stats.t.ppf(1 - alpha / sides, df)
    return float((tstat > crit).mean() if sides == 1 else (np.abs(tstat) > crit).mean())


def decision_rule_oc(effect, per_draft, rho, rng, treat_share=None):
    """Two-look rule of pilot design section 6 on simulated pilots (80% interval, each bound a one-sided
    t-test at 0.10 on the treatment coefficient, OLS with the covariate when rho > 0). Look 1 after two
    drafts: above 0 -> expand, below 0 -> return DL to its volume share, else a third draft. Look 2 after
    three drafts: above 0 -> expand, otherwise return to the volume share. Strata dummies are left out;
    with balanced arms in every stratum they change the df only."""
    alpha, _ = cfg.PILOT_TESTS["decision_rule"]
    treated, control = split(per_draft, cfg.PILOT_TREAT_SHARE if treat_share is None else treat_share)
    t_one = np.concatenate([np.ones(treated), np.zeros(control)])
    sims = cfg.N_PILOT_SIMS
    x = rng.standard_normal((sims, 3, per_draft))
    y = rho * x + np.sqrt(1 - rho**2) * rng.standard_normal((sims, 3, per_draft)) + effect * t_one

    def tstat(drafts):
        yy, xx = y[:, :drafts].reshape(sims, -1), x[:, :drafts].reshape(sims, -1)
        t = np.tile(t_one, drafts)
        design = np.broadcast_to(np.column_stack([np.ones(len(t)), t]), (sims, len(t), 2))
        if rho > 0:
            design = np.concatenate([design, xx[:, :, None]], axis=2)
        xtx = np.einsum("snk,snl->skl", design, design)
        beta = np.linalg.solve(xtx, np.einsum("snk,sn->sk", design, yy)[:, :, None])[:, :, 0]
        resid = yy - np.einsum("snk,sk->sn", design, beta)
        df = len(t) - design.shape[2]
        se = np.sqrt((resid**2).sum(axis=1) / df * np.linalg.inv(xtx)[:, 1, 1])
        return beta[:, 1] / se, stats.t.ppf(1 - alpha, df)

    t2, c2 = tstat(2)
    t3, c3 = tstat(3)
    up2, down2 = t2 > c2, t2 < -c2
    third = ~up2 & ~down2
    up3 = third & (t3 > c3)
    return {"effect_sd": effect, "pool_per_draft": per_draft, "rho": rho,
            "p_expand_after_2": up2.mean(), "p_volume_share_after_2": down2.mean(),
            "p_third_draft": third.mean(), "p_expand_after_3": up3.mean(),
            "p_expand_total": (up2 | up3).mean(), "p_volume_share_total": 1 - (up2 | up3).mean()}


def scope_options(pool_df, tiers_df, rng):
    """Decision-rule error rates per pilot scope (D-070). Pools are three times the yearly client-band picks
    of the scope (A-12 sizing); days are DL's baseline days or all ALLOC_N_BASE days."""
    tiers = tiers_df.query("outcome_field == @FIELD")
    years = int(tiers["years"].iloc[0])
    dl = tiers.query("position_primary == @cfg.PILOT_GROUP").iloc[0]
    band_per_year = {"DL": pool_df.iloc[-1]["dl_band_picks"], "ALL": tiers["client_band_picks"].sum() / years}
    days = {"DL": float(dl["days_baseline"]), "ALL": float(cfg.ALLOC_N_BASE)}
    rows = []
    for option, (scope, share) in cfg.PILOT_SCOPE_OPTIONS.items():
        pool = int(round(cfg.PILOT_SCOPE_POOL_MULTIPLE * band_per_year[scope]))
        treated, control = split(pool, share)
        for rho in cfg.PILOT_RHO:
            for effect in cfg.PILOT_OC_EFFECTS:
                oc = decision_rule_oc(effect, pool, rho, rng, treat_share=share)
                rows.append({"option": option, "scope": scope, "treat_share": share,
                             "band_picks_per_year": band_per_year[scope], "treated_per_draft": treated,
                             "control_per_draft": control, "pilot_days": days[scope],
                             "days_per_treated": days[scope] / treated, **oc})
    return pd.DataFrame(rows)


def split(n, share):
    treated = int(np.floor(n * share))
    return treated, n - treated


def power_rows(pool_df, tiers_df):
    rng = np.random.default_rng([cfg.SEED_MODEL, 25])
    mean = pool_df.iloc[-1]
    dt_share = mean["dt_band_picks"] / mean["dl_band_picks"]
    dl = tiers_df.query("outcome_field == @FIELD and position_primary == @cfg.PILOT_GROUP").iloc[0]
    dt_days = int(round(cfg.PILOT_DT_SHARE * dl["days_baseline"]))  # D-049 split, DL sensitivity only
    days = {"dl": dl["days_baseline"], "dt": dt_days, "edge": dl["days_baseline"] - dt_days}
    bases = [(f"{m}x client-band picks", int(round(m * mean["dl_band_picks"]))) for m in cfg.PILOT_POOL_MULTIPLES]
    bases.append(("all DL participants (data ceiling)", int(round(mean["dl_participants"]))))
    rows = []
    for basis, pool in bases:
        dt_pool = int(round(pool * dt_share))
        edge_pool = pool - dt_pool
        (dt_t, dt_c), (edge_t, edge_c) = split(dt_pool, cfg.PILOT_TREAT_SHARE), split(edge_pool, cfg.PILOT_TREAT_SHARE)
        dose = {"days_per_treated_dl": days["dl"] / (dt_t + edge_t), "days_per_treated_dt": days["dt"] / dt_t,
                "days_per_treated_edge": days["edge"] / edge_t}
        for drafts in cfg.PILOT_DRAFTS:
            cells = [c * drafts for c in (dt_t, dt_c, edge_t, edge_c)]
            for rho in cfg.PILOT_RHO:
                for test, (alpha, sides) in cfg.PILOT_TESTS.items():
                    for contrast in ("main", "dt_vs_edge"):
                        n_t, n_c = cells[0] + cells[2], cells[1] + cells[3]
                        effect = (mde(n_t, n_c, alpha, sides, cfg.PILOT_POWER, rho) if contrast == "main"
                                  else mde(None, None, alpha, sides, cfg.PILOT_POWER, rho, cells=cells))
                        rows.append({
                            "pool_basis": basis, "pool_per_draft": pool, "dt_pool_per_draft": dt_pool,
                            "edge_pool_per_draft": edge_pool, "drafts": drafts, "rho": rho, "test": test,
                            "alpha": alpha, "sides": sides, "power_target": cfg.PILOT_POWER, "contrast": contrast,
                            "n_treated": n_t, "n_control": n_c, "mde_sd": effect,
                            "power_simulated": simulated_power(effect, cells, alpha, sides, rho, contrast, rng),
                            **dose, "dose_below_floor": min(dose.values()) < cfg.PILOT_MIN_DAYS_PER_TREATED,
                        })
    return pd.DataFrame(rows)


# Primary design: school-year clusters across all segments (D-072, D-073) -------------------------------

def club_lists(sample_df, tiers_df, rng):
    """The club's list per year 2022-26 (A-12 sizing, implementation plan section 1): for every segment with
    baseline days, round(3 x yearly client-band picks) prospects, capped at the segment's participants.
    Client-band picks are listed first (the club grades them draftable), the rest are random other
    participants of the segment. Only the roster structure (who shares a school-year) enters the
    simulation; outcomes are simulated."""
    lo, hi = (int(y) for y in cfg.PRIORITY_ERA.split("-"))
    tiers = tiers_df.query("outcome_field == @FIELD").set_index("position_primary")
    size = (cfg.PILOT_SCOPE_POOL_MULTIPLE * tiers["client_band_picks"] / tiers["years"]).round().astype(int)
    size = size[tiers["in_pilot"]]
    era_df = (sample_df.query("@lo <= year <= @hi").assign(band=lambda d: fog.client_band(d, FIELD))
              [["year", "school_clean", "position_primary", "band", "has_common_battery", "pick"]].reset_index(drop=True))
    era_df = era_df.assign(key=rng.random(len(era_df)))
    listed = []
    for (year, group), g_df in era_df.groupby(["year", "position_primary"]):
        if group not in size.index:
            continue
        ordered = g_df.sort_values(["band", "key"], ascending=[False, True])
        listed.append(ordered.head(int(size[group])))
    list_df = pd.concat(listed, ignore_index=True).drop(columns="key")
    assert (list_df.groupby(["year", "position_primary"])["band"].sum()
            == era_df.query("position_primary in @size.index").groupby(["year", "position_primary"])["band"].sum()
            ).all(), "a client-band pick is missing from the list"
    return list_df, size


def cluster_structure(sample_df, list_df):
    """All-segment cluster structure per year (D-073): who shares a school-year with whom."""
    lo, hi = (int(y) for y in cfg.PRIORITY_ERA.split("-"))
    era_df = sample_df.query("@lo <= year <= @hi")
    rows = []
    for year, y_df in era_df.groupby("year"):
        sy = y_df.groupby("school_clean").agg(m=("position_primary", "size"), k=("position_primary", "nunique"))
        l_df = list_df.query("year == @year")
        lsy = l_df.groupby("school_clean").agg(m=("position_primary", "size"), k=("position_primary", "nunique"))
        rows.append({"year": str(year), "participants_all": len(y_df), "school_years_all": len(sy),
                     "share_in_multi_segment_school_years": float((sy["m"] * (sy["k"] > 1)).sum() / sy["m"].sum()),
                     "listed_prospects": len(l_df), "listed_school_years": len(lsy),
                     "listed_per_school_year": float(lsy["m"].mean()),
                     "listed_missing_battery": int((~l_df["has_common_battery"].astype(bool)).sum()),
                     "listed_effective_cluster_size": float((lsy["m"] ** 2).sum() / lsy["m"].sum()),
                     "listed_share_in_multi_segment_school_years":
                         float((lsy["m"] * (lsy["k"] > 1)).sum() / lsy["m"].sum())})
    return pd.DataFrame(rows)


def stratum_of(m):
    for label, (lo, hi) in cfg.PILOT_CLUSTER_STRATA.items():
        if lo <= m <= hi:
            return label
    raise ValueError(m)


def assign_clusters(strata, sims, rng):
    """Stratified school-year randomization: half of each stratum treated; an odd stratum gives its extra
    school-year to treatment with probability one half."""
    treat = np.zeros((sims, len(strata)), dtype=bool)
    for label in cfg.PILOT_CLUSTER_STRATA:
        idx = np.flatnonzero(strata == label)
        n = len(idx)
        if n == 0:
            continue
        rank = rng.random((sims, n)).argsort(axis=1).argsort(axis=1)
        n_treat = n // 2 + ((n % 2 == 1) & (rng.random(sims) < 0.5))
        treat[:, idx] = rank < n_treat[:, None]
    return treat


def cluster_tstat(y, t, x, starts, n_clusters, rho):
    """OLS of y on [1, T, (x)] per simulated pilot with cluster-robust (CR1) standard errors by school-year;
    rows are sorted by cluster and starts gives each cluster's first row. df = clusters - 2."""
    sims, n = y.shape
    columns = [np.ones((sims, n)), t] + ([x] if rho > 0 else [])
    design = np.stack(columns, axis=2)
    k = design.shape[2]
    xtx_inv = np.linalg.inv(np.einsum("snk,snl->skl", design, design))
    beta = np.einsum("skl,sl->sk", xtx_inv, np.einsum("snk,sn->sk", design, y))
    resid = y - np.einsum("snk,sk->sn", design, beta)
    scores = np.add.reduceat(design * resid[:, :, None], starts, axis=1)
    meat = np.einsum("sgk,sgl->skl", scores, scores)
    scale = n_clusters / (n_clusters - 1) * (n - 1) / (n - k)
    var = scale * np.einsum("skl,slm,smn->skn", xtx_inv, meat, xtx_inv)
    df = n_clusters - 2
    return beta[:, 1] / np.sqrt(var[:, 1, 1]), stats.t.ppf(1 - cfg.PILOT_TESTS["decision_rule"][0], df)


def cluster_oc(list_df, size, tiers_df, rng):
    """Two-look rule (pilot design section 6) on the primary design. Each simulated pilot takes three
    distinct 2022-26 rosters in a given order as drafts 1-3 (all 60 ordered triples, equal weight), draws
    a stratified school-year assignment, and simulates outcome = rho x covariate + sqrt(1 - rho^2) x
    (sqrt(ICC) x school-year effect + sqrt(1 - ICC) x prospect noise) + effect x treated. Common random
    numbers across effect, ICC and rho. Strata dummies are left out; the simulation has no stratum effects,
    so leaving them out costs a little precision and does not bias the test. At rho > 0 the ICC is the
    residual ICC (raw ICC = (1 - rho^2) x ICC). Zero-share rows (D-074): a random share of prospects, drawn
    from a separate generator so the other rows keep their random numbers, has outcome exactly 0 in both
    arms (no room for a gain); the effect applies to the others. Futility options (round-4 judge, D-076):
    an extra look after draft 1 that ends the days if the draft-1 t-statistic is below 0 (estimate not
    positive) or below minus the one-sided critical value; reported as separate columns, the two-look rule
    itself is unchanged."""
    tiers = tiers_df.query("outcome_field == @FIELD").set_index("position_primary")
    rosters = {}
    for year, y_df in list_df.groupby("year"):
        y_df = y_df.sort_values(["school_clean", "position_primary"]).reset_index(drop=True)
        cluster = y_df.groupby("school_clean", sort=False).ngroup().to_numpy()
        m = np.bincount(cluster)
        rosters[year] = {"cluster": cluster, "strata": np.array([stratum_of(v) for v in m]),
                         "groups": y_df["position_primary"].to_numpy()}
    sims = cfg.PILOT_CLUSTER_SIMS_PER_ORDER
    keys = [(icc, rho, e, 0.0) for rho in cfg.PILOT_RHO for icc in cfg.PILOT_ICC for e in cfg.PILOT_CLUSTER_EFFECTS]
    keys += [(0.05, 0.0, e, cfg.PILOT_ZERO_SHARE) for e in cfg.PILOT_CLUSTER_EFFECTS]
    zero_rng = np.random.default_rng([cfg.SEED_MODEL, 25, 6])
    tallies = {k: {"up2": [], "down2": [], "up3": [], "fut0": [], "futc": []} for k in keys}
    treated_per_draft, clusters_per_draft = [], []
    for order in itertools.permutations(sorted(rosters), 3):
        parts = [rosters[y] for y in order]
        offsets = np.cumsum([0] + [p["cluster"].max() + 1 for p in parts])
        cluster = np.concatenate([p["cluster"] + off for p, off in zip(parts, offsets)])
        draft = np.concatenate([np.full(len(p["cluster"]), d) for d, p in enumerate(parts)])
        treat_c = np.concatenate([assign_clusters(p["strata"], sims, rng) for p in parts], axis=1)
        t = treat_c[:, cluster].astype(float)
        u = rng.standard_normal((sims, offsets[-1]))[:, cluster]
        e = rng.standard_normal((sims, len(cluster)))
        x = rng.standard_normal((sims, len(cluster)))
        zero = zero_rng.random((sims, len(cluster))) < cfg.PILOT_ZERO_SHARE
        treated_per_draft.append(t[:, draft == 0].sum(axis=1).mean())
        clusters_per_draft.append(offsets[1])
        for icc, rho, effect, zero_share in keys:
            y = rho * x + np.sqrt(1 - rho**2) * (np.sqrt(icc) * u + np.sqrt(1 - icc) * e) + effect * t
            if zero_share > 0:
                y = np.where(zero, 0.0, y)
            out = {}
            for look in (1, 2, 3):
                rows = draft < look
                starts = np.flatnonzero(np.r_[True, np.diff(cluster[rows]) != 0])
                out[look] = cluster_tstat(y[:, rows], t[:, rows], x[:, rows], starts, offsets[look], rho)
            (t1, c1), (t2, c2), (t3, c3) = out[1], out[2], out[3]
            up2, down2 = t2 > c2, t2 < -c2
            tallies[(icc, rho, effect, zero_share)]["up2"].append(up2)
            tallies[(icc, rho, effect, zero_share)]["down2"].append(down2)
            tallies[(icc, rho, effect, zero_share)]["up3"].append(~up2 & ~down2 & (t3 > c3))
            tallies[(icc, rho, effect, zero_share)]["fut0"].append(t1 < 0)
            tallies[(icc, rho, effect, zero_share)]["futc"].append(t1 < -c1)
    days = float(tiers.loc[size.index, "days_baseline"].sum())
    treated = float(np.mean(treated_per_draft))
    rows = []
    for icc, rho, effect, zero_share in keys:
        up2, down2, up3, fut0, futc = (np.concatenate(tallies[(icc, rho, effect, zero_share)][k])
                                       for k in ("up2", "down2", "up3", "fut0", "futc"))
        expand = up2 | up3
        rows.append({"design": "school-year clusters, all segments", "effect_sd": effect, "icc": icc, "rho": rho,
                     "zero_share": zero_share,
                     "n_pilots": len(up2), "listed_per_draft": int(size.sum()),
                     "school_years_per_draft": float(np.mean(clusters_per_draft)),
                     "treated_prospects_per_draft": treated, "pilot_days": days,
                     "days_per_treated_prospect": days / treated,
                     "days_per_treated_school_year": days / (np.mean(clusters_per_draft) / 2),
                     "p_expand_after_2": up2.mean(), "p_end_after_2": down2.mean(),
                     "p_third_draft": (~up2 & ~down2).mean(), "p_expand_after_3": up3.mean(),
                     "p_expand_total": expand.mean(), "p_end_total": 1 - expand.mean(),
                     "p_expand_total_se": np.sqrt(expand.mean() * (1 - expand.mean()) / len(up2)),
                     "p_end_after_1_fut0": fut0.mean(), "p_expand_total_fut0": (expand & ~fut0).mean(),
                     "p_third_draft_fut0": (~fut0 & ~up2 & ~down2).mean(),
                     # draft-2 split under the signed strict futility look (D-080)
                     "p_expand_after_2_fut0": (~fut0 & up2).mean(),
                     "p_end_after_2_fut0": (~fut0 & down2).mean(),
                     "p_end_after_1_futc": futc.mean(), "p_expand_total_futc": (expand & ~futc).mean(),
                     "p_third_draft_futc": (~futc & ~up2 & ~down2).mean(),
                     # expected pilot drafts (cycles of additional days) per rule (round-5 judge, D-077)
                     "expected_drafts": 2 + (~up2 & ~down2).mean(),
                     "expected_drafts_fut0": 1 + (~fut0).mean() + (~fut0 & ~up2 & ~down2).mean(),
                     "expected_drafts_futc": 1 + (~futc).mean() + (~futc & ~up2 & ~down2).mean()})
    return pd.DataFrame(rows)


def dose_draws(list_df, size, tiers_df, rng):
    """Days per treated prospect per segment across PILOT_DOSE_DRAWS stratified assignments per roster year
    (red team, D-074): the segment's days are fixed, the number of its treated prospects varies."""
    tiers = tiers_df.query("outcome_field == @FIELD").set_index("position_primary")
    doses = {group: [] for group in size.index}
    for _, y_df in list_df.groupby("year"):
        y_df = y_df.sort_values(["school_clean", "position_primary"]).reset_index(drop=True)
        cluster = y_df.groupby("school_clean", sort=False).ngroup().to_numpy()
        strata = np.array([stratum_of(v) for v in np.bincount(cluster)])
        t = assign_clusters(strata, cfg.PILOT_DOSE_DRAWS, rng)[:, cluster]
        for group in size.index:
            treated = t[:, y_df["position_primary"].to_numpy() == group].sum(axis=1)
            doses[group].append(tiers.loc[group, "days_baseline"] / np.maximum(treated, 1))
    return {group: np.concatenate(v) for group, v in doses.items()}


def school_year_days(y_df, treat, tiers, share):
    """Planned scouting days per school-year for each assignment (rows of treat, a draws x school-years
    boolean array) when a share of every segment's days is pure travel (A-15). As in dose_draws, a
    segment's scouting days are split evenly over its treated listed prospects; a school-year's days are the
    sum over its treated listed prospects. y_df must be sorted by school_clean (cluster order). Returns the
    days per school-year and the dose per treated prospect per segment (draws x segments, segment order of
    groups)."""
    cluster = y_df.groupby("school_clean", sort=False).ngroup().to_numpy()
    groups = list(tiers.index)
    seg = pd.Categorical(y_df["position_primary"], categories=groups).codes
    assert (seg >= 0).all(), "listed prospect outside the pilot segments"
    t_p = treat[:, cluster]  # draws x prospects
    onehot = np.eye(len(groups))[seg]  # prospects x segments
    treated = t_p.astype(float) @ onehot
    seg_days = tiers["days_baseline"].to_numpy(dtype=float) * (1 - share)
    dose = seg_days / np.maximum(treated, 1)
    per_prospect = t_p * dose[:, seg]
    per_sy = np.stack([np.bincount(cluster, weights=row, minlength=treat.shape[1]) for row in per_prospect])
    return per_sy, dose


def fall_load(list_df, size, tiers_df, rng):
    """Fall workload of one cross-checker (round-7 judge point 3, D-083; A-15): per roster year 2022-26 and
    pooled, times the share of pure travel days, the number of treated school-years, the planned days per
    treated school-year and the dose per treated prospect, over PILOT_FALL_DRAWS stratified assignments.
    Travel-only days count inside the ALLOC_N_BASE days, so the scouting days and every dose shrink by
    the travel share."""
    tiers = tiers_df.query("outcome_field == @FIELD").set_index("position_primary").loc[size.index]
    draws = cfg.PILOT_FALL_DRAWS
    per_year = {}
    for year, y_df in list_df.groupby("year"):
        y_df = y_df.sort_values(["school_clean", "position_primary"]).reset_index(drop=True)
        cluster = y_df.groupby("school_clean", sort=False).ngroup().to_numpy()
        strata = np.array([stratum_of(v) for v in np.bincount(cluster)])
        treat = assign_clusters(strata, draws, rng)
        per_year[str(year)] = (y_df, treat)
    rows = []
    for share in cfg.PILOT_TRAVEL_ONLY_SHARES:
        pooled = {"n_sy": [], "sy_days": [], "dose": [], "mean_dose": []}
        for year, (y_df, treat) in per_year.items():
            per_sy, dose = school_year_days(y_df, treat, tiers, share)
            n_sy = treat.sum(axis=1)
            sy_days = per_sy[treat]
            treated_prospects = treat[:, y_df.groupby("school_clean", sort=False).ngroup().to_numpy()].sum(axis=1)
            mean_dose = per_sy.sum(axis=1) / treated_prospects
            # every segment has a treated prospect in every draw, so all scouting days are planned
            assert np.allclose(per_sy.sum(axis=1), cfg.ALLOC_N_BASE * (1 - share)), "planned days differ from N"
            for key, value in zip(pooled, (n_sy, sy_days, dose, mean_dose)):
                pooled[key].append(value)
            rows.append(fall_row(year, share, n_sy, sy_days, dose, mean_dose, tiers.index))
        rows.append(fall_row(f"pooled {cfg.PRIORITY_ERA}", share, *(np.concatenate(v) for v in pooled.values()),
                             tiers.index))
    return pd.DataFrame(rows)


def fall_row(year, share, n_sy, sy_days, dose, mean_dose, groups):
    seg_p05 = np.percentile(dose, 5, axis=0)
    scouting = cfg.ALLOC_N_BASE * (1 - share)
    return {"roster_year": year, "travel_only_share": share, "pilot_days": cfg.ALLOC_N_BASE,
            "scouting_days": scouting, "travel_only_days": cfg.ALLOC_N_BASE * share,
            "draws": len(n_sy),
            "treated_school_years_p05": float(np.percentile(n_sy, 5)),
            "treated_school_years_p50": float(np.percentile(n_sy, 50)),
            "treated_school_years_p95": float(np.percentile(n_sy, 95)),
            "days_per_treated_school_year_mean": float(sy_days.mean()),
            "days_per_treated_school_year_p05": float(np.percentile(sy_days, 5)),
            "days_per_treated_school_year_p50": float(np.percentile(sy_days, 50)),
            "days_per_treated_school_year_p95": float(np.percentile(sy_days, 95)),
            "days_per_treated_school_year_max": float(sy_days.max()),
            "share_school_years_under_1_day": float((sy_days < 1).mean()),
            "share_school_years_5_days_plus": float((sy_days >= cfg.PILOT_FALL_HEAVY_DAYS).mean()),
            "days_per_trip_one_trip_per_school_year": float(np.mean(cfg.ALLOC_N_BASE / n_sy)),
            "trip_days_cost_model_low": cfg.TRIP_DAYS[0], "trip_days_cost_model_high": cfg.TRIP_DAYS[1],
            "days_away_per_week": cfg.ALLOC_N_BASE / cfg.PILOT_FALL_WEEKS,
            "dose_mean": float(mean_dose.mean()),
            "dose_lowest_segment_p05": float(seg_p05.min()),
            "dose_lowest_segment": groups[int(seg_p05.argmin())],
            "share_draws_any_segment_below_floor": float((dose < cfg.PILOT_MIN_DAYS_PER_TREATED).any(axis=1).mean()),
            "meets_dose_floor_p05": bool(seg_p05.min() >= cfg.PILOT_MIN_DAYS_PER_TREATED)}


def cluster_icc(sample_df, list_df):
    """Within-school-year ICC of log(actual pick), 2022-26, net of position x year means; undrafted = the
    last recorded pick of that year + 1 (as the pilot outcome). Two estimators: one-way ANOVA (unequal
    cluster sizes, can be negative) and REML from a random-intercept model with position x year fixed
    effects (bounded at 0). Reference for the ICC grid, not the pilot outcome itself (red team, D-074)."""
    import warnings
    import statsmodels.formula.api as smf
    lo, hi = (int(y) for y in cfg.PRIORITY_ERA.split("-"))
    era_df = sample_df.query("@lo <= year <= @hi")
    last = era_df.groupby("year")["pick"].max()
    rows = []
    for population, df in (("all participants", era_df), ("simulated list", list_df)):
        df = df.assign(log_pick=np.log(df["pick"].fillna(df["year"].map(last) + 1).astype(float)),
                       school_year=df["year"].astype(str) + "|" + df["school_clean"],
                       cell=df["position_primary"].astype(str) + "|" + df["year"].astype(str))
        resid = df["log_pick"] - df.groupby("cell")["log_pick"].transform("mean")
        g = df["school_year"]
        sizes = g.value_counts()
        k, n = len(sizes), len(df)
        means = resid.groupby(g).transform("mean")
        msb = ((means - resid.mean()) ** 2).sum() / (k - 1)
        msw = ((resid - means) ** 2).sum() / (n - k)
        n0 = (n - (sizes ** 2).sum() / n) / (k - 1)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = smf.mixedlm("log_pick ~ C(cell)", df, groups=df["school_year"]).fit(reml=True)
        var_between = float(fit.cov_re.iloc[0, 0])
        base = {"population": population, "era": cfg.PRIORITY_ERA, "n_prospects": n, "n_school_years": k,
                "mean_school_year_size": float(n / k)}
        rows.append({**base, "estimator": "anova", "icc": float((msb - msw) / (msb + (n0 - 1) * msw))})
        rows.append({**base, "estimator": "reml_fixed_position_year",
                     "icc": var_between / (var_between + float(fit.scale))})
    return pd.DataFrame(rows)


def cluster_segments(list_df, size, tiers_df, doses):
    """Per segment: listed prospects per draft, baseline days and the dose per treated prospect (half the
    list is treated in expectation), with the 5th to 95th percentile across assignments."""
    tiers = tiers_df.query("outcome_field == @FIELD").set_index("position_primary")
    years = list_df["year"].nunique()
    sy = list_df.groupby(["year", "school_clean"])["position_primary"].transform("nunique")
    shared = list_df.assign(multi=sy > 1).groupby("position_primary")["multi"].mean()
    rows = []
    for group in cfg.POSITION_GROUPS:
        days = int(tiers.loc[group, "days_baseline"])
        listed = int(size[group]) if group in size.index else 0
        n_listed = float((list_df["position_primary"] == group).sum() / years)
        rows.append({"position_primary": group, "tier": tiers.loc[group, "tier"], "in_pilot": group in size.index,
                     "list_size_target": listed, "listed_per_draft": n_listed, "days_baseline": days,
                     "days_per_treated_prospect": days / (n_listed / 2) if n_listed else np.nan,
                     "dose_p05": float(np.percentile(doses[group], 5)) if group in doses else np.nan,
                     "dose_p50": float(np.percentile(doses[group], 50)) if group in doses else np.nan,
                     "dose_p95": float(np.percentile(doses[group], 95)) if group in doses else np.nan,
                     "share_listed_in_multi_segment_school_years": float(shared.get(group, np.nan))})
    return pd.DataFrame(rows)


def main():
    sample_df = fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS)
    tiers_df = pd.read_csv(TABLES_DIR / "priority_tiers.csv")
    pool_df = pool_counts(sample_df)
    list_df, size = club_lists(sample_df, tiers_df, np.random.default_rng([cfg.SEED_MODEL, 25, 4]))
    structure_df = cluster_structure(sample_df, list_df)
    structure_df = pd.concat([structure_df, structure_df.drop(columns="year").mean().to_frame().T
                              .assign(year=f"mean {cfg.PRIORITY_ERA}")], ignore_index=True)
    pool_df = structure_df.merge(pool_df, on="year", how="inner", validate="one_to_one")
    assert len(pool_df) == len(structure_df), "pool and structure years differ"
    cluster_df = cluster_oc(list_df, size, tiers_df, np.random.default_rng([cfg.SEED_MODEL, 25, 5]))
    doses = dose_draws(list_df, size, tiers_df, np.random.default_rng([cfg.SEED_MODEL, 25, 7]))
    segments_df = cluster_segments(list_df, size, tiers_df, doses)
    icc_df = cluster_icc(sample_df, list_df)
    # new seed (D-083), so every other step 25 table keeps its random numbers
    fall_df = fall_load(list_df, size, tiers_df, np.random.default_rng([cfg.SEED_MODEL, 25, 8]))
    no_travel = fall_df.query("travel_only_share == 0")
    assert (no_travel["scouting_days"] + no_travel["travel_only_days"]).eq(cfg.ALLOC_N_BASE).all(), \
        "fall load days differ from N"
    for _, f_df in fall_df.groupby("roster_year"):
        f_df = f_df.sort_values("travel_only_share")
        assert (f_df["dose_mean"].diff().dropna() < 0).all(), "dose not monotone in the travel share"
        assert (f_df["dose_lowest_segment_p05"].diff().dropna() < 0).all(), "lowest dose not monotone"
    pooled_fall = fall_df[fall_df["roster_year"].str.startswith("pooled")]
    travel_cap = pooled_fall.loc[pooled_fall["meets_dose_floor_p05"], "travel_only_share"].max()
    assert travel_cap == cfg.PILOT_TRAVEL_ONLY_CAP, f"K4 travel cap moved to {travel_cap}; update D-083"
    assert segments_df["days_baseline"].sum() == cfg.ALLOC_N_BASE, "pilot days differ from N"
    assert segments_df.query("~in_pilot")["days_baseline"].eq(0).all(), "a segment with days is not in the pilot"
    null = cluster_df.query("effect_sd == 0 and zero_share == 0")
    assert (null["p_expand_after_2"].sub(cfg.PILOT_TESTS["decision_rule"][0]).abs() < 0.03).all(), \
        "cluster-robust test does not hold its size at look 1"
    tier_dl = tiers_df.query("outcome_field == @FIELD and position_primary == @cfg.PILOT_GROUP").iloc[0]
    assert int(pool_df.iloc[:-1]["dl_band_picks"].sum()) == int(tier_dl["client_band_picks"]), "DL picks differ from step 24"
    # PILOT_OC_POOL is fixed in config as 3 x the mean DL client-band picks per draft; fail if the data moved it.
    assert cfg.PILOT_OC_POOL == round(3 * pool_df.iloc[:-1]["dl_band_picks"].mean()), "PILOT_OC_POOL is stale"
    power_df = power_rows(pool_df, tiers_df)
    oc_rng = np.random.default_rng([cfg.SEED_MODEL, 25, 2])
    oc_df = pd.DataFrame([decision_rule_oc(e, cfg.PILOT_OC_POOL, rho, oc_rng)
                          for rho in cfg.PILOT_RHO for e in cfg.PILOT_OC_EFFECTS])
    scope_df = scope_options(pool_df, tiers_df, np.random.default_rng([cfg.SEED_MODEL, 25, 3]))
    base = scope_df.query("option == 'dl_half'").set_index(["rho", "effect_sd"])
    ref = oc_df.set_index(["rho", "effect_sd"])
    assert ((base["p_expand_total"] - ref["p_expand_total"]).abs() < 0.03).all(), "scope baseline differs from OC"
    # The simulation must reproduce the analytic power within Monte Carlo error (4,000 sims: SE about 0.006).
    gap = (power_df["power_simulated"] - cfg.PILOT_POWER).abs().max()
    assert gap < 0.03, f"simulated power differs from the analytic target by {gap:.3f}"

    pool_df.round(6).to_csv(POOL_TABLE, index=False)
    power_df.round(6).to_csv(POWER_TABLE, index=False)
    oc_df.round(6).to_csv(OC_TABLE, index=False)
    scope_df.round(6).to_csv(SCOPE_TABLE, index=False)
    cluster_df.round(6).to_csv(CLUSTER_OC_TABLE, index=False)
    segments_df.round(6).to_csv(CLUSTER_SEGMENT_TABLE, index=False)
    icc_df.round(6).to_csv(CLUSTER_ICC_TABLE, index=False)
    fall_df.round(6).to_csv(FALL_LOAD_TABLE, index=False)
    print(fall_df.round(3).to_string(index=False))
    print(f"K4 travel-only cap (largest share with the lowest segment p05 dose >= "
          f"{cfg.PILOT_MIN_DAYS_PER_TREATED}): {travel_cap}")
    print(icc_df.round(4).to_string(index=False))
    print(cluster_df.round(3).to_string(index=False))
    print(segments_df.round(3).to_string(index=False))
    print(scope_df.query("rho == 0").round(3).to_string(index=False))
    print(f"Wrote {POOL_TABLE.name} ({len(pool_df)} rows), {POWER_TABLE.name} ({len(power_df)} rows), "
          f"{OC_TABLE.name} ({len(oc_df)} rows)")
    print(oc_df.round(3).to_string(index=False))
    print(pool_df.round(2).to_string(index=False))
    show = power_df.query("test == 'decision_rule' and rho == 0.5")
    print(show[["pool_basis", "pool_per_draft", "drafts", "contrast", "n_treated", "n_control", "mde_sd",
                "power_simulated", "days_per_treated_dt", "days_per_treated_edge"]].round(3).to_string(index=False))
    print(f"max |simulated - target power| = {gap:.3f}")


if __name__ == "__main__":
    main()
