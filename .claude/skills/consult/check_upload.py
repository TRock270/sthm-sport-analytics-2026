"""Check a consultant upload folder against the data rules before Tom uploads it (hard rule 13).

Usage: python .claude/skills/consult/check_upload.py consultations/<tool>/<date>_<topic>_UPLOAD
Prints "Upload check: passed" or one line per problem and exits 1. It does not replace reading the files.
"""

import csv
import re
import sys
from pathlib import Path

MAX_FILES = 5
ALLOWED_SUFFIXES = {".md", ".txt", ".pdf", ".png", ".jpg", ".jpeg", ".csv", ".py", ".mp4", ".mov"}
TEXT_SUFFIXES = {".md", ".txt", ".csv", ".py"}
ALLOWED_SENTENCE = "a check against public draft records was run"
# Terms that point to Pro-Football-Reference/nflverse values or to corrected draft fields.
FORBIDDEN_TERMS = [
    r"\bw_?av\b",
    r"\bcarav\b",
    r"\bdrav\b",
    r"\bpfr",
    r"pro-football-reference",
    r"sports-reference",
    r"nflverse",
    r"draft_picks",
    r"\bcorrected\b",
    r"_corrected\b",
    r"\brecod(e|ed|es|ing)\b",
    r"\bdrafted_final\b",
]
# Player-level identifiers, also with suffixes such as first_raw or player_id.
NAME_COLUMN_PATTERN = re.compile(r"(^|_)(first|last|name|player|source_row)(_|$)")
# Aggregates are small (position x year is about 216 rows); one row per player is not.
MAX_CSV_ROWS = 300
# A CSV that shares this many columns with the analysis-ready dataset is treated as a copy of it.
MAX_SHARED_DATASET_COLUMNS = 5
ANALYSIS_READY_CSV = (
    Path(__file__).resolve().parents[3] / "data" / "processed" / "nfl_combine_analysis_ready.csv"
)


def find_upload_problems(folder: Path) -> list[str]:
    """Return a list of rule violations for the files directly inside `folder`."""
    if not folder.is_dir():
        return [f"{folder}: not a folder"]
    files = sorted(p for p in folder.iterdir() if p.is_file() and not p.name.startswith("."))
    problems = []
    if len(files) > MAX_FILES:
        problems.append(f"{len(files)} files; at most {MAX_FILES} may be uploaded")
    if any(p.is_dir() for p in folder.iterdir()):
        problems.append("subfolders are not allowed; put the files directly in the upload folder")
    for path in files:
        problems += _check_file(path)
    return problems


def _check_file(path: Path) -> list[str]:
    problems = []
    suffix = path.suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        problems.append(f"{path.name}: file type {suffix or '(none)'} not allowed")
        return problems
    if re.search(r"analysis_ready|nfl_combine|_typed|_reconciled|_derived|_crosswalked", path.name):
        problems.append(f"{path.name}: looks like a copy of a dataset from data/")
    if suffix not in TEXT_SUFFIXES:
        return problems
    text = path.read_text(encoding="utf-8", errors="replace")
    cleaned = text.lower().replace(ALLOWED_SENTENCE, "")
    for term in FORBIDDEN_TERMS:
        match = re.search(term, cleaned)
        if match:
            problems.append(f"{path.name}: forbidden term '{match.group(0)}'")
    if suffix == ".csv":
        problems += _check_csv(path, text)
    return problems


def _check_csv(path: Path, text: str) -> list[str]:
    rows = list(csv.reader(text.splitlines()))
    if not rows:
        return []
    problems = []
    header = {cell.strip().lower() for cell in rows[0]}
    found = sorted(col for col in header if NAME_COLUMN_PATTERN.search(col))
    if found:
        problems.append(
            f"{path.name}: player-level name column(s) {found}; only aggregates may be uploaded"
        )
    if len(rows) - 1 > MAX_CSV_ROWS:
        problems.append(
            f"{path.name}: {len(rows) - 1} data rows (max {MAX_CSV_ROWS}); looks player-level"
        )
    shared = header & _analysis_ready_columns()
    if len(shared) >= MAX_SHARED_DATASET_COLUMNS:
        problems.append(
            f"{path.name}: shares {len(shared)} columns with the analysis-ready dataset"
        )
    return problems


def _analysis_ready_columns() -> set[str]:
    if not ANALYSIS_READY_CSV.exists():
        return set()
    with ANALYSIS_READY_CSV.open(encoding="utf-8") as handle:
        return {cell.strip().lower() for cell in next(csv.reader(handle))}


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    problems = find_upload_problems(Path(argv[1]))
    if problems:
        for problem in problems:
            print(f"FAIL {problem}")
        return 1
    print("Upload check: passed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
