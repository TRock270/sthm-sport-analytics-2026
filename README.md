# Where should an NFL club send 100 more scout-days?

Graduate Champion of the 4th STHM Sport Analytics Competition at Temple University (Philadelphia, November 17, 2026). I entered alone as team AlphaHawk for Lehigh University's College of Business and competed against teams of four. The award went to the highest score in the competition. Teams came from Kutztown, Lehigh, Temple, Delaware and Widener, and presented to a panel of academic and industry judges.

<p align="center">
  <img src="docs/img/presenting_at_temple.jpg" height="320" alt="Tom Sickert presenting the recommendation at Temple University, Nov 17, 2026">
  <img src="docs/img/graduate_champion_certificate.jpg" height="320" alt="Certificate: Temple University Sport Analytics Competition, 2026 Graduate Champion, for the highest score in the competition">
</p>

This repository holds the full analysis behind that win: a pipeline that rebuilds every number in the deck from the raw file, the tests and checks around it, and the submitted deck and executive summary.

[Presentation (PDF)](deliverables/presentation/STHM2026_AlphaHawk_Presentation.pdf) · [Executive summary (PDF)](deliverables/executive_summary/STHM2026_AlphaHawk_Executive_Summary.pdf) · [Codebook](deliverables/codebook/team_codebook.md) · [Methods in plain words](docs/methods/methods_explained.md)

## The case

Temple's School of Sport, Tourism and Hospitality Management released the case on November 2 and wanted the submission by November 15: two weeks, in the middle of the semester. Each team acted as scouting consultants for an NFL club that picks late in every round. The general manager and the director of college scouting had 100 additional scout-days a year and wanted to know where to spend them. The data was a file of 8,968 NFL Combine and pro-day records from 2000 to 2026. The submission was a slide deck, a one-page executive summary, a cleaned dataset with a codebook, and reproducible code. At the event each team had 12 minutes to present and 8 minutes of questions from the judges.

## What I recommended

I tested whether some position groups are measured worse by the Combine than others, with the tests and pass criteria written down before I ran them. No position ranking passed, so I did not recommend one.

So the recommendation had three parts:

1. Split the 100 days by how many picks the club actually makes at each position in its draft range (chart below).
2. Run the days as a randomized pilot, with a keep-or-stop rule signed before the first draw, so the club finds out whether extra scouting pays.
3. Measure the prospects the public data misses. Among picks in the club's range, the share with no 40-yard dash, vertical or broad jump on record went from about 22% (2000 to 2016) to 38.5% (2022 to 2026). The club should get those numbers itself before the final board.

<p align="center">
  <img src="outputs/figures/deck_s6_scout_days.png" width="48%" alt="Additional scout-days per year by position group, with 95% intervals">
  <img src="outputs/figures/deck_s4_missing_common_tests.png" width="48%" alt="Share of picks in the club's range missing a 40, vertical or broad jump, 2000 to 2026">
</p>

## How the analysis is built

- One command, `python run_all.py`, runs 28 steps from the raw file to the analysis-ready dataset, all result tables, the figures and the codebook. Seeds are fixed, and two full runs give byte-identical files.
- The core model and its checks (C1 to C15) were pre-registered in [docs/methods/method_spec.md](docs/methods/method_spec.md) before the first result. Validation added a backtest, a career-outcome test, a gradient-boosting ceiling, a grid of position schemes and multiple imputation ([robustness scorecard](outputs/robustness_scorecard.md)).
- The supplied file had drafted players coded as undrafted. I rebuilt the draft fields from public nflverse records (195 rows corrected from N to Y, 23 hard cases signed by hand) and kept every raw value next to the corrected one. A spot check against pinned Wikipedia revisions found 0 errors in 37 corrections.
- An independent blind replication of the core model, written from a spec without seeing my code, matches the pipeline ([replication/](replication/)).
- The pilot is simulated as a cluster-randomized trial on the real 2022 to 2026 rosters, with power, error rates of the decision rule and a fall travel calendar built from real college game schedules.
- [src/validation/number_trace.py](src/validation/number_trace.py) checks every number shown on the slides and in the summary against its result table: 225 numbers in the deck, 140 in the summary, 0 mismatches at submission.
- 192 pytest tests cover the raw checksum, cleaning rules, models and the codebook sync.

Stack: Python (pandas, NumPy, SciPy, statsmodels, scikit-learn, matplotlib, python-pptx), pytest.

## Repository map

```
run_all.py           rebuilds everything from the raw file (28 steps)
src/build/           checks, loading, crosswalks, draft reconciliation, derived variables, codebook
src/analysis/        models, checks, backtest, allocation, pilot simulation
src/viz/             figures for the deck and summary
src/validation/      number trace and check helpers
src/deck/            deck and summary layout (python-pptx)
outputs/tables/      every result table (CSV), each column defined in the codebook
outputs/figures/     PNG and SVG
deliverables/        submitted deck and executive summary (PDF), codebook, number manifests
docs/methods/        method spec, allocation spec, pilot design, methods in plain words
docs/findings/       findings of the core model, validation and recommendations
docs/logs/           decision log, assumptions register, external sources, AI use
replication/         blind replication and its comparison with the pipeline
tests/               pytest suite
.claude/             Claude Code setup: reviewer agents, skills, rules, hooks
```

## Reproducing it

The competition dataset (NFL Combine Dataset by Isaak Sipple, as supplied by the organizers) is not redistributed here, and neither is the analysis-ready dataset built from it. The only player-level file is `data/external/draft_match_snapshot.csv` (year, name, school, position and the corrected draft result per row, no test results), which lets step 04 run when the public draft data has changed.

```bash
python3.14 -m venv .venv && source .venv/bin/activate   # also runs under Python 3.12
pip install -r requirements-lock.txt
# put the supplied NFL_Combine_Since_2000.xlsx into data/raw/
python run_all.py   # step 00 checks the file against data/raw/CHECKSUMS.sha256
pytest -q
```

Without the raw file, the tests that need it are skipped and the committed tables and figures stay as they are. nflverse has updated its draft file since the build, so step 01 notices the change and step 04 replays the committed snapshot of the draft columns; a run on 2026-12-15 reproduced every result table (one calibration table differs in the sixth decimal) and figures with identical pixels. A full run takes about 21 minutes on a laptop. Step 26 uses a free CollegeFootballData.com key from `.env`; without it the committed tables are kept. The full technical submission README is in [docs/SUBMISSION_README.md](docs/SUBMISSION_README.md).

## Data sources and licenses

- nflverse draft picks (data from Pro-Football-Reference; nflverse data CC BY 4.0): only derived draft columns and cell aggregates are included.
- Wikipedia "<year> NFL draft" articles (CC BY-SA), pinned revisions: only agreement flags and revision IDs.
- Data provided by CollegeFootballData.com: only derived rows.
- Public pro-day reports: codes and URLs only.

Details, match rates and redistribution terms are in [docs/logs/external_sources.md](docs/logs/external_sources.md). The code is MIT licensed (see [LICENSE](LICENSE)); data and figures follow the terms of their sources.

## Use of AI

I used AI tools (mostly Claude Code, plus other models for blind ideation, red-teaming and code review) for coding, drafting and review. I made the analytical decisions, every number was recomputed from the project tables, and references were checked through Crossref. How I set up Claude Code with phases, gates and read-only reviewer agents is in [docs/AI_WORKFLOW.md](docs/AI_WORKFLOW.md). Each substantive contribution is logged in [docs/logs/ai_usage_log.md](docs/logs/ai_usage_log.md). The logs name some internal working files (AI consultation packets, rehearsal notes, competition notes) that are not part of this public repository.

## About me

Tom Sickert. Fulbright Scholar in Lehigh University's M.S. in Business Analytics & AI (fall 2026), and Industrial Engineering (Dipl.-Wi.-Ing.) at TU Dresden. Before that I worked in battery production at Mercedes-Benz, industrial asset analysis and a pharmacy data migration.

[LinkedIn](https://www.linkedin.com/in/sickerttom/) · [GitHub](https://github.com/TRock270)
