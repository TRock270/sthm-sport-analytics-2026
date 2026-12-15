"""Compare the Codex blind replication (replication/output_real) with the pipeline tables (D-042).

Not part of run_all.py: a one-off verification of an outside AI tool's output. Run after
`python replication/replicate.py data/interim/replication_input.csv replication/output_real`.
Only the supplied draft field (outcome_field == "drafted_raw") is compared; Codex never saw another one.
Tolerances are the ones fixed before Codex ran (consultations/codex/2026-11-03_blind-replication_PACKET.md).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.special import expit  # noqa: E402

from src.utils.paths import TABLES_DIR  # noqa: E402

REPLICATION_DIR = Path(__file__).resolve().parent / "output_real"
OUT = REPLICATION_DIR / "comparison.csv"
TOL_COUNT, TOL_POINT, TOL_BOOT = 0, 0.002, 0.02
KEYS_SEG = ["era", "position_primary", "model"]


def ours(name):
    return pd.read_csv(TABLES_DIR / f"{name}.csv").query("outcome_field == 'drafted_raw'")


def theirs(name):
    return pd.read_csv(REPLICATION_DIR / f"replicated_{name}.csv")


def compare(table, ours_df, theirs_df, keys, columns, tol):
    merged_df = ours_df.merge(theirs_df, on=keys, how="inner", suffixes=("_ours", "_codex"),
                              validate="one_to_one", indicator=True)
    assert len(merged_df) == len(theirs_df), f"{table}: {len(merged_df)} of {len(theirs_df)} rows matched"
    rows = []
    for column, ours_col, codex_col in columns:
        diff = (merged_df[ours_col] - merged_df[codex_col]).abs()
        worst = diff.idxmax()
        rows.append({"table": table, "column": column, "rows": len(merged_df), "tolerance": tol,
                     "max_abs_diff": float(diff.max()), "mean_abs_diff": float(diff.mean()),
                     "n_outside": int((diff > tol + 1e-12).sum()),
                     "worst_row": " / ".join(str(merged_df.loc[worst, k]) for k in keys)})
    return rows


def main():
    rows = []
    seg_codex = theirs("segment_auc")
    seg_ours = ours("fog_by_segment").query("model in ['M0', 'M2']")
    rows += compare("segment", seg_ours, seg_codex, KEYS_SEG,
                    [(c, f"{c}_ours", f"{c}_codex") for c in ["n", "n_drafted", "n_undrafted"]], TOL_COUNT)
    rows += compare("segment", seg_ours, seg_codex, KEYS_SEG,
                    [(c, f"{c}_ours", f"{c}_codex") for c in ["auc", "fog"]], TOL_POINT)
    rows += compare("segment", seg_ours, seg_codex, KEYS_SEG,
                    [(c, f"{c}_ours", f"{c}_codex") for c in ["auc_lo", "auc_hi", "auc_repeat_sd", "auc_logit_se"]],
                    TOL_BOOT)

    era_codex = theirs("pooled_era")
    era_ours = ours("fog_pooled_by_era").query("model == 'M2'")
    rows += compare("pooled_era", era_ours, era_codex, ["era", "model"],
                    [(c, f"{c}_ours", f"{c}_codex") for c in ["n", "n_drafted", "n_undrafted"]], TOL_COUNT)
    rows += compare("pooled_era", era_ours, era_codex, ["era", "model"], [("auc", "auc_ours", "auc_codex")], TOL_POINT)
    rows += compare("pooled_era", era_ours, era_codex, ["era", "model"],
                    [(c, f"{c}_ours", f"{c}_codex") for c in ["auc_lo", "auc_hi", "auc_repeat_sd"]], TOL_BOOT)

    change_codex = theirs("era_change")
    change_ours = ours("fog_era_change").query(
        "scope == 'pooled' and model == 'M2' and era_from == '2000-2016' and era_to == '2022-2026'"
        " and interval_type == 'oof_score_bootstrap'")
    rows += compare("era_change", change_ours, change_codex, ["era_from", "era_to"],
                    [(c, f"{c}_ours", f"{c}_codex") for c in ["auc_from", "auc_to", "auc_diff"]], TOL_POINT)
    rows += compare("era_change", change_ours, change_codex, ["era_from", "era_to"],
                    [(c, f"{c}_ours", f"{c}_codex") for c in ["auc_diff_lo", "auc_diff_hi"]], TOL_BOOT)

    pool_codex = theirs("pooling")
    shrunk_ours = seg_ours.query("model == 'M2'")
    rows += compare("pooling_segment", shrunk_ours, pool_codex.assign(model="M2"), KEYS_SEG,
                    [(c, f"{c}_ours", f"{c}_codex")
                     for c in ["shrink_factor", "auc_shrunk", "auc_shrunk_lo", "auc_shrunk_hi", "fog_shrunk"]],
                    TOL_BOOT)
    era_pool_codex = (pool_codex.groupby("era", as_index=False)[["tau2", "tau2_lo", "tau2_hi", "mu"]].first()
                      .assign(mu_auc=lambda d: expit(d["mu"]), model="M2"))
    rows += compare("pooling_era", ours("fog_pooling").query("model == 'M2'"), era_pool_codex, ["era", "model"],
                    [(c, f"{c}_ours", f"{c}_codex") for c in ["tau2", "tau2_lo", "tau2_hi", "mu_auc"]], TOL_BOOT)

    comparison_df = pd.DataFrame(rows)
    comparison_df.to_csv(OUT, index=False)
    print(comparison_df.to_string(index=False))

    # Reading checks (D-042)
    c_o, c_c = change_ours.iloc[0], change_codex.iloc[0]
    print("\nEra change sign / excludes 0 (ours, codex):",
          np.sign(c_o["auc_diff"]), c_o["auc_diff_hi"] < 0 or c_o["auc_diff_lo"] > 0,
          np.sign(c_c["auc_diff"]), c_c["auc_diff_hi"] < 0 or c_c["auc_diff_lo"] > 0)
    tau_o = ours("fog_pooling").query("model == 'M2'").set_index("era")
    for era, row in era_pool_codex.set_index("era").iterrows():
        print(f"{era}: tau2 interval includes 0 (ours, codex): {tau_o.loc[era, 'tau2_lo'] <= 1e-12},"
              f" {row['tau2_lo'] <= 1e-12}; tau2 {tau_o.loc[era, 'tau2']:.5f} vs {row['tau2']:.5f}")
    late_o = shrunk_ours.query("era == '2022-2026'").nlargest(3, "fog_shrunk")["position_primary"]
    late_c = pool_codex.query("era == '2022-2026'").nlargest(3, "fog_shrunk")["position_primary"]
    print("2022-26 top 3 by fog_shrunk (ours, codex):", sorted(late_o), sorted(late_c))


if __name__ == "__main__":
    main()
