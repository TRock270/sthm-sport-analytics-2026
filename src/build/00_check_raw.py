"""Step 00: verify that the raw file is untouched and follows the codebook conventions.

Run directly (python src/build/00_check_raw.py) or through run_all.py. Exits with code 1 on any
problem so that the pipeline stops before cleaning starts.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.build.raw_checks import (  # noqa: E402
    find_raw_problems,
    get_expected_sha256,
    get_file_sha256,
    load_raw_as_strings,
)
from src.utils.config import TEST_COLUMNS  # noqa: E402
from src.utils.paths import RAW_XLSX  # noqa: E402


def main():
    actual_sha = get_file_sha256(RAW_XLSX)
    expected_sha = get_expected_sha256()
    print(f"Raw file: {RAW_XLSX.name}")
    print(f"SHA-256 {'OK' if actual_sha == expected_sha else 'MISMATCH'}: {actual_sha}")

    raw_player_year_df = load_raw_as_strings()
    print(f"Shape: {raw_player_year_df.shape}")
    print("Drafted:", raw_player_year_df["Drafted"].value_counts().to_dict())
    dnp_counts = {column: int((raw_player_year_df[column] == "DNP").sum()) for column in TEST_COLUMNS}
    print("DNP per test:", dnp_counts)

    problems = find_raw_problems(raw_player_year_df)
    if actual_sha != expected_sha:
        problems.insert(0, "raw file checksum does not match data/raw/CHECKSUMS.sha256")
    if problems:
        print("PROBLEMS:")
        for problem in problems:
            print(f"  - {problem}")
        sys.exit(1)
    print("All raw checks passed.")


if __name__ == "__main__":
    main()
