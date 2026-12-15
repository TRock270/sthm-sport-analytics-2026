"""Backtest helpers of step 17 on small inputs with known answers (method spec section 10.1)."""

import importlib.util
from itertools import permutations
from pathlib import Path

import numpy as np
import pandas as pd

from src.utils.config import POSITION_GROUPS

STEP17 = Path(__file__).resolve().parents[1] / "src" / "analysis" / "17_backtest.py"
spec = importlib.util.spec_from_file_location("step17", STEP17)
step17 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step17)


def test_low_share_counts_ranked_low_client_band_picks_per_group():
    test_df = pd.DataFrame({"position_primary": ["QB", "QB", "QB", "RB", "RB"]})
    band = np.array([True, True, False, True, False])
    ranked_low = np.array([True, False, True, True, True])
    share = step17.low_shares(test_df, band, ranked_low)
    assert share["QB"] == 0.5 and share["RB"] == 1.0 and share["WR"] == 0  # no picks -> 0, not NaN


def test_rule_scores_pass_only_above_random_p95_and_volume():
    share = {g: v for g, v in zip(POSITION_GROUPS, [0.9, 0.8, 0.7, 0.1, 0.1, 0.1, 0.1, 0.1])}
    eligible = POSITION_GROUPS
    best = step17.rule_scores(share, {"QB", "RB", "WR"}, {"TE", "OL", "DL"}, eligible)
    assert best["fog_passes"] and best["random_n_sets"] == 56 and np.isclose(best["score_fog"], 0.8)
    beaten = step17.rule_scores(share, {"TE", "OL", "DL"}, {"QB", "RB", "WR"}, eligible)
    assert not beaten["fog_passes"]


def test_placebo_shuffles_band_only_among_drafted_rows_within_year():
    test_df = pd.DataFrame({"year": [2022] * 4 + [2023] * 4})
    band = np.array([True, False, False, False, True, True, False, False])
    drafted = np.array([True, True, False, False, True, True, True, False])
    rng = np.random.default_rng(1)
    for _ in range(20):
        shuffled = step17.placebo_band(test_df, band, drafted, rng)
        assert not shuffled[~drafted].any()  # undrafted rows never become client-band picks
        assert shuffled[:4].sum() == 1 and shuffled[4:].sum() == 2  # counts kept per year


def test_rule_scores_count_fog_tie_with_its_own_random_set_in_any_order():
    # 1/7, 1/7, 4/7: the float mean depends on summation order, so an unordered sum flipped this tie.
    share = {g: v for g, v in zip(POSITION_GROUPS, [1 / 7, 1 / 7, 4 / 7, 0.5, 0.3, 0.3, 0.3, 0.3])}
    eligible = ["QB", "RB", "WR", "TE"]
    scores = [step17.rule_scores(share, list(order), {"TE", "QB", "RB"}, eligible)["fog_percentile_in_random"]
              for order in permutations(["QB", "RB", "WR"])]
    assert set(scores) == {0.5}  # QB+RB+TE and the tied QB+RB+WR itself, 2 of 4 sets
