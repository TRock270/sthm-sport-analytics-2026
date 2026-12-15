"""A-04 spot-check sample (D-051, D-053) on small inputs with known answers."""

import numpy as np
import pandas as pd
import pytest

from src.analysis import a04_sample
from src.utils import config as cfg


def synthetic_inputs(rng):
    """Recoded rows of every tier, unrecoded rows, and undrafted DL rows of the priority era with M2 scores."""
    rows = []
    for tier, n in [("T2", 30), ("T3", 12), ("T4_signed", 9), ("undrafted_copy", 4), ("T1_exact", 20)]:
        for i in range(n):
            rows.append({"first_raw": f"F{i}", "last_raw": f"{tier}_{i}", "school_raw": "S", "position_raw": "WR",
                         "year": str(2000 + i % 20), "draft_match_tier": tier,
                         "flag_draft_recoded": str(tier != "T1_exact"),
                         "drafted": "N" if tier == "undrafted_copy" else "Y"})
    for i in range(6):
        rows.append({"first_raw": f"D{i}", "last_raw": f"DL_{i}", "school_raw": "S", "position_raw": "DT",
                     "year": "2024", "draft_match_tier": "no_match", "flag_draft_recoded": "False", "drafted": "N"})
    dataset_df = pd.DataFrame(rows).assign(source_row=lambda d: np.arange(len(d)))
    for column in a04_sample.SHEET_COLUMNS:
        if column not in dataset_df:
            dataset_df[column] = ""
    dl_rows = dataset_df[dataset_df["position_raw"] == "DT"]["source_row"].to_numpy()
    oof_df = pd.DataFrame({"source_row": dl_rows, "era": cfg.PRIORITY_ERA, "position_primary": cfg.FLIP_GROUP,
                           "model": "M2", "y": False, "score": [0.9, 0.5, 0.9, 0.95, 0.1, 0.2],
                           "outcome_field": "drafted"})
    return dataset_df, oof_df


@pytest.fixture
def small_design(monkeypatch):
    monkeypatch.setattr(cfg, "A04_STRATA", {"T2": 5, "T3": 3, "T4_signed": 2, "undrafted_copy": 4})
    monkeypatch.setattr(cfg, "A04_TOM_CHECKS", {"T2": 2, "T3": 1, "T4_signed": 1, "undrafted_copy": 1,
                                                "dl_top_undrafted": 1})


def test_sample_has_the_stratum_sizes_and_is_reproducible(small_design):
    dataset_df, oof_df = synthetic_inputs(np.random.default_rng(1))
    sample_df = a04_sample.draw_sample(dataset_df, oof_df)
    counts = sample_df["stratum"].value_counts().to_dict()
    assert counts == {**cfg.A04_STRATA, a04_sample.DL_STRATUM: cfg.A04_DL_TOP_N}
    assert (sample_df["draft_match_tier"] != "T1_exact").all()  # unrecoded rows are never drawn
    assert sample_df["tom_checks"].sum() == sum(cfg.A04_TOM_CHECKS.values())
    assert sample_df.equals(a04_sample.draw_sample(dataset_df, oof_df))
    shuffled_df = dataset_df.sample(frac=1, random_state=7)
    assert sample_df.equals(a04_sample.draw_sample(shuffled_df, oof_df))  # independent of file order


def test_top_undrafted_dl_takes_highest_scores_and_breaks_ties_by_source_row(small_design):
    dataset_df, oof_df = synthetic_inputs(np.random.default_rng(1))
    top_df = a04_sample.top_undrafted_dl(dataset_df, oof_df)
    dl_rows = oof_df["source_row"].to_numpy()
    assert set(top_df["source_row"]) == {dl_rows[3], dl_rows[0], dl_rows[2]}  # 0.95, then the 0.9 tie


def test_a_stratum_smaller_than_requested_fails(small_design, monkeypatch):
    monkeypatch.setattr(cfg, "A04_STRATA", {"T2": 5, "T3": 3, "T4_signed": 2, "undrafted_copy": 5})
    dataset_df, oof_df = synthetic_inputs(np.random.default_rng(1))
    with pytest.raises(AssertionError, match="stratum has 4 rows"):
        a04_sample.draw_sample(dataset_df, oof_df)
