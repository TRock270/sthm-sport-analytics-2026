"""Project paths. Everything is relative to the project root, so the repo runs on any machine."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
RAW_XLSX = RAW_DIR / "NFL_Combine_Since_2000.xlsx"
RAW_CHECKSUMS = RAW_DIR / "CHECKSUMS.sha256"
EXTERNAL_DIR = DATA_DIR / "external"
INTERIM_DIR = DATA_DIR / "interim"
PROCESSED_DIR = DATA_DIR / "processed"

OUTPUTS_DIR = PROJECT_ROOT / "outputs"
FIGURES_DIR = OUTPUTS_DIR / "figures"
TABLES_DIR = OUTPUTS_DIR / "tables"

DELIVERABLES_DIR = PROJECT_ROOT / "deliverables"
DOCS_DIR = PROJECT_ROOT / "docs"

# Phase 2 additions
EXTERNAL_RAW_DIR = (
    EXTERNAL_DIR / "raw_downloads"
)  # third-party files, git-ignored, rebuilt by 01_fetch
DRAFT_PICKS_CSV = EXTERNAL_RAW_DIR / "draft_picks.csv"
EXTERNAL_MANIFEST = EXTERNAL_DIR / "MANIFEST.md"
REFERENCE_DIR = DATA_DIR / "reference"  # our own crosswalks and signed overrides (in git)
CODEBOOK_DIR = DELIVERABLES_DIR / "codebook"
# Derived draft columns per source row (no player names), written by step 04 and replayed when the
# nflverse file is unavailable or has changed since our access date (R-S3).
DRAFT_SNAPSHOT = EXTERNAL_DIR / "draft_match_snapshot.csv"
DRAFT_SNAPSHOT_META = EXTERNAL_DIR / "draft_match_snapshot_meta.json"
DRAFT_REPLAY_MARKER = INTERIM_DIR / "01_use_draft_snapshot.txt"
# Check C13 (Phase 3): external client-band picks per era x position group (counts only, no names),
# written on a live run by src/analysis/13_fog_checks.py and read in replay mode.
CLIENT_BAND_SNAPSHOT = EXTERNAL_DIR / "client_band_coverage_snapshot.csv"
# Resolve test (Phase 4, spec 10.2): outcome dispersion per position x cohort cell (aggregates only, no
# names or player values), written on a live run by src/analysis/18_resolve_test.py and read when the
# download is missing or its career columns changed.
RESOLVE_SNAPSHOT = EXTERNAL_DIR / "resolve_dispersion_snapshot.csv"
RESOLVE_SNAPSHOT_META = EXTERNAL_DIR / "resolve_dispersion_snapshot_meta.json"
# Real-schedule fall calendar (Phase 5 gate, D-083; X-06 CollegeFootballData): raw API responses stay in the
# git-ignored cache (CFBD terms section 5), the manifest and the replay fingerprint are shipped.
CFBD_RAW_DIR = EXTERNAL_RAW_DIR / "cfbd"
CFBD_MANIFEST = EXTERNAL_DIR / "cfbd_manifest.json"
CFBD_CROSSWALK = REFERENCE_DIR / "cfbd_school_crosswalk.csv"
FALL_CALENDAR_META = EXTERNAL_DIR / "fall_calendar_snapshot_meta.json"
ENV_FILE = PROJECT_ROOT / ".env"  # holds CFBD_API_KEY; git-ignored, never read into logs or outputs
