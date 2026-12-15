"""Fog functions on synthetic data with known answers (method spec section 13)."""

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.metrics import roc_auc_score
from statsmodels.stats.meta_analysis import combine_effects

from src.analysis import fog

SEED = 7


def test_auc_rank_equals_sklearn_with_ties():
    rng = np.random.default_rng(SEED)
    y = rng.random(300) < 0.4
    score = rng.integers(0, 5, 300).astype(float)  # many ties
    assert np.isclose(fog.auc_rank(y, score), roc_auc_score(y, score))


def test_auc_of_two_normals_matches_theory():
    # Scores N(d, 1) for positives and N(0, 1) for negatives: AUC = Phi(d / sqrt(2)).
    rng = np.random.default_rng(SEED)
    d, n = 1.0, 20000
    y = np.r_[np.ones(n, bool), np.zeros(n, bool)]
    score = np.r_[rng.normal(d, 1, n), rng.normal(0, 1, n)]
    assert abs(fog.auc_rank(y, score) - stats.norm.cdf(d / np.sqrt(2))) < 0.01


def test_fog_scale():
    assert np.allclose(fog.fog_from_auc([1.0, 0.5, 0.75]), [0.0, 1.0, 0.5])
    assert np.isclose(fog.inv_logit(fog.logit(0.7)), 0.7)


def test_out_of_fold_scores_do_not_leak():
    # Pure noise features: in-sample AUC is inflated, out-of-fold AUC stays near a coin flip.
    rng = np.random.default_rng(SEED)
    X, y = rng.normal(size=(400, 15)), rng.random(400) < 0.5
    scores, repeat_aucs = fog.oof_scores(X, y, C=1.0, n_splits=5, n_repeats=5, seed=SEED)
    in_sample = fog.auc_rank(y, fog.fit_logit(X, y, 1.0).predict_proba(X)[:, 1])
    assert abs(fog.auc_rank(y, scores) - 0.5) < 0.08
    assert in_sample > fog.auc_rank(y, scores) + 0.05
    assert repeat_aucs.shape == (5,)


def test_out_of_fold_recovers_signal_and_is_deterministic():
    rng = np.random.default_rng(SEED)
    X = rng.normal(size=(600, 3))
    y = rng.random(600) < fog.inv_logit(1.5 * X[:, 0])
    first, _ = fog.oof_scores(X, y, 1.0, 5, 5, SEED)
    second, _ = fog.oof_scores(X, y, 1.0, 5, 5, SEED)
    assert np.array_equal(first, second)
    assert fog.auc_rank(y, first) > 0.75


def test_stratified_resamples_keep_class_counts():
    y = np.array([True] * 7 + [False] * 13)
    rows = fog.stratified_resamples(y, 50, np.random.default_rng(SEED))
    assert rows.shape == (50, 20)
    assert y[rows[:, :7]].all() and not y[rows[:, 7:]].any()


def test_bootstrap_auc_matches_direct_computation_and_pairs_rows():
    rng = np.random.default_rng(SEED)
    y = rng.random(200) < 0.3
    score_a, score_b = rng.normal(size=200) + y, rng.normal(size=200)
    paired = fog.bootstrap_auc(y, [score_a, score_b], n_boot=40, seed=SEED)
    rows = fog.stratified_resamples(y, 40, np.random.default_rng(SEED))
    direct = [fog.auc_rank(y[r], score_a[r]) for r in rows]
    assert np.allclose(paired[:, 0], direct)
    assert np.allclose(fog.bootstrap_auc(y, score_a, 40, SEED)[:, 0], direct)
    assert paired.shape == (40, 2)


def test_refit_oob_auc_reflects_signal():
    rng = np.random.default_rng(SEED)
    X = rng.normal(size=(300, 2))
    y = rng.random(300) < fog.inv_logit(2 * X[:, 0])
    aucs = fog.refit_oob_auc(X, y, 1.0, n_boot=30, seed=SEED)
    assert np.nanmean(aucs) > 0.75 and np.isnan(aucs).sum() == 0


def _brute_force_reml(y, v):
    grid = np.linspace(0, 2, 200001)
    values = [fog._neg_restricted_loglik(t, y, v) for t in grid[::100]]
    coarse = grid[::100][int(np.argmin(values))]
    fine = np.linspace(max(coarse - 0.002, 0), coarse + 0.002, 4001)
    return fine[int(np.argmin([fog._neg_restricted_loglik(t, y, v) for t in fine]))]


def test_reml_matches_brute_force_and_zero_without_spread():
    y = np.array([0.10, 0.35, -0.20, 0.55, 0.05, 0.40, -0.10, 0.25])
    v = np.array([0.02, 0.03, 0.05, 0.04, 0.02, 0.06, 0.03, 0.05])
    assert abs(fog.reml_tau2(y, v) - _brute_force_reml(y, v)) < 1e-5
    assert fog.reml_tau2(np.full(8, 0.3), v) == 0.0


def test_reml_satisfies_its_estimating_equation():
    # Independent of the likelihood code: at the REML estimate tau2 = sum w^2 ((y - mu)^2 - v) /
    # sum w^2 + 1 / sum w (Viechtbauer 2005, Journal of Educational and Behavioral Statistics 30:261-293).
    y = np.array([0.10, 0.35, -0.20, 0.55, 0.05, 0.40, -0.10, 0.25])
    v = np.array([0.02, 0.03, 0.05, 0.04, 0.02, 0.06, 0.03, 0.05])
    tau2 = fog.reml_tau2(y, v)
    w = 1 / (v + tau2)
    mu = np.sum(w * y) / np.sum(w)
    fixed_point = np.sum(w**2 * ((y - mu) ** 2 - v)) / np.sum(w**2) + 1 / np.sum(w)
    assert tau2 > 0 and np.isclose(tau2, fixed_point, rtol=1e-6)


def test_dl_matches_statsmodels():
    y = np.array([0.10, 0.35, -0.20, 0.55, 0.05, 0.40, -0.10, 0.25])
    v = np.array([0.02, 0.03, 0.05, 0.04, 0.02, 0.06, 0.03, 0.05])
    result = combine_effects(y, v, method_re="dl")
    assert np.isclose(fog.dl_tau2(y, v), result.tau2)


def test_q_profile_bounds_solve_the_defining_equation():
    y = np.array([0.10, 0.35, -0.20, 0.55, 0.05, 0.40, -0.10, 0.25])
    v = np.array([0.02, 0.03, 0.05, 0.04, 0.02, 0.06, 0.03, 0.05])
    lo, hi = fog.q_profile_tau2_ci(y, v)
    q_975, q_025 = stats.chi2.ppf([0.975, 0.025], len(y) - 1)
    assert lo == 0.0 or np.isclose(fog.generalized_q(lo, y, v), q_975)
    assert np.isclose(fog.generalized_q(hi, y, v), q_025)
    assert lo <= fog.reml_tau2(y, v) <= hi
    # No spread at all: both bounds are 0.
    assert fog.q_profile_tau2_ci(np.full(8, 0.3), v) == (0.0, 0.0)


def test_shrinkage_limits():
    y, se = np.array([0.0, 1.0, 2.0]), np.array([0.5, 0.5, 0.5])
    mu, shrunk, post_sd, factor = fog.shrink_normal(y, se, tau2=0.0)
    assert np.allclose(shrunk, mu) and np.allclose(post_sd, 0)  # no spread: everything at mu
    mu, shrunk, _, factor = fog.shrink_normal(y, se, tau2=1e9)
    assert np.allclose(shrunk, y, atol=1e-6) and np.allclose(factor, 1)
    _, shrunk, _, _ = fog.shrink_normal(np.array([0.0, 2.0]), np.array([0.1, 1.0]), tau2=0.25)
    assert abs(shrunk[1] - 2.0) > abs(shrunk[0] - 0.0)  # the noisier estimate moves more


def test_rank_draws_find_a_clear_leader():
    mean, sd = np.array([0.0, 5.0, 5.1, 5.2, 5.3]), np.full(5, 0.01)
    p_top1, rank_lo, rank_hi = fog.rank_draws(mean, sd, 2000, top_k=1, seed=SEED)
    assert p_top1[0] == 1.0 and rank_lo[0] == rank_hi[0] == 1
    p_top3, _, _ = fog.rank_draws(np.zeros(5), np.ones(5), 20000, top_k=3, seed=SEED)
    assert np.allclose(p_top3, 0.6, atol=0.02)  # exchangeable segments: 3 of 5


def test_gamma_poisson_shrinks_toward_the_mean():
    counts, exposure = np.array([10.0, 40.0, 80.0, 25.0]), np.full(4, 5.0)
    mean, lo, hi, (shape, rate) = fog.gamma_poisson_shrink(counts, exposure)
    rates, prior_mean = counts / exposure, (counts / exposure).mean()
    assert np.all(np.abs(mean - prior_mean) <= np.abs(rates - prior_mean) + 1e-12)
    assert np.all((lo < mean) & (mean < hi))
    flat_mean, _, _, prior = fog.gamma_poisson_shrink(np.full(4, 20.0), exposure)
    assert np.allclose(flat_mean, 4.0) and prior == (np.inf, np.inf)


def test_feature_matrix_sets_unavailable_z_to_zero_and_adds_full_dummies():
    sample_df = pd.DataFrame(
        {"z_a": [1.0, np.nan], "dnp_a": [False, True], "position_primary": ["QB", "WR"]}
    )
    X = fog.feature_matrix(sample_df, ["z_a", "dnp_a"], position_groups=["QB", "RB", "WR"])
    assert np.array_equal(X, [[1.0, 0.0, 1.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0, 1.0]])


def test_harrell_and_out_of_fold_bracket_a_coin_flip_without_signal():
    # Noise features (D-039): out-of-fold AUCs fall below 0.5, Harrell's correction removes most but
    # not all of the in-sample optimism, so on average the two bracket the true 0.5.
    # Size close to the small 2022-26 segments (QB, TE: about 100 rows, 14 M2 features); fixed seeds.
    apparent, corrected, out_of_fold = [], [], []
    for r in range(20):
        rng = np.random.default_rng([SEED, r, 100, 14])
        X, y = rng.normal(size=(100, 14)), rng.random(100) < 0.7
        a, c = fog.harrell_corrected_auc(X, y, 1.0, n_boot=100, seed=[r])
        scores, _ = fog.oof_scores(X, y, 1.0, 5, 5, 1)
        apparent.append(a), corrected.append(c), out_of_fold.append(fog.auc_rank(y, scores))
    assert np.mean(out_of_fold) < 0.5 < np.mean(corrected) < np.mean(apparent)


def test_harrell_correction_keeps_a_real_signal():
    rng = np.random.default_rng(SEED)
    X = rng.normal(size=(600, 3))
    y = rng.random(600) < fog.inv_logit(1.5 * X[:, 0])
    _, corrected = fog.harrell_corrected_auc(X, y, 1.0, n_boot=100, seed=SEED)
    scores, _ = fog.oof_scores(X, y, 1.0, 5, 5, SEED)
    assert abs(corrected - fog.auc_rank(y, scores)) < 0.02
