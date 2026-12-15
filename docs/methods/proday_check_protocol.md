# Pro-day hand check: protocol (D-085 item 7, X-07)

Status: fixed 2026-11-06 before the first lookup (D-086). First pass by Claude done 2026-11-06 (all 40 rows); second check by Tom on the 8 second_check rows done 2026-11-07 (6 of 8 agree; rows 28 and 29 resolved to the first-pass codes, see the note column), so step 27 reports `complete`. The second check changed no code, so every share stays as in the first pass.

## Why

S4 says that 38.5% [33.9, 43.4] of the 400 client-band picks of 2022-26 miss at least one of the three common tests in the supplied file (takers_share.csv). A scout will ask whether those numbers exist somewhere else. This check counts how often a public page gives the missing number from the draft-year pro day or Combine. The answer decides how P5 is worded: collect public numbers first, or measure the players.

## Sample

40 of the 78 client-band picks of 2025 and 2026 in the analysis sample whose file record lacks the 40-yd dash, vertical jump or broad jump (cfg.PRODAY_SEED, src/analysis/proday_sample.py). The sheet is data/reference/validation/proday_check.csv, written by src/validation/proday_template.py. 2025 has 25 sampled rows, 2026 has 15.

## Rules for each row

1. Work in check_order (1, 2, 3, ...). You can stop at any row k: rows 1 to k are still a random subsample. Target 40 rows, minimum 20.
2. Search the web for `<first_raw> <last_raw> <school_raw> pro day`, and if needed `<first_raw> <last_raw> <year> combine results`. Read the first page of results. Spend at most 5 minutes per row.
3. Use school athletics pages, NFL.com and club pages, and news reports that state the number. Do not use Pro-Football-Reference or other Sports Reference sites: their terms bar using the data to prompt AI models, and Claude reads this sheet. Databases that compile testing numbers across many players (for example MockDraftable or RAS sites) are not on the list either: the check asks what reports of the event itself say.
4. A test counts as found only if the page gives a number for that player and that test from the draft-year spring (January to April): `pro_day` for a school pro day, `combine` for the Combine. A range or a description ("ran in the low 4.5s") does not count. Neither does a number from another event (all-star game, private workout, high school).
5. Fill every test column that does not say `n/a` with `pro_day`, `combine` or `not_found`. `public_report` is `yes` if any public page reports that player's testing that spring, even without the missing tests, otherwise `no`. `source_url` is the one page with the most missing numbers (empty when `public_report` is `no`). `checked_by` is `Tom` or `Claude`, `checked_on` the date (YYYY-MM-DD). Use `note` for doubts such as namesakes or conflicting numbers.
6. Never type the numbers into the sheet. The sheet ships with the submission. The numbers stay on the source pages.
7. The 8 rows with `second_check = True` are repeated by the other person: Tom checks them if Claude did the first pass, and Claude checks them if Tom did. `second_check_result` is `agree` when the three test codes and `public_report` match, otherwise `disagree`, with a note that gives the resolution.
8. Run `python src/analysis/27_proday_check.py` after filling. It rejects skipped rows, missing URLs and invalid codes. `python run_all.py` runs it as step 27.

## How the result is read (fixed now)

The primary measure is `all_missing_found`: the share of checked rows where every missing common test has a public number.

- Lower Wilson bound above 0.5: the gap is mostly in the supplied file. S1 and S4 say "the supplied file misses", and P5 starts with collecting the public pro-day numbers before the club measures the rest.
- Upper Wilson bound below 0.5: most of the gap is also missing in public reports. P5 stays as it is: the club measures these prospects.
- Interval contains 0.5: the deck reports the share with its interval and keeps both steps in P5.

`combine_number_found` is a check on the file itself: a public Combine number where the file has DNP points to a gap in the source file, not in the player's testing.

The check says nothing about the players. The file does not say why a result is missing, and a public report does not say it either.

## Application notes from the first pass (2026-11-06)

The first pass hit four cases the rules above leave open. Claude applied these defaults; Tom approved all four unchanged on 2026-11-07, with his second check.

1. Evidence for `pro_day` or `combine`: the number for that player and test is on a page that was opened, or in a verbatim quote of that page in the search index (rows 12 and 27, where the page blocked direct reading). A paraphrased search summary, a page that could not be opened and the database sites of rule 3 do not count; such claims go in the note.
2. `public_report` is `yes` only when a page read gives at least one test result of that player from that spring, any test (bench and shuttle included). A page that only mentions attendance, height and weight, position drills or an injury is `no`.
3. An individual pro day held at the school (row 40) counts as `pro_day`. A club workout or a private session elsewhere does not.
4. When a page gives the number but the event is unclear (row 19), the code is `pro_day` and the note says so, so that `combine_number_found` does not claim a gap in the file on weak evidence.

Some results pages were blocked (Eleven Warriors, On3), so a `not_found` can also mean the page could not be read. Counting every claim on an allowed site that the pass could not verify (rows 20, 29 and 37, all three in the second check) raises `all_missing_found` from 7 to 10 of 40, upper Wilson bound 0.40, so the reading does not change.
