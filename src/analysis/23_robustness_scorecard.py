"""Step 23 (Phase 4 exit criterion): robustness scorecard over V1-V5, C1-C15 and the post hoc and external checks.

Two parts:
1. External check against Doyle et al. (2026, JSCR; D-019, D-055): M2 on complete-case rows (all six tests recorded)
   in their four position groups, rebuilt from our labels (cfg.DOYLE_GROUPS, our assumption), all years, 5x5 CV with
   position dummies and the out-of-fold-score bootstrap interval; the same groups on all rows next to it. Pre-set
   reading (Tom): consistent if the point estimate is below cfg.DOYLE_AUC_BOUND. -> outputs/tables/doyle_check.csv
2. Scorecard: one row per check (Tom, D-055). The text of each row (claim, competing explanation, registration,
   decision link) and its pointer to one source-table row (or a count or minimum over rows) live in
   docs/findings/scorecard_spec.csv; every number and every rule-based verdict is read from the source table here,
   so each scorecard value traces to a pipeline table. Where the source row has no row count (rank and overlap
   checks), n_table / n_query / n_column name the table row that gives it; n_meaning says what n counts.
   -> outputs/tables/robustness_scorecard.csv
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import DOCS_DIR, PROJECT_ROOT, TABLES_DIR  # noqa: E402

SPEC = DOCS_DIR / "findings" / "scorecard_spec.csv"
DOYLE_TABLE = TABLES_DIR / "doyle_check.csv"
TABLE = TABLES_DIR / "robustness_scorecard.csv"
READABLE = PROJECT_ROOT / "outputs" / "robustness_scorecard.md"  # generated; never edit by hand
FEATURES = cfg.FOG_MODELS["M2"]
COLUMNS = ["check_id", "claim", "competing_explanation", "registration", "scope", "source_table", "n", "n_meaning",
           "estimate", "estimate_lo", "estimate_hi", "verdict", "estimate_of", "interval_meaning", "decision_link"]
DNP_FLAGS = [f for f in FEATURES if f.startswith("dnp_")]


def doyle_rows(sample_df):
    grouped = sorted(p for positions in cfg.DOYLE_GROUPS.values() for p in positions)
    assert grouped == sorted(cfg.POSITION_GROUPS), "DOYLE_GROUPS must partition the position groups once"
    complete = ~sample_df[DNP_FLAGS].astype(bool).any(axis=1)
    rows = []
    for g, (group, positions) in enumerate(cfg.DOYLE_GROUPS.items()):
        for s, (sample, mask) in enumerate([("complete_case", complete), ("all_rows", complete | ~complete)]):
            group_df = sample_df[mask & sample_df["position_primary"].isin(positions)]
            for f, outcome_field in enumerate(cfg.OUTCOME_FIELDS):
                model_df = group_df.assign(y=fog.outcome(group_df, outcome_field))
                n_drafted, n_undrafted = int(model_df["y"].sum()), int((~model_df["y"]).sum())
                row = {"group": group, "positions": "+".join(positions), "sample": sample,
                       "outcome_field": outcome_field, "n": len(model_df), "n_drafted": n_drafted,
                       "n_undrafted": n_undrafted,
                       "flag_small": min(n_drafted, n_undrafted) < cfg.MIN_SEGMENT_N,
                       "estimated": min(n_drafted, n_undrafted) >= cfg.CV_SPLITS}
                if row["estimated"]:
                    columns, _ = fog.fit_and_score(model_df, FEATURES, [cfg.SEED_MODEL, 2300, g, s, f],
                                                   position_groups=positions)
                    row |= {k: columns[k] for k in ["auc", "auc_lo", "auc_hi"]}
                    row["reading"] = (f"consistent with Doyle et al. (point estimate below {cfg.DOYLE_AUC_BOUND})"
                                      if columns["auc"] < cfg.DOYLE_AUC_BOUND else "above the published bound")
                else:
                    row |= {"auc": np.nan, "auc_lo": np.nan, "auc_hi": np.nan,
                            "reading": "not estimated: fewer rows in the smaller class than CV folds"}
                rows.append(row)
    return pd.DataFrame(rows)


def source(name):
    path = PROJECT_ROOT / name if name.endswith(".csv") else TABLES_DIR / f"{name}.csv"
    return pd.read_csv(path)


def evaluate(frame, expr):
    return frame.eval(expr, engine="python", local_dict={"cfg": cfg}).astype(bool)


def number(row, column):
    return float(row[column]) if column and pd.notna(row[column]) else np.nan


def row_count(spec):
    """n from a second table when the source row has none (for example the rows behind a ranking)."""
    if not spec.get("n_table"):
        return np.nan
    selected_df = source(spec["n_table"]).query(spec["n_query"], engine="python")
    assert len(selected_df) == 1, f"{spec['check_id']}: n query selects {len(selected_df)} rows, expected 1"
    return float(selected_df.iloc[0][spec["n_column"]])


def scorecard_row(spec):
    selected_df = source(spec["source_table"]).query(spec["query"], engine="python", local_dict={"cfg": cfg})
    assert len(selected_df), f"{spec['check_id']}: query selects no row"
    out = {k: spec[k] for k in ["check_id", "claim", "competing_explanation", "registration", "scope",
                                "source_table"]}
    if spec["aggregate"] == "count":
        hits = evaluate(selected_df, spec["verdict_expr"])
        out |= {"n": len(selected_df), "estimate": float(hits.sum()), "estimate_lo": np.nan, "estimate_hi": np.nan,
                "verdict": f"{int(hits.sum())} of {len(selected_df)} {spec['verdict_true']}"}
    else:
        if spec["aggregate"] == "min":
            row = selected_df.loc[selected_df[spec["estimate_col"]].idxmin()]
        else:
            assert len(selected_df) == 1, f"{spec['check_id']}: query selects {len(selected_df)} rows, expected 1"
            row = selected_df.iloc[0]
        if spec["verdict_expr"]:
            verdict = spec["verdict_true"] if evaluate(row.to_frame().T, spec["verdict_expr"]).iloc[0] \
                else spec["verdict_false"]
        else:
            verdict = "descriptive (no pass rule)"
        n = number(row, spec["n_col"]) if spec["n_col"] else row_count(spec)
        out |= {"n": n, "estimate": number(row, spec["estimate_col"]),
                "estimate_lo": number(row, spec["lo_col"]), "estimate_hi": number(row, spec["hi_col"]),
                "verdict": verdict}
    return out | {"n_meaning": spec.get("n_meaning", ""), "estimate_of": spec["estimate_col"] or "count of rows meeting the rule",
                  "interval_meaning": spec["interval_meaning"], "decision_link": spec["decision_link"]}


def fmt(value, digits=3):
    return "" if pd.isna(value) else (f"{value:,.0f}" if float(value).is_integer() and abs(value) >= 2 else
                                      f"{value:.{digits}f}")


def readable(scorecard_df):
    """Markdown view of the scorecard (generated from the CSV; numbers rounded to 3 decimals)."""
    lines = ["# Robustness scorecard (generated by src/analysis/23_robustness_scorecard.py)", "",
             "Source of every number: the table named in each row (outputs/tables). Edit docs/findings/"
             "scorecard_spec.csv, never this file. Primary outcome = corrected draft field unless the scope says "
             "otherwise.", "",
             "| ID | Claim | Competing explanation | Registration | Scope | n (what it counts) | Estimate [lo, hi] | "
             "What [lo, hi] means | Verdict | Decision link |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in scorecard_df.itertuples():
        interval = f" [{fmt(r.estimate_lo)}, {fmt(r.estimate_hi)}]" if pd.notna(r.estimate_lo) else ""
        lines.append(f"| {r.check_id} | {r.claim} | {r.competing_explanation} | {r.registration} | {r.scope} | "
                     f"{fmt(r.n)} ({r.n_meaning}) | {fmt(r.estimate)}{interval} | {r.interval_meaning if interval else '-'} | "
                     f"{r.verdict} | {r.decision_link} |")
    return "\n".join(lines) + "\n"


def main():
    sample_df = fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS)
    doyle_df = doyle_rows(sample_df)
    print(doyle_df[["group", "sample", "outcome_field", "n", "n_undrafted", "auc", "auc_lo", "auc_hi",
                    "reading"]].to_string())
    doyle_df.round(6).to_csv(DOYLE_TABLE, index=False)
    print(f"Wrote {DOYLE_TABLE.name} ({len(doyle_df)} rows)")

    spec_df = pd.read_csv(SPEC, dtype=str, keep_default_na=False)
    assert spec_df["check_id"].is_unique
    scorecard_df = pd.DataFrame([scorecard_row(spec) for _, spec in spec_df.iterrows()])[COLUMNS]
    assert scorecard_df["n"].notna().all(), "every scorecard row needs an n (rule 7)"
    with pd.option_context("display.width", 220, "display.max_colwidth", 70):
        print(scorecard_df[["check_id", "registration", "n", "estimate", "estimate_lo", "estimate_hi",
                            "verdict"]].to_string())
    scorecard_df.round(6).to_csv(TABLE, index=False)
    READABLE.write_text(readable(scorecard_df), encoding="utf-8")
    print(f"Wrote {TABLE.name} ({len(scorecard_df)} rows) and {READABLE.name}")


if __name__ == "__main__":
    main()
