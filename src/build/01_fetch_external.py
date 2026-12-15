"""Step 01: make sure the nflverse draft_picks file (external source X-01) is present and unchanged.

Downloads the release CSV only if it is missing, records URL, access date and checksums in
data/external/MANIFEST.md, and checks a checksum of the draft-only columns for 2000-2026. The raw
download stays git-ignored (Sports Reference terms); only derived columns are shipped.
"""
import hashlib
import sys
import urllib.request
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402

from src.utils.config import (  # noqa: E402
    DRAFT_PICKS_URL,
    DRAFT_SUBSET_COLUMNS,
    DRAFT_SUBSET_SHA256,
    EXPECTED_DRAFT_PICKS,
    FIRST_YEAR,
    LAST_YEAR,
    RESOLVE_SUBSET_SHA256,
)
from src.utils.paths import (  # noqa: E402
    DRAFT_PICKS_CSV,
    DRAFT_REPLAY_MARKER,
    DRAFT_SNAPSHOT,
    EXTERNAL_MANIFEST,
)


def get_draft_subset_sha256(draft_picks_df):
    """Checksum of the columns the reconciliation reads, sorted, for the analysis seasons."""
    subset_df = (
        draft_picks_df.query("@FIRST_YEAR <= season <= @LAST_YEAR")[DRAFT_SUBSET_COLUMNS]
        .sort_values(["season", "pick"])
    )
    return hashlib.sha256(subset_df.to_csv(index=False).encode()).hexdigest(), len(subset_df)


def write_manifest(access_date, how):
    file_sha = hashlib.sha256(DRAFT_PICKS_CSV.read_bytes()).hexdigest()
    EXTERNAL_MANIFEST.write_text(
        "# External downloads manifest\n\n"
        "Written by src/build/01_fetch_external.py. Raw downloads live in data/external/raw_downloads/ "
        "(git-ignored; Sports Reference terms, see docs/logs/external_sources.md).\n\n"
        "| ID | File | URL | Access date | How | Full-file SHA-256 at access | "
        "Draft-subset SHA-256 (pinned) |\n|---|---|---|---|---|---|---|\n"
        f"| X-01 | raw_downloads/{DRAFT_PICKS_CSV.name} | {DRAFT_PICKS_URL} | {access_date} | {how} | "
        f"{file_sha} | {DRAFT_SUBSET_SHA256} |\n\n"
        "The full-file checksum changes whenever nflverse refreshes career columns; the draft fields only "
        "require the draft-subset checksum (columns: " + ", ".join(DRAFT_SUBSET_COLUMNS) + ") to match."
        "\n\nDerived files shipped in the repository: draft_match_snapshot.csv (derived draft columns per source "
        "row next to the supplied name, school and position, no external names; replayed by step 04 when the "
        "download is missing or changed, D-025); data/reference/external_college_aliases.csv (12 external college "
        "spellings mapped to supplied school labels); client_band_coverage_snapshot.csv (external client-band "
        "pick counts per era x position group, no names or player values), written by src/analysis/13_fog_checks.py "
        "for check C13 and read when the download is missing (D-036); since Phase 5 also always read by "
        "src/analysis/24_allocation.py for the full_draft weight sensitivity (D-068: 2022-26 rows, the 8 position "
        "groups, specialists dropped; unmatched picks carry the C13_POSITION_MAP group); "
        "resolve_dispersion_snapshot.csv (dispersion per "
        "position x cohort cell, 2000-2019 classes, aggregates only), written by src/analysis/18_resolve_test.py for "
        "the Resolve test, with resolve_dispersion_snapshot_meta.json (fingerprint of its inputs), and read in replay "
        "mode, when the download is missing, or when its career columns changed (w_av and games 2000-2019, pinned as "
        "RESOLVE_SUBSET_SHA256 = " + RESOLVE_SUBSET_SHA256 + ").\n\n"
        # X-06 paragraph kept here so a fresh download rewrites the full manifest (found in the package rebuild, AI-130).
        "X-06 (CollegeFootballData.com, since the Phase 5 gate, D-083): src/analysis/26_fall_calendar.py downloads "
        "teams, venues and the 2021-2025 regular-season games into raw_downloads/cfbd/ (git-ignored; CFBD terms "
        "section 5 forbid redistributing API data as a standalone dataset). URLs without the key, access date, record "
        "counts and SHA-256 per file are in cfbd_manifest.json. Without the key or the cache, step 26 replays its "
        "committed output tables and checks them against fall_calendar_snapshot_meta.json (fingerprints of code, "
        "crosswalk, list and constants, and each output SHA-256). Data provided by CollegeFootballData.com.\n",
        encoding="utf-8",
    )


def use_snapshot_or_stop(problems):
    """Fall back to the shipped snapshot of derived draft columns instead of stopping the pipeline."""
    print("PROBLEMS:\n  - " + "\n  - ".join(problems))
    if not DRAFT_SNAPSHOT.exists():
        print(f"No snapshot at {DRAFT_SNAPSHOT.name}; cannot continue.")
        sys.exit(1)
    DRAFT_REPLAY_MARKER.parent.mkdir(parents=True, exist_ok=True)
    DRAFT_REPLAY_MARKER.write_text("\n".join(problems) + "\n", encoding="utf-8")
    print(f"FALLBACK: step 04 will replay {DRAFT_SNAPSHOT.name} (derived draft columns of our build).")


def main():
    DRAFT_PICKS_CSV.parent.mkdir(parents=True, exist_ok=True)
    DRAFT_REPLAY_MARKER.unlink(missing_ok=True)
    manifest_entry = None
    if not DRAFT_PICKS_CSV.exists():
        print(f"Downloading {DRAFT_PICKS_URL}")
        try:
            urllib.request.urlretrieve(DRAFT_PICKS_URL, DRAFT_PICKS_CSV)
        except OSError as error:
            use_snapshot_or_stop([f"download failed: {error}"])
            return
        manifest_entry = (date.today().isoformat(), "downloaded by 01_fetch_external.py")
    elif not EXTERNAL_MANIFEST.exists():
        # File fetched before this script existed (Phase 1 spikes); its modification date is the access date.
        mtime = datetime.fromtimestamp(DRAFT_PICKS_CSV.stat().st_mtime).date().isoformat()
        manifest_entry = (mtime, "downloaded manually in Phase 1; date = file modification time")
    else:
        print(f"Found {DRAFT_PICKS_CSV.name}; manifest present, not re-downloading.")

    try:
        draft_picks_df = pd.read_csv(DRAFT_PICKS_CSV)
        subset_sha, n_picks = get_draft_subset_sha256(draft_picks_df)
    except (pd.errors.ParserError, pd.errors.EmptyDataError, KeyError, UnicodeDecodeError) as error:
        use_snapshot_or_stop([f"external file unreadable (partial download?): {error!r}"])
        return
    print(f"Picks {FIRST_YEAR}-{LAST_YEAR}: {n_picks} (expected {EXPECTED_DRAFT_PICKS})")
    print(f"Draft-subset SHA-256: {subset_sha}")
    problems = []
    if n_picks != EXPECTED_DRAFT_PICKS:
        problems.append(f"expected {EXPECTED_DRAFT_PICKS} picks, found {n_picks}")
    if subset_sha != DRAFT_SUBSET_SHA256:
        problems.append(
            "draft-subset checksum differs from the pinned value: nflverse changed draft records; "
            "review the change before updating DRAFT_SUBSET_SHA256 in src/utils/config.py"
        )
    if problems:
        use_snapshot_or_stop(problems)
        return
    # The manifest records a file only after it passed the checks.
    if manifest_entry is not None:
        write_manifest(*manifest_entry)
    print("External draft data OK.")


if __name__ == "__main__":
    main()
