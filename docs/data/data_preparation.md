# Data preparation (Phase 2, dataset v1)

Status: v1, built 2026-11-02, updated 2026-11-03 with Tom's signatures, by `python run_all.py` (steps `src/build/00`-`07`). Every number below is printed by the pipeline or read from `outputs/tables/recode_log.csv` and `outputs/tables/draft_reconciliation_by_year.csv`, except where marked "Phase 0 audit". This file feeds the README "major cleaning decisions" section and the codebook. Tags: E = evidence, A = assumption, J = judgment.

Tom signed the 23 review pairs on 2026-11-03 (21 accept, 2 reject: Tampa 2024, Jackson 2025). At the gate Claude recommended changing the Tampa case to accept after public player profiles showed that 'T.J.' stands for 'Tampa Jr.'; Tom reviewed and finally approved that recommendation (D-032, D-081), so 22 accept and 1 reject apply. The counts below include the signed pairs.

## Pipeline

| Step | Script | Output | Main checks |
|---|---|---|---|
| 00 | `00_check_raw.py` | none | raw SHA-256 unchanged; DNP only in tests; "NA" exactly when Drafted = N |
| 01 | `01_fetch_external.py` | `data/external/MANIFEST.md` | nflverse file present (download if missing); 6,901 picks 2000-2026; pinned checksum of the draft-only columns |
| 02 | `02_load_and_type.py` | `02_typed.parquet` | 8,968 rows; every source value kept as text in `*_raw`; DNP -> missing + `dnp_*`, never 0 |
| 03 | `03_crosswalks.py` | `03_crosswalked.parquet` | every raw position/school/team label maps exactly once |
| 04 | `04_reconcile_draft.py` | `04_reconciled.parquet`, review list | one-to-one matches; each pick used once; (year, pick) unique among drafted |
| 05 | `05_derived_variables.py` | `05_derived.parquet` | `player_id` unique; z-scores never defined for a DNP |
| 06 | `06_export_analysis_ready.py` | `data/processed/nfl_combine_analysis_ready.csv/.xlsx`, recode log | all 8,968 rows; byte-identical on rebuild |
| 07 | `07_build_codebook.py` | `deliverables/codebook/team_codebook.xlsx/.md` | codebook and dataset names identical, else the run fails |

Tests: `pytest -q` (50 tests: raw integrity, loader rules, crosswalk coverage, name and school keys, z-score helper, reconciliation invariants, derived flags, codebook sync).

## Conventions (J)
- Unit: one recorded player entry per Combine/pro-day year. All 8,968 rows stay in the file (Tom, 2026-11-02); analyses use `exclude_any == False` (8,963 rows).
- Each source column keeps its exact value as text in `<base>_raw` (for example `forty_yd_dash_raw` for "40-yd Dash"); the cleaned version uses the base name. The codebook has the crosswalk (R-B3).
- Missing cells in the shipped CSV/XLSX are empty. Their meaning is variable-specific (DNP, undrafted, small cell, excluded row) and stated in the codebook column `missing_convention`.

## Data-quality items and handling

| ID | Issue | Rows (v1) | Handling | Flag / variable | Sensitivity planned |
|---|---|---|---|---|---|
| DQ-01 | Drafted players coded Drafted = N | 195 rows recoded N -> Y: 176 by automatic tiers (T2 158, T3 21, minus 3 rows that were coded Y) and 19 signed review pairs | Rebuild draft fields from nflverse `draft_picks` (X-01) in tiers; raw kept; T4 only with Tom's signature | `drafted`, `team`, `round`, `pick`, `draft_match_tier`, `draft_recode_type`, `flag_draft_recoded` | raw vs corrected; without 2021 and 2023-26 |
| DQ-02 | Draft info copied between namesakes | 11 rows; 8 set to undrafted, 3 matched to their own pick (Mike Green 2000 -> #254 automatically; Derrick Johnson CB 2005 and Buster Davis WR 2007 by signed review) | A coded-Y row whose pick is taken by a better match, or whose raw team/round do not belong to that pick in that year, is a copy; it is a namesake copy if its raw team, round and pick equal a pick (any year) made by a player with the same name | `flag_name_merge_copy`, `draft_match_tier = undrafted_copy` | none (errors) |
| DQ-03 | Wrong 2026 pick numbers | 2 | Re-matched by name + school (Terrell 2 -> 48, Taylor 6 -> 202) | `flag_raw_pick_wrong`, `draft_recode_type = pick_team_or_round_changed` | none |
| DQ-04 | Duplicate (year, pick) pairs | 11 pairs in raw | Resolved by DQ-02/03; asserted unique after correction | assertion in step 04 | none |
| DQ-05 | Same person twice (D'Ante Smith 2021) | 1 | Rule: same year, name key and identical measurements; the unmatched twin is excluded | `flag_duplicate_row`, `exclude_duplicate_row` | none |
| DQ-06 | File holds participants only | all | Kept; stated as interpretation rule 1 | codebook profile | denominators from external totals if needed |
| DQ-07 | 2021 = pro-day data | 464 | Flagged; z-scores within 2021 only | `is_proday_2021` | every test result without 2021 |
| DQ-08 | DNP regimes change over time | all tests | Indicators, `n_tests_completed`, eras | `dnp_*`, `era` | MI vs indicator (Phase 4) |
| DQ-09 | Pre-2017 40-yd likely back-filled (J: inferred from the DNP pattern, the source does not say) | 664 | Flagged | `flag_forty_only_pre2017` | 40-yd results on 2017+ only |
| DQ-10 | All six tests DNP | 520 | Kept; used through indicators only | `flag_all_dnp` | all-DNP indicator in draft models |
| DQ-11 | Implausible records (2021; J: likely position or entry errors) | 4 "OL" below 260 lb (incl. Patterson mis-entry); 1 3-cone | OL rows excluded (position not trustworthy); 3-cone value kept but left out of its z-score | `flag_implausible_body`, `exclude_implausible_body`, `flag_implausible_three_cone` | none |
| DQ-12 | Extreme but plausible values | about 29 (Phase 0 audit) | Kept | none | winsorize inside models only if tails matter |
| DQ-13 | Integers stored for times; heaping | many | Converted to float; raw text kept | `*_raw` | none |
| DQ-14 | Position scheme changes | all | Three schemes from `data/reference/position_crosswalk.csv` | `position_fine/primary/coarse` | fine and coarse schemes |
| DQ-15 | CB/WR two-way player | 1 | CB / DB, flagged | `flag_two_way` | none |
| DQ-16 | Specialists | 308 | Flagged; excluded from athletic models by the analysis | `is_specialist` | include |
| DQ-17 | School label variants | 667 rows, 358 -> 302 labels | `data/reference/school_crosswalk.csv` | `school_clean`, `school_recode_reason` | none |
| DQ-18 | Many small schools | 134 schools < 5 rows | Schools are a volume tier only (D-012) | none yet | pooling / shrinkage |
| DQ-19 | Name formatting | about 300 (Phase 0 audit) | Matching keys only (suffix strip, nickname table, prefix rule); names never changed | internal keys, not shipped | none |
| DQ-20 | Re-entries and namesakes | 4 rows (Patterson 2021/2023, Turk 2020/2023) | Rule: same name key and position group within 3 years, same school or same height and weight within 5 lb | `flag_reentry` | none |
| DQ-21 | Historical franchise labels | 37 -> 32 | `data/reference/franchise_crosswalk.csv`; `team` keeps the draft-year label | `franchise_current`, `franchise_abbr` | none |
| DQ-22 | Missing-value codes | - | "NA"/"DNP" read as text; assertion before conversion | `*_raw` | none |
| DQ-23 (new) | School label disagrees with the external draft record | 48 drafted rows (42 automatic tiers + 6 signed pairs) | Flag only. Clusters look like source mapping errors (J) (Hampton -> "Kansas State" 6 + "South Carolina" 1, Northern Iowa -> "New Mexico" 6, Sam Houston State -> "SMU" 3) plus transfers (e.g., Pittsburgh vs Delaware 3; J). Only drafted rows can be checked, so `school_clean` is not recoded | `flag_school_disagrees_external` | school-tier results with and without flagged rows |

## DQ-01 reconciliation in detail

Matching keys (E): name key = letters only, lower case, suffix (Jr, Sr, II-V) removed; school key = cleaned school with "St." -> "State" and directional abbreviations expanded; nflverse college labels go through the same school crosswalk plus 12 spelling aliases (`data/reference/external_college_aliases.csv`). nflverse positions are mapped to compatible position groups (`NFLVERSE_POSITION_GROUPS` in `src/utils/config.py`; DE and LB/OLB are compatible with both DL and LB because edge rushers moved labels in 2018).

| Tier | Rule | Rows |
|---|---|---|
| T1_exact | coded Y; year + pick; name and school agree | 5,652 |
| T1_name | coded Y; year + pick; name agrees, compatible position, school label differs (DQ-23) | 42 |
| T1_school | coded Y; year + pick; school agrees, compatible position, name variant (Ziggy/Ezekiel Ansah) | 41 |
| T2 | year + full name key + school key, unique on both sides | 158 |
| T3 | year + last name + school, nickname or 3+ letter prefix first name, compatible position, unique | 21 |
| T4_signed | review pair (same year and last name with the same school or the same full name, a raw pick nobody else claims, or 1 manual case) accepted by Tom (Tampa 2024 after Claude's evidence-based recommendation, D-032 and D-081); 1 pair rejected | 22 |
| unverified_raw | coded Y, no confirming match, raw team and round agree with that year's pick (the one case, Janoris Jenkins 2012, is now T4_signed) | 0 |
| undrafted_copy | coded Y, raw draft info belongs to another player (namesake), no own pick found | 8 |
| no_match | coded N, no draft record found | 3,024 |

Effect on the drafted rate (E, `outputs/tables/draft_reconciliation_by_year.csv`): by era 65.5 % -> 66.0 % (2000-16), 59.7 % -> 61.9 % (2017-21), 64.3 % -> 71.8 % (2022-26). Largest years: 2021 +6.5 points, 2023 +10.0, 2024 +8.7, 2025 +7.0, 2026 +11.7. Recoded N -> Y rows by round: 7 / 7 / 18 / 35 / 36 / 50 / 42 (rounds 1-7), so the errors reach first-round picks (for example Fashanu 2024 #11).

What the correction cannot fix (A-04): players whose record has a name and school that the external file spells very differently and that are not on the review list; draft-day trades do not matter because `team` is the team that made the pick in the nflverse record.

## Z-scores (J, decision log)
Within `position_primary` x `year`, available cases, sign-aligned so that higher is better, excluded rows and the implausible 3-cone value left out of the reference, cells with fewer than 10 observed values left missing (`Z_MIN_CELL_N`). Over all years 836 observed test values lose their z-score because their cell is too small (TE 205, ST 194, QB 180, LB 69, WR 57, RB 55, DB 53, DL 23), plus the 1 implausible 3-cone value; no cell has zero spread (recode log rules Z-SMALL, Z-ZERO-SD, Z-THREE-CONE). In the priority era 2022-26 the loss is large for the three tests most players did not participate in: 3-cone 374 observed -> 225 z-scores, shuttle 433 -> 293, bench 372 -> 273 (40-yd, vertical, broad lose 3-4 %, almost all QB). Year-level cells use no information from other years, so they do not leak across backtest windows (D-014). Specialists get z-scores within their own cells; analyses filter `is_specialist`.

Small-cell fallback (D-034, D-040): `z_<test>_fb` equals `z_<test>` where it exists; a taken result without a position-year z-score is standardized against `position_primary` x era instead (`z_<test>_era`; `z_source_<test>` says which). The 2021 pro days form their own reference cell, so 2017-20 rows use 2017-20 only. No DNP gets a fallback value; counts per test are in the recode log (Z-FALLBACK, Z-NONE).

Common battery (D-038): `has_common_battery` is True when the 40-yd dash, vertical and broad jump are all recorded. It describes participation in the file only; the file does not say why a result is missing, and no reason is inferred.

## Redistribution (R-D3, decided 2026-11-03, D-026)
The shipped dataset contains values derived from nflverse/PFR: corrected `drafted`, `team`, `round`, `pick`, `round_slot`, `in_client_band` for matched rows and the flags built from the match. It contains no PFR career values (no AV, games, starts). This follows D-013 ("only derived columns plus a fetch script are shipped"). The review evidence with PFR player names and colleges is kept apart in `docs/data/draft_review_evidence_INTERNAL.csv` and is not part of the submission package; the pipeline reads only `data/reference/draft_overrides.csv` (our keys, the pick, the decision). `data/external/draft_match_snapshot.csv` holds the same derived draft columns per source row, keyed by our own source fields (year, first, last, school, position; no PFR names), for rebuilds without the external file.

## Gate decisions (2026-11-03)
1. Draft review pairs: signed by Tom (D-025).
2. Z-score cells: position x year with min n 10 stays primary; a pooled position x era (training window only) sensitivity is added in Phase 3 (Tom, D-025; parked in docs/logs/phase_status.md).
3. Rebuild without the live nflverse file: if the download fails or the draft-only checksum differs, step 01 writes `data/interim/01_use_draft_snapshot.txt` and step 04 replays `data/external/draft_match_snapshot.csv`. Tested 2026-11-03 with an altered external file and with a failed download: all processed files, the codebook and the tables were byte-identical to the normal build; interim parquet files differ and no review list is written in replay mode. The replay is refused if the raw file, any reference CSV, the matching code or the snapshot itself changed since the snapshot was written (Tom, D-025; hardened after the Codex review, D-030).
4. Redistribution: see the section above (Claude recommendation, reviewed and approved by Tom, D-026 and D-081).
