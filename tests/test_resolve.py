"""Resolve-test helpers of step 18 on small inputs with known answers (method spec section 10.2)."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

from src.utils.config import POSITION_GROUPS, RESOLVE_COHORTS

STEP18 = Path(__file__).resolve().parents[1] / "src" / "analysis" / "18_resolve_test.py"
spec = importlib.util.spec_from_file_location("step18", STEP18)
step18 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step18)

COHORTS = list(RESOLVE_COHORTS)


def exact_cells(slope=0.5):
    """32 cells whose dispersion is exactly intercept + slope x fog + position and cohort effects."""
    rng = np.random.default_rng(0)
    rows = [{"position_primary": g, "cohort": c, "fog": rng.uniform(0.4, 0.9),
             "n_dispersion": int(rng.integers(50, 200)), "g": i, "c": j}
            for i, g in enumerate(POSITION_GROUPS) for j, c in enumerate(COHORTS)]
    cells_df = pd.DataFrame(rows)
    return cells_df.assign(
        dispersion=0.2 + slope * cells_df["fog"] + 0.03 * cells_df["g"] - 0.02 * cells_df["c"]
    ).drop(columns=["g", "c"])


def test_dispersion_is_zero_for_matching_order_and_two_for_reversed():
    pick = np.array([1, 5, 20, 40, 90])
    assert np.isclose(step18.dispersion(pick, [0.9, 0.7, 0.5, 0.3, 0.1]), 0.0)
    assert np.isclose(step18.dispersion(pick, [0.1, 0.3, 0.5, 0.7, 0.9]), 2.0)


def test_vectorized_bootstrap_dispersion_equals_scipy_per_draw():
    rng = np.random.default_rng(1)
    pick, pct = rng.permutation(60) + 1.0, rng.uniform(size=60).round(1)  # rounding creates ties
    draws = step18.bootstrap_dispersion(pick, pct, 5, seed=7)
    rows = np.random.default_rng(7).integers(0, 60, (5, 60))
    expected = [step18.dispersion(pick[r], pct[r]) for r in rows]
    assert np.allclose(draws, expected)


def test_wls_recovers_a_known_fog_slope_with_fixed_effects():
    cells_df = exact_cells(slope=0.5)
    assert np.isclose(step18.wls_fog_coef(cells_df), 0.5)
    fit = step18.hc3_fit(cells_df)
    assert np.isclose(fit["coef_fog"], 0.5) and fit["df_resid"] == 32 - 12


def test_draw_without_a_position_keeps_an_identified_coefficient():
    cells_df = exact_cells(slope=0.5)
    assert np.isclose(step18.wls_fog_coef(cells_df[cells_df["position_primary"] != "QB"]), 0.5)


def test_fog_not_identified_when_each_position_sits_in_one_cohort():
    cells_df = exact_cells().groupby("position_primary").head(1)  # one cell per position, all cohort 1
    assert np.isnan(step18.wls_fog_coef(cells_df))


def test_permutation_keeps_each_position_set_of_fog_values():
    cells_df = exact_cells()
    permuted_df = step18.permuted_fog(cells_df, np.random.default_rng(3))
    for group in POSITION_GROUPS:
        mask = cells_df["position_primary"] == group
        assert sorted(permuted_df.loc[mask, "fog"]) == sorted(cells_df.loc[mask, "fog"])
    assert permuted_df["dispersion"].equals(cells_df["dispersion"])
    assert not permuted_df["fog"].equals(cells_df["fog"])


def test_stratified_bootstrap_recovers_an_exact_slope():
    cells_df = exact_cells(slope=0.5)
    draws = step18.cell_bootstrap(cells_df, 20, seed=5, by_position=True)
    # Exact data: every identified draw recovers the slope.
    assert np.allclose(draws[~np.isnan(draws)], 0.5)


def test_reliability_is_one_without_noise_and_residual_variance_ignores_fixed_effects():
    cells_df = exact_cells()
    pure_effects = 0.03 * pd.factorize(cells_df["position_primary"])[0] - 0.02 * pd.factorize(cells_df["cohort"])[0]
    assert np.isclose(step18.fixed_effect_residual_variance(pure_effects, cells_df), 0.0)
    fog = cells_df["fog"].to_numpy()
    _, error_var, rel = step18.reliability(fog, fog, fog, cells_df)
    assert error_var == 0.0 and rel == 1.0
    # Noise as large as the whole residual variation: reliability 0.
    resid_var = step18.fixed_effect_residual_variance(fog, cells_df)
    half_width = 1.96 * np.sqrt(4 * resid_var)
    assert step18.reliability(fog, fog - half_width, fog + half_width, cells_df)[2] == 0.0
