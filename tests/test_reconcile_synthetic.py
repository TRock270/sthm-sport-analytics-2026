"""Synthetic tests of the step 04 tier rules (parked D-030 items from the Codex review, closed in Phase 4).

Every case runs the real reconcile() on tiny frames with a known answer: tier competition, ties, one row with two
picks, two rows with one pick, row-order invariance, empty tiers without overrides, and a live run followed by a
snapshot replay on synthetic files.
"""

import json

import pandas as pd
import pytest

from conftest import load_step

step04 = load_step("04_reconcile_draft.py")
NA_TEXT = "NA"


def raw_row(source_row, first, last, school, position="WR", drafted="N", pick=None, team=None, rnd=None,
            year=2010, group="WR"):
    return {"source_row": source_row, "year": year, "first_raw": first, "last_raw": last, "school_raw": school,
            "school_clean": school, "position_raw": position, "position_primary": group, "drafted_raw": drafted,
            "team_raw": team or NA_TEXT, "round_raw": str(rnd) if rnd else NA_TEXT,
            "pick_raw": str(pick) if pick else NA_TEXT}


def pick_row(pick, name, college, position="WR", season=2010, rnd=1, team="Team A"):
    return {"season": season, "round": rnd, "pick": pick, "team_nflverse": "AAA", "pfr_player_name": name,
            "position_nflverse": position, "college": college, "team_label": team}


def frames(raw_rows, pick_rows):
    raw_df = step04.add_raw_keys(pd.DataFrame(raw_rows))
    picks_df = pd.DataFrame(pick_rows)
    first_pick = picks_df.groupby(["season", "round"])["pick"].transform("min")
    picks_df = picks_df.assign(
        pick_name_key=picks_df["pfr_player_name"].map(step04.name_key),
        pick_last_token=picks_df["pfr_player_name"].map(step04.last_token),
        pick_school_key=picks_df["college"].map(step04.school_key),
        round_slot=picks_df["pick"] - first_pick + 1,
    )
    return raw_df, picks_df


@pytest.fixture
def run(monkeypatch):
    def _run(raw_rows, pick_rows, listed_df=None):
        raw_df, picks_df = frames(raw_rows, pick_rows)
        monkeypatch.setattr(step04, "EXPECTED_ROWS", len(raw_df))
        reconciled_df, review_df = step04.reconcile(raw_df, picks_df, listed_df)
        step04.check_reconciled(reconciled_df)
        return reconciled_df.set_index("source_row"), review_df
    return _run


def test_weak_t1_claim_against_an_exact_identity_stops_the_step(run):
    # Row 1 is coded Y with pick 10; pick 10 shares only school, position and the first three letters (T1_school).
    # Row 2 is coded N and is the exact identity of pick 10 (name + school). T1 runs first, so the weak claim would
    # take the pick silently (the review pool excludes assigned picks); the guard stops instead (D-030, D-054).
    with pytest.raises(AssertionError, match="exact identity"):
        run([raw_row(1, "John", "Smith", "State U", drafted="Y", pick=10, team="Team A", rnd=1),
             raw_row(2, "Johnny", "Smithers", "State U")],
            [pick_row(10, "Johnny Smithers", "State U")])
    # Without the exact identity the weak claim is accepted as before.
    reconciled_df, _ = run([raw_row(1, "John", "Smith", "State U", drafted="Y", pick=10, team="Team A", rnd=1)],
                           [pick_row(10, "Johnny Smithers", "State U")])
    assert reconciled_df.loc[1, "draft_match_tier"] == "T1_school"


def test_better_t1_claimant_wins_and_an_unexplained_loser_needs_a_signature(run):
    with pytest.raises(AssertionError, match="need a signed decision"):
        run([raw_row(1, "Mike", "Jones", "State U", drafted="Y", pick=10, team="Team A", rnd=1),
             raw_row(2, "Mark", "Jordan", "State U", drafted="Y", pick=10, team="Team A", rnd=1)],
            [pick_row(10, "Mike Jones", "State U")])


def test_namesake_copy_from_another_year_becomes_undrafted(run):
    # Row 2 (2011) carries team, round and pick of the 2010 Mike Jones (DQ-02); 2011 pick 10 is someone else.
    reconciled_df, _ = run(
        [raw_row(1, "Mike", "Jones", "State U", drafted="Y", pick=10, team="Team A", rnd=1),
         raw_row(2, "Mike", "Jones", "Other U", drafted="Y", pick=10, team="Team A", rnd=1, year=2011)],
        [pick_row(10, "Mike Jones", "State U"), pick_row(10, "Al Other", "Elsewhere", season=2011, team="Team B")],
    )
    assert reconciled_df.loc[1, "draft_match_tier"] == "T1_exact"
    assert reconciled_df.loc[2, "drafted"] == "N" and reconciled_df.loc[2, "draft_match_tier"] == "undrafted_copy"
    assert bool(reconciled_df.loc[2, "flag_name_merge_copy"]) and reconciled_df.loc[2, "draft_recode_type"] == "Y_to_N"


def test_tied_t1_claimants_cannot_both_keep_a_raw_pick():
    # Two rows coded Y with the same raw pick and the same score: no T1 winner; both fall back to their raw pick,
    # which the final one-to-one attachment rejects instead of using one pick twice.
    raw_df, picks_df = frames(
        [raw_row(1, "Mike", "Jones", "State U", drafted="Y", pick=10, team="Team A", rnd=1, position="WR"),
         raw_row(2, "Mike", "Jones", "State U", drafted="Y", pick=10, team="Team A", rnd=1, position="CB",
                 group="DB")],
        [pick_row(10, "Mike Jones", "State U", position="TE")],
    )
    step04.EXPECTED_ROWS, saved = len(raw_df), step04.EXPECTED_ROWS
    try:
        with pytest.raises(pd.errors.MergeError, match="Duplicates in left"):
            step04.reconcile(raw_df, picks_df, None)
    finally:
        step04.EXPECTED_ROWS = saved


def test_one_row_with_two_possible_picks_is_not_matched(run):
    reconciled_df, review_df = run(
        [raw_row(1, "Mike", "Jones", "State U")],
        [pick_row(10, "Mike Jones", "State U"), pick_row(40, "Mike Jones", "State U", rnd=2)],
    )
    assert reconciled_df.loc[1, "drafted"] == "N" and reconciled_df.loc[1, "draft_match_tier"] == "no_match"
    assert set(review_df.loc[review_df["source_row"] == 1, "pick"]) == {10, 40}


def test_two_rows_with_one_possible_pick_are_not_matched(run):
    reconciled_df, review_df = run(
        [raw_row(1, "Mike", "Jones", "State U"), raw_row(2, "Mike", "Jones", "State U", position="SLOT")],
        [pick_row(10, "Mike Jones", "State U")],
    )
    assert (reconciled_df["drafted"] == "N").all()  # same name, school and position group: no unique pair
    assert set(review_df["source_row"]) == {1, 2}


def mixed_case():
    raw_rows = [raw_row(1, "Mike", "Jones", "State U", drafted="Y", pick=10, team="Team A", rnd=1),
                raw_row(2, "Tre", "Smith", "Tech", drafted="N"),
                raw_row(3, "Zach", "Brown", "Coastal", drafted="N"),
                raw_row(4, "Leo", "Grant", "Valley", drafted="N"),
                raw_row(5, "Sam", "Hill", "Plains", drafted="N")]
    pick_rows = [pick_row(10, "Mike Jones", "State U"), pick_row(20, "Tre Smith", "Tech"),
                 pick_row(30, "Zachary Brown", "Coastal", rnd=2), pick_row(45, "Al Other", "Elsewhere", rnd=2)]
    return raw_rows, pick_rows


def test_result_does_not_depend_on_row_order(run):
    raw_rows, pick_rows = mixed_case()
    first_df, _ = run(raw_rows, pick_rows)
    second_df, _ = run(raw_rows[::-1], pick_rows[::-1])
    assert first_df["draft_match_tier"].to_dict() == {1: "T1_exact", 2: "T2", 3: "T3", 4: "no_match", 5: "no_match"}
    pd.testing.assert_frame_equal(first_df.sort_index(), second_df.sort_index()[first_df.columns])


def test_empty_tiers_and_no_override_file_keep_the_output_types(run):
    # Nothing matches in T2 or T3, and there is no override file: every snapshot column keeps the type it has when
    # all tiers match something (the empty-frame concern of Codex finding 16).
    empty_df, review_df = run([raw_row(1, "Mike", "Jones", "State U", drafted="Y", pick=10, team="Team A", rnd=1),
                               raw_row(2, "Nobody", "Here", "Nowhere")],
                              [pick_row(10, "Mike Jones", "State U")])
    assert review_df.empty and set(empty_df["draft_match_tier"]) == {"T1_exact", "no_match"}
    full_df, _ = run(*mixed_case())
    columns = list(step04.SNAPSHOT_TYPES)
    assert empty_df[columns].dtypes.to_dict() == full_df[columns].dtypes.to_dict()


def test_signed_override_assigns_a_pick_and_replay_reproduces_the_live_run(run, monkeypatch, tmp_path):
    raw_rows, pick_rows = mixed_case()
    listed_df = pd.DataFrame([{"year": "2010", "first_raw": "Leo", "last_raw": "Grant", "school_raw": "Valley",
                               "position_raw": "WR", "action": "assign_pick", "season": "2010", "pick": "45",
                               "claude_proposal": "accept", "tom_decision": "accept", "decided_date": "2026-11-04"}])
    live_df, _ = run(raw_rows, pick_rows, listed_df)
    assert live_df.loc[4, "draft_match_tier"] == "T4_signed" and live_df.loc[4, "pick"] == 45
    # Write the snapshot as main() does, on synthetic files, then replay it without the external picks.
    for name, value in {"DRAFT_SNAPSHOT": tmp_path / "snapshot.csv", "DRAFT_SNAPSHOT_META": tmp_path / "meta.json",
                        "RAW_XLSX": tmp_path / "raw.xlsx", "REFERENCE_DIR": tmp_path}.items():
        monkeypatch.setattr(step04, name, value)
    (tmp_path / "raw.xlsx").write_bytes(b"synthetic raw file")
    listed_df.to_csv(tmp_path / "draft_overrides.csv", index=False)
    live_out_df = live_df.reset_index()
    live_out_df[["source_row"] + step04.OVERRIDE_KEY + list(step04.SNAPSHOT_TYPES)].sort_values(
        "source_row").to_csv(step04.DRAFT_SNAPSHOT, index=False, na_rep="")
    meta = {**step04.get_input_fingerprint(), "snapshot_csv_sha256": step04.get_file_sha256(step04.DRAFT_SNAPSHOT)}
    step04.DRAFT_SNAPSHOT_META.write_text(json.dumps(meta), encoding="utf-8")
    raw_df, _ = frames(raw_rows, pick_rows)
    replayed_df = step04.replay_snapshot(raw_df).set_index("source_row")
    columns = list(step04.SNAPSHOT_TYPES)
    pd.testing.assert_frame_equal(replayed_df.loc[live_df.index, columns], live_df[columns], check_dtype=False)
    # A changed reference file makes the snapshot stale.
    listed_df.assign(pick="30").to_csv(tmp_path / "draft_overrides.csv", index=False)
    with pytest.raises(AssertionError, match="stale"):
        step04.replay_snapshot(raw_df)
