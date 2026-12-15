"""A-04 hand spot-check sample (D-051, D-053), shared by the Wikipedia fetch script and step 22.

Draws a seeded sample of recoded draft rows stratified by draft_match_tier (cfg.A04_STRATA), adds the highest-scored
undrafted DL rows of 2022-26 (M2, corrected field; the order of the V5 flip search), and marks the rows Tom checks by
hand (cfg.A04_TOM_CHECKS). Rows are identified by substantive keys (KEY), never by row number; candidates are sorted by
KEY before drawing, so the sample does not depend on file order.
"""

import numpy as np
import pandas as pd

from src.utils import config as cfg

KEY = ["year", "first_raw", "last_raw", "school_raw", "position_raw"]  # the override key of step 04
SHEET_COLUMNS = KEY + ["stratum", "tom_checks", "position_fine", "drafted_raw", "team_raw", "round_raw", "pick_raw",
                       "drafted", "team", "round", "pick", "draft_match_tier", "draft_recode_type"]
DL_STRATUM = "dl_top_undrafted"


def draw(candidates_df, n, rng):
    ordered_df = candidates_df.sort_values(KEY).reset_index(drop=True)
    assert len(ordered_df) >= n, f"stratum has {len(ordered_df)} rows, {n} requested"
    return ordered_df.iloc[np.sort(rng.choice(len(ordered_df), n, replace=False))]


def top_undrafted_dl(dataset_df, oof_df):
    """Undrafted DL rows of the priority era with the highest M2 out-of-fold score (ties: lower source_row first)."""
    scores_df = oof_df.query("model == 'M2' and outcome_field == 'drafted' and position_primary == @cfg.FLIP_GROUP "
                             "and era == @cfg.PRIORITY_ERA and not y")
    assert scores_df["source_row"].is_unique
    order = np.lexsort((scores_df["source_row"].to_numpy(), -scores_df["score"].to_numpy()))
    top_rows = scores_df["source_row"].to_numpy()[order[: cfg.A04_DL_TOP_N]]
    top_df = dataset_df[dataset_df["source_row"].isin(top_rows)]
    assert len(top_df) == cfg.A04_DL_TOP_N and (top_df["drafted"] == "N").all()
    return top_df


def draw_sample(dataset_df, oof_df):
    """The spot-check sheet: one row per sampled player-year, with the supplied and the corrected draft fields."""
    rng = np.random.default_rng(cfg.A04_SEED)
    recoded_df = dataset_df[dataset_df["flag_draft_recoded"].astype(str) == "True"]
    strata = []
    for tier, n in cfg.A04_STRATA.items():
        strata.append(draw(recoded_df[recoded_df["draft_match_tier"] == tier], n, rng).assign(stratum=tier))
    strata.append(top_undrafted_dl(dataset_df, oof_df).sort_values(KEY).assign(stratum=DL_STRATUM))
    sample_df = pd.concat(strata, ignore_index=True)
    tom = pd.Series(False, index=sample_df.index)
    for stratum, n in cfg.A04_TOM_CHECKS.items():
        in_stratum = sample_df.index[sample_df["stratum"] == stratum]
        tom[np.sort(rng.choice(in_stratum, n, replace=False))] = True
    sample_df = sample_df.assign(tom_checks=tom, year=sample_df["year"].astype(int))
    assert not sample_df.duplicated(KEY).any(), "a player-year was drawn twice"
    assert sample_df["tom_checks"].sum() == sum(cfg.A04_TOM_CHECKS.values())
    return sample_df[SHEET_COLUMNS]
