# Phase 0 data audit: NFL_Combine_Since_2000.xlsx

Status: preliminary. Produced on Nov 2, 2026 by a Claude data-audit subagent (script `phase0_audit/audit.py`, tables in `phase0_audit/tables/`), with DQ-01 re-checked against nflverse (see "Verification addendum"). Everything here must be re-derived by repo code in Phase 2 before it appears in a deliverable. Row numbers are Excel rows (header = row 1). The raw file was only read.

## Verification addendum (main session, nflverse check)

DQ-01 was first found by comparing missing pick numbers with draft lists that an LLM-based reader pulled from Wikipedia/PFR pages (`phase0_audit/ext_lists/`). It was then re-checked with the nflverse `draft_picks` release (6,901 picks 2000-2026; per-year totals match official draft sizes):
- Strict match (season + normalized full name + school, PFR school labels identical in both files): 145 raw rows coded `Drafted = N` belong to drafted players. By year: 2000 1, 2002 1, 2004 1, 2008 1, 2011 1, 2015 1, 2016 1, 2017 2, 2018 3, 2019 1, 2021 29, 2023 31, 2024 16, 2025 23, 2026 33.
- A looser match (season + last name + school) adds about 44 candidates, many of them real nickname cases (e.g., "Olumuyiwa" vs "Olu" Fashanu, "Mookie" vs "Michael" Moore, "Dez" vs "Dezmin" Lewis) but also false positives (teammates with the same last name, e.g., Jarvis Jones and Abry Jones, Georgia 2013). Realistic total: about 150-175 rows. Exact reconciliation is Phase 2 work with hand review.
- Confirmed by direct lookup in the raw file: Olumuyiwa Fashanu (2024, real #11), Byron Murphy II (2024, #16), Chop Robinson (2024, #21), Will McDonald IV (2023, #15), KC Concepcion (2026, #24), Asante Samuel Jr. (2021, #47), D'Ante Smith (2021, #139) are all coded N.
- Name-only matching is not safe: namesakes exist in the same year (Alex Smith QB #1 and TE #71 in 2005; Byron Young 2023 x2; Robert Griffin 2012).
- Script: `phase0_audit/verify_dq01_nflverse.py` (inputs: raw xlsx, nflverse combine.csv, draft_picks.csv).

## Summary table

| ID | Issue | Rows | Severity | Proposed handling | Sensitivity check |
|---|---|---|---|---|---|
| DQ-01 | Drafted players coded Drafted=N (Team/Round/Pick NA) | >= 145 (strict), ~150-175 realistic; concentrated 2021, 2023-2026; includes first-round picks | Critical | Rebuild draft fields from nflverse, keep raw columns, flag | Yes |
| DQ-02 | Draft info copied between same-name players | 11 | High | Recode after verification, flag | Yes |
| DQ-03 | Wrong overall pick numbers (2026) | 2 | High | Recode | No |
| DQ-04 | Duplicate (Year, Pick) pairs and round/pick order breaks | 11 pairs; 3 culprit rows | High (explained by DQ-02/03) | Resolve via DQ-02/03; assert uniqueness | No |
| DQ-05 | Duplicate person (D'Ante Smith 2021) | 1 | High | Exclude copy | No |
| DQ-06 | File holds Combine/pro-day participants only (about 83 % of actual picks) | whole sample | High (interpretation) | Keep, document; external totals as denominators | Yes |
| DQ-07 | 2021 = pro-day data | 464 | High | Flag; standardize within position x year | Yes |
| DQ-08 | DNP rates change structurally over time | all tests | High | Era effects, missingness indicators | Yes |
| DQ-09 | Pre-2017 40-yd almost never missing (likely back-filled) | 664 rows with only a 40 | Medium-high | Flag | Yes |
| DQ-10 | All six tests DNP; DNP carries information | 520 (291 drafted) | Medium-high | Keep, flag; exclude only from test-based models | Yes |
| DQ-11 | Implausible values (likely errors, all 2021) | 6 | Medium | Set to missing or exclude | No |
| DQ-12 | Extreme but plausible values | ~29 | Low | Keep; winsorize only inside models | Yes |
| DQ-13 | Precision, storage and heaping | many | Low | Convert to float, document | No |
| DQ-14 | Position label scheme changes over time | all | High | Crosswalk (primary + sensitivity) | Yes |
| DQ-15 | CB/WR label (Travis Hunter) | 1 | Low | Recode to CB/DB, flag | No |
| DQ-16 | Specialists with athletic tests | 308 (202 with a test) | Medium | Exclude from athletic models | Yes |
| DQ-17 | School name variants | 82 labels / 667 rows | Medium | Crosswalk | No |
| DQ-18 | Many schools with few records | 134 cleaned schools < 5 rows | Medium | Pool, shrink, or use conference/region | Yes |
| DQ-19 | Name formatting inconsistencies | ~300 | Medium (for joins) | Normalized name key + nickname table | No |
| DQ-20 | Same-name rows, re-entries, father/son; no player ID | 133 names | Medium | Build player_id, flag re-entries | No |
| DQ-21 | Historical franchise labels | 37 labels -> 32 franchises | Low | Crosswalk | No |
| DQ-22 | Missing-value codes (check passed) | - | Info | Keep NA/DNP as strings on import | No |

## A. Draft fields

DQ-01 Drafted players coded as undrafted. Inside the file the coding is consistent (every Drafted=N row has NA in Team, Round, Pick). Against external draft lists many real draftees are present but coded N. Likely cause: the source joined draft results by name and school and missed nicknames (Olumuyiwa/Olu, Theodore/Theo, Kaitori/KT, Labbeus/LT, Re'Mahn/Ray, Jam/Jamarion), suffixes (Samuel vs Samuel Jr., Brown vs Brown IV) and the "St." school abbreviations used from 2021. Effect on raw drafted rates (preliminary): 2021 41.6 % -> about 48 %, 2023 60.2 % -> about 70 %, 2024 65.7 % -> about 71-74 %, 2025 65.3 % -> about 72 %, 2026 61.2 % -> about 72 %. The misses cluster by year, name format and school label, so they bias any draft-outcome model and any trend over time. Handling: rebuild Drafted/Team/Round/Pick for all years from nflverse `draft_picks` (join on normalized name + cleaned school + year, hand-review the rest), keep raw columns, add `flag_draft_recoded`. Sensitivity: raw coding vs corrected vs corrected without 2021 and 2023-2026.

DQ-02 Draft info copied between same-name players (11 rows). The source attached draft results by name and ignored the year.

| Row | As recorded | Draft info carried | Where it belongs | Proposed fix |
|---|---|---|---|---|
| 116 | Mike Green S NW State (LA) 2000 | TEN 7/213 | row 118 Mike Green FB Houston | CHI 7/254 |
| 157 | Eric Johnson S Yale 2000 | SF 7/224 | 2001 pick #224 | undrafted for 2000 or mis-yeared row; verify |
| 314 | Jack Williams S Azusa Pacific 2000 | DEN 4/119 | row 2921 (2008) | undrafted |
| 362 | Chris Brown OT Georgia Tech 2001 | TEN 3/93 | row 993 (2003) | undrafted (verify) |
| 945 | Jeff Webb P Vanderbilt 2002 | KC 6/190 | row 2248 (2006) | undrafted (verify) |
| 1606 | Travis Wilson FB Kansas State 2004 | CLE 3/78 | row 2267 (2006) | undrafted (verify) |
| 1784 | Derrick Johnson CB "Texas" 2005 | KC 1/15 | row 1785 OLB Texas; the CB attended Washington | fix school, verify draft |
| 2354 | Buster Davis WR "Florida State" 2007 | ARI 3/69 | row 2357 ILB FSU; the WR was LSU, SD 1/30 | school LSU, SD 1/30 |
| 3312 | Chris Carter WR UC Davis 2010 | PIT 5/162 | row 3635 (2011) | undrafted (verify) |
| 4201 | Phillip Thomas S Syracuse 2012 | WAS 4/119 | row 4519 (2013) | undrafted (verify) |
| 4305 | Mike Edwards CB Hawaii 2013 | TB 3/99 | row 6311 (2019); causes the 2013 R3/R4 overlap | undrafted (verify) |

DQ-03 Wrong 2026 pick numbers: row 8933 Avieon Terrell (ATL, R2) has Pick 2, really 48; row 8932 Logan Taylor (LAC, R6) has Pick 6, really 202. Both confirmed by the nflverse check.

DQ-04 Duplicate (Year, Pick) pairs: 2000 #213 and #224, 2001 #93, 2004 #78, 2005 #15, 2007 #69, 2010 #162, 2012 #119, 2013 #99, 2026 #2 and #6. DQ-02 explains 9, DQ-03 explains 2. Only 3 rows break round order (4305, 8933, 8932). Rounds 1-7, picks 1-262. Add an assertion that (Year, Pick) is unique after the fixes.

DQ-05 Rows 7264 (D'Ante Smith OL East Carolina) and 7265 ("DAnte Smith" LB Arizona) have identical measurements. The real D'Ante Smith was drafted by Cincinnati at #139. Exclude row 7265, recode row 7264.

DQ-06 Coverage: distinct picks present cover about 83 % of actual selections (74-90 % by year). Non-invited draftees are absent (e.g., five 2021 first-rounders). "Drafted" therefore means "drafted, given Combine/pro-day participation" (interpretation rule 1).

## B. Tests and missingness

DQ-07 2021 pro days: 464 rows (others average 327), 104 schools, generic labels (OL 64, DB 59, LB 42, DL 38). More tests completed than other years (3-cone 75 % vs 56 %). Drafted players test better than in Combine years (DL 40-yd median 4.77 vs 4.90 s; OL 5.12 vs 5.22 s), which fits the pro-day timing literature (pro-day 40 times about 0.04-0.08 s faster). Handling: `is_proday_2021` flag, standardize within position x year, re-run every test-based result without 2021.

DQ-08 DNP regimes:

| Period | 40-yd | Vertical | Bench | Broad | 3-cone | Shuttle | All six done |
|---|---|---|---|---|---|---|---|
| 2000-16 | 0-3 % | 16-34 % | 22-46 % | 17-33 % | 24-43 % | 22-43 % | 46.8 % |
| 2017-21 | 15-22 % | 14-26 % | 24-36 % | 17-29 % | 25-54 % | 23-53 % | 44.7 % |
| 2022-26 | 28-40 % | 28-40 % | 68-81 % | 29-45 % | 72-84 % | 69-81 % | 5.0 % |

QBs almost never bench (94-100 % DNP). In 2022-26 OL bench DNP is 89 % and RB 3-cone DNP 93 %. First-round picks skip more than others (2022-26 bench 82 % vs 76 %). Complete-case analysis on all six tests after 2021 keeps only 5 % of rows: use per-test available cases plus DNP indicators and `n_tests_completed`.

DQ-09 Pre-2017 40-yd looks back-filled: 40-yd DNP is 0-3 % per year through 2016, then 17.4 % in 2017 while other tests barely move; 664 pre-2017 rows (12 %) have only a 40 time; 81 % of kickers/punters have a 40 before 2017 (26 % and 11 % later); times ending in .x0/.x5 are over-represented in 2000-07. Flag `flag_forty_only_pre2017`; sensitivity: 40-yd analyses on 2017+ only.

DQ-10 All six tests DNP: 520 rows (291 drafted, 414 non-specialists). Per year 0-10 (2000-16), 19-40 (2017-22), 56/64/84/85 (2023-26). Share of first-round picks with no test: 0.6 % (2000-16), 11.7 % (2017-21), 29.6 % (2022-26). Keep the rows (outcome, position, school, height, weight are observed), exclude them only from test-based models, flag `flag_all_dnp`, and test an all-DNP indicator in draft models.

DQ-11 Likely errors (all 2021): row 7203 Jarrett Patterson OL 66 in / 195 lb (his real entry is 2023, row 7895); rows 6942, 7050, 7347 "OL" at 194-254 lb (probably wrong position); row 6901 Calvin Ashley 3-cone 7.00 with 5.10 shuttle (set 3-cone to missing); row 7265 (DQ-05). No value is outside physical bounds.

DQ-12 About 29 extreme but real values (e.g., Jason Peters TE 336 lb, Paea 49 reps, Byron Jones 147 in broad jump). Keep; winsorize within position x era only inside models if tails matter.

DQ-13 Integers stored for some times (40-yd 68 values, 3-cone 110, shuttle 56): convert to float. Heaping at round values (3-cone 7.00 appears 95 times vs 39-56 for neighbors). Height whole inches only.

## C. Positions

DQ-14 Scheme changes: 2018+ ILB/OLB become LB and EDGE appears; 2019-2020 mostly generic OL/DL/LB; 2021 generic labels mixed with specific ones; 2023 DB means safeties; S -> SAF and OG -> G from 2024. DE averages 269 lb and EDGE 254 lb in overlapping years, and 3-4 edge rushers were labeled OLB before 2018, so the DL/LB boundary moves in 2018. Proposed crosswalk (`phase0_audit/tables/position_crosswalk.csv`):

| Scheme | Groups | Use |
|---|---|---|
| primary (recommended) | QB, RB (incl. FB), WR, TE, OL, DL (incl. EDGE), LB, DB, ST | main analysis, consistent across all years |
| fine | original labels where they exist (CB, S, OT, G, C, DT, DE, EDGE, ILB, OLB, ...) | valid for 2000-17 and 2022-26 only |
| coarse | QB, OFF_SKILL, OL, FRONT7 (DL + EDGE + LB), DB, ST | sensitivity check for the 2018 DL/LB boundary |

DQ-15 Row 8457 "CB/WR" is Travis Hunter (2025, drafted #2): recode to CB/DB, flag two-way.

DQ-16 308 K/P/LS rows, 202 with at least one test: flag `is_specialist`, exclude from athletic and draft models (sensitivity: include).

## D. Schools

DQ-17 358 raw labels -> about 302 cleaned (82 labels, 667 rows recoded; `phase0_audit/tables/school_crosswalk.csv`). "X St." abbreviations appear only from 2021, which splits schools across years ("Ohio State" vs "Ohio St."). "Boston Col." 76 rows vs "Boston College" 1. Aliases: UAB ("Ala-Birmingham"), UCF, UTEP, UTSA, Louisiana-Monroe, Southern Miss, Middle Tennessee, Miami (OH), and more. "Miami" from 2020 is Miami (FL). One garbled en dash (row 7156, Wisconsin-Whitewater). Keep `School` raw, add `school_clean` and a reason column.

DQ-18 After cleaning: 134 schools with < 5 rows (250 rows), 69 with 5-19 (575 rows), 99 with 20+ (8,143 rows). Pool small schools, use conference/region, or shrink rates.

## E. Names

DQ-19 Suffixes appear only from 2014 (97 rows); initials "D.J." style (mostly to 2021) vs "DJ" (2015+); one dropped apostrophe ("DAnte"); nickname vs formal first names (see DQ-01). Build `name_key` (lower-case letters, suffix stripped) plus a nickname table.

DQ-20 Same-name pairs within a year: 12 (8 different real players, 4 errors). Across years: 133 names, mostly namesakes (Josh Allen QB 2018 and EDGE 2019). Same person entered twice: Michael Turk (P, 2020 and 2023), Jarrett Patterson (2021 and 2023). Father/son pairs: Stanford Samuels (2004/2020), Mario Edwards / Mario Edwards Jr. Never de-duplicate on name alone; create `player_id` and `flag_reentry`.

## F. Teams and codes

DQ-21 Oakland Raiders -> Las Vegas Raiders (2020); San Diego Chargers -> Los Angeles Chargers (2017); St. Louis Rams -> Los Angeles Rams (2016); Washington Redskins / Washington Football Team -> Washington Commanders. The 2020 draft is labeled "Washington Football Team" although the rename came in July 2020 (harmless). Houston Texans start in 2002. Crosswalk: `phase0_audit/tables/franchise_crosswalk.csv`.

DQ-22 DNP counts: 40-yd 929, vertical 2,178, bench 3,573, broad 2,288, 3-cone 3,894, shuttle 3,741. "NA" appears only in Team/Round/Pick, exactly when Drafted = N (3,219 rows). Pandas defaults would silently turn "NA" into NaN.

## Columns and flags to add in Phase 2 (proposal)
school_clean, position_fine, position_primary, position_coarse, franchise_current, franchise_abbr, name_key, player_id, is_proday_2021, era, n_tests_completed, dnp_<test>, flag_draft_recoded, flag_name_merge_copy, flag_duplicate_row, flag_forty_only_pre2017, flag_all_dnp, flag_implausible_<measure>, is_specialist, flag_two_way, flag_reentry. Exclusion candidates: rows 7265 and 7203 (with rule-based justification).
