---
paths:
  - "R/**"
  - "**/*.R"
  - "**/*.Rmd"
  - "**/*.qmd"
---
# R and Shiny rules

- R is optional in this project (decision D-002). Use it where it is clearly better (e.g., a Shiny decision tool, lme4/brms models) and keep the data pipeline in Python.
- Paths with `here::here()`, never `setwd()`. Read raw data only through the processed outputs (`data/processed/`); a Shiny app never re-implements cleaning or analysis logic, it only displays results produced by the pipeline.
- If R reads the raw xlsx for a check: `readxl::read_excel(path, na = character())` so "NA" and "DNP" stay strings.
- tidyverse style, pipes, named arguments for clarity. Record package versions with `sessionInfo()` output in `R/SESSION_INFO.txt` before the freeze.
- Any R script that produces a result used in a deliverable must be called from `run_all.py` (via `Rscript`) or documented in the README execution order.
