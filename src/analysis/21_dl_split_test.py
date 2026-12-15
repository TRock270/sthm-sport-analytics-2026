"""Step 21 (post hoc, D-050, D-052): is the DT vs EDGE gap of the 10.4 grid (V5) more than noise?

Post hoc relative to the failed pre-registered spread test (C10); no rule or verdict changes. Within DL, interior
rows (position_fine DT) and edge rows (DE or EDGE) get their own M2 models. Estimates are the 5x5 out-of-fold AUCs with
out-of-fold-score bootstrap intervals. The test statistic is the same 5x5 AUC gap (edge - DT), against 1,000 refits
with the interior/edge labels permuted within year (D-052). The single-repeat gap of check C10, the statistic D-050
first named, is tested on the same permutations and reported next to it; Holm across the 8 rows is reported too. 2022-26 is run with EDGE only (the V5
comparison) and with DE + EDGE; 2000-16 and 2017-21 replicate it; both draft fields.

Input: data/processed/nfl_combine_analysis_ready.csv (analysis sample). Output: outputs/tables/dl_split_test.csv.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import importlib.util  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from joblib import Parallel, delayed  # noqa: E402
from statsmodels.stats.multitest import multipletests  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import TABLES_DIR  # noqa: E402

TABLE = TABLES_DIR / "dl_split_test.csv"
FEATURES = cfg.FOG_MODELS["M2"]
_spec = importlib.util.spec_from_file_location("step20", Path(__file__).with_name("20_grid.py"))
step20 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(step20)
SUBGROUPS = ["interior", "edge"]


def split_sample(sample_df, era, edge_labels):
    """DL rows of the era with an interior or edge label; `subgroup` names the side."""
    era_df = sample_df[(sample_df["era"] == era) & (sample_df["position_primary"] == "DL")]
    interior = era_df["position_fine"].isin(cfg.DL_INTERIOR_LABELS)
    edge = era_df["position_fine"].isin(edge_labels)
    return era_df[interior | edge].assign(subgroup=np.where(interior[interior | edge], "interior", "edge"))


def oof_group_aucs(X, y, labels, groups, n_repeats):
    """AUC per group from n_repeats repeats of stratified CV (scores averaged over repeats, as fog.fit_and_score).
    Fold rule as step20.single_repeat_aucs: a group whose smaller class has fewer rows than CV_SPLITS uses that many
    folds; with fewer than 2 the result is None (counted as unidentified)."""
    aucs = []
    for group in groups:
        mask = labels == group
        minority = min(int(y[mask].sum()), int((~y[mask]).sum()))
        if minority < 2:
            return None
        scores, _ = fog.oof_scores(X[mask], y[mask], cfg.C_RIDGE, min(cfg.CV_SPLITS, minority), n_repeats,
                                   cfg.SEED_MODEL)
        aucs.append(fog.auc_rank(y[mask], scores))
    return np.array(aucs)


def gap_test(split_df, outcome_field, seed):
    """AUC gap (edge - interior) and its within-year permutation null, for the 5x5 statistic (primary, D-052) and the
    single-repeat statistic (C10 style), both on the same permutations."""
    X = fog.feature_matrix(split_df, FEATURES)
    y = fog.outcome(split_df, outcome_field)
    labels, years = split_df["subgroup"].to_numpy(), split_df["year"].to_numpy()

    def gaps(shuffled):
        out = []
        for n_repeats in [cfg.CV_REPEATS, 1]:
            aucs = oof_group_aucs(X, y, shuffled, SUBGROUPS, n_repeats)
            out.append(None if aucs is None else aucs[1] - aucs[0])
        return out

    observed = gaps(labels)
    null = Parallel(n_jobs=-1)(delayed(step20.single_thread)(gaps, s)
                               for s in step20.within_year_shuffles(labels, years, cfg.N_PERM, seed))
    results = {}
    for k, name in enumerate(["five_by_five", "single_repeat"]):
        draws = np.array([g[k] for g in null if g[k] is not None])
        results[name] = {
            "observed": observed[k],
            "p_two_sided": (1 + int((np.abs(draws) >= abs(observed[k])).sum())) / (len(draws) + 1),
            "null_abs_gap_q95": float(np.quantile(np.abs(draws), cfg.NULL_QUANTILE)),
            "n_perm_unidentified": cfg.N_PERM - len(draws),
        }
    return results


def era_row(split_df, era, edge_name, outcome_field, seed):
    draws_by, out = {}, {}
    for s, subgroup in enumerate(SUBGROUPS):
        sub_df = split_df[split_df["subgroup"] == subgroup].assign(y=lambda d: fog.outcome(d, outcome_field))
        columns, scores = fog.fit_and_score(sub_df, FEATURES, seed + [10 + s])
        draws_by[subgroup] = fog.bootstrap_auc(sub_df["y"].to_numpy(dtype=bool), scores, cfg.N_BOOT,
                                               seed + [10 + s])[:, 0]
        out |= {f"{k}_{subgroup}": columns[k] for k in ["n", "n_drafted", "n_undrafted", "auc", "auc_lo", "auc_hi",
                                                        "fog"]}
    gap_lo, gap_hi = fog.percentile_interval(draws_by["edge"] - draws_by["interior"])  # disjoint rows: independent
    test = gap_test(split_df, outcome_field, seed + [20])
    gap = out["auc_edge"] - out["auc_interior"]
    main_test, single = test["five_by_five"], test["single_repeat"]
    assert np.isclose(main_test["observed"], gap, atol=1e-9), "5x5 statistic must equal the reported gap"
    reading = (f"post hoc: edge - DT gap {gap:+.3f} [{gap_lo:+.3f}, {gap_hi:+.3f}]; permutation p = "
               f"{main_test['p_two_sided']:.3f}")
    return {"era": era, "edge_labels": edge_name, "outcome_field": outcome_field, **out, "auc_gap": gap,
            "auc_gap_lo": gap_lo, "auc_gap_hi": gap_hi, "p_two_sided": main_test["p_two_sided"],
            "p_holm_8_rows": np.nan, "null_abs_gap_q95": main_test["null_abs_gap_q95"],
            "n_perm_unidentified": main_test["n_perm_unidentified"], "gap_single_repeat": single["observed"],
            "p_two_sided_single_repeat": single["p_two_sided"],
            "null_abs_gap_q95_single_repeat": single["null_abs_gap_q95"],
            "n_perm_unidentified_single_repeat": single["n_perm_unidentified"], "reading": reading}


def main():
    sample_df = fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS)
    runs = [(cfg.PRIORITY_ERA, "EDGE", ["EDGE"])] + [(era, "DE+EDGE", cfg.DL_EDGE_LABELS) for era in cfg.ERAS]
    rows = []
    for r, (era, edge_name, edge_labels) in enumerate(runs):
        split_df = split_sample(sample_df, era, edge_labels)
        print(f"  {era} {edge_name}: {split_df['subgroup'].value_counts().to_dict()}, "
              f"labels {split_df['position_fine'].value_counts().to_dict()}")
        for f, outcome_field in enumerate(cfg.OUTCOME_FIELDS):
            row = era_row(split_df, era, edge_name, outcome_field, [cfg.SEED_MODEL, 2100, r, f])
            rows.append(row)
            print(f"    {outcome_field}: {row['reading']}, single repeat p {row['p_two_sided_single_repeat']:.3f}")
    table_df = pd.DataFrame(rows)
    # Holm across all rows (D-052, Tom): conservative, because the rows overlap (EDGE is nested in DE + EDGE, both
    # fields share the rows). The verdict phrase uses the adjusted p; the unadjusted p stays labeled as such.
    table_df["p_holm_8_rows"] = multipletests(table_df["p_two_sided"], method="holm")[1]
    table_df["reading"] = [
        f"{row.reading} ({'unadjusted p < 0.05' if row.p_two_sided < cfg.HOLM_ALPHA else 'unadjusted p >= 0.05'}, "
        f"Holm across the {len(table_df)} rows {row.p_holm_8_rows:.3f}); single-repeat statistic "
        f"{row.gap_single_repeat:+.3f}, p = {row.p_two_sided_single_repeat:.3f}"
        for row in table_df.itertuples()
    ]
    # The EDGE-only 2022-26 run reuses the V5 rows, so its 5x5 AUCs must equal the fine-scheme rows of step 20.
    grid_df = pd.read_csv(TABLES_DIR / "grid_segments.csv").query("grid_item == 'scheme' and variant == 'fine'")
    for _, row in table_df[table_df["edge_labels"] == "EDGE"].iterrows():
        field_df = grid_df[grid_df["outcome_field"] == row["outcome_field"]].set_index("segment")
        assert np.isclose(field_df.loc["EDGE", "auc"], row["auc_edge"], atol=1e-6)
        assert np.isclose(field_df.loc["DT", "auc"], row["auc_interior"], atol=1e-6)
    print(table_df[["era", "edge_labels", "outcome_field", "p_two_sided", "p_holm_8_rows"]].to_string())
    table_df.round(6).to_csv(TABLE, index=False)
    print(f"Wrote {TABLE.name} ({len(table_df)} rows)")


if __name__ == "__main__":
    main()
