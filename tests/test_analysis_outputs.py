"""Phase 3 tables agree with the method spec and with themselves (run python run_all.py first)."""

import numpy as np
import pandas as pd
import pytest

from src.utils.config import GBM_RHO_MIN, K_TOP, POSITION_GROUPS, RESOLVE_PASS_SHARE
from src.utils.paths import RESOLVE_SNAPSHOT, TABLES_DIR

# Method spec v2, section 3 (computed on data/processed v1 before any fog value):
# (era, group): (n, drafted, undrafted, client-band picks)
SPEC_SEGMENTS = {
    ("2017-2021", "DB"): (352, 232, 120, 78), ("2017-2021", "DL"): (286, 209, 77, 73),
    ("2017-2021", "LB"): (194, 119, 75, 38), ("2017-2021", "OL"): (273, 177, 96, 61),
    ("2017-2021", "QB"): (86, 52, 34, 19), ("2017-2021", "RB"): (165, 93, 72, 33),
    ("2017-2021", "TE"): (107, 65, 42, 21), ("2017-2021", "WR"): (266, 148, 118, 62),
    ("2022-2026", "DB"): (297, 223, 74, 81), ("2022-2026", "DL"): (308, 232, 76, 74),
    ("2022-2026", "LB"): (135, 91, 44, 29), ("2022-2026", "OL"): (285, 217, 68, 81),
    ("2022-2026", "QB"): (75, 53, 22, 14), ("2022-2026", "RB"): (144, 94, 50, 37),
    ("2022-2026", "TE"): (105, 76, 29, 29), ("2022-2026", "WR"): (223, 151, 72, 55),
}


def read(name):
    path = TABLES_DIR / f"{name}.csv"
    if not path.exists():
        pytest.skip("run python run_all.py first")
    return pd.read_csv(path)


def test_segment_counts_match_method_spec_table():
    fog_df = read("fog_by_segment").query("model == 'M2' and outcome_field == 'drafted'")
    stakes_df = read("stakes_by_segment").query("outcome_field == 'drafted'")
    merged_df = fog_df.merge(stakes_df, on=["era", "position_primary"], validate="one_to_one")
    for (era, group), expected in SPEC_SEGMENTS.items():
        r = merged_df[(merged_df["era"] == era) & (merged_df["position_primary"] == group)].iloc[0]
        assert (r["n"], r["n_drafted"], r["n_undrafted"], r["client_band_picks"]) == expected, (era, group)


def test_s_min_is_half_an_even_share_of_training_picks():
    stakes_df = read("stakes_by_segment").query("outcome_field == 'drafted'")
    assert np.allclose(stakes_df["s_min"], 0.5 * (385 / 5) / 8)  # 4.8125, spec section 7


def test_intervals_contain_estimates_and_fog_scale_holds():
    fog_df = read("fog_by_segment")
    assert ((fog_df["auc_lo"] <= fog_df["auc"]) & (fog_df["auc"] <= fog_df["auc_hi"])).all()
    assert np.allclose(fog_df["fog"], 2 * (1 - fog_df["auc"]), atol=1e-6)
    assert np.allclose(fog_df["fog_shrunk"], 2 * (1 - fog_df["auc_shrunk"]), atol=1e-6)
    assert ((fog_df["fog_shrunk_lo"] <= fog_df["fog_shrunk"]) & (fog_df["fog_shrunk"] <= fog_df["fog_shrunk_hi"])).all()
    # Shrinkage never moves a segment away from its era mean on the logit scale.
    assert fog_df["shrink_factor"].between(0, 1).all()


def test_p_top3_sums_to_k_within_each_pool():
    fog_df = read("fog_by_segment").dropna(subset=["p_top3"])
    sums = fog_df.groupby(["era", "model", "outcome_field"])["p_top3"].sum()
    assert np.allclose(sums, K_TOP, atol=1e-6)


def test_priority_ranking_applies_the_signed_rule():
    ranking_df = read("priority_ranking")
    for field, field_df in ranking_df.groupby("outcome_field"):
        assert set(field_df["position_primary"]) == set(POSITION_GROUPS)
        eligible_df = field_df[field_df["top3_eligible"]]
        assert (eligible_df["eligible"] & ~eligible_df["flag_small_segment"]).all()
        assert (eligible_df["share_z_fallback"] <= 0.5).all()
        assert (eligible_df["stakes_shrunk"] >= eligible_df["s_min"]).all()
        # Rank 1 = highest shrunk fog among the top-3-eligible segments.
        ordered = eligible_df.sort_values("rank_priority")["fog_shrunk"].to_numpy()
        assert (np.diff(ordered) <= 1e-12).all()
        assert field_df.loc[~field_df["top3_eligible"], "rank_priority"].isna().all()
        assert (field_df.loc[~field_df["top3_eligible"], "demotion_reason"].str.len() > 0).all()


def test_every_check_has_a_reading():
    checks_df = read("fog_checks")
    assert {f"C{i}" for i in range(1, 16)} == set(checks_df["check_id"])
    assert checks_df["reading"].notna().all()


def test_c13_snapshot_matches_coverage_rows():
    # The aggregate snapshot used in replay mode reproduces the C13 coverage values.
    from src.utils.paths import CLIENT_BAND_SNAPSHOT

    if not CLIENT_BAND_SNAPSHOT.exists():
        pytest.skip("run python run_all.py first")
    snapshot_df = pd.read_csv(CLIENT_BAND_SNAPSHOT)
    assert int(snapshot_df["external_client_band_picks"].sum()) == 2444
    stakes_df = read("stakes_by_segment").query("outcome_field == 'drafted'")
    coverage_df = read("fog_checks").query("check_id == 'C13'")
    merged_df = stakes_df.merge(snapshot_df.rename(columns={"position_group": "position_primary"}),
                                on=["era", "position_primary"], validate="one_to_one").merge(
        coverage_df[["era", "position_primary", "value"]], on=["era", "position_primary"], validate="one_to_one")
    assert np.allclose(merged_df["value"], merged_df["client_band_picks"] / merged_df["external_client_band_picks"],
                       atol=1e-6)


def test_takers_split_partitions_the_sample():
    split_df = read("takers_split").query("model == 'M2' and period in ['2000-2016', '2017-2021', '2022-2026']")
    for field, field_df in split_df.groupby("outcome_field"):
        parts = field_df[field_df["subgroup"].isin(["with_battery", "without_battery"])].groupby("period")["n"].sum()
        whole = field_df[field_df["subgroup"] == "all"].set_index("period")["n"]
        assert parts.equals(whole.loc[parts.index]), field
        # D-057: rows without the battery minus rows with no recorded result.
        by = field_df.set_index(["period", "subgroup"])["n"]
        share_era = read("takers_share").query("level == 'era'").set_index("key")["n_no_result"]
        for period in share_era.index:
            assert by[(period, "without_battery")] - by[(period, "without_battery_some_result")] == share_era[period]
    share_df = read("takers_share")
    assert share_df.query("level == 'era'")["n"].sum() == 8655
    assert (share_df["share_lo"] <= share_df["share_without_battery"]).all()
    assert (share_df["share_without_battery"] <= share_df["share_hi"]).all()


def test_calibration_keeps_the_primary_auc():
    calibration_df = read("oof_calibration")
    primary_df = read("fog_by_segment").query("outcome_field == 'drafted'")
    merged_df = calibration_df.merge(primary_df, on=["era", "position_primary", "model"], suffixes=("", "_p"),
                                     validate="one_to_one")
    assert np.allclose(merged_df["auc"], merged_df["auc_p"], atol=1e-6)
    assert np.allclose(calibration_df["optimism"], calibration_df["auc_apparent"] - calibration_df["auc_harrell"],
                       atol=1e-5)


def test_resolve_cells_match_the_spec_and_the_snapshot():
    cells_df = read("resolve_cells")
    primary_df = cells_df.query("variant == 'primary'")
    # Method spec 10.2: 32 cells, 52-211 drafted players each; every drafted row 2000-2019 enters once.
    assert len(primary_df) == 32 and primary_df["n_dispersion"].between(52, 211).all()
    assert primary_df["n_dispersion"].sum() == 4257 and (primary_df["n_dispersion"] == primary_df["n_drafted"]).all()
    assert (cells_df.query("variant == 'played_only'")["n_no_game"] == 0).all()
    snapshot_df = pd.read_csv(RESOLVE_SNAPSHOT)
    merged_df = cells_df.merge(snapshot_df, on=["variant", "position_primary", "cohort"], suffixes=("", "_snap"),
                               how="outer", validate="one_to_one", indicator=True)
    assert (merged_df["_merge"] == "both").all() and np.allclose(merged_df["dispersion"], merged_df["dispersion_snap"],
                                                           atol=1e-6)


def test_resolve_pass_rule_is_decided_by_the_primary_row_only():
    test_df = read("resolve_test")
    assert test_df["decides_pass"].sum() == 1 and test_df.loc[test_df["decides_pass"], "variant"].item() == "primary"
    assert (test_df["meets_pass_rule"] == (test_df["boot_share_positive"] >= RESOLVE_PASS_SHARE)).all()
    assert (test_df["coef_boot_lo"] <= test_df["coef_boot_hi"]).all()


def test_gbm_ceiling_verdict_follows_the_rule():
    summary_df = read("gbm_ceiling_summary")
    segments_df = read("gbm_ceiling_segments")
    assert len(segments_df) == 16 and set(segments_df["era"]) == {"2022-2026"}
    for _, row in summary_df.iterrows():
        field_df = segments_df[segments_df["outcome_field"] == row["outcome_field"]]
        assert np.isclose(row["spearman_fog_m2_gbm"], field_df["fog_m2"].corr(field_df["fog_gbm"], method="spearman"),
                          atol=1e-5)
        assert row["n_gbm_exceeds_m2_hi"] == (field_df["auc_gbm"] > field_df["auc_hi_m2"]).sum()
        assert row["model_stable"] == (row["spearman_fog_m2_gbm"] >= GBM_RHO_MIN and row["n_gbm_exceeds_m2_hi"] == 0)
    assert summary_df["decides_rule"].sum() == 1


def test_grid_tables_agree_with_phase3_and_their_readings():
    segments_df = read("grid_segments")
    checks_df = read("grid_checks")
    fog_df = read("fog_by_segment").query("model == 'M2'")
    # Primary rows of the pooled items reproduce step 10 (same rows, folds and seeds).
    primary_df = segments_df[(segments_df["variant"] == "primary") & (segments_df["segment"] != "ALL")
                             & (segments_df["years"] == segments_df["era"])]
    merged_df = primary_df.merge(fog_df, left_on=["era", "segment", "outcome_field"],
                                 right_on=["era", "position_primary", "outcome_field"], how="left",
                                 validate="many_to_one", indicator=True, suffixes=("", "_step10"))
    assert (merged_df["_merge"] == "both").all()
    assert np.allclose(merged_df["fog_shrunk"], merged_df["fog_shrunk_step10"], atol=1e-5)
    # Every pooled variant x window x field has exactly K_TOP groups in the top 3.
    pooled_df = segments_df[segments_df["grid_item"].isin(["edge_by_weight", "labels", "multiple_imputation"])
                            & (segments_df["segment"] != "ALL")]
    assert (pooled_df.groupby(["grid_item", "variant", "years", "outcome_field"])["in_top3"].sum() == K_TOP).all()
    # The C10 readings follow the value and the null threshold.
    spread_df = checks_df[checks_df["metric"] == "sd_segment_auc_single_repeat"]
    assert len(spread_df) == 4
    for _, row in spread_df.iterrows():
        assert row["reading"].startswith("holds") == (row["value"] > row["value_hi"])
    named_df = checks_df[checks_df["metric"] == "n_groups_named_different"]
    for _, row in named_df.iterrows():
        groups_df = checks_df[(checks_df["metric"] == "auc_minus_mean_of_others")
                              & (checks_df["variant"] == row["variant"])
                              & (checks_df["outcome_field"] == row["outcome_field"])]
        assert row["value"] == groups_df["reading"].str.startswith("different").sum()


def test_dl_split_test_links_to_the_grid_and_reads_its_p_value():
    split_df = read("dl_split_test")
    grid_df = read("grid_segments").query("grid_item == 'scheme' and variant == 'fine'")
    assert len(split_df) == 8  # 2022-26 EDGE only plus three eras with DE + EDGE, both draft fields
    assert not split_df.duplicated(["era", "edge_labels", "outcome_field"]).any()
    # The EDGE-only 2022-26 rows are the V5 fine-scheme rows (same rows, folds and seeds).
    for _, row in split_df[split_df["edge_labels"] == "EDGE"].iterrows():
        field_df = grid_df[grid_df["outcome_field"] == row["outcome_field"]].set_index("segment")
        assert np.isclose(field_df.loc["EDGE", "auc"], row["auc_edge"], atol=1e-6)
        assert np.isclose(field_df.loc["DT", "auc"], row["auc_interior"], atol=1e-6)
    assert np.allclose(split_df["auc_gap"], split_df["auc_edge"] - split_df["auc_interior"], atol=1e-6)
    assert split_df["auc_gap"].between(split_df["auc_gap_lo"], split_df["auc_gap_hi"]).all()
    for column in ["p_two_sided", "p_two_sided_single_repeat"]:
        assert split_df[column].between(0, 1, inclusive="right").all()
    for _, row in split_df.iterrows():
        assert row["reading"].startswith("post hoc")
        assert ("unadjusted p < 0.05" in row["reading"]) == (row["p_two_sided"] < 0.05)
        assert row["p_holm_8_rows"] >= row["p_two_sided"]


def test_scorecard_follows_its_spec_and_source_tables():
    from src.utils.paths import DOCS_DIR

    scorecard_df = read("robustness_scorecard")
    spec_df = pd.read_csv(DOCS_DIR / "findings" / "scorecard_spec.csv", dtype=str, keep_default_na=False)
    assert scorecard_df["check_id"].tolist() == spec_df["check_id"].tolist()
    assert (scorecard_df["verdict"].str.len() > 0).all() and (scorecard_df["decision_link"].str.len() > 0).all()
    assert scorecard_df["n"].notna().all() and (scorecard_df["n_meaning"].str.len() > 0).all()  # rule 7
    era = scorecard_df.set_index("check_id").loc["ERA"]
    change_df = read("fog_era_change").query("scope == 'pooled' and model == 'M2' and outcome_field == 'drafted' "
                                             "and era_from == '2000-2016' and era_to == '2022-2026'")
    # Headline values show the wider of the two intervals (spec section 6, D-033).
    assert np.isclose(era["estimate_lo"], change_df["auc_diff_lo"].min())
    assert np.isclose(era["estimate_hi"], change_df["auc_diff_hi"].max())
    doyle_df = read("doyle_check")
    complete_df = doyle_df.query("sample == 'complete_case' and outcome_field == 'drafted'")
    estimated_df = complete_df[complete_df["estimated"]]
    doy = scorecard_df.set_index("check_id").loc["DOY"]
    assert (doy["estimate"], doy["n"]) == ((estimated_df["auc"] < 0.75).sum(), len(estimated_df))
    # The four groups partition the complete-case rows and all rows of the analysis sample.
    for sample, total in [("complete_case", None), ("all_rows", 8655)]:
        n = doyle_df.query("sample == @sample and outcome_field == 'drafted'")["n"].sum()
        assert total is None or n == total


def test_a04_spot_check_strata_and_pooled_row():
    from src.utils.config import A04_DL_TOP_N, A04_STRATA

    a04_df = read("a04_spot_check").set_index("stratum")
    assert a04_df.loc[list(A04_STRATA), "n_checked"].to_dict() == A04_STRATA
    assert a04_df.loc["dl_top_undrafted", "n_checked"] == A04_DL_TOP_N
    pooled = a04_df.loc["all_recoded_unweighted"]
    recoded_df = a04_df.loc[list(A04_STRATA)]
    for column in ["n_population", "n_checked", "n_errors", "n_school_flag", "n_tom_checked", "n_tom_disagree"]:
        assert pooled[column] == recoded_df[column].sum()
    assert (a04_df["error_share_lo"] <= a04_df["error_share"]).all()
    assert (a04_df["error_share"] <= a04_df["error_share_hi"]).all()


def test_takers_interaction_matches_the_subgroup_changes():
    interaction_df = read("takers_split_interaction")
    change_df = read("takers_split_change").query("model == 'M2'").set_index(["period_from", "outcome_field", "subgroup"])
    for r in interaction_df.itertuples():
        without = change_df.loc[(r.period_from, r.outcome_field, "without_battery"), "auc_diff"]
        with_ = change_df.loc[(r.period_from, r.outcome_field, "with_battery"), "auc_diff"]
        assert np.isclose(r.interaction, without - with_, atol=2e-6)
        assert r.interaction_lo <= r.interaction <= r.interaction_hi
    assert read("a04_spot_check").set_index("stratum").loc["all_recoded_weighted_bound", "error_share_hi"] > 0.2


def test_fall_load_keeps_100_days_and_dose_falls_with_travel():
    """pilot_fall_load.csv (D-083, A-15): travel days count inside the 100, every dose shrinks with them,
    and the K4 travel cap is the largest grid share whose lowest segment p05 dose meets the floor."""
    from src.utils.config import ALLOC_N_BASE, PILOT_MIN_DAYS_PER_TREATED, PILOT_TRAVEL_ONLY_CAP

    fall_df = read("pilot_fall_load")
    assert np.allclose(fall_df["scouting_days"] + fall_df["travel_only_days"], ALLOC_N_BASE)
    for _, year_df in fall_df.groupby("roster_year"):
        year_df = year_df.sort_values("travel_only_share")
        assert (year_df["dose_mean"].diff().dropna() < 0).all()
        assert (year_df["dose_lowest_segment_p05"].diff().dropna() < 0).all()
    assert (fall_df["meets_dose_floor_p05"] == (fall_df["dose_lowest_segment_p05"] >= PILOT_MIN_DAYS_PER_TREATED)).all()
    pooled = fall_df[fall_df["roster_year"].str.startswith("pooled")]
    assert pooled.loc[pooled["meets_dose_floor_p05"], "travel_only_share"].max() == PILOT_TRAVEL_ONLY_CAP


def test_fall_calendar_route_stays_inside_100_days_and_matches_schedules():
    """pilot_fall_calendar*.csv (step 26, X-06): no route uses more than 100 days, the day types add up,
    every roster year meets the CFBD match target, and the example calendar is a single 100-day fall."""
    from src.utils.config import ALLOC_N_BASE, CFBD_MATCH_TARGET

    cal_df = read("pilot_fall_calendar").set_index(["roster_year", "metric"])
    years = [y for y in cal_df.index.get_level_values(0).unique() if not y.startswith("pooled")]
    assert len(years) == 5
    for year in years:
        row = cal_df.loc[year]
        assert row.loc["days_used", "p95"] <= ALLOC_N_BASE
        parts = sum(row.loc[f"days_{k}", "mean"] for k in ("campus", "game", "film", "travel_only"))
        assert np.isclose(parts, row.loc["days_used", "mean"], atol=1e-6)
        assert row.loc["listed_school_years_matched_share", "mean"] >= CFBD_MATCH_TARGET
        assert 0 <= row.loc["share_planned_days_delivered_on_site", "p05"] <= 1
    example_df = read("pilot_fall_calendar_example")
    assert len(example_df) <= ALLOC_N_BASE and example_df["date"].is_unique
    assert set(example_df["day_type"]) <= {"campus", "game", "film", "travel_only"}
    travel = example_df["day_type"].eq("travel_only")
    assert example_df.loc[travel, "school_clean"].isna().all() and example_df.loc[~travel, "school_clean"].notna().all()


def test_proday_check_counts_and_intervals():
    proday_df = read("proday_check")
    assert (proday_df["n_yes"] <= proday_df["n_checked"]).all()
    assert (proday_df["n_checked"] <= proday_df["n_sample"]).all()
    assert (proday_df["n_sample"] <= proday_df["n_population"]).all()
    checked_df = proday_df[proday_df["n_checked"] > 0]
    assert ((checked_df["share_lo"] <= checked_df["share"]) & (checked_df["share"] <= checked_df["share_hi"])).all()
    assert proday_df.loc[proday_df["n_checked"] == 0, "share"].isna().all()
    assert proday_df["status"].nunique() == 1
