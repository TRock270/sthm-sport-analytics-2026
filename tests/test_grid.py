"""Grid items of step 20 on small inputs with known answers (method spec section 10.4, D-048)."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

from src.analysis import fog

STEP20 = Path(__file__).resolve().parents[1] / "src" / "analysis" / "20_grid.py"
spec = importlib.util.spec_from_file_location("step20", STEP20)
step20 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step20)
SEED = 20261102


def m2_matrix(n, rng, all_dnp_rows=()):
    """Synthetic M2 matrix: 2 body z, 6 test z (NaN where DNP), 6 DNP flags."""
    body = rng.normal(size=(n, 2))
    tests = rng.normal(size=(n, 6)) + body[:, [0]]
    dnp = rng.random((n, 6)) < 0.3
    dnp[list(all_dnp_rows)] = True
    tests[dnp] = np.nan
    return np.hstack([body, tests, dnp.astype(float)])


def test_imputation_keeps_all_dnp_rows_at_zero_and_ignores_the_outcome():
    rng = np.random.default_rng(SEED)
    X = m2_matrix(200, rng, all_dnp_rows=[0, 1, 2])
    y_a, y_b = rng.random(200) < 0.5, rng.random(200) < 0.5
    model_a, model_b = step20.ImputedLogit(SEED).fit(X, y_a), step20.ImputedLogit(SEED).fit(X, y_b)
    for imputer_a, imputer_b in zip(model_a.imputers, model_b.imputers):
        completed_a, completed_b = model_a._complete(imputer_a, X), model_b._complete(imputer_b, X)
        assert np.array_equal(completed_a, completed_b)  # the outcome never enters the imputation
        assert (completed_a[:3, step20.Z_COLUMNS] == 0).all()
        observed = ~np.isnan(X)
        assert np.array_equal(completed_a[observed], X[observed])  # observed values and DNP flags unchanged
    assert len(model_a.imputers) == step20.cfg.MI_IMPUTATIONS


def test_imputed_model_recovers_signal_carried_by_a_partly_missing_test():
    rng = np.random.default_rng(SEED)
    X = m2_matrix(600, rng)
    latent = np.nan_to_num(X[:, 2]) + X[:, 0]
    y = rng.random(600) < fog.inv_logit(2 * latent)
    scores, _ = fog.oof_scores(X, y, 1.0, 5, 1, SEED, fit=lambda X_, y_: step20.ImputedLogit(SEED).fit(X_, y_))
    assert fog.auc_rank(y, scores) > 0.75


def test_edge_by_weight_moves_only_heavy_pre_2018_olb():
    sample_df = pd.DataFrame({
        "position_fine": ["OLB", "OLB", "OLB", "ILB", "EDGE"],
        "position_primary": ["LB", "LB", "LB", "LB", "DL"],
        "year": [2010, 2010, 2018, 2010, 2022],
        "weight_lb": [250.0, 240.0, 260.0, 255.0, 250.0],
    })
    moved_df, moved = step20.edge_by_weight(sample_df)
    assert moved.tolist() == [True, False, False, False, False]
    assert moved_df["position_primary"].tolist() == ["DL", "LB", "LB", "LB", "DL"]


def test_single_repeat_aucs_reduces_folds_and_flags_unfittable_groups():
    rng = np.random.default_rng(SEED)
    X = rng.normal(size=(60, 3))
    labels = np.array(["A"] * 40 + ["B"] * 20)
    y = np.zeros(60, dtype=bool)
    y[:20] = True  # group A: 20 of 40
    y[40:43] = True  # group B: 3 of 20, fewer than 5 folds' worth
    aucs = step20.single_repeat_aucs(X, y, labels, ["A", "B"])
    assert aucs is not None and len(aucs) == 2
    y[41:43] = False  # group B: 1 drafted row, cannot be fitted
    assert step20.single_repeat_aucs(X, y, labels, ["A", "B"]) is None


def test_within_year_shuffles_keep_each_years_label_multiset():
    labels = np.array(["A", "A", "B", "C", "C", "B"])
    years = np.array([1, 1, 1, 2, 2, 2])
    for shuffled in step20.within_year_shuffles(labels, years, 20, SEED):
        for year in (1, 2):
            assert sorted(shuffled[years == year]) == sorted(labels[years == year])


def test_fixed_score_columns_match_the_full_auc_columns():
    rng = np.random.default_rng(SEED)
    y = rng.random(150) < 0.6
    scores = rng.normal(size=150) + y
    fixed = step20.fixed_score_columns(y, scores, [SEED, 1])
    full = fog.auc_columns(y, scores, np.array([0.5, 0.6]), [SEED, 1])
    assert np.isclose(fixed["auc"], full["auc"]) and np.isclose(fixed["auc_logit_se"], full["auc_logit_se"])


def test_top3_status_treats_equal_shrunk_values_as_undefined_not_out():
    groups = ["A", "B", "C", "D", "E"]
    pooled_df = pd.DataFrame({"position_primary": groups, "fog_shrunk": [0.6] * 5})
    assert step20.top3_status(pooled_df, "A", groups) == "undefined"
    pooled_df["fog_shrunk"] = [0.50, 0.70, 0.65, 0.60, 0.40]
    assert step20.top3_status(pooled_df, "A", groups) == "out"  # strictly below the third (0.60)
    pooled_df["fog_shrunk"] = [0.60, 0.70, 0.65, 0.60, 0.40]
    assert step20.top3_status(pooled_df, "A", groups) == "in"  # a tie with the third is not an exit
    assert step20.top3_status(pooled_df, "B", ["B", "C", "D", "E"]) == "in"
