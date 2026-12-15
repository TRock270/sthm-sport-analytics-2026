---
paths:
  - "**/*.py"
  - "**/*.ipynb"
---
# Python rules (based on the LeDataSciFi golden rules, Lehigh FIN 377)

- Plan first: write the steps as comments (pseudocode), then fill in code. One script per pipeline step, numbered in execution order (`src/build/01_...py`), registered in `run_all.py`.
- Relative paths only, via `src/utils/paths.py`. No absolute paths, no `os.chdir`.
- Method chains for pandas work: `(df.query(...).assign(...).groupby(...).agg(...))`. Use `.assign()` and `.rename()`; avoid `inplace=True`.
- No magic numbers: thresholds, periods, seeds and lists live in `src/utils/config.py` and are imported.
- DRY: write a function only when it removes repetition or makes the code clearer. Test such functions in `tests/` on small inputs with known answers.
- Self-documenting names; dataframes are named after their unit (`player_year_df`, `position_era_df`).
- Comments explain why (source, intentional choice), not what.
- Format with Black (line length 100). Keep imports at the top.
- Regression and model language: "is associated with". No causal words for findings from this data (case rule: never present historical association as proof of causation or future success).
- Machine learning: split before EDA on the modeling sample, preprocessing inside a sklearn Pipeline, never fit on test data, compare against a dummy baseline, and be suspicious of results that beat published benchmarks by a lot (e.g., combine-only AUC for drafted vs undrafted is about 0.6-0.72 in Zhao et al. 2025).
- Notebooks are for exploration. Anything a result depends on moves into a script. A notebook that is kept must run top to bottom after "Restart and Run All".
- Plots: labels instead of legends where possible, meaningful sort order, shared axes for comparisons, no pie charts, no 3D, no dual y-axes, show uncertainty (intervals or n).
