"""Step 21 (post hoc DT vs EDGE test, D-050, D-052) on small inputs with known answers."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

from src.analysis import fog

STEP21 = Path(__file__).resolve().parents[1] / "src" / "analysis" / "21_dl_split_test.py"
spec = importlib.util.spec_from_file_location("step21", STEP21)
step21 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step21)
cfg, step20 = step21.cfg, step21.step20
SEED = 20261102


def synthetic_dl(n_per_side, rng, edge_signal, interior_signal, era="2022-2026", years=(2022, 2023, 2024)):
    """DL rows with M2 columns; drafted depends on z_forty_yd_dash_fb with a side-specific strength."""
    rows = []
    for fine, signal in [("DT", interior_signal), ("EDGE", edge_signal)]:
        z = rng.normal(size=n_per_side)
        drafted = rng.random(n_per_side) < 1 / (1 + np.exp(-signal * z))
        frame = pd.DataFrame({column: rng.normal(size=n_per_side) for column in step21.FEATURES})
        frame["z_forty_yd_dash_fb"] = z
        for column in [c for c in step21.FEATURES if c.startswith("dnp_")]:
            frame[column] = 0.0
        rows.append(frame.assign(era=era, position_primary="DL", position_fine=fine,
                                 year=rng.choice(years, n_per_side),
                                 drafted=np.where(drafted, "Y", "N"), drafted_raw=np.where(drafted, "Y", "N")))
    return pd.concat(rows, ignore_index=True)


def test_split_sample_labels_sides_and_drops_other_rows():
    sample_df = pd.DataFrame({
        "era": ["2022-2026"] * 5 + ["2017-2021"],
        "position_primary": ["DL", "DL", "DL", "DL", "LB", "DL"],
        "position_fine": ["DT", "EDGE", "DE", "DL_unspecified", "EDGE", "DT"],
    })
    edge_only = step21.split_sample(sample_df, "2022-2026", ["EDGE"])
    assert edge_only["position_fine"].tolist() == ["DT", "EDGE"]
    assert edge_only["subgroup"].tolist() == ["interior", "edge"]
    both = step21.split_sample(sample_df, "2022-2026", cfg.DL_EDGE_LABELS)
    assert both["subgroup"].tolist() == ["interior", "edge", "edge"]  # LB EDGE, generic DL and other eras left out


def test_within_year_permutation_keeps_side_counts_per_year():
    rng = np.random.default_rng(SEED)
    split_df = step21.split_sample(synthetic_dl(40, rng, 1.0, 1.0), "2022-2026", ["EDGE"])
    labels, years = split_df["subgroup"].to_numpy(), split_df["year"].to_numpy()
    for shuffled in step20.within_year_shuffles(labels, years, 5, SEED):
        assert not np.array_equal(shuffled, labels)
        for year in np.unique(years):
            in_year = years == year
            assert sorted(shuffled[in_year]) == sorted(labels[in_year])


def test_five_by_five_statistic_equals_the_reported_auc():
    rng = np.random.default_rng(SEED)
    split_df = step21.split_sample(synthetic_dl(80, rng, 2.0, 0.3), "2022-2026", ["EDGE"])
    X, y = fog.feature_matrix(split_df, step21.FEATURES), fog.outcome(split_df, "drafted")
    aucs = step21.oof_group_aucs(X, y, split_df["subgroup"].to_numpy(), step21.SUBGROUPS, cfg.CV_REPEATS)
    for k, side in enumerate(step21.SUBGROUPS):
        side_df = split_df[split_df["subgroup"] == side].assign(y=lambda d: fog.outcome(d, "drafted"))
        columns, _ = fog.fit_and_score(side_df, step21.FEATURES, [SEED, k])
        assert np.isclose(aucs[k], columns["auc"], atol=1e-12)


def test_side_without_two_minority_rows_is_unidentified():
    rng = np.random.default_rng(SEED)
    split_df = step21.split_sample(synthetic_dl(30, rng, 1.0, 1.0), "2022-2026", ["EDGE"])
    y = np.zeros(len(split_df), dtype=bool)
    y[(split_df["subgroup"] == "edge").to_numpy()] = True
    y[np.flatnonzero((split_df["subgroup"] == "interior").to_numpy())[0]] = True  # one drafted DT row only
    X = fog.feature_matrix(split_df, step21.FEATURES)
    assert step21.oof_group_aucs(X, y, split_df["subgroup"].to_numpy(), step21.SUBGROUPS, 1) is None


def test_gap_test_separates_a_real_gap_from_none(monkeypatch):
    monkeypatch.setattr(cfg, "N_PERM", 59)
    rng = np.random.default_rng(SEED)
    real = step21.split_sample(synthetic_dl(150, rng, 3.0, 0.0), "2022-2026", ["EDGE"])
    none = step21.split_sample(synthetic_dl(150, rng, 1.0, 1.0), "2022-2026", ["EDGE"])
    real_test = step21.gap_test(real, "drafted", [SEED, 1])
    none_test = step21.gap_test(none, "drafted", [SEED, 2])
    assert real_test["five_by_five"]["observed"] > 0.2
    assert real_test["five_by_five"]["p_two_sided"] <= 1 / 60 + 1e-12  # no permutation reaches the real gap
    assert none_test["five_by_five"]["p_two_sided"] > 0.05
    for test in [real_test, none_test]:
        assert set(test) == {"five_by_five", "single_repeat"}
        assert all(t["n_perm_unidentified"] == 0 for t in test.values())
