"""Step 04: reconcile the draft fields with nflverse draft_picks (DQ-01 to DQ-05, decision D-003).

Inputs: data/interim/03_crosswalked.parquet, data/external/raw_downloads/draft_picks.csv,
data/reference/{school,franchise}_crosswalk.csv, nicknames.csv, draft_overrides.csv.
Outputs: data/interim/04_reconciled.parquet (all 8,968 rows) and
data/interim/04_review_candidates.csv (pairs that need Tom's signature).

Matching tiers (each nflverse pick is used at most once, every tier is one-to-one):
- T1  rows coded Drafted = Y, joined on year + overall pick. Accepted if the names agree and the
      schools agree (T1_exact), or the names agree and the positions are compatible (T1_name; the
      school label differs), or the schools agree and the positions are compatible (T1_school; a
      name variant). If two rows claim one pick, the better match keeps it and
      the other is a namesake copy (DQ-02).
- T2  remaining rows on year + name key + school key, unique on both sides.
- T3  remaining rows on year + last name + school key with equivalent first names (nickname table
      or a prefix of 3+ letters) and compatible positions, unique on both sides.
- T4  everything weaker (same last name and school, or same full name at another school) is NOT
      applied automatically. It is written to the review list; only pairs that Tom signed in
      data/reference/draft_overrides.csv are applied (decision log, 2026-11-02).
Rows coded Y whose pick belongs to another row in the file default to undrafted (namesake copy).
Raw values stay in drafted_raw / team_raw / round_raw / pick_raw.
"""
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402

from src.build.raw_checks import get_file_sha256  # noqa: E402
from src.build.cleaning import (  # noqa: E402
    first_names_equivalent,
    load_nicknames,
    name_key,
    school_key,
    strip_suffix,
)
from src.utils.config import (  # noqa: E402
    CLIENT_BAND_SLOTS,
    EXPECTED_DRAFT_PICKS,
    EXPECTED_ROWS,
    FIRST_YEAR,
    LAST_YEAR,
    NFLVERSE_POSITION_GROUPS,
)
from src.utils.paths import (  # noqa: E402
    DRAFT_PICKS_CSV,
    DRAFT_REPLAY_MARKER,
    DRAFT_SNAPSHOT,
    DRAFT_SNAPSHOT_META,
    INTERIM_DIR,
    PROJECT_ROOT,
    RAW_XLSX,
    REFERENCE_DIR,
)

INPUT = INTERIM_DIR / "03_crosswalked.parquet"
OUTPUT = INTERIM_DIR / "04_reconciled.parquet"
REVIEW_OUTPUT = INTERIM_DIR / "04_review_candidates.csv"
OVERRIDES = REFERENCE_DIR / "draft_overrides.csv"
# Position is part of the key because two DQ-02 namesake pairs share year, name and school.
OVERRIDE_KEY = ["year", "first_raw", "last_raw", "school_raw", "position_raw"]
OVERRIDE_ACTIONS = {"assign_pick", "keep_raw", "undrafted"}
OVERRIDE_DECISIONS = {"", "accept", "reject"}
NICKNAMES = load_nicknames()


def last_token(text):
    tokens = strip_suffix(text).split()
    return tokens[-1] if tokens else ""


def names_match(raw_first, raw_last, external_name):
    """Full name keys equal, or the external name ends with all words of our last name (word
    boundaries kept, so 'Ross' never matches 'Gross') and the words before it form an equivalent
    first name ('Josh Allen' ~ 'Josh Hines-Allen', 'Mike Green' ~ 'Michael Green')."""
    if name_key(f"{raw_first} {raw_last}") == name_key(external_name):
        return True
    last_words, external_words = strip_suffix(raw_last).split(), strip_suffix(external_name).split()
    n_last = len(last_words)
    if not last_words or len(external_words) <= n_last or external_words[-n_last:] != last_words:
        return False
    return first_names_equivalent(
        name_key(raw_first), "".join(external_words[:-n_last]), NICKNAMES
    )


def names_partly_agree(raw_first, raw_last, external_name):
    """Weak identity evidence for T1_school: same last word or same first three letters."""
    external_words = strip_suffix(external_name).split()
    if not external_words:
        return False
    same_last = last_token(raw_last) == external_words[-1]
    same_start = name_key(raw_first)[:3] == external_words[0][:3]
    return same_last or same_start


def add_raw_keys(player_year_df):
    return player_year_df.assign(
        name_key=(player_year_df["first_raw"] + " " + player_year_df["last_raw"]).map(name_key),
        first_key=player_year_df["first_raw"].map(name_key),
        last_key=player_year_df["last_raw"].map(name_key),
        last_token=player_year_df["last_raw"].map(last_token),
        school_key=player_year_df["school_clean"].map(school_key),
        pick_raw_int=pd.to_numeric(player_year_df["pick_raw"], errors="coerce").astype("Int64"),
    )


def load_picks():
    """nflverse picks 2000-2026 with comparable keys, our team labels and the within-round slot."""
    school_map = pd.read_csv(REFERENCE_DIR / "school_crosswalk.csv", dtype=str, keep_default_na=False)
    school_map = dict(zip(school_map["school_raw"], school_map["school_clean"]))
    # nflverse (PFR) spellings of the same school that never occur in the supplied file.
    alias_df = pd.read_csv(REFERENCE_DIR / "external_college_aliases.csv", dtype=str, keep_default_na=False)
    school_map.update(dict(zip(alias_df["college_external"], alias_df["school_clean"])))
    franchise_df = pd.read_csv(REFERENCE_DIR / "franchise_crosswalk.csv", keep_default_na=False)
    team_years_df = pd.DataFrame(
        [
            {"team_nflverse": r.nflverse_team, "season": year, "team_label": r.team_raw}
            for r in franchise_df.itertuples()
            for year in range(r.first_draft_year, r.last_draft_year + 1)
        ]
    )
    picks_df = (
        pd.read_csv(DRAFT_PICKS_CSV)
        .query("@FIRST_YEAR <= season <= @LAST_YEAR")[
            ["season", "round", "pick", "team", "pfr_player_name", "position", "college"]
        ]
        .rename(columns={"team": "team_nflverse", "position": "position_nflverse"})
        .assign(college=lambda d: d["college"].fillna(""))
    )
    assert len(picks_df) == EXPECTED_DRAFT_PICKS
    assert not picks_df.duplicated(["season", "pick"]).any()
    picks_df = picks_df.merge(
        team_years_df, on=["season", "team_nflverse"], how="left", validate="many_to_one", indicator=True
    )
    assert (picks_df["_merge"] == "both").all(), "nflverse team code without a team label"
    first_pick_of_round = picks_df.groupby(["season", "round"])["pick"].transform("min")
    return picks_df.drop(columns="_merge").assign(
        pick_name_key=lambda d: d["pfr_player_name"].map(name_key),
        pick_last_token=lambda d: d["pfr_player_name"].map(last_token),
        pick_school_key=lambda d: d["college"].map(lambda c: school_key(school_map.get(c, c))),
        round_slot=picks_df["pick"] - first_pick_of_round + 1,
    )


def score_pairs(pairs_df):
    """Add name_ok, school_ok and position_ok for candidate (raw row, nflverse pick) pairs."""
    return pairs_df.assign(
        name_ok=[
            names_match(f, l, e)
            for f, l, e in zip(pairs_df["first_raw"], pairs_df["last_raw"], pairs_df["pfr_player_name"])
        ],
        name_partial=[
            names_partly_agree(f, l, e)
            for f, l, e in zip(pairs_df["first_raw"], pairs_df["last_raw"], pairs_df["pfr_player_name"])
        ],
        school_ok=pairs_df["school_key"] == pairs_df["pick_school_key"],
        position_ok=[
            group in NFLVERSE_POSITION_GROUPS.get(position, set())
            for group, position in zip(pairs_df["position_primary"], pairs_df["position_nflverse"])
        ],
    )


def match_t1(raw_df, picks_df):
    drafted_df = raw_df.query("drafted_raw == 'Y'")
    pairs_df = drafted_df.merge(
        picks_df,
        left_on=["year", "pick_raw_int"],
        right_on=["season", "pick"],
        how="left",
        validate="many_to_one",
        indicator=True,
    )
    print(f"T1 join: {len(drafted_df)} drafted rows, merge {pairs_df['_merge'].value_counts().to_dict()}")
    assert (pairs_df["_merge"] == "both").all()
    pairs_df = score_pairs(pairs_df.drop(columns="_merge"))
    pairs_df = pairs_df.assign(
        tier=pd.Series(pd.NA, index=pairs_df.index, dtype="string")
        .mask(pairs_df["school_ok"] & pairs_df["position_ok"] & pairs_df["name_partial"], "T1_school")
        .mask(pairs_df["name_ok"] & pairs_df["position_ok"], "T1_name")
        .mask(pairs_df["name_ok"] & pairs_df["school_ok"], "T1_exact"),
        score=4 * pairs_df["name_ok"] + 2 * pairs_df["school_ok"] + pairs_df["position_ok"],
    )
    # One pick, several claimants (DQ-04): the best accepted match keeps the pick.
    accepted_df = pairs_df[pairs_df["tier"].notna()]
    best_score = accepted_df.groupby(["season", "pick"])["score"].transform("max")
    n_best = accepted_df.assign(is_best=accepted_df["score"] == best_score).groupby(["season", "pick"])[
        "is_best"
    ].transform("sum")
    winners_df = accepted_df[(accepted_df["score"] == best_score) & (n_best == 1)]
    claimed = set(zip(winners_df["season"], winners_df["pick"]))
    losers_df = pairs_df[~pairs_df["source_row"].isin(winners_df["source_row"])]
    # A copy either lost its pick to a better match, or carries team/round that do not belong to
    # that pick in that year (draft info copied from a namesake in another year, DQ-02).
    pick_taken = pd.Series(
        [(s, p) in claimed for s, p in zip(losers_df["season"], losers_df["pick"])], index=losers_df.index
    )
    raw_round = pd.to_numeric(losers_df["round_raw"], errors="coerce")
    draft_info_inconsistent = (losers_df["team_raw"] != losers_df["team_label"]) | (
        raw_round != losers_df["round"]
    )
    copies = losers_df.loc[pick_taken | draft_info_inconsistent, "source_row"]
    print(f"T1 accepted: {winners_df['tier'].value_counts().to_dict()}")
    print(
        f"T1 not accepted: {len(losers_df)} rows; copies: {len(copies)} "
        f"(pick taken {int(pick_taken.sum())}, team/round not of that pick {int(draft_info_inconsistent.sum())})"
    )
    return winners_df[["source_row", "season", "pick", "tier"]], set(copies), losers_df


def find_namesake_copies(raw_df, picks_df, copy_rows):
    """Copies whose raw team, round and pick are exactly those of a pick (any year 2000-2026) made
    by a player with the same name (DQ-02). The other copies carry a wrong pick number (DQ-03)."""
    copy_df = raw_df[raw_df["source_row"].isin(copy_rows)].assign(
        round_raw_int=lambda d: pd.to_numeric(d["round_raw"], errors="coerce"),
        pick_raw_number=lambda d: pd.to_numeric(d["pick_raw"], errors="coerce"),
    )
    # Candidate enumeration, not a unit-level merge (decision log D-031): one raw team/round/pick
    # can exist in several years; the frame is filtered by name and never written as player rows.
    candidates_df = copy_df.merge(
        picks_df[["team_label", "round", "pick", "pfr_player_name"]],
        left_on=["team_raw", "round_raw_int", "pick_raw_number"],
        right_on=["team_label", "round", "pick"],
        how="inner",
    )
    print(f"Namesake check: {len(copy_df)} copy rows -> {len(candidates_df)} candidate pairs")
    is_namesake = [
        names_match(f, l, e)
        for f, l, e in zip(
            candidates_df["first_raw"], candidates_df["last_raw"], candidates_df["pfr_player_name"]
        )
    ]
    return set(candidates_df.loc[is_namesake, "source_row"])


def weak_t1_conflicts(raw_df, picks_df, t1_df):
    """Weak T1 claims (T1_school, T1_name) whose pick is the exact name + school identity of another row. T1 runs
    first, so such a claim would silently take the pick from the exact identity, which then never reaches the review
    list (D-030 synthetic test). The real data have none (2026-11-04); a new case stops the step (D-054)."""
    weak_df = t1_df[t1_df["tier"].isin(["T1_school", "T1_name"])].merge(
        picks_df[["season", "pick", "pick_name_key", "pick_school_key"]], on=["season", "pick"], how="left",
        validate="one_to_one",
    )
    others_df = raw_df[~raw_df["source_row"].isin(t1_df["source_row"])]
    conflicts_df = weak_df.merge(
        others_df[["source_row", "year", "name_key", "school_key"]],
        left_on=["season", "pick_name_key", "pick_school_key"], right_on=["year", "name_key", "school_key"],
        how="inner", suffixes=("", "_exact"),
    )
    return conflicts_df[["source_row", "source_row_exact", "season", "pick", "tier"]]


def match_unique(raw_rem_df, picks_rem_df, left_on, right_on, tier, keep=None):
    """One-to-one matches on keys: a pair counts only if neither side has another candidate.
    Without a filter (T2), only key values that are unique on both sides enter a validated
    one-to-one merge. With a filter (T3), candidates are enumerated first, filtered by name and
    position, and uniqueness is enforced on both sides afterwards (decision log D-031)."""
    if keep is None:
        raw_unique_df = raw_rem_df[~raw_rem_df.duplicated(left_on, keep=False)]
        picks_unique_df = picks_rem_df[~picks_rem_df.duplicated(right_on, keep=False)]
        pairs_df = raw_unique_df.merge(
            picks_unique_df, left_on=left_on, right_on=right_on, how="inner", validate="one_to_one"
        )
        print(f"{tier}: {len(raw_unique_df)} rows and {len(picks_unique_df)} picks with unique keys, "
              f"{len(pairs_df)} one-to-one matches")
        return pairs_df.assign(tier=tier)[["source_row", "season", "pick", "tier"]]
    pairs_df = raw_rem_df.merge(picks_rem_df, left_on=left_on, right_on=right_on, how="inner")
    pairs_df = score_pairs(pairs_df)
    if keep is not None:
        pairs_df = pairs_df[keep(pairs_df)]
    unique_df = pairs_df[
        (pairs_df.groupby("source_row")["pick"].transform("size") == 1)
        & (pairs_df.groupby(["season", "pick"])["source_row"].transform("size") == 1)
    ]
    print(f"{tier}: {len(pairs_df)} candidate pairs, {len(unique_df)} unique one-to-one matches")
    return unique_df.assign(tier=tier)[["source_row", "season", "pick", "tier"]]


def build_review_candidates(raw_rem_df, picks_rem_df, t1_losers_df, copy_rows):
    """Weaker candidates for Tom: same year + last name (any school), or a raw pick that nobody
    else claimed. Nothing here is applied without a signed row in draft_overrides.csv."""
    by_last_df = score_pairs(
        raw_rem_df.merge(
            picks_rem_df, left_on=["year", "last_token"], right_on=["season", "pick_last_token"], how="inner"
        )
    )
    by_last_df = by_last_df[by_last_df["school_ok"] | by_last_df["name_ok"]].assign(
        candidate_source="same year + last name, and same school or same full name"
    )
    unclaimed_df = t1_losers_df[
        t1_losers_df["source_row"].isin(raw_rem_df["source_row"])
        & ~t1_losers_df["source_row"].isin(copy_rows)
        & t1_losers_df.set_index(["season", "pick"]).index.isin(
            picks_rem_df.set_index(["season", "pick"]).index
        )
    ].assign(candidate_source="raw pick of a row coded Y; nobody else claims this pick")
    candidates_df = pd.concat([by_last_df, unclaimed_df], ignore_index=True).drop_duplicates(
        ["source_row", "season", "pick"]
    )
    candidates_df = candidates_df.assign(
        n_candidates_for_row=candidates_df.groupby("source_row")["pick"].transform("size"),
        n_candidates_for_pick=candidates_df.groupby(["season", "pick"])["source_row"].transform("size"),
    )
    columns = OVERRIDE_KEY + [
        "source_row", "drafted_raw", "pick_raw", "season", "pick", "round",
        "team_label", "pfr_player_name", "position_nflverse", "college", "name_ok", "school_ok",
        "position_ok", "n_candidates_for_row", "n_candidates_for_pick", "candidate_source",
    ]
    return candidates_df[columns].sort_values(["year", "last_raw", "first_raw"])


def validate_overrides(overrides_df, picks_df):
    """Fail on any malformed override: unknown action or decision, duplicate key, or an accepted
    pick that is not an existing pick of the record's own year."""
    problems = []
    if overrides_df.duplicated(OVERRIDE_KEY).any():
        problems.append("duplicate override keys")
    if not set(overrides_df["action"]) <= OVERRIDE_ACTIONS:
        problems.append(f"unknown actions {set(overrides_df['action']) - OVERRIDE_ACTIONS}")
    if not set(overrides_df["tom_decision"]) <= OVERRIDE_DECISIONS:
        problems.append(f"unknown decisions {set(overrides_df['tom_decision']) - OVERRIDE_DECISIONS}")
    with_pick = overrides_df[overrides_df["action"].isin(["assign_pick", "keep_raw"])]
    if (with_pick["season"] != with_pick["year"]).any():
        problems.append("override assigns a pick from another year")
    existing = set(zip(picks_df["season"].astype(str), picks_df["pick"].astype(str)))
    missing = [(s, k) for s, k in zip(with_pick["season"], with_pick["pick"]) if (s, k) not in existing]
    if missing:
        problems.append(f"override picks not in the draft record: {missing}")
    assert not problems, "; ".join(problems)


def read_override_file():
    """The signed review decisions as text, or None when the file does not exist."""
    return pd.read_csv(OVERRIDES, dtype=str, keep_default_na=False) if OVERRIDES.exists() else None


def signed_overrides(listed_df, picks_df):
    """Accepted decisions of the override file (pending and rejected rows are not applied)."""
    if listed_df is None:
        return pd.DataFrame(columns=OVERRIDE_KEY + ["action", "season", "pick", "tom_decision"])
    validate_overrides(listed_df, picks_df)
    n_pending = int((listed_df["tom_decision"] == "").sum())
    print(f"Overrides: {len(listed_df)} rows, {n_pending} pending Tom's decision (not applied)")
    return listed_df[listed_df["tom_decision"] == "accept"].astype({"year": int})


SNAPSHOT_TYPES = {
    "drafted": "string", "team": "string", "round": "Int64", "pick": "Int64", "round_slot": "Int64",
    "in_client_band": bool, "draft_match_tier": "string", "draft_recode_type": "string",
    "flag_draft_recoded": bool, "flag_name_merge_copy": bool, "flag_raw_pick_wrong": bool,
    "flag_school_disagrees_external": bool,
}


FINGERPRINT_CODE = [
    PROJECT_ROOT / "src" / "build" / "04_reconcile_draft.py",
    PROJECT_ROOT / "src" / "build" / "cleaning.py",
]


def fingerprint_constants():
    """The config values this step imports (cleaning.py imports none). Hashing these instead of the
    whole config.py keeps the snapshot valid when an unrelated constant is added (D-045);
    tests/test_reconcile.py fails if an import is added here without adding it to this list."""
    return {
        "CLIENT_BAND_SLOTS": list(CLIENT_BAND_SLOTS),
        "EXPECTED_DRAFT_PICKS": EXPECTED_DRAFT_PICKS,
        "EXPECTED_ROWS": EXPECTED_ROWS,
        "FIRST_YEAR": FIRST_YEAR,
        "LAST_YEAR": LAST_YEAR,
        "NFLVERSE_POSITION_GROUPS": {k: sorted(v) for k, v in NFLVERSE_POSITION_GROUPS.items()},
    }


def get_input_fingerprint():
    """Hashes of everything the draft fields depend on besides the external file: the raw file,
    all reference CSVs (incl. signed overrides), the matching code and the config values it reads."""
    reference_hash = hashlib.sha256()
    for path in sorted(REFERENCE_DIR.glob("*.csv")):
        reference_hash.update(path.name.encode() + path.read_bytes())
    code_hash = hashlib.sha256()
    for path in FINGERPRINT_CODE:
        code_hash.update(path.name.encode() + path.read_bytes())
    code_hash.update(json.dumps(fingerprint_constants(), sort_keys=True).encode())
    return {
        "raw_xlsx_sha256": get_file_sha256(RAW_XLSX),
        "reference_csv_sha256": reference_hash.hexdigest(),
        "code_sha256": code_hash.hexdigest(),
        "rows": EXPECTED_ROWS,
    }


def check_reconciled(reconciled_df):
    """Integrity checks shared by the live match and the snapshot replay."""
    assert len(reconciled_df) == EXPECTED_ROWS and reconciled_df["source_row"].is_unique
    drafted_df = reconciled_df.query("drafted == 'Y'")
    assert set(reconciled_df["drafted"]) <= {"Y", "N"}
    assert not drafted_df.duplicated(["year", "pick"]).any(), "(year, pick) not unique among drafted"
    assert (reconciled_df.query("drafted == 'N'")[["team", "round", "pick"]].isna().all()).all()
    assert drafted_df[["team", "round", "pick", "round_slot"]].notna().all().all()
    flags = [c for c, kind in SNAPSHOT_TYPES.items() if kind is bool]
    assert reconciled_df[flags].notna().all().all(), "missing values in a draft flag"
    assert (reconciled_df["flag_draft_recoded"] == (reconciled_df["draft_recode_type"] != "none")).all()
    assert not (reconciled_df["flag_name_merge_copy"] & reconciled_df["flag_raw_pick_wrong"]).any()


def replay_snapshot(raw_df):
    """Rebuild the reconciled file from the shipped snapshot (no external file needed). The
    snapshot must come from the same raw file and the same reference files (incl. signed
    overrides); each row is matched on source_row and must carry the same substantive key."""
    meta = json.loads(DRAFT_SNAPSHOT_META.read_text(encoding="utf-8"))
    snapshot_sha = meta.pop("snapshot_csv_sha256")
    assert meta == get_input_fingerprint(), "snapshot is stale: raw file, reference files or code changed"
    assert get_file_sha256(DRAFT_SNAPSHOT) == snapshot_sha, "snapshot file was edited after it was written"
    snapshot_df = pd.read_csv(DRAFT_SNAPSHOT, dtype=str, keep_default_na=False, na_values=[""])
    for column, kind in SNAPSHOT_TYPES.items():
        if kind is bool:
            assert snapshot_df[column].isin(["True", "False"]).all(), f"malformed {column}"
            snapshot_df[column] = snapshot_df[column] == "True"
        else:
            snapshot_df[column] = snapshot_df[column].astype("float" if kind == "Int64" else kind)
            snapshot_df[column] = snapshot_df[column].astype(kind)
    snapshot_df = snapshot_df.astype({"source_row": int, "year": int})
    reconciled_df = raw_df.drop(columns="pick_raw_int").merge(
        snapshot_df, on="source_row", how="left", validate="one_to_one", indicator=True,
        suffixes=("", "_snapshot"),
    )
    print(f"Replay: {len(raw_df)} -> {len(reconciled_df)} rows, "
          f"merge {reconciled_df['_merge'].value_counts().to_dict()}")
    assert (reconciled_df["_merge"] == "both").all()
    for column in OVERRIDE_KEY:
        mismatch = reconciled_df[column].astype(str) != reconciled_df[f"{column}_snapshot"].astype(str)
        assert not mismatch.any(), f"snapshot key {column} differs from the data"
    reconciled_df = reconciled_df.drop(columns=["_merge"] + [f"{c}_snapshot" for c in OVERRIDE_KEY])
    check_reconciled(reconciled_df)
    return reconciled_df


def reconcile(raw_df, picks_df, listed_df):
    """Match every supplied row to at most one external pick and build the corrected draft fields.

    Pure function of its inputs (raw rows with keys, external picks, the override file as text or None), so the tier
    rules can be tested on synthetic frames (D-030). Returns the reconciled rows and the review candidates."""
    t1_df, copy_rows, t1_losers_df = match_t1(raw_df, picks_df)
    namesake_rows = find_namesake_copies(raw_df, picks_df, copy_rows)
    conflicts_df = weak_t1_conflicts(raw_df, picks_df, t1_df)
    assert conflicts_df.empty, f"weak T1 claims hold the pick of an exact identity, review first:\n{conflicts_df}"
    print(f"Copies: {len(copy_rows)}; namesake copies (DQ-02) {len(namesake_rows)}, "
          f"wrong raw pick number (DQ-03) {len(copy_rows - namesake_rows)}")
    assignments = [t1_df]
    for tier, left_on, right_on, keep in [
        ("T2", ["year", "name_key", "school_key"], ["season", "pick_name_key", "pick_school_key"], None),
        (
            "T3",
            ["year", "last_token", "school_key"],
            ["season", "pick_last_token", "pick_school_key"],
            lambda d: d["name_ok"] & d["position_ok"],
        ),
    ]:
        assigned_df = pd.concat(assignments)
        raw_rem_df = raw_df[~raw_df["source_row"].isin(assigned_df["source_row"])]
        picks_rem_df = picks_df[~picks_df.set_index(["season", "pick"]).index.isin(
            assigned_df.set_index(["season", "pick"]).index
        )]
        assignments.append(match_unique(raw_rem_df, picks_rem_df, left_on, right_on, tier, keep))

    assigned_df = pd.concat(assignments)
    raw_rem_df = raw_df[~raw_df["source_row"].isin(assigned_df["source_row"])]
    picks_rem_df = picks_df[~picks_df.set_index(["season", "pick"]).index.isin(
        assigned_df.set_index(["season", "pick"]).index
    )]
    review_df = build_review_candidates(raw_rem_df, picks_rem_df, t1_losers_df, copy_rows)
    print(f"Review candidates (T4, not applied unless signed): {len(review_df)} pairs, "
          f"{review_df['source_row'].nunique()} rows")

    if listed_df is not None:
        listed = listed_df.astype({"year": int})
        unlisted_df = review_df.merge(
            listed[OVERRIDE_KEY], on=OVERRIDE_KEY, how="left", validate="many_to_one", indicator=True
        )
        n_unlisted = int((unlisted_df["_merge"] == "left_only").sum())
        print(f"Review candidates without a row in draft_overrides.csv: {n_unlisted}")
        stale_df = listed.merge(
            raw_df[OVERRIDE_KEY + ["source_row"]], on=OVERRIDE_KEY, how="left",
            validate="one_to_one", indicator=True,
        )
        stale = stale_df["source_row"].isin(assigned_df["source_row"]) | (stale_df["_merge"] != "both")
        assert not stale.any(), f"override rows already matched or not found: {stale_df[stale]}"

    # Signed overrides: assign a pick, mark undrafted, or keep the raw draft values.
    overrides_df = signed_overrides(listed_df, picks_df)
    override_rows_df = overrides_df.merge(
        raw_df[OVERRIDE_KEY + ["source_row"]], on=OVERRIDE_KEY, how="left", validate="one_to_one",
        indicator=True,
    )
    assert (override_rows_df["_merge"] == "both").all(), "override key not found in the data"
    assert not override_rows_df["source_row"].isin(assigned_df["source_row"]).any(), (
        "override for a row that an automatic tier already matched"
    )
    signed_assign_df = override_rows_df.query("action in ['assign_pick', 'keep_raw']").assign(
        season=lambda d: d["season"].astype(int), pick=lambda d: d["pick"].astype(int), tier="T4_signed"
    )[["source_row", "season", "pick", "tier"]]
    signed_undrafted = set(override_rows_df.query("action == 'undrafted'")["source_row"])
    assigned_df = pd.concat([assigned_df, signed_assign_df])
    assert assigned_df["source_row"].is_unique, "a row got two picks"
    assert not assigned_df.duplicated(["season", "pick"]).any(), "a pick was used twice"

    # Rows coded Y that keep no match: namesake copies default to undrafted (their draft info is a
    # namesake's pick); a wrong raw pick number without a recovered own pick needs a signed decision.
    unmatched_y = set(raw_df.query("drafted_raw == 'Y'")["source_row"]) - set(assigned_df["source_row"])
    unresolved_wrong = (copy_rows - namesake_rows) & unmatched_y - signed_undrafted
    assert not unresolved_wrong, (
        f"rows with a wrong raw pick and no own pick need a signed decision: {sorted(unresolved_wrong)}"
    )
    keep_raw_rows = unmatched_y - copy_rows - signed_undrafted
    keep_raw_df = raw_df[raw_df["source_row"].isin(keep_raw_rows)].assign(
        season=lambda d: d["year"], pick=lambda d: d["pick_raw_int"].astype(int), tier="unverified_raw"
    )[["source_row", "season", "pick", "tier"]]
    clash = keep_raw_df.set_index(["season", "pick"]).index.isin(assigned_df.set_index(["season", "pick"]).index)
    assert not clash.any(), "an unverified raw pick collides with a matched pick"
    assigned_df = pd.concat([assigned_df, keep_raw_df])

    picks_out_df = picks_df[["season", "pick", "round", "team_label", "round_slot", "pick_school_key"]]
    matched_df = assigned_df.merge(
        picks_out_df, on=["season", "pick"], how="left", validate="one_to_one", indicator=True
    )
    assert (matched_df["_merge"] == "both").all()
    reconciled_df = raw_df.merge(
        matched_df.drop(columns="_merge"), on="source_row", how="left", validate="one_to_one", indicator=True
    )
    print(f"Attach picks: {len(raw_df)} -> {len(reconciled_df)} rows, "
          f"merge {reconciled_df['_merge'].value_counts().to_dict()}")
    assert len(reconciled_df) == EXPECTED_ROWS

    is_drafted = reconciled_df["tier"].notna()
    low, high = CLIENT_BAND_SLOTS
    reconciled_df = reconciled_df.assign(
        drafted=is_drafted.map({True: "Y", False: "N"}),
        team=reconciled_df["team_label"].astype("string"),
        round=reconciled_df["round"].astype("Int64"),
        pick=reconciled_df["pick"].astype("Int64"),
        round_slot=reconciled_df["round_slot"].astype("Int64"),
        in_client_band=reconciled_df["round_slot"].between(low, high).fillna(False).astype(bool),
        draft_match_tier=reconciled_df["tier"]
        .fillna("undrafted_copy")
        .where(is_drafted | reconciled_df["source_row"].isin(copy_rows), "no_match")
        .astype("string"),
        flag_name_merge_copy=reconciled_df["source_row"].isin(namesake_rows),
        flag_raw_pick_wrong=reconciled_df["source_row"].isin(copy_rows - namesake_rows),
        flag_school_disagrees_external=(is_drafted & reconciled_df["tier"].ne("unverified_raw")
                                        & (reconciled_df["school_key"] != reconciled_df["pick_school_key"])),
    )
    reconciled_df.loc[reconciled_df["source_row"].isin(signed_undrafted), "draft_match_tier"] = "T4_signed_undrafted"
    raw_round = pd.to_numeric(reconciled_df["round_raw"], errors="coerce").astype("Int64")
    raw_team = reconciled_df["team_raw"].where(reconciled_df["team_raw"] != "NA")
    recode_type = pd.Series("none", index=reconciled_df.index, dtype="string")
    changed_fields = (
        (reconciled_df["pick"].fillna(-1) != reconciled_df["pick_raw_int"].fillna(-1))
        | (reconciled_df["round"].fillna(-1) != raw_round.fillna(-1))
        | (reconciled_df["team"].fillna("") != raw_team.fillna(""))
    )
    recode_type = recode_type.mask(changed_fields, "pick_team_or_round_changed")
    recode_type = recode_type.mask((reconciled_df["drafted_raw"] == "N") & is_drafted, "N_to_Y")
    recode_type = recode_type.mask((reconciled_df["drafted_raw"] == "Y") & ~is_drafted, "Y_to_N")
    reconciled_df = reconciled_df.assign(
        draft_recode_type=recode_type, flag_draft_recoded=recode_type != "none"
    ).drop(columns=["tier", "team_label", "season", "pick_school_key", "_merge", "pick_raw_int"])

    return reconciled_df, review_df


def main():
    crosswalked_df = pd.read_parquet(INPUT)
    raw_df = add_raw_keys(crosswalked_df)
    if DRAFT_REPLAY_MARKER.exists():
        print("External draft file unavailable or changed: " + DRAFT_REPLAY_MARKER.read_text().strip())
        replay_snapshot(raw_df).to_parquet(OUTPUT, index=False)
        print(f"Wrote {OUTPUT.name} from {DRAFT_SNAPSHOT.name} (no review list in replay mode)")
        return
    picks_df = load_picks()

    reconciled_df, review_df = reconcile(raw_df, picks_df, read_override_file())
    review_df.to_csv(REVIEW_OUTPUT, index=False)
    print(f"Wrote {REVIEW_OUTPUT.name}")
    check_reconciled(reconciled_df)
    drafted_df = reconciled_df.query("drafted == 'Y'")
    print("draft_match_tier:", reconciled_df["draft_match_tier"].value_counts().to_dict())
    print("draft_recode_type:", reconciled_df["draft_recode_type"].value_counts().to_dict())
    print(f"flag_school_disagrees_external: {int(reconciled_df['flag_school_disagrees_external'].sum())}")
    print(f"in_client_band: {int(reconciled_df['in_client_band'].sum())} of {len(drafted_df)} drafted rows")
    rates_df = reconciled_df.assign(
        raw=reconciled_df["drafted_raw"] == "Y", corrected=reconciled_df["drafted"] == "Y"
    ).groupby("year")[["raw", "corrected"]].mean().round(3)
    print("Drafted rate raw vs corrected (years with a change):")
    print(rates_df[rates_df["raw"] != rates_df["corrected"]].to_string())
    reconciled_df.to_parquet(OUTPUT, index=False)
    reconciled_df[["source_row"] + OVERRIDE_KEY + list(SNAPSHOT_TYPES)].sort_values("source_row").to_csv(
        DRAFT_SNAPSHOT, index=False, na_rep=""
    )
    meta = {**get_input_fingerprint(), "snapshot_csv_sha256": get_file_sha256(DRAFT_SNAPSHOT)}
    DRAFT_SNAPSHOT_META.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {DRAFT_SNAPSHOT.name} (fallback for rebuilds without the external file)")
    print(f"Wrote {OUTPUT.name}: {reconciled_df.shape}")


if __name__ == "__main__":
    main()
