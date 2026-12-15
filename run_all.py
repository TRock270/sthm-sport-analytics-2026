"""Rebuild the whole project from the raw file, in execution order.

Usage:  python run_all.py
Every script that produces a dataset, table or figure used in a deliverable must be listed in
STEPS. The pipeline stops at the first failing step.
"""

import subprocess
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent

STEPS = [
    "src/build/00_check_raw.py",
    "src/build/01_fetch_external.py",
    "src/build/02_load_and_type.py",
    "src/build/03_crosswalks.py",
    "src/build/04_reconcile_draft.py",
    "src/build/05_derived_variables.py",
    "src/build/06_export_analysis_ready.py",
    "src/analysis/10_fog_by_segment.py",
    "src/analysis/11_going_dark_trend.py",
    "src/analysis/12_stakes_floor.py",
    "src/analysis/13_fog_checks.py",
    "src/analysis/14_priority_ranking.py",
    "src/analysis/15_takers_split.py",  # post hoc (D-038)
    "src/analysis/16_oof_calibration.py",  # post hoc sensitivity (D-039)
    "src/analysis/17_backtest.py",  # Phase 4, pre-registered (spec 10.1)
    "src/analysis/18_resolve_test.py",  # Phase 4, pre-registered (spec 10.2)
    "src/analysis/19_gbm_ceiling.py",  # Phase 4, pre-registered (spec 10.3)
    "src/analysis/20_grid.py",  # Phase 4, pre-registered (spec 10.4)
    "src/analysis/21_dl_split_test.py",  # Phase 4, post hoc (D-050, D-052)
    "src/analysis/22_a04_spot_check.py",  # Phase 4, A-04 hand spot-check (D-051, D-053, D-056)
    "src/analysis/23_robustness_scorecard.py",  # Phase 4 exit criterion (D-055)
    "src/analysis/24_allocation.py",  # Phase 5 tiers and scout-day allocation (D-064)
    "src/analysis/25_pilot_power.py",  # Phase 5 pilot pool and power (D-066)
    "src/analysis/26_fall_calendar.py",  # Phase 5 gate, real-schedule fall calendar (D-083, X-06)
    "src/analysis/27_proday_check.py",  # Phase 6, pro-day hand check (D-085 item 7, X-07)
    "src/viz/28_deck_figures.py",  # Phase 6, deck figures S3, S4, S6 and the summary figure (D-085 item 9, D-091)
    "src/analysis/29_allocation_rule_check.py",  # Phase 6, proportional-rule check of the split (D-087)
    # The codebook runs last: it documents the dataset and the analysis tables (rule 9).
    "src/build/07_build_codebook.py",
]


def main():
    for step in STEPS:
        started = time.time()
        print(f"\n=== {step} ===", flush=True)
        result = subprocess.run([sys.executable, str(PROJECT_ROOT / step)], cwd=PROJECT_ROOT)
        if result.returncode != 0:
            print(f"\nFAILED: {step} (exit code {result.returncode})")
            sys.exit(result.returncode)
        print(f"--- done in {time.time() - started:.1f} s")
    print(f"\nPipeline finished: {len(STEPS)} step(s) OK.")


if __name__ == "__main__":
    main()
