---
paths:
  - "data/**"
  - "src/**"
  - "notebooks/**"
  - "R/**"
  - "tests/**"
---
# Data handling rules (apply to all code that touches data)

Reading the raw file
- Read with pandas `pd.read_excel(RAW_XLSX, dtype=object, keep_default_na=False, na_values=[])` (R: `readxl::read_excel(..., na = character())`) so that the strings "NA" and "DNP" survive. Only then convert.
- The six test columns: "DNP" -> NaN in the numeric column plus a boolean `dnp_<test>` indicator. Never 0. Store all test values as float.
- Team/Round/Pick: assert that "NA" appears exactly when Drafted == "N" before converting to missing. If the assertion fails, stop and report.
- Keep every source column unchanged under its original name or as `<name>_raw` when a cleaned version replaces it. The codebook gives the crosswalk (R-B3).

Recodes, exclusions, flags
- Every recode and exclusion is a rule on substantive variables (e.g., `Year == 2021 & Position == "OL" & Weight < 260`), never a row number or index list. Exception: documented one-off source errors keyed on (Year, First, Last, School) with a reason and an external reference.
- Each rule writes a flag column (`flag_<reason>`) and the count of affected rows to the exclusion/recode log that feeds the codebook (R-B7).
- Do not drop players for DNP. Test-based models use available cases per test or explicit missingness handling; say which in the code and the codebook (R-M1, R-M4).

Merges
- Always pass `on`, `how`, `validate` (smallest true relationship) and `indicator=True`. Print row counts before and after and the `_merge` counts. Never `many_to_many`.
- Name the result after its unit level (`player_year_df`, `school_year_df`), not `merged` or `df2`.
- External data: the fetch script stores URL and access date; raw third-party downloads go to `data/external/` and stay out of git unless the license allows redistribution. Log every source in docs/logs/external_sources.md.

Keys and checks
- The unit is one player entry per Combine/pro-day year. Build `player_id` (normalized name + school + year) and assert uniqueness after removing documented duplicates.
- Always be checking: print shape, `value_counts`, `describe` on new columns; assert expected row counts at each pipeline step.
- Random seeds are set once in `src/utils/config.py` and reused.

Outputs
- interim files -> `data/interim/` (parquet), analysis-ready -> `data/processed/`, tables -> `outputs/tables/` (CSV), figures -> `outputs/figures/` (PNG + SVG). Every output file is produced by a script listed in `run_all.py`.
