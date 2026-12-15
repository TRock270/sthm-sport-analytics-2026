"""Draft reconciliation: name matching rules and the invariants of the reconciled file."""

import ast

import pandas as pd
import pytest

from conftest import BUILD_DIR, load_step
from src.utils.paths import INTERIM_DIR, RAW_XLSX

step04 = load_step("04_reconcile_draft.py")
RECONCILED = INTERIM_DIR / "04_reconciled.parquet"


def match(raw_first, raw_last, external_name):
    return step04.names_match(raw_first, raw_last, external_name)


def test_names_match_accepts_suffix_nickname_prefix_and_hyphenation():
    assert match("Byron", "Murphy", "Byron Murphy II")
    assert match("Mike", "Green", "Michael Green")
    assert match("Dez", "Lewis", "Dezmin Lewis")
    assert match("Josh", "Allen", "Josh Hines-Allen")
    assert match("Amon-Ra", "St. Brown", "Amon-Ra St. Brown")


def test_names_match_rejects_teammates_and_namesake_first_names():
    assert not match("Jarvis", "Jones", "Abry Jones")
    assert not match(
        "Mookie", "Moore", "Michael Moore"
    )  # player-specific nickname: review list only
    assert not match("Eric", "Johnson", "Mark Tauscher")
    assert not match("John", "Ross", "John Gross")  # word boundary (Codex review)
    assert not match("John", "Jon", "John Gross")


@pytest.fixture(scope="module")
def reconciled_df():
    if not RECONCILED.exists():
        pytest.skip("run python run_all.py first")
    return pd.read_parquet(RECONCILED)


def test_each_pick_used_once_and_undrafted_have_no_pick(reconciled_df):
    drafted_df = reconciled_df.query("drafted == 'Y'")
    assert not drafted_df.duplicated(["year", "pick"]).any()
    assert reconciled_df.query("drafted == 'N'")[["team", "round", "pick"]].isna().all().all()


def test_raw_draft_values_are_kept_and_recodes_flagged(reconciled_df):
    assert set(reconciled_df["drafted_raw"]) == {"Y", "N"}
    assert (
        (reconciled_df.query("drafted_raw == 'N'")[["team_raw", "round_raw", "pick_raw"]] == "NA")
        .all()
        .all()
    )
    changed = reconciled_df["drafted"] != reconciled_df["drafted_raw"]
    assert reconciled_df.loc[changed, "flag_draft_recoded"].all()


def test_known_dq01_cases_are_recoded(reconciled_df):
    fashanu = reconciled_df.query("year == 2024 and last_raw == 'Fashanu'")
    assert fashanu["pick"].tolist() == [11] and fashanu["drafted_raw"].tolist() == ["N"]
    terrell = reconciled_df.query(
        "year == 2026 and last_raw == 'Terrell' and first_raw == 'Avieon'"
    )
    assert terrell["pick"].tolist() == [48]  # DQ-03: raw pick 2


def test_client_band_only_for_slots_20_to_32(reconciled_df):
    band_df = reconciled_df[reconciled_df["in_client_band"]]
    assert band_df["round_slot"].between(20, 32).all()
    assert (band_df["drafted"] == "Y").all()


def test_namesake_copies_separate_from_wrong_pick_numbers(reconciled_df):
    buster_wr = reconciled_df.query(
        "year == 2007 and first_raw == 'Buster' and last_raw == 'Davis' and position_raw == 'WR'"
    )
    assert buster_wr["flag_name_merge_copy"].all() and not buster_wr["flag_raw_pick_wrong"].any()
    terrell = reconciled_df.query(
        "year == 2026 and last_raw == 'Terrell' and first_raw == 'Avieon'"
    )
    assert terrell["flag_raw_pick_wrong"].all() and not terrell["flag_name_merge_copy"].any()
    assert not (reconciled_df["flag_name_merge_copy"] & reconciled_df["flag_raw_pick_wrong"]).any()


def test_snapshot_replay_reproduces_reconciled_file(reconciled_df):
    crosswalked_df = pd.read_parquet(INTERIM_DIR / "03_crosswalked.parquet")
    replayed_df = step04.replay_snapshot(step04.add_raw_keys(crosswalked_df))
    columns = ["source_row"] + list(step04.SNAPSHOT_TYPES)
    expected = reconciled_df[columns].sort_values("source_row").reset_index(drop=True)
    actual = replayed_df[columns].sort_values("source_row").reset_index(drop=True)
    pd.testing.assert_frame_equal(actual, expected, check_dtype=False)


def config_imports(path):
    """Names imported with `from src.utils.config import ...`; any other way of reaching the config module
    (`import src.utils.config`, `from src.utils import config`) fails, since the fingerprint could not see it."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert not any(a.name.startswith("src.utils.config") for a in node.names), path.name
        if isinstance(node, ast.ImportFrom) and node.module == "src.utils":
            assert "config" not in {a.name for a in node.names}, path.name
    return {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module == "src.utils.config"
        for alias in node.names
    }


def test_fingerprint_lists_every_config_value_the_step_imports():
    imported = config_imports(BUILD_DIR / "04_reconcile_draft.py") | config_imports(BUILD_DIR / "cleaning.py")
    assert imported == set(step04.fingerprint_constants())


@pytest.mark.skipif(
    not RAW_XLSX.exists(),
    reason="NFL_Combine_Since_2000.xlsx is not published in this repo; see README",
)
def test_fingerprint_ignores_other_config_but_tracks_imported_values(monkeypatch):
    # D-045: adding an unrelated constant to config.py must not make the snapshot stale.
    assert "config.py" not in {path.name for path in step04.FINGERPRINT_CODE}
    before = step04.get_input_fingerprint()
    changed_groups = {**step04.NFLVERSE_POSITION_GROUPS, "DE": {"DL"}}
    monkeypatch.setattr(step04, "NFLVERSE_POSITION_GROUPS", changed_groups)
    assert step04.get_input_fingerprint()["code_sha256"] != before["code_sha256"]


def synthetic_picks():
    return pd.DataFrame({"season": [2020, 2020, 2021], "pick": [10, 11, 10]})


def synthetic_override(**changes):
    row = {
        "year": "2020",
        "first_raw": "A",
        "last_raw": "B",
        "school_raw": "S",
        "position_raw": "WR",
        "action": "assign_pick",
        "season": "2020",
        "pick": "10",
        "claude_proposal": "accept",
        "tom_decision": "accept",
        "decided_date": "2026-11-03",
    }
    row.update(changes)
    return pd.DataFrame([row])


def test_validate_overrides_accepts_a_clean_row():
    step04.validate_overrides(synthetic_override(), synthetic_picks())


@pytest.mark.parametrize(
    "changes",
    [{"season": "2021"}, {"pick": "99"}, {"action": "move"}, {"tom_decision": "yes"}],
)
def test_validate_overrides_rejects_cross_year_unknown_pick_action_or_decision(changes):
    with pytest.raises(AssertionError):
        step04.validate_overrides(synthetic_override(**changes), synthetic_picks())


def test_check_reconciled_rejects_a_reused_pick(reconciled_df):
    broken_df = reconciled_df.copy()
    drafted_index = broken_df.index[broken_df["drafted"] == "Y"][:2]
    broken_df.loc[drafted_index, ["year", "pick"]] = broken_df.loc[
        drafted_index[0], ["year", "pick"]
    ].values
    with pytest.raises(AssertionError):
        step04.check_reconciled(broken_df)
