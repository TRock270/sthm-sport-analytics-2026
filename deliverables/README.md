# Deliverables

> Public copy: these entries were written during the project and are kept as they were. Paths under `consultations/`, `docs/rules/`, `docs/strategy/`, `docs/qa/`, `docs/workflow/`, `docs/research/competition_intel.md`, `deliverables/presentation/storyline.md`, `CLAUDE.md` and the jury and red-team reviews in `docs/findings/` are internal working files and are not part of this repository.
> In this repository only the PDFs of the deck and the summary, the codebook and the number manifests are included; the `.pptx` sources, the analysis-ready dataset and the submission package are not.

| Deliverable | File(s) | Requirements |
|---|---|---|
| Presentation | `presentation/STHM2026_AlphaHawk_Presentation.pptx` and the identical `.pdf` (built by src/deck/build_deck.py) | R-P1 to R-P5 |
| Executive summary | `executive_summary/STHM2026_AlphaHawk_Executive_Summary.pdf` (source `.pptx`, built by src/deck/build_summary.py) | R-E1, R-E2 |
| Number manifests | `presentation/number_manifest.csv`, `executive_summary/number_manifest.csv` (checked by src/validation/number_trace.py) | R-S4 |
| Analysis-ready dataset | `../data/processed/nfl_combine_analysis_ready.csv` and `.xlsx` | R-D1 to R-D3 |
| Team codebook | `codebook/team_codebook.xlsx` and `.md` (built by src/build/07_build_codebook.py) | R-B1 to R-B9, R-S1, R-S2 |
| Analytical files and README | repository root (`README.md`, `run_all.py`, `src/`, `tests/`) | R-F1, R-F2, R-S3 |
| Submission package | `submission/upload/` (zip and the loose upload files), `submission/SHA256SUMS.txt`, `submission/zip_contents.txt`; built at the freeze by `python src/submission/build_package.py` from a clean git tree (git-ignored) | R-T1, R-X4, R-D3 |

## Upload to the submission form
The form has three upload fields. Team name on the form: AlphaHawk (Lehigh University, College of Business), Graduate division.

| Form field (limit) | File |
|---|---|
| Executive Summary (1 file, 10 MB) | `STHM2026_AlphaHawk_Executive_Summary.pdf` |
| PowerPoint presentation (1 file, 100 MB) | `STHM2026_AlphaHawk_Presentation.pptx` |
| Data Analysis files (up to 10 files, 1 GB each) | 1. `STHM2026_AlphaHawk_Analysis_Files.zip` (code, tests, data, outputs, documentation; this README inside); 2. `STHM2026_AlphaHawk_Presentation.pdf` (identical to the .pptx); 3. `STHM2026_AlphaHawk_Graduate_nfl_combine_analysis_ready.xlsx`; 4. `STHM2026_AlphaHawk_Graduate_nfl_combine_analysis_ready.csv`; 5. `STHM2026_AlphaHawk_Graduate_team_codebook.xlsx`; 6. `STHM2026_AlphaHawk_Graduate_README.md` (loose copies with the team prefix, D-102; inside the zip the files keep their repository names) |
