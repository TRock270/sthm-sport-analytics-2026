# Data folder

| Folder | Content | In git? |
|---|---|---|
| `raw/` | Place the supplied file `NFL_Combine_Since_2000.xlsx` here, unchanged. Its SHA-256 is in `CHECKSUMS.sha256` and is checked by step 00 and `tests/test_raw_integrity.py`. | checksum only; the file is not redistributed |
| `external/` | Third-party data used in the analysis, each with a fetch script, URL and access date. Raw downloads that may not be redistributed go to `external/raw_downloads/` (git-ignored). | derived files only |
| `interim/` | Intermediate files written by `src/build/` scripts. Always rebuilt by `run_all.py`. | no |
| `processed/` | The analysis-ready dataset (CSV and XLSX) that the analysis reads, rebuilt by `run_all.py`. | no (player-level, not redistributed) |

Raw file facts (Phase 0 check, re-verified by `src/build/00_check_raw.py`):
- 8,968 rows x 17 columns, one sheet ("STHM Sport Analytics Competitio").
- "DNP" appears only in the six test columns; "NA" appears only in Team, Round and Pick and exactly when Drafted == "N" (3,219 rows).
- No blanks, no stray whitespace. Height and weight are whole numbers.
- Known content problems (outcome errors, duplicates, label changes): docs/data/phase0_data_audit.md.

`external/draft_match_snapshot.csv` is the one player-level file in the repository: for each row of the supplied file it holds year, name, school and position (no test results) next to the corrected draft fields (team, round, pick) from public draft records. Step 04 replays it when the nflverse download is missing or has changed since the build.

External data policy: the supplied dataset stays central; every external source is cited, and its matching, coverage and redistribution terms are in docs/logs/external_sources.md.
