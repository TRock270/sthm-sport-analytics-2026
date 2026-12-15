"""Step 25 (pilot design, D-066): minimum detectable effect against a known reference, and output checks."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from statsmodels.stats.power import TTestIndPower

from src.utils.paths import PROCESSED_DIR, TABLES_DIR

STEP25 = Path(__file__).resolve().parents[1] / "src" / "analysis" / "25_pilot_power.py"
spec = importlib.util.spec_from_file_location("step25", STEP25)
step25 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step25)
cfg = step25.cfg


@pytest.mark.parametrize("n, alpha, sides", [(44, 0.05, 2), (44, 0.10, 1), (22, 0.05, 2)])
def test_mde_matches_statsmodels(n, alpha, sides):
    reference = TTestIndPower().solve_power(nobs1=n, ratio=1, alpha=alpha, power=0.8,
                                            alternative="two-sided" if sides == 2 else "larger")
    assert step25.mde(n, n, alpha, sides, 0.8, 0.0) == pytest.approx(reference, rel=1e-4)


def test_covariate_shrinks_mde_by_about_the_residual_sd():
    plain, adjusted = step25.mde(60, 60, 0.05, 2, 0.8, 0.0), step25.mde(60, 60, 0.05, 2, 0.8, 0.5)
    assert adjusted / plain == pytest.approx(np.sqrt(1 - 0.25), rel=0.01)


def test_interaction_mde_is_about_twice_the_main_mde_for_equal_cells():
    main = step25.mde(40, 40, 0.05, 2, 0.8, 0.0)
    interaction = step25.mde(None, None, 0.05, 2, 0.8, 0.0, cells=[20, 20, 20, 20])
    assert interaction / main == pytest.approx(2.0, rel=0.02)


def test_simulation_reproduces_target_power():
    rng = np.random.default_rng(7)
    cells = [10, 10, 15, 15]
    effect = step25.mde(25, 25, 0.10, 1, 0.8, 0.5)
    assert step25.simulated_power(effect, cells, 0.10, 1, 0.5, "main", rng) == pytest.approx(0.8, abs=0.03)


def read(name):
    path = TABLES_DIR / f"{name}.csv"
    if not path.exists():
        pytest.skip("run python run_all.py first")
    return pd.read_csv(path)


def test_pool_matches_step24_and_mde_falls_with_drafts():
    pool_df = read("pilot_pool")
    tiers_df = read("priority_tiers").query("outcome_field == 'drafted' and position_primary == 'DL'")
    years = pool_df[~pool_df["year"].astype(str).str.startswith("mean")]
    assert years["dl_band_picks"].sum() == tiers_df["client_band_picks"].iloc[0]
    assert (years["dt_band_picks"] + years["edge_band_picks"] == years["dl_band_picks"]).all()
    power_df = read("pilot_power")
    keys = ["pool_basis", "rho", "test", "contrast"]
    assert power_df.groupby(keys)["mde_sd"].apply(lambda s: s.is_monotonic_decreasing).all()
    assert (power_df["power_simulated"] - cfg.PILOT_POWER).abs().max() < 0.03


def test_decision_rule_null_rate_per_look():
    # at effect 0 the first look rejects upward in about alpha = 0.10 of pilots (Monte Carlo SE about 0.005)
    oc = step25.decision_rule_oc(0.0, 44, 0.0, np.random.default_rng(7))
    assert abs(oc["p_expand_after_2"] - 0.10) < 0.02
    assert oc["p_expand_total"] > oc["p_expand_after_2"]
    assert oc["p_expand_total"] + oc["p_volume_share_total"] == pytest.approx(1.0)


def test_scope_options_table():
    # D-070: same null rate for every scope, and the larger all-segment pool detects 0.15 SD more often
    df = pd.read_csv(TABLES_DIR / "pilot_scope_options.csv")
    assert set(df["option"]) == set(cfg.PILOT_SCOPE_OPTIONS)
    assert len(df) == len(cfg.PILOT_SCOPE_OPTIONS) * len(cfg.PILOT_RHO) * len(cfg.PILOT_OC_EFFECTS)
    null = df.query("effect_sd == 0")
    assert (null["p_expand_after_2"].sub(0.10).abs() < 0.03).all()
    at = df.query("effect_sd == 0.15 and rho == 0").set_index("option")["p_expand_total"]
    assert at["all_half"] > at["dl_half"] > at["dl_quarter"]
    assert (df["treated_per_draft"] + df["control_per_draft"] == df["pool_per_draft"]).all()


def test_assign_clusters_treats_half_of_each_stratum():
    strata = np.array(["1"] * 5 + ["2-3"] * 4 + ["4-6"] * 3 + ["7+"] * 2)
    treat = step25.assign_clusters(strata, 2000, np.random.default_rng(7))
    for label, n in (("1", 5), ("2-3", 4), ("4-6", 3), ("7+", 2)):
        counts = treat[:, strata == label].sum(axis=1)
        assert set(counts) <= {n // 2, n // 2 + n % 2}
    assert treat[:, strata == "2-3"].sum(axis=1).tolist() == [2] * 2000
    assert treat.mean() == pytest.approx(0.5, abs=0.02)


def test_cluster_robust_se_equals_ols_se_with_singleton_clusters():
    # with one row per cluster CR1 equals HC1; for a two-arm design HC1 is close to the pooled-variance SE
    rng = np.random.default_rng(3)
    n = 400
    t = np.tile(np.r_[np.ones(n // 2), np.zeros(n // 2)], (50, 1))
    y = rng.standard_normal((50, n)) + 0.2 * t
    tstat, crit = step25.cluster_tstat(y, t, np.zeros_like(y), np.arange(n), n, 0.0)
    diff = y[:, : n // 2].mean(axis=1) - y[:, n // 2:].mean(axis=1)
    se = np.sqrt(y[:, : n // 2].var(axis=1, ddof=1) / (n // 2) + y[:, n // 2:].var(axis=1, ddof=1) / (n // 2))
    assert tstat == pytest.approx(diff / se, rel=0.01)
    assert crit == pytest.approx(1.2837, abs=0.002)


def test_cluster_oc_table():
    # D-073: the cluster-robust rule holds its size at look 1, power rises with the effect and falls with ICC
    df = read("pilot_cluster_oc")
    n_effects = len(cfg.PILOT_CLUSTER_EFFECTS)
    assert len(df) == len(cfg.PILOT_RHO) * len(cfg.PILOT_ICC) * n_effects + n_effects
    null = df.query("effect_sd == 0")
    assert (null["p_expand_after_2"].sub(0.10).abs() < 0.03).all()
    assert df.groupby(["icc", "rho", "zero_share"])["p_expand_total"].apply(lambda s: s.is_monotonic_increasing).all()
    at = df.query("effect_sd == 0.15 and rho == 0 and zero_share == 0").set_index("icc")["p_expand_total"]
    assert at.is_monotonic_decreasing
    assert (df["pilot_days"] == cfg.ALLOC_N_BASE).all()
    seg = read("pilot_cluster_segments")
    assert seg["days_baseline"].sum() == cfg.ALLOC_N_BASE
    assert (seg["in_pilot"] == (seg["days_baseline"] > 0)).all()


@pytest.mark.skipif(
    not (PROCESSED_DIR / "nfl_combine_analysis_ready.csv").exists(),
    reason="data/processed/nfl_combine_analysis_ready.csv is not published in this repo; see README",
)
def test_cluster_tstat_matches_statsmodels_on_a_three_draft_pilot():
    # red team 2026-11-05 (D-074): the multi-draft path (offsets, prefix subset, reduceat starts) against
    # statsmodels cluster-robust OLS on real 2022-26 list rosters
    import statsmodels.api as sm
    sample = step25.fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS)
    tiers = read("priority_tiers")
    list_df, _ = step25.club_lists(sample, tiers, np.random.default_rng([cfg.SEED_MODEL, 25, 4]))
    parts = []
    for year in (2024, 2022, 2026):
        y_df = list_df.query("year == @year").sort_values(["school_clean", "position_primary"]).reset_index(drop=True)
        cluster = y_df.groupby("school_clean", sort=False).ngroup().to_numpy()
        parts.append({"cluster": cluster, "strata": np.array([step25.stratum_of(v) for v in np.bincount(cluster)])})
    rng = np.random.default_rng(3)
    offsets = np.cumsum([0] + [p["cluster"].max() + 1 for p in parts])
    cluster = np.concatenate([p["cluster"] + off for p, off in zip(parts, offsets)])
    draft = np.concatenate([np.full(len(p["cluster"]), d) for d, p in enumerate(parts)])
    t = np.concatenate([step25.assign_clusters(p["strata"], 1, rng) for p in parts], axis=1)[:, cluster].astype(float)
    u = rng.standard_normal((1, offsets[-1]))[:, cluster]
    x = rng.standard_normal((1, len(cluster)))
    y = 0.5 * x + np.sqrt(0.75) * (np.sqrt(0.1) * u + np.sqrt(0.9) * rng.standard_normal((1, len(cluster)))) + 0.2 * t
    for look in (2, 3):
        rows = draft < look
        starts = np.flatnonzero(np.r_[True, np.diff(cluster[rows]) != 0])
        for rho in (0.0, 0.5):
            tstat, _ = step25.cluster_tstat(y[:, rows], t[:, rows], x[:, rows], starts, offsets[look], rho)
            design = np.column_stack([np.ones(rows.sum()), t[0, rows]] + ([x[0, rows]] if rho > 0 else []))
            fit = sm.OLS(y[0, rows], design).fit(cov_type="cluster", cov_kwds={"groups": cluster[rows]})
            assert tstat[0] == pytest.approx(fit.tvalues[1], rel=1e-4)
            assert offsets[look] == len(np.unique(cluster[rows]))


def test_zero_share_rows_lose_power_but_hold_size():
    df = read("pilot_cluster_oc").query("icc == 0.05 and rho == 0").set_index(["zero_share", "effect_sd"])
    zero, base = df.loc[cfg.PILOT_ZERO_SHARE], df.loc[0.0]
    assert abs(zero.loc[0.0, "p_expand_after_2"] - 0.10) < 0.03
    assert (zero.loc[[0.10, 0.15, 0.25], "p_expand_total"] < base.loc[[0.10, 0.15, 0.25], "p_expand_total"]).all()


def test_dose_percentiles_and_icc_table():
    seg = read("pilot_cluster_segments").query("in_pilot")
    assert (seg["dose_p05"] <= seg["dose_p50"]).all() and (seg["dose_p50"] <= seg["dose_p95"]).all()
    assert ((seg["days_per_treated_prospect"] > seg["dose_p05"]) & (seg["days_per_treated_prospect"] < seg["dose_p95"])).all()
    icc = read("pilot_cluster_icc")
    assert set(icc["estimator"]) == {"anova", "reml_fixed_position_year"}
    assert (icc.query("estimator == 'reml_fixed_position_year'")["icc"] >= 0).all()
    assert (icc["icc"].abs() < max(cfg.PILOT_ICC)).all()
    pool = read("pilot_pool").iloc[:-1]
    assert (pool["listed_missing_battery"] <= pool["listed_prospects"]).all()


def test_futility_columns_are_consistent():
    oc = pd.read_csv(TABLES_DIR / "pilot_cluster_oc.csv")
    for tag in ("fut0", "futc"):
        assert (oc[f"p_expand_total_{tag}"] <= oc["p_expand_total"] + 1e-12).all()
        assert (oc[f"p_third_draft_{tag}"] <= oc["p_third_draft"] + 1e-12).all()
    assert (oc["p_end_after_1_futc"] <= oc["p_end_after_1_fut0"] + 1e-12).all()
    null = oc.query("effect_sd == 0 and zero_share == 0")
    assert null["p_end_after_1_fut0"].between(0.4, 0.6).all()
    assert null["p_end_after_1_futc"].between(0.05, 0.15).all()


def test_expected_drafts_follow_the_look_shares():
    oc = pd.read_csv(TABLES_DIR / "pilot_cluster_oc.csv")
    assert np.allclose(oc["expected_drafts"], 2 + oc["p_third_draft"], atol=1e-6)
    assert np.allclose(oc["expected_drafts_fut0"], 1 + (1 - oc["p_end_after_1_fut0"]) + oc["p_third_draft_fut0"], atol=1e-6)
    assert (oc["expected_drafts_fut0"] <= oc["expected_drafts"] + 1e-9).all()


def test_strict_futility_outcomes_sum_to_one():
    """Under the signed strict futility look (D-080) every pilot ends after draft 1, expands or
    ends after draft 2, or runs a third draft."""
    oc = pd.read_csv(TABLES_DIR / "pilot_cluster_oc.csv")
    total = (oc["p_end_after_1_fut0"] + oc["p_expand_after_2_fut0"] + oc["p_end_after_2_fut0"]
             + oc["p_third_draft_fut0"])
    assert np.allclose(total, 1.0, atol=1e-9)
    assert (oc["p_expand_after_2_fut0"] <= oc["p_expand_after_2"] + 1e-12).all()
