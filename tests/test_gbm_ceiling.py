"""GBM ceiling check of step 19 on small inputs with known answers (method spec section 10.3)."""

import importlib.util
from pathlib import Path

import numpy as np

from src.analysis import fog

STEP19 = Path(__file__).resolve().parents[1] / "src" / "analysis" / "19_gbm_ceiling.py"
spec = importlib.util.spec_from_file_location("step19", STEP19)
step19 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step19)
SEED = 20261102


def test_custom_fit_uses_the_same_folds_as_the_default_logit():
    rng = np.random.default_rng(SEED)
    X = rng.normal(size=(300, 4))
    y = rng.random(300) < fog.inv_logit(X[:, 0])
    default, _ = fog.oof_scores(X, y, 1.0, 5, 5, SEED)
    explicit, _ = fog.oof_scores(X, y, 1.0, 5, 5, SEED, fit=lambda X_, y_: fog.fit_logit(X_, y_, 1.0))
    assert np.array_equal(default, explicit)


def test_gbm_is_deterministic_and_finds_a_signal_the_logit_misses():
    # Outcome depends on |x|: no linear signal, a tree model finds it out of fold.
    rng = np.random.default_rng(SEED)
    X = rng.normal(size=(800, 2))
    y = rng.random(800) < fog.inv_logit(3 * (np.abs(X[:, 0]) - 0.8))
    first, _ = fog.oof_scores(X, y, 1.0, 5, 2, SEED, fit=step19.fit_gbm)
    second, _ = fog.oof_scores(X, y, 1.0, 5, 2, SEED, fit=step19.fit_gbm)
    logit_scores, _ = fog.oof_scores(X, y, 1.0, 5, 2, SEED)
    assert np.array_equal(first, second)
    assert fog.auc_rank(y, first) > 0.75 > fog.auc_rank(y, logit_scores) + 0.15
