# STHM Sport Analytics Competition 2026: NFL college scouting priorities

Team AlphaHawk, Lehigh University (College of Business), Graduate division. Submission README (R-F2): file organization, software requirements, execution order and the major cleaning decisions.

## Project in one paragraph
I advise the GM and the director of college scouting of a contender that picks late in every round (slots 20 to 32 within each round). The question is where 100 additional scout-days a year should go. I tested whether some position groups are measured less well by the Combine, and no position ranking passed the tests I set in advance. So the recommendation has three parts. Split the days by the volume of picks in the club's range. Run the days as a randomized pilot with a decision rule signed before the first draw. Give the listed prospects who lack a common Combine test a club measurement before the final board. Everything rests on the supplied file (8,968 records, 2000-2026). The draft fields are corrected from public draft records, and every raw value is kept.

## File organization
```
.
├── run_all.py                 # rebuilds every dataset, table, figure and the codebook from the raw file
├── requirements.txt           # Python packages (minimum versions)
├── requirements-lock.txt      # exact versions that produced the submitted outputs
├── data/
│   ├── raw/                   # supplied file, never modified (SHA-256 in CHECKSUMS.sha256)
│   ├── external/              # derived external aggregates, manifests; raw downloads are git-ignored
│   ├── reference/             # crosswalks (position, school, franchise), signed draft overrides, validation files
│   ├── interim/               # rebuilt intermediate parquet files (not submitted)
│   └── processed/             # analysis-ready dataset (CSV and XLSX)
├── src/
│   ├── build/                 # steps 00-07: checks, loading, crosswalks, draft reconciliation, derived variables, export, codebook
│   ├── analysis/              # steps 10-27 and 29: models, checks, backtest, allocation, pilot simulation
│   ├── viz/                   # step 28: figures for the deck and the executive summary
│   ├── deck/                  # deck and executive-summary builds (python-pptx)
│   ├── validation/            # number trace (every displayed number vs its table), check helpers
│   └── utils/                 # paths, constants and seeds (config.py)
├── outputs/
│   ├── tables/                # every result table (CSV); each column is defined in the codebook
│   └── figures/               # PNG and SVG
├── deliverables/              # presentation and executive summary (PDF), codebook, number manifests
├── docs/                      # rules, methods, findings, logs (decisions, assumptions, external sources, AI use)
├── replication/               # independent blind replication of the core model (Phase 4, V2)
└── tests/                     # raw integrity, cleaning, model and codebook-sync tests
```
This is the README submitted with the analysis files on 2026-11-14, kept for reference. In this public repository the supplied raw file, the analysis-ready player-level dataset, the PowerPoint sources and internal process files (AI consultation packets, the AI tools' working instructions, simulated jury reviews, competition notes, talk rehearsal notes) are not included. Log and planning entries still name some of these internal paths. The AI use is fully disclosed below and in docs/logs/ai_usage_log.md.

## Software requirements
- Python 3.14.7 with the exact versions in `requirements-lock.txt` (pandas 3.0.5, numpy 2.4.6, scipy 1.18.0, statsmodels 0.14.6, scikit-learn 1.9.0, matplotlib 3.11.0). This is the environment that produced the submitted outputs, and with it two full runs give byte-identical files. `requirements.txt` gives minimum versions; the code also runs under Python 3.12.10.
- With other library versions, two tables can differ in late decimals (oof_calibration.csv at the sixth decimal; pilot_fall_calendar.csv, where one of the 200 route draws per roster year can break a tie differently). No number shown in the deck or the executive summary changes (docs/findings/2026-11-06_simplification_review.md).
- The deck and summary builds need python-pptx. Microsoft PowerPoint exports their PDFs.
- Internet is optional. Without the nflverse download, step 01 and the reconciliation replay a committed snapshot of the derived draft columns. Without a CollegeFootballData.com key, step 26 keeps its committed tables after checking their fingerprints. Steps 13, 18 and 24 read committed snapshots in data/external/ (client-band coverage, career-value cell aggregates).

## How to reproduce
```bash
python3.14 -m venv .venv && source .venv/bin/activate   # Python 3.14.7
pip install -r requirements-lock.txt
python run_all.py      # raw file -> analysis-ready dataset -> result tables -> figures -> codebook
pytest -q              # raw checksum, cleaning rules, models, codebook sync
# the two number traces need the storyline and PowerPoint sources (not in the public repo)
python -I src/validation/number_trace.py --source deliverables/presentation/storyline.md deliverables/presentation/STHM2026_AlphaHawk_Presentation.pptx
python -I src/validation/number_trace.py --manifest deliverables/executive_summary/number_manifest.csv --source deliverables/executive_summary/STHM2026_AlphaHawk_Executive_Summary.pptx
```
Fixed seeds live in `src/utils/config.py`. Two full runs give byte-identical files. A full run took 21 minutes on a laptop (28 steps, measured 2026-11-08).

## Execution order (run_all.py)
| Step | Script | What it does |
|---|---|---|
| 00 | src/build/00_check_raw.py | checks the SHA-256 of the supplied file |
| 01 | src/build/01_fetch_external.py | nflverse draft_picks present and unchanged (pinned checksum of the draft columns) |
| 02 | src/build/02_load_and_type.py | reads the xlsx as text; DNP to missing plus indicator; NA asserted against Drafted |
| 03 | src/build/03_crosswalks.py | position, school and franchise crosswalks |
| 04 | src/build/04_reconcile_draft.py | rebuilds the draft fields from public draft records; raw values kept |
| 05 | src/build/05_derived_variables.py | flags, z-scores within position and year, eras, client band |
| 06 | src/build/06_export_analysis_ready.py | writes data/processed (CSV and XLSX) and the recode log |
| 10-14 | src/analysis/10_fog_by_segment.py to 14_priority_ranking.py | pre-registered core model: separation by position group and era, checks C1 to C15, ranking |
| 15-16 | 15_takers_split.py, 16_oof_calibration.py | post hoc split by missing common tests (D-038); calibration sensitivity |
| 17-23 | 17_backtest.py to 23_robustness_scorecard.py | validation: backtest, career-outcome test, boosting ceiling, grid, DT vs EDGE, draft-page spot-check, scorecard |
| 24 | 24_allocation.py | 100 scout-days by volume, posterior intervals, tornado and grid |
| 25-26 | 25_pilot_power.py, 26_fall_calendar.py | cluster-randomized pilot simulation; fall feasibility on real schedules |
| 27 | 27_proday_check.py | web check of 40 picks against public pro-day reports (AI first pass, 8 rows re-checked by Tom) |
| 28 | src/viz/28_deck_figures.py | figures for the deck and the executive summary |
| 29 | 29_allocation_rule_check.py | proportional-rule check of the split |
| 07 | src/build/07_build_codebook.py | codebook (xlsx and md); fails if a variable lacks a definition |

Not in run_all, because they lay out deliverables and compute no number: `src/deck/build_deck.py` (deck), `src/deck/build_summary.py` (executive summary; both need the storyline and the PowerPoint sources, which are not published), `src/validation/number_trace.py` (checks every displayed number against its table). The blind replication in `replication/` is also outside run_all: `replication/output_real/` holds its stored output, and `replication/compare_to_pipeline.py` compares it with the pipeline tables.

## Data
- Supplied: `data/raw/NFL_Combine_Since_2000.xlsx` (NFL Combine Dataset, Isaak Sipple; 8,968 records, 2000-2026), SHA-256 `5849945884409c883da376e213b128e1b81f4b73e0eb768f9efe0a7842c12edd`.
- Analysis-ready: `data/processed/nfl_combine_analysis_ready.csv` and `.xlsx`, 8,968 rows, one per recorded player entry and year. No row is dropped; exclusions are flags (`exclude_*`, `flag_*`). To keep the source codes, read the files as text first: pandas `pd.read_csv(path, dtype=str, keep_default_na=False)` or `pd.read_excel(path, dtype=object, keep_default_na=False)`, R `readr::read_csv(path, na = character())`. With default settings, the 3,219 "NA" values in `team_raw`, `round_raw` and `pick_raw` (undrafted, as the source codes them) turn into generic missing values.
- Codebook: `deliverables/codebook/team_codebook.xlsx` and `.md`. It covers every dataset column, every result-table column, the crosswalks, the recode log with row counts and the external sources.

External sources (details, keys, match quality and redistribution: docs/logs/external_sources.md):

| ID | Source | Use | Shipped |
|---|---|---|---|
| X-01 | nflverse draft_picks (data from Pro-Football-Reference; nflverse data CC BY 4.0) | corrects the draft fields; career values only to validate (2000-2019 classes) | derived draft columns and cell aggregates only (Sports Reference terms) |
| X-02 | Wikipedia "<year> NFL draft" articles, pinned revisions | spot-check of the corrections (AI first pass, sample re-checked by Tom) | agreement flags and revision IDs only (CC BY-SA) |
| X-04 | reported rookie contract of the 2026 No. 1 pick | context for the break-even | one cited figure |
| X-05 | published cost figures (GSA, IRS, BTS, scouting salary sources) | scout-day budget | cited figures |
| X-06 | CollegeFootballData.com (data provided by CollegeFootballData.com) | fall-calendar feasibility | derived rows only (CFBD terms) |
| X-07 | public pro-day and Combine reports | web check of 40 picks (AI first pass, 8 rows re-checked by Tom) | codes and URLs only |

Published research and reports cited in the deliverables: Doyle et al. (2026), Langan et al. (2019), Massey and Thaler (2013), Pereles (2026), Veroniki et al. (2016), the cost sources of X-05 and four dated sources on college football changes since 2020 (slide 9); the full list is on the deck's references slide and page 2 of the executive summary.

## Major cleaning decisions
1. DNP means "result not available". It is never coded 0, and no player is dropped for it. Each test gets a `dnp_<test>` indicator (recode log M-DNP-*, 929 to 3,894 rows per test). The data does not say why a player did not take a test, and I do not guess.
2. NA in Team, Round and Pick is converted to missing only after asserting that it appears exactly when Drafted is N (3,219 rows, M-NA).
3. Draft fields are rebuilt from nflverse draft_picks (X-01), matched on year, name and school in tiers (codebook `draft_match_tier`). 195 rows coded N were drafted (D-N_to_Y), 8 rows coded Y were not (D-Y_to_N, namesake copies), and 5 picks change. 23 hard cases were signed by hand (data/reference/draft_overrides.csv). A check against pinned Wikipedia revisions (Claude compared all 40 sampled rows, Tom re-checked 10) found 0 errors in 37 corrections. Raw values stay in `*_raw`.
4. Positions: 25 raw labels map to a fine, a primary (9 groups; the analysis uses the 8 non-specialist groups) and a coarse scheme (data/reference/position_crosswalk.csv). The label changes of 2016-2024 (ILB/OLB to LB/EDGE, S to SAF, OG to G, generic OL/DL/DB) are handled there, and the other schemes serve as sensitivity checks.
5. Schools: 358 raw labels collapse to 302 (abbreviations, aliases, renames, one encoding error); franchises: 37 labels to 32 current franchises.
6. 2021 holds pro-day results (no Combine). Z-scores are computed within 2021 only (`is_proday_2021`), and a sensitivity check drops 2021 (check C12 in fog_checks.csv).
7. No row is deleted. Five rows are excluded from every analysis by flag: one duplicated person (`exclude_duplicate_row`, 1 row) and four OL rows under 260 lb (`exclude_implausible_body`, 4 rows); `exclude_any` marks all five. The 308 specialists (`position_primary` ST) stay in the dataset but are outside the model sample. Other flags only mark rows, which stay in the analysis: 520 rows with all six tests DNP (291 drafted in the raw file, 313 after the correction), 4 re-entries and one implausible 3-cone value (left out of its z-score). Each rule is a condition on substantive variables with a row count in outputs/tables/recode_log.csv (63 rules).

## Where each claim comes from
- Deck: `deliverables/presentation/number_manifest.csv` maps every number on slides S1 to S10 to a table, column and filter. Executive summary: `deliverables/executive_summary/number_manifest.csv`. `number_trace.py` recomputes each number and checks that it appears in the file.
- Findings: docs/findings/phase3_core_findings.md (core model), phase4_validation_findings.md (validation), phase5_recommendations.md (priorities, pilot, cost).
- Methods in plain words: docs/methods/methods_explained.md; pilot: docs/methods/pilot_design.md; implementation: docs/methods/implementation_plan.md.
- Decisions, assumptions and AI use: docs/logs/decision_log.md, assumptions_register.md, ai_usage_log.md.

## Generative AI disclosure
AI supported brainstorming, coding and editing. Tom reviewed every option and made every analytical and organizational decision. Every AI output was verified before use: code was run and checked against the data, numbers were recomputed from the project tables, and references were resolved through Crossref. Other AI tools received the schema, aggregates, method descriptions and code. Raw data rows were never shared. Small logged exceptions (12 college spellings, one count from the external draft file and one per-player fact in a school-crosswalk note in the first Codex packet; one match statistic in an early DeepSeek packet; one Codex documentation pass inside the full repository) are recorded in docs/logs/ai_usage_log.md (AI-017, AI-083), which has one row per substantive contribution. No outside person or expert, including faculty advisors, took part in the analysis or its interpretation. External data, published research and AI tools were used as the case allows and are disclosed here and in the codebook.

| Tool | Purpose | Substantive contribution | Verification |
|---|---|---|---|
| Claude (Opus 5.5, Claude Code) | coding, analysis runs, drafting, internal review agents, literature and source research (web search, Crossref) | pipeline and analysis code, drafts of method notes, deck and summary text, simulated judge panels, red-team and rules audits | code run end to end with tests; every number traced to a table; references resolved through Crossref; Tom reviewed and approved all text |
| Claude (Sonnet 5.5 subagents with web search, Claude Code) | pro-day look-ups | first pass of all 40 pro-day rows: codes, source URLs, notes (AI-095) | protocol fixed before the look-up (D-086); Tom re-checked 8 random rows |
| Claude (claude.ai, Research mode) | research brief | scouting operations and cost per scout-day (AI-062) | each figure traced to its primary source (X-05) |
| DeepSeek | blind ideation, methods red team, judge panels | strategy directions, missing-data threats, competing explanations, deck scores | each claim checked against the data or sources before adoption (docs/logs/ai_usage_log.md) |
| Qwen | blind ideation, football check of crosswalks, judge panels | position-crosswalk rules, structural changes 2000-2026, deck scores | as above |
| Codex | code review, blind replication, documentation pass | review of the cleaning code; independent replication of the core model; one repository-wide documentation consistency pass (AI-083) | findings re-run on the data; replication compared in replication/compare_to_pipeline.py |
| ChatGPT | plain-language pass on the talk, deck jury | wording suggestions, deck scores | every number came back from the project tables; each point checked against the deck |
| Grok | deck jury | deck scores and Q&A questions | each point checked against the deck and the tables |
| Gemini | research brief | scouting operations and cost per day | cost sources cited and checked (X-05) |

## Limitations
- The data covers recorded Combine and pro-day participants, not every draftable college player.
- Draft selection and draft position are club choices. They do not measure NFL performance, career value or scouting efficiency, and the drafting team shows a selection, not how much anyone scouted.
- The data holds no scouting spend, current coverage, roster needs, contracts or careers. Assumptions A-01 to A-15 (docs/logs/assumptions_register.md) bridge these gaps.
- All findings are associations. Relationships change across eras and position groups. The pilot is a proposed test, not a finding.
