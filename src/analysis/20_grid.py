"""Step 20: pre-registered grid items (method spec v2 section 10.4; readings D-048).

Each item asks whether the Phase 3 reading survives a different, defensible preparation choice. Features stay the
primary-scheme z-scores and DNP flags of M2 throughout; only the grouping, the labels or the missing-value handling
change.
- Position schemes (2022-26, both outcome fields): check C10 (spread of single-repeat segment AUCs against a
  within-year permutation null, per-group Holm tests) on position_fine and position_coarse. Generic source labels
  (`*_unspecified`) are their own groups and flagged; groups with fewer drafted or undrafted rows than CV folds are
  left out and listed.
- Edge by weight (D-029): pre-2018 OLB with weight_lb >= 245 counted as DL; M2 fog and shrunk ranks in 2000-16,
  2017-21 and 2017-20 (without the 2021 pro days) next to the primary labels. 2022-26 has EDGE labels already.
- Residual label errors (2022-26, corrected field): all review candidates of step 04 flipped to drafted; loose
  matches (T3, signed T4) reverted to undrafted (reported only); drafted rows limited to the verified tiers; and the
  number of undrafted DL rows, highest out-of-fold score first, that must flip to drafted before DL leaves the top 3.
- Multiple imputation inside the training folds (D-027): unavailable z-scores imputed MI_IMPUTATIONS times from the
  body and test z-scores (pooled models: also the position dummies), never for flag_all_dnp rows, never from the
  outcome; DNP flags stay in the model. Segments 2022-26 and pooled eras, with the era change.

Outputs: outputs/tables/grid_segments.csv (one row per grid item x variant x window x segment x outcome field) and
outputs/tables/grid_checks.csv (long table of the metrics and their mechanical readings).
"""

import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from joblib import Parallel, delayed  # noqa: E402
from sklearn.exceptions import ConvergenceWarning  # noqa: E402
from sklearn.experimental import enable_iterative_imputer  # noqa: E402, F401
from sklearn.impute import IterativeImputer  # noqa: E402
from statsmodels.stats.multitest import multipletests  # noqa: E402
from threadpoolctl import threadpool_limits  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import EXTERNAL_DIR, INTERIM_DIR, TABLES_DIR  # noqa: E402

SEGMENT_TABLE = TABLES_DIR / "grid_segments.csv"
CHECKS_TABLE = TABLES_DIR / "grid_checks.csv"
REVIEW_CANDIDATES = INTERIM_DIR / "04_review_candidates.csv"
# step 04 writes no review list in replay mode; this file holds the source_row values of the build's list
REVIEW_CANDIDATES_SNAPSHOT = EXTERNAL_DIR / "review_candidates_snapshot.csv"
FEATURES = cfg.FOG_MODELS["M2"]
N_BODY, N_TESTS = len(cfg.BODY_FEATURES), len(cfg.TEST_BASES)
Z_COLUMNS = list(range(N_BODY, N_BODY + N_TESTS))  # positions of the test z-scores in the M2 matrix
DNP_COLUMNS = list(range(N_BODY + N_TESTS, N_BODY + 2 * N_TESTS))
SEGMENT_COLUMNS = ["grid_item", "variant", "position_scheme", "era", "years", "segment", "outcome_field", "n",
                   "n_drafted", "n_undrafted", "n_relabeled", "auc", "auc_lo", "auc_hi", "fog", "fog_lo", "fog_hi",
                   "fog_shrunk", "fog_shrunk_lo", "fog_shrunk_hi", "rank_fog", "top3_eligible", "in_top3",
                   "flag_small_segment", "flag_unspecified_label"]
CHECK_COLUMNS = ["grid_item", "variant", "position_scheme", "era", "years", "segment", "outcome_field", "metric",
                 "value", "value_lo", "value_hi", "n", "reading"]


def check(item, variant, metric, value, scheme="primary", era=cfg.PRIORITY_ERA, years=None, segment="ALL",
          outcome_field="drafted", lo=np.nan, hi=np.nan, n=np.nan, reading="reported"):
    return {"grid_item": item, "variant": variant, "position_scheme": scheme, "era": era,
            "years": years or era, "segment": segment, "outcome_field": outcome_field, "metric": metric,
            "value": value, "value_lo": lo, "value_hi": hi, "n": n, "reading": reading}


def interval_text(lo, hi):
    return f"[{lo:.3f}, {hi:.3f}]"


# Position schemes: check C10 per scheme ---------------------------------------------------------


def scheme_groups(recent_df, column):
    """Groups of a scheme that 5-fold stratified CV can fit under both outcome fields, and those it cannot."""
    counts = {field: pd.crosstab(recent_df[column], fog.outcome(recent_df, field)) for field in cfg.OUTCOME_FIELDS}
    smallest = pd.concat([c.min(axis=1) for c in counts.values()], axis=1).min(axis=1)
    return sorted(smallest[smallest >= cfg.CV_SPLITS].index), sorted(smallest[smallest < cfg.CV_SPLITS].index)


def single_thread(function, *args, **kwargs):
    """Run in one BLAS/OpenMP thread: on these small fits about 2x faster with identical results, and joblib
    workers do not compete for cores."""
    with threadpool_limits(limits=1):
        return function(*args, **kwargs)


def single_repeat_aucs(X, y, labels, groups):
    """AUC per group from one repeat of stratified CV. A group whose smaller class has fewer rows than CV_SPLITS uses
    that many folds; with fewer than 2 it cannot be fitted and the result is None (counted as unidentified)."""
    aucs = []
    for group in groups:
        mask = labels == group
        minority = min(int(y[mask].sum()), int((~y[mask]).sum()))
        if minority < 2:
            return None
        scores, _ = fog.oof_scores(X[mask], y[mask], cfg.C_RIDGE, min(cfg.CV_SPLITS, minority), 1, cfg.SEED_MODEL)
        aucs.append(fog.auc_rank(y[mask], scores))
    return np.array(aucs)


def within_year_shuffles(labels, years, n_perm, seed):
    rng = np.random.default_rng(seed)
    shuffles = []
    for _ in range(n_perm):
        shuffled = labels.copy()
        for year in np.unique(years):
            in_year = years == year
            shuffled[in_year] = rng.permutation(shuffled[in_year])
        shuffles.append(shuffled)
    return shuffles


def spread_test(X, y, labels, years, groups, seed):
    """Observed SD of the single-repeat group AUCs and its within-year permutation null (as check C10)."""
    observed = float(np.std(single_repeat_aucs(X, y, labels, groups), ddof=1))
    null_aucs = Parallel(n_jobs=-1)(delayed(single_thread)(single_repeat_aucs, X, y, s, groups)
                                    for s in within_year_shuffles(labels, years, cfg.N_PERM, seed))
    null_sd = np.array([np.std(a, ddof=1) for a in null_aucs if a is not None])
    return observed, null_sd, len(null_aucs) - len(null_sd)


def group_differences(y_by_group, scores_by_group, seeds):
    """Per group: AUC minus the mean AUC of the others, its out-of-fold-score bootstrap interval and Holm p."""
    aucs = np.array([fog.auc_rank(y, s) for y, s in zip(y_by_group, scores_by_group)])
    draws = np.column_stack([fog.bootstrap_auc(y, s, cfg.N_BOOT, seed)[:, 0]
                             for y, s, seed in zip(y_by_group, scores_by_group, seeds)])
    results, p_raw = [], []
    for g in range(len(aucs)):
        others = [i for i in range(len(aucs)) if i != g]
        diff_draws = draws[:, g] - draws[:, others].mean(axis=1)
        results.append((aucs[g] - aucs[others].mean(), *fog.percentile_interval(diff_draws)))
        tail = min((diff_draws <= 0).sum(), (diff_draws >= 0).sum())
        p_raw.append(min(1.0, 2 * (tail + 1) / (cfg.N_BOOT + 1)))
    return results, multipletests(p_raw, method="holm")[1], draws


def segment_row(y, scores, draws, **keys):
    auc = fog.auc_rank(y, scores)
    auc_lo, auc_hi = fog.percentile_interval(draws)
    n_drafted = int(y.sum())
    return {**keys, "n": len(y), "n_drafted": n_drafted, "n_undrafted": len(y) - n_drafted, "auc": auc,
            "auc_lo": auc_lo, "auc_hi": auc_hi, "fog": float(fog.fog_from_auc(auc)),
            "fog_lo": float(fog.fog_from_auc(auc_hi)), "fog_hi": float(fog.fog_from_auc(auc_lo)),
            "flag_small_segment": min(n_drafted, len(y) - n_drafted) < cfg.MIN_SEGMENT_N}


def scheme_item(sample_df):
    recent_df = sample_df[sample_df["era"] == cfg.PRIORITY_ERA]
    segments, checks = [], []
    for s, (scheme, column) in enumerate(cfg.GRID_SCHEMES.items()):
        groups, left_out = scheme_groups(recent_df, column)
        scheme_df = recent_df[recent_df[column].isin(groups)]
        checks.append(check("scheme", scheme, "groups_left_out", len(left_out), scheme,
                            n=int((~recent_df[column].isin(groups)).sum()),
                            reading=f"left out (fewer than {cfg.CV_SPLITS} drafted or undrafted rows): "
                                    + (", ".join(left_out) or "none")))
        X = fog.feature_matrix(scheme_df, FEATURES)
        labels, years = scheme_df[column].to_numpy(), scheme_df["year"].to_numpy()
        for outcome_field in cfg.OUTCOME_FIELDS:
            y = fog.outcome(scheme_df, outcome_field)
            observed, null_sd, n_unidentified = spread_test(X, y, labels, years, groups, [cfg.SEED_MODEL, 2000, s])
            threshold = float(np.quantile(null_sd, cfg.NULL_QUANTILE))
            p_value = (1 + int((null_sd >= observed).sum())) / (len(null_sd) + 1)
            holds = observed > threshold
            checks.append(check("scheme", scheme, "sd_segment_auc_single_repeat", observed, scheme,
                                outcome_field=outcome_field, lo=float(null_sd.mean()), hi=threshold, n=len(scheme_df),
                                reading=("holds: spread exceeds the 95th percentile of the null" if holds
                                         else "fails: no detectable spread") + f" (p = {p_value:.4f}; "
                                        f"{n_unidentified} of {cfg.N_PERM} permutations unidentified)"))
            y_by_group, scores_by_group, seeds = [], [], []
            for g, group in enumerate(groups):
                mask = labels == group
                scores, _ = fog.oof_scores(X[mask], y[mask], cfg.C_RIDGE, cfg.CV_SPLITS, cfg.CV_REPEATS,
                                           cfg.SEED_MODEL)
                y_by_group.append(y[mask])
                scores_by_group.append(scores)
                seeds.append([cfg.SEED_MODEL, 2001, s, g])
            diffs, p_holm, draws = group_differences(y_by_group, scores_by_group, seeds)
            for g, group in enumerate(groups):
                segments.append(segment_row(y_by_group[g], scores_by_group[g], draws[:, g], grid_item="scheme",
                                            variant=scheme, position_scheme=scheme, era=cfg.PRIORITY_ERA,
                                            years=cfg.PRIORITY_ERA, segment=group, outcome_field=outcome_field,
                                            flag_unspecified_label=group.endswith(cfg.GRID_UNSPECIFIED_SUFFIX)))
                diff, lo, hi = diffs[g]
                checks.append(check("scheme", scheme, "auc_minus_mean_of_others", diff, scheme, segment=group,
                                    outcome_field=outcome_field, lo=lo, hi=hi, n=len(y_by_group[g]),
                                    reading=(f"different (Holm p = {p_holm[g]:.4f})" if p_holm[g] < cfg.HOLM_ALPHA
                                             else f"not named as different (Holm p = {p_holm[g]:.4f})")))
            n_named = int((p_holm < cfg.HOLM_ALPHA).sum())
            checks.append(check("scheme", scheme, "n_groups_named_different", n_named, scheme,
                                outcome_field=outcome_field, n=len(groups),
                                reading=f"{n_named} of {len(groups)} groups named as different at Holm "
                                        f"{cfg.HOLM_ALPHA}"))
            print(f"  scheme {scheme} {outcome_field}: SD {observed:.4f}, null 95th {threshold:.4f}, p {p_value:.4f}, "
                  f"named {n_named}, unidentified {n_unidentified}")
    return segments, checks


# Pooled ranking helpers -------------------------------------------------------------------------


def m2_rows(labeled_df, era, years, **keys):
    """M2 fog per primary group of one window (label column `y`); segment seeds as in step 10, so a primary run
    reproduces step 10 and every variant is scored on paired resamples."""
    rows, scores = [], {}
    for group in cfg.POSITION_GROUPS:
        segment_df = labeled_df[labeled_df["position_primary"] == group]
        columns, scores[group] = fog.fit_and_score(segment_df, FEATURES, fog.segment_seed(era, group))
        rows.append({**keys, "era": era, "years": years, "position_primary": group, "model": "M2", **columns})
    return rows, scores


def pooled(rows_df):
    """Within-era partial pooling per variant x window (fog.pool_within_era keys on variant and era)."""
    frames, pools = [], []
    for _, window_df in rows_df.groupby(["variant", "years"], sort=False):
        frame, pool = fog.pool_within_era(window_df)
        frames.append(frame)
        pools.append(pool.assign(years=window_df["years"].iloc[0]))
    return pd.concat(frames, ignore_index=True), pd.concat(pools, ignore_index=True)


def ranked_segments(pooled_df, eligible, item, scheme):
    """Segment rows of a pooled table; in_top3 = the K_TOP highest shrunk fog among `eligible` groups."""
    out = []
    for _, variant_df in pooled_df.groupby(["variant", "years", "outcome_field"], sort=False):
        boundary = np.sort(variant_df.loc[variant_df["position_primary"].isin(eligible), "fog_shrunk"])[::-1]
        assert boundary[cfg.K_TOP - 1] > boundary[cfg.K_TOP] + 1e-12, "tie at the top-3 boundary (tau2 = 0?)"
        top = fog.top_k(variant_df, "fog_shrunk", variant_df["position_primary"].isin(eligible))
        out.append(variant_df.assign(top3_eligible=variant_df["position_primary"].isin(eligible),
                                     in_top3=variant_df["position_primary"].isin(top)))
    return (pd.concat(out, ignore_index=True)
            .assign(grid_item=item, position_scheme=scheme, flag_unspecified_label=False)
            .rename(columns={"position_primary": "segment"}))


def compare_to_primary(item, variant_df, primary_df, eligible, scheme, era, years, outcome_field, n_relabeled):
    primary, variant = primary_df.set_index("segment"), variant_df.set_index("segment")
    rho = fog.spearman(primary.loc[eligible, "fog_shrunk"], variant.loc[eligible, "fog_shrunk"])
    top_primary = set(primary_df.loc[primary_df["in_top3"], "segment"])
    top_variant = set(variant_df.loc[variant_df["in_top3"], "segment"])
    name = variant_df["variant"].iloc[0]
    rank_text = ", ".join(f"{g} {int(primary.loc[g, 'rank_fog'])}->{int(variant.loc[g, 'rank_fog'])}"
                          for g in cfg.POSITION_GROUPS)
    return [
        check(item, name, "spearman_fog_shrunk_vs_primary", rho, scheme, era, years, outcome_field=outcome_field,
              n=len(eligible), reading=f"over the {len(eligible)} eligible groups; ranks primary->variant: "
                                       f"{rank_text}"),
        check(item, name, "top3_overlap_with_primary", len(top_primary & top_variant), scheme, era, years,
              outcome_field=outcome_field, n=n_relabeled,
              reading=("same top 3" if top_primary == top_variant else "top 3 changes")
              + f": {', '.join(sorted(top_variant))} (primary {', '.join(sorted(top_primary))})"),
    ]


def eligible_groups(outcome_field):
    ranking_df = pd.read_csv(TABLES_DIR / "priority_ranking.csv")
    field_df = ranking_df[ranking_df["outcome_field"] == outcome_field]
    return list(field_df.loc[field_df["top3_eligible"], "position_primary"])


def assert_matches_step10(rows_df, keys):
    step10_df = pd.read_csv(TABLES_DIR / "fog_by_segment.csv").query("model == 'M2'")
    check_df = rows_df.merge(step10_df[keys + ["auc", "auc_logit_se"]], on=keys, how="left", validate="one_to_one",
                             indicator=True, suffixes=("", "_step10"))
    assert (check_df["_merge"] == "both").all()
    assert np.allclose(check_df["auc"], check_df["auc_step10"], atol=1e-6)
    assert np.allclose(check_df["auc_logit_se"], check_df["auc_logit_se_step10"], atol=1e-6)


# Edge by weight (D-029) -------------------------------------------------------------------------


def edge_by_weight(sample_df):
    """position_primary with heavy pre-2018 OLB counted as DL; the boolean mask of the moved rows."""
    moved = ((sample_df["position_fine"] == cfg.EDGE_SOURCE_LABEL) & (sample_df["year"] <= cfg.EDGE_LAST_YEAR)
             & (sample_df["weight_lb"] >= cfg.EDGE_MIN_WEIGHT))
    return sample_df.assign(position_primary=sample_df["position_primary"].mask(moved, "DL")), moved


def edge_item(sample_df):
    edge_df, moved = edge_by_weight(sample_df)
    rows = []
    for years, (first, last) in cfg.EDGE_WINDOWS.items():
        era = next(e for e, (lo, hi) in cfg.ERAS.items() if lo <= first and last <= hi)
        for variant, labeled_df in [("primary", sample_df), ("edge_by_weight", edge_df)]:
            window_df = labeled_df[labeled_df["year"].between(first, last)]
            for outcome_field in cfg.OUTCOME_FIELDS:
                field_rows, _ = m2_rows(window_df.assign(y=lambda d: fog.outcome(d, outcome_field)), era, years,
                                        variant=variant, outcome_field=outcome_field)
                n_moved = int((moved & labeled_df["year"].between(first, last)).sum()) if variant != "primary" else 0
                rows += [r | {"n_relabeled": n_moved} for r in field_rows]
            print(f"  edge {years} {variant}: done")
    rows_df = pd.DataFrame(rows)
    assert_matches_step10(rows_df[(rows_df["variant"] == "primary") & (rows_df["years"] == rows_df["era"])],
                          ["era", "position_primary", "outcome_field"])
    pooled_df, _ = pooled(rows_df)
    segments_df = ranked_segments(pooled_df, cfg.POSITION_GROUPS, "edge_by_weight", "primary")
    checks = []
    for (years, outcome_field), window_df in segments_df.groupby(["years", "outcome_field"], sort=False):
        primary_df = window_df[window_df["variant"] == "primary"]
        edge_window_df = window_df[window_df["variant"] == "edge_by_weight"]
        era, n_moved = window_df["era"].iloc[0], int(edge_window_df["n_relabeled"].iloc[0])
        checks += compare_to_primary("edge_by_weight", edge_window_df, primary_df, cfg.POSITION_GROUPS, "primary",
                                     era, years, outcome_field, n_moved)
        for group in ["DL", "LB"]:
            before = primary_df.set_index("segment").loc[group]
            after = edge_window_df.set_index("segment").loc[group]
            checks.append(check("edge_by_weight", "edge_by_weight", "fog_shrunk", after["fog_shrunk"], "primary", era,
                                years, group, outcome_field, after["fog_shrunk_lo"], after["fog_shrunk_hi"],
                                after["n"], reading=f"rank {int(before['rank_fog'])} -> {int(after['rank_fog'])} of 8; "
                                                    f"primary fog_shrunk {before['fog_shrunk']:.3f}; "
                                                    f"{n_moved} rows moved LB -> DL"))
    return segments_df, checks


# Residual label errors (2022-26, corrected field) -----------------------------------------------


def label_variants(recent_df):
    """Labeled samples of the label-error variants: name -> (sample with `y`, rows whose label differs)."""
    drafted = fog.outcome(recent_df, "drafted")
    review_file = REVIEW_CANDIDATES if REVIEW_CANDIDATES.exists() else REVIEW_CANDIDATES_SNAPSHOT
    candidates = recent_df["source_row"].isin(pd.read_csv(review_file)["source_row"]).to_numpy()
    loose = recent_df["draft_match_tier"].isin(cfg.LOOSE_TIERS).to_numpy()
    verified = ~drafted | recent_df["draft_match_tier"].isin(cfg.VERIFIED_TIERS).to_numpy()
    return {
        "primary": (recent_df.assign(y=drafted), 0),
        "labels_loose_flipped": (recent_df.assign(y=drafted | candidates), int((candidates & ~drafted).sum())),
        "labels_loose_reverted": (recent_df.assign(y=drafted & ~loose), int((drafted & loose).sum())),
        "labels_verified_only": (recent_df[verified].assign(y=drafted[verified]), int((~verified).sum())),
    }


def fixed_score_columns(y, scores, seed):
    """AUC and its logit-scale bootstrap SE with the out-of-fold scores held fixed (only labels change)."""
    draws = fog.bootstrap_auc(y, scores, cfg.N_BOOT, seed)[:, 0]
    return {"n": len(y), "n_drafted": int(y.sum()), "n_undrafted": int((~y).sum()), "auc": fog.auc_rank(y, scores),
            "auc_logit_se": float(np.std(fog.logit(draws), ddof=1))}


def top3_status(pooled_df, group, eligible):
    """'in' if `group` is among the K_TOP highest shrunk fog of the eligible groups, 'out' if strictly below the
    K_TOP-th, 'undefined' when within-era pooling finds no spread (tau2 = 0: all shrunk values equal, so a rank
    would only reflect the sort order)."""
    values = pooled_df.set_index("position_primary").loc[eligible, "fog_shrunk"]
    if np.isclose(values.max(), values.min(), rtol=0, atol=1e-12):
        return "undefined"
    others = values.drop(group).sort_values(ascending=False)
    return "out" if values[group] < others.iloc[cfg.K_TOP - 1] else "in"


def pooled_after_flips(rows_df, group, y, scores, k, order):
    """Pooled table after the k highest-scored undrafted rows of `group` are coded drafted (scores held fixed)."""
    flipped = y.copy()
    flipped[order[:k]] = True
    flipped_df = rows_df.copy()
    columns = fixed_score_columns(flipped, scores, fog.segment_seed(cfg.PRIORITY_ERA, group))
    flipped_df.loc[flipped_df["position_primary"] == group, list(columns)] = list(columns.values())
    return fog.pool_within_era(flipped_df)


def flip_count(recent_df, rows_df, scores, eligible):
    """Smallest number of undrafted FLIP_GROUP rows (highest out-of-fold score first, ties by source_row) that
    must be coded drafted before the group is no longer in the top 3: either strictly below the third eligible
    group or no detectable spread left (tau2 = 0). Scores held fixed for the search; one refit checks the result."""
    group = cfg.FLIP_GROUP
    group_df = recent_df[recent_df["position_primary"] == group]
    y, group_scores = fog.outcome(group_df, "drafted"), scores[group]
    undrafted = np.flatnonzero(~y)
    order = undrafted[np.lexsort((group_df["source_row"].to_numpy()[undrafted], -group_scores[undrafted]))]
    status = {}
    for k in range(1, len(order) + 1):
        pooled_df, pool_df = pooled_after_flips(rows_df, group, y, group_scores, k, order)
        status[k] = (top3_status(pooled_df, group, eligible), float(pool_df["tau2"].iloc[0]), pooled_df)
        if status[k][0] != "in":
            break
    assert status[k][0] != "in", f"{group} stays in the top 3 even with every undrafted row flipped"
    how, tau2, fixed_df = status[k]
    flipped = y.copy()
    flipped[order[:k]] = True
    refit, _ = fog.fit_and_score(group_df.assign(y=flipped), FEATURES, fog.segment_seed(cfg.PRIORITY_ERA, group))
    refit_df = rows_df.copy()
    refit_df.loc[refit_df["position_primary"] == group, list(refit)] = list(refit.values())
    refit_pooled_df, refit_pool_df = fog.pool_within_era(refit_df)
    refit_status = top3_status(refit_pooled_df, group, eligible)
    before_tau2 = status[k - 1][1] if k > 1 else np.nan
    if how == "undefined":
        text = (f"{k} of {len(undrafted)} undrafted {group} rows ({k / len(undrafted):.0%}) coded drafted remove "
                f"all detectable spread between the groups (tau2 {before_tau2:.5f} at {k - 1} flips -> 0); "
                f"{group} is never overtaken before that")
    else:
        fixed_fog = fixed_df.set_index("position_primary").loc[group, "fog_shrunk"]
        text = (f"{k} of {len(undrafted)} undrafted {group} rows ({k / len(undrafted):.0%}) coded drafted move "
                f"{group} below the third eligible group (fog_shrunk {fixed_fog:.3f}, tau2 {tau2:.5f})")
    text += (f"; refit at {k} flips: {refit_status} (tau2 {float(refit_pool_df['tau2'].iloc[0]):.5f}); "
             "out-of-fold scores held fixed during the search")
    return [check("labels", "flips_to_leave_top3", "n_flips", k, segment=group, n=len(undrafted), reading=text)]


def label_item(sample_df):
    recent_df = sample_df[sample_df["era"] == cfg.PRIORITY_ERA]
    eligible = eligible_groups("drafted")
    rows, primary_scores = [], None
    for variant, (labeled_df, n_relabeled) in label_variants(recent_df).items():
        variant_rows, scores = m2_rows(labeled_df, cfg.PRIORITY_ERA, cfg.PRIORITY_ERA, variant=variant,
                                       outcome_field="drafted")
        rows += [r | {"n_relabeled": n_relabeled} for r in variant_rows]
        primary_scores = scores if variant == "primary" else primary_scores
        print(f"  labels {variant}: {n_relabeled} rows differ from the primary labels")
    rows_df = pd.DataFrame(rows)
    assert_matches_step10(rows_df[rows_df["variant"] == "primary"], ["era", "position_primary", "outcome_field"])
    pooled_df, _ = pooled(rows_df)
    segments_df = ranked_segments(pooled_df, eligible, "labels", "primary")
    primary_df = segments_df[segments_df["variant"] == "primary"]
    checks = []
    for variant, variant_df in segments_df[segments_df["variant"] != "primary"].groupby("variant", sort=False):
        checks += compare_to_primary("labels", variant_df, primary_df, eligible, "primary", cfg.PRIORITY_ERA,
                                     cfg.PRIORITY_ERA, "drafted", int(variant_df["n_relabeled"].iloc[0]))
    primary_rows_df = rows_df[rows_df["variant"] == "primary"].reset_index(drop=True)
    checks += flip_count(recent_df, primary_rows_df, primary_scores, eligible)
    return segments_df, checks


# Multiple imputation inside the training folds (D-027) --------------------------------------------


class ImputedLogit:
    """L2 logit averaged over MI_IMPUTATIONS completed copies of the training fold. Each IterativeImputer (posterior
    draws) is fit on the training rows that have at least one test result, from the body and test z-scores and any
    columns after the DNP flags (pooled models: position dummies); the outcome is never an input. Rows with all six
    tests DNP keep their test z-scores at the reference 0 (D-027); DNP flags stay as features."""

    def __init__(self, seed):
        self.seed = seed

    def _inputs(self, X):
        return np.delete(X, DNP_COLUMNS, axis=1)

    def _complete(self, imputer, X):
        all_dnp = X[:, DNP_COLUMNS].astype(bool).all(axis=1)
        completed = X.copy()
        imputed = imputer.transform(self._inputs(X[~all_dnp]))
        completed[np.ix_(~all_dnp, Z_COLUMNS)] = imputed[:, Z_COLUMNS]
        completed[np.ix_(all_dnp, Z_COLUMNS)] = 0.0
        assert not np.isnan(completed).any()
        return completed

    def fit(self, X, y):
        all_dnp = X[:, DNP_COLUMNS].astype(bool).all(axis=1)
        self.imputers, self.models = [], []
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            for i in range(cfg.MI_IMPUTATIONS):
                imputer = IterativeImputer(sample_posterior=True, random_state=self.seed + i,
                                           keep_empty_features=True).fit(self._inputs(X[~all_dnp]))
                self.imputers.append(imputer)
                self.models.append(fog.fit_logit(self._complete(imputer, X), y, cfg.C_RIDGE))
        return self

    def predict_proba(self, X):
        return np.mean([model.predict_proba(self._complete(imputer, X))
                        for imputer, model in zip(self.imputers, self.models)], axis=0)


def nan_feature_matrix(model_df, position_groups=None):
    """The M2 matrix with unavailable z-scores left as NaN (fog.feature_matrix sets them to 0)."""
    X = fog.feature_matrix(model_df, FEATURES, position_groups)
    X[:, Z_COLUMNS] = model_df[FEATURES[N_BODY:N_BODY + N_TESTS]].astype(float).to_numpy()
    return X


def mi_compare(model_df, seed, position_groups=None):
    """Primary M2 and the imputed model on the same folds; AUC columns of both and the paired difference."""
    primary, primary_scores = fog.fit_and_score(model_df, FEATURES, seed, position_groups)
    y = model_df["y"].to_numpy(dtype=bool)
    mi_scores, repeat_aucs = fog.oof_scores(nan_feature_matrix(model_df, position_groups), y, cfg.C_RIDGE,
                                            cfg.CV_SPLITS, cfg.CV_REPEATS, cfg.SEED_MODEL,
                                            fit=lambda X, y_: ImputedLogit(cfg.SEED_MODEL).fit(X, y_))
    mi = fog.auc_columns(y, mi_scores, repeat_aucs, seed)
    draws = fog.bootstrap_auc(y, [primary_scores, mi_scores], cfg.N_BOOT, seed)
    return primary, mi, draws


def mi_item(sample_df):
    # Every segment and pooled era is an independent fit; run them in parallel (deterministic seeds per job).
    jobs = []
    for outcome_field in cfg.OUTCOME_FIELDS:
        labeled_df = sample_df.assign(y=lambda d: fog.outcome(d, outcome_field))
        recent_df = labeled_df[labeled_df["era"] == cfg.PRIORITY_ERA]
        jobs += [(outcome_field, group, cfg.PRIORITY_ERA, recent_df[recent_df["position_primary"] == group],
                  fog.segment_seed(cfg.PRIORITY_ERA, group), None) for group in cfg.POSITION_GROUPS]
        jobs += [(outcome_field, "ALL", era, labeled_df[labeled_df["era"] == era], fog.era_seed(era),
                  cfg.POSITION_GROUPS) for era in cfg.ERAS]
    results = Parallel(n_jobs=-1)(delayed(single_thread)(mi_compare, model_df, seed, groups)
                                  for _, _, _, model_df, seed, groups in jobs)
    segments, checks, pool_inputs, era_draws, era_auc = [], [], [], {}, {}
    for (outcome_field, group, era, _, _, _), (primary, mi, draws) in zip(jobs, results):
        lo, hi = fog.percentile_interval(draws[:, 1] - draws[:, 0])
        if group != "ALL":
            for variant, columns in [("primary", primary), ("multiple_imputation", mi)]:
                pool_inputs.append({"variant": variant, "era": era, "years": era, "position_primary": group,
                                    "outcome_field": outcome_field, "model": "M2", "n_relabeled": 0, **columns})
            checks.append(check("multiple_imputation", "multiple_imputation", "auc_mi_minus_primary",
                                mi["auc"] - primary["auc"], segment=group, outcome_field=outcome_field, lo=lo, hi=hi,
                                n=mi["n"], reading="paired out-of-fold-score bootstrap"))
            continue
        era_draws[outcome_field, era], era_auc[outcome_field, era] = draws, (primary["auc"], mi["auc"])
        for variant, columns in [("primary", primary), ("multiple_imputation", mi)]:
            segments.append({"grid_item": "multiple_imputation", "variant": variant, "position_scheme": "primary",
                             "era": era, "years": era, "segment": "ALL", "outcome_field": outcome_field,
                             "n_relabeled": 0, **{k: columns[k] for k in SEGMENT_COLUMNS if k in columns},
                             "flag_small_segment": False, "flag_unspecified_label": False})
        checks.append(check("multiple_imputation", "multiple_imputation", "auc_mi_minus_primary",
                            mi["auc"] - primary["auc"], era=era, outcome_field=outcome_field, lo=lo, hi=hi,
                            n=mi["n"], reading="pooled model with position dummies; paired bootstrap"))
        print(f"  MI {outcome_field} pooled {era}: primary {primary['auc']:.3f}, MI {mi['auc']:.3f}")
    for outcome_field in cfg.OUTCOME_FIELDS:
        for j, variant in enumerate(["primary", "multiple_imputation"]):
            late, early = (outcome_field, cfg.PRIORITY_ERA), (outcome_field, cfg.EARLY_ERA)
            lo, hi = fog.percentile_interval(era_draws[late][:, j] - era_draws[early][:, j])  # disjoint eras
            change = era_auc[late][j] - era_auc[early][j]
            checks.append(check("multiple_imputation", variant, "era_change_pooled_auc", change, era="ALL",
                                years=f"{cfg.EARLY_ERA} -> {cfg.PRIORITY_ERA}", outcome_field=outcome_field, lo=lo,
                                hi=hi, reading=("drop holds: interval below 0" if hi < 0 else
                                                "drop not detectable: interval includes 0" if lo <= 0 else
                                                "rise: interval above 0") + f" {interval_text(lo, hi)}"))
    rows_df = pd.DataFrame(pool_inputs)
    assert_matches_step10(rows_df[rows_df["variant"] == "primary"], ["era", "position_primary", "outcome_field"])
    pooled_df, _ = pooled(rows_df)
    ranked = []
    for outcome_field in cfg.OUTCOME_FIELDS:
        field_df = pooled_df[pooled_df["outcome_field"] == outcome_field]
        eligible = eligible_groups(outcome_field)
        field_segments_df = ranked_segments(field_df, eligible, "multiple_imputation", "primary")
        ranked.append(field_segments_df)
        checks += compare_to_primary("multiple_imputation",
                                     field_segments_df[field_segments_df["variant"] == "multiple_imputation"],
                                     field_segments_df[field_segments_df["variant"] == "primary"], eligible,
                                     "primary", cfg.PRIORITY_ERA, cfg.PRIORITY_ERA, outcome_field, 0)
    return pd.concat(ranked + [pd.DataFrame(segments)], ignore_index=True), checks


def main():
    sample_df = fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS)
    scheme_segments, scheme_checks = scheme_item(sample_df)
    edge_segments_df, edge_checks = edge_item(sample_df)
    label_segments_df, label_checks = label_item(sample_df)
    mi_segments_df, mi_checks = mi_item(sample_df)
    segments_df = pd.concat([pd.DataFrame(scheme_segments), edge_segments_df, label_segments_df, mi_segments_df],
                            ignore_index=True).reindex(columns=SEGMENT_COLUMNS)
    checks_df = pd.DataFrame(scheme_checks + edge_checks + label_checks + mi_checks, columns=CHECK_COLUMNS)
    segments_df.round(6).to_csv(SEGMENT_TABLE, index=False)
    checks_df.round(6).to_csv(CHECKS_TABLE, index=False)
    print(f"Wrote {SEGMENT_TABLE.name} ({len(segments_df)} rows), {CHECKS_TABLE.name} ({len(checks_df)} rows)")
    with pd.option_context("display.max_colwidth", 140, "display.width", 250):
        print(checks_df.query("metric != 'auc_minus_mean_of_others' and metric != 'auc_mi_minus_primary'")
              [["grid_item", "variant", "years", "segment", "outcome_field", "metric", "value", "reading"]]
              .round(3).to_string())


if __name__ == "__main__":
    main()
