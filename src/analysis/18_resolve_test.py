"""Step 18: pre-registered Resolve test (method spec v2 section 10.2, D-014, D-034, D-035; readings D-044).

Question: do position x cohort cells where the measurements tell less about who is drafted (higher fog) also
show more disagreement between draft order and later career value among the drafted players?

Input: data/processed/nfl_combine_analysis_ready.csv (analysis sample, draft classes 2000-2019) and the career
value w_av of external source X-01, joined on the reconciled (year, pick). Outputs:
- outputs/tables/resolve_cells.csv: per variant and cell, M2 fog (drafted vs undrafted) and the dispersion
  1 - Spearman(pick, -outcome percentile) among drafted players, both with intervals
- outputs/tables/resolve_test.csv: per variant the WLS fog coefficient (position and cohort fixed effects,
  weights = drafted players in the dispersion), HC3 one-sided p, cell bootstrap and within-position permutation
  null; only the primary variant decides the pass rule (bootstrap share of coefficient > 0 >= 0.90)
- outputs/tables/resolve_power.csv (post hoc, D-046): reliability of the within-fixed-effects variation of fog
  and dispersion, minimum detectable coefficient, and the paired difference to the primary coefficient
- data/external/resolve_dispersion_snapshot.csv and its _meta.json (live runs only): the dispersion columns per cell
  (aggregates, no names or player values) and a fingerprint of their inputs, read instead of the download when it
  is missing or its career columns changed
"""

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import statsmodels.api as sm  # noqa: E402
from scipy import stats  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import (  # noqa: E402
    DRAFT_PICKS_CSV,
    DRAFT_REPLAY_MARKER,
    RESOLVE_SNAPSHOT,
    RESOLVE_SNAPSHOT_META,
    TABLES_DIR,
)

CELLS_TABLE = TABLES_DIR / "resolve_cells.csv"
TEST_TABLE = TABLES_DIR / "resolve_test.csv"
POWER_TABLE = TABLES_DIR / "resolve_power.csv"
COHORTS = list(cfg.RESOLVE_COHORTS)
# Dispersion samples. primary, played_only and raw_field are pre-registered (spec 10.2 and the S-RAW rule of
# section 8); year_percentile is a reading sensitivity chosen by Tom (D-044).
VARIANTS = {
    "primary": {"outcome_field": "drafted", "sample": "all drafted, no NFL game = 0 (A-09)",
                "percentile_within": "position x cohort", "reading": "pre-registered"},
    "played_only": {"outcome_field": "drafted", "sample": "drafted with an NFL game",
                    "percentile_within": "position x cohort", "reading": "pre-registered"},
    "raw_field": {"outcome_field": "drafted_raw", "sample": "drafted in both fields, no NFL game = 0 (A-09)",
                  "percentile_within": "position x cohort", "reading": "pre-registered (S-RAW)"},
    "year_percentile": {"outcome_field": "drafted", "sample": "all drafted, no NFL game = 0 (A-09)",
                        "percentile_within": "position x year", "reading": "reading sensitivity (D-044)"},
}
SNAPSHOT_COLUMNS = ["variant", "position_primary", "cohort", "n_dispersion", "n_no_game", "dispersion",
                    "dispersion_lo", "dispersion_hi"]


def cohort_labels(years):
    labels = pd.Series(None, index=years.index, dtype=object)
    for label, (low, high) in cfg.RESOLVE_COHORTS.items():
        labels[years.between(low, high)] = label
    return labels


def cell_seed(stream, cohort, group):
    return [cfg.SEED_MODEL, stream, COHORTS.index(cohort), cfg.POSITION_GROUPS.index(group)]


# External career values ------------------------------------------------------------------------


def career_values():
    """w_av and games of the resolve years if the download is present and unchanged since our access
    date; otherwise None and the reasons (the dispersion then comes from the snapshot)."""
    if DRAFT_REPLAY_MARKER.exists():
        return None, ["step 01 switched to replay mode"]
    if not DRAFT_PICKS_CSV.exists():
        return None, [f"{DRAFT_PICKS_CSV.name} not found"]
    low, high = cfg.RESOLVE_YEARS
    career_df = (pd.read_csv(DRAFT_PICKS_CSV, usecols=cfg.RESOLVE_SUBSET_COLUMNS, low_memory=False)
                 .query("@low <= season <= @high")[cfg.RESOLVE_SUBSET_COLUMNS]
                 .sort_values(["season", "pick"]))
    subset_sha = hashlib.sha256(career_df.to_csv(index=False).encode()).hexdigest()
    print(f"Career columns {low}-{high}: {len(career_df)} picks, SHA-256 {subset_sha}")
    if len(career_df) != cfg.EXPECTED_RESOLVE_PICKS or subset_sha != cfg.RESOLVE_SUBSET_SHA256:
        return None, ["w_av/games differ from the pinned values (nflverse refreshed the career columns)"]
    assert not career_df.duplicated(["season", "pick"]).any()
    return career_df, []


def valued_drafted(resolve_df, career_df):
    """Drafted rows (corrected field) with w_av from the external pick they were reconciled to."""
    drafted_df = resolve_df[resolve_df["drafted"] == "Y"].assign(pick=lambda d: d["pick"].astype(int))
    valued_df = drafted_df.merge(career_df, left_on=["year", "pick"], right_on=["season", "pick"], how="left",
                                 validate="one_to_one", indicator=True)
    print(f"w_av join: {len(drafted_df)} drafted rows -> {len(valued_df)}, "
          f"merge {valued_df['_merge'].value_counts().to_dict()}")
    assert (valued_df["_merge"] == "both").all(), "a reconciled pick is missing from the external file"
    assert (valued_df["w_av"].isna() == valued_df["games"].isna()).all(), "A-09 premise: w_av missing iff games"
    print(f"No NFL game (w_av missing, A-09 -> 0): {int(valued_df['w_av'].isna().sum())}; "
          f"negative w_av: {int((valued_df['w_av'] < 0).sum())}")
    return valued_df.drop(columns=["_merge", "season"]).assign(no_game=lambda d: d["w_av"].isna())


# Dispersion per cell ---------------------------------------------------------------------------


def dispersion(pick, outcome_pct):
    """1 - Spearman(pick, -outcome percentile): 0 = draft order matches outcome order, 1 = unrelated,
    2 = reversed. Ties get average ranks."""
    return 1 - fog.spearman(pick, -np.asarray(outcome_pct, dtype=float))


def bootstrap_dispersion(pick, outcome_pct, n_boot, seed):
    """Dispersion of n_boot resamples of the cell's drafted players (Spearman = Pearson of average ranks)."""
    pick, outcome_pct = np.asarray(pick, dtype=float), np.asarray(outcome_pct, dtype=float)
    rows = np.random.default_rng(seed).integers(0, len(pick), (n_boot, len(pick)))
    a, b = stats.rankdata(pick[rows], axis=1), stats.rankdata(-outcome_pct[rows], axis=1)
    a, b = a - a.mean(axis=1, keepdims=True), b - b.mean(axis=1, keepdims=True)
    with np.errstate(invalid="ignore", divide="ignore"):
        rho = (a * b).sum(axis=1) / np.sqrt((a * a).sum(axis=1) * (b * b).sum(axis=1))
    return 1 - rho


def dispersion_sample(valued_df, variant):
    if variant == "played_only":
        return valued_df[~valued_df["no_game"]].assign(value=lambda d: d["w_av"])
    sample_df = valued_df[valued_df["drafted_raw"] == "Y"] if variant == "raw_field" else valued_df
    return sample_df.assign(value=lambda d: d["w_av"].fillna(0.0))


def dispersion_cells(valued_df):
    rows = []
    for variant, spec in VARIANTS.items():
        sample_df = dispersion_sample(valued_df, variant)
        within = ["position_primary", "cohort"] if spec["percentile_within"] == "position x cohort" else [
            "position_primary", "year"]
        sample_df = sample_df.assign(outcome_pct=sample_df.groupby(within)["value"].rank(pct=True))
        for group in cfg.POSITION_GROUPS:
            for cohort in COHORTS:
                cell_df = sample_df[(sample_df["position_primary"] == group) & (sample_df["cohort"] == cohort)]
                pick, pct = cell_df["pick"].to_numpy(), cell_df["outcome_pct"].to_numpy()
                lo, hi = fog.percentile_interval(bootstrap_dispersion(pick, pct, cfg.N_BOOT_RESOLVE,
                                                                      cell_seed(1910, cohort, group)))
                rows.append({"variant": variant, "position_primary": group, "cohort": cohort,
                             "n_dispersion": len(cell_df), "n_no_game": int(cell_df["no_game"].sum()),
                             "dispersion": dispersion(pick, pct), "dispersion_lo": lo, "dispersion_hi": hi})
    return pd.DataFrame(rows, columns=SNAPSHOT_COLUMNS)


def snapshot_fingerprint(resolve_df):
    """Everything the snapshot depends on besides the external file: the drafted rows that enter the
    dispersion, the pinned career-column checksum, the resampling constants and this step's code."""
    rows_csv = (resolve_df[resolve_df["drafted"] == "Y"][["year", "pick", "position_primary", "cohort", "drafted_raw"]]
                .sort_values(["year", "pick"]).to_csv(index=False))
    return {"drafted_rows_sha256": hashlib.sha256(rows_csv.encode()).hexdigest(),
            "resolve_subset_sha256": cfg.RESOLVE_SUBSET_SHA256, "n_boot": cfg.N_BOOT_RESOLVE,
            "seed": cfg.SEED_MODEL, "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}


def write_snapshot(dispersion_df, resolve_df):
    dispersion_df.to_csv(RESOLVE_SNAPSHOT, index=False)
    meta = {**snapshot_fingerprint(resolve_df),
            "snapshot_csv_sha256": hashlib.sha256(RESOLVE_SNAPSHOT.read_bytes()).hexdigest()}
    RESOLVE_SNAPSHOT_META.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {RESOLVE_SNAPSHOT.name} ({len(dispersion_df)} rows, aggregates only) and its meta file")


def snapshot_cells(resolve_df):
    """Dispersion from the shipped snapshot. Its inputs must be unchanged (fingerprint), the file must not
    have been edited, and the counts that do not depend on the external file must match."""
    if not (RESOLVE_SNAPSHOT.exists() and RESOLVE_SNAPSHOT_META.exists()):
        print(f"No snapshot at {RESOLVE_SNAPSHOT.name}; cannot run the Resolve test.")
        sys.exit(1)
    meta = json.loads(RESOLVE_SNAPSHOT_META.read_text(encoding="utf-8"))
    snapshot_sha = meta.pop("snapshot_csv_sha256")
    assert meta == snapshot_fingerprint(resolve_df), "snapshot is stale: drafted rows, constants or code changed"
    assert hashlib.sha256(RESOLVE_SNAPSHOT.read_bytes()).hexdigest() == snapshot_sha, "snapshot was edited"
    snapshot_df = pd.read_csv(RESOLVE_SNAPSHOT)
    assert list(snapshot_df.columns) == SNAPSHOT_COLUMNS and len(snapshot_df) == len(VARIANTS) * 32
    drafted_df = resolve_df[resolve_df["drafted"] == "Y"]
    expected = {
        "primary": drafted_df.groupby(["position_primary", "cohort"]).size(),
        "raw_field": drafted_df[drafted_df["drafted_raw"] == "Y"].groupby(["position_primary", "cohort"]).size(),
    }
    for variant, counts in expected.items():
        got = snapshot_df[snapshot_df["variant"] == variant].set_index(["position_primary", "cohort"])["n_dispersion"]
        assert got.to_dict() == counts.to_dict(), f"snapshot counts differ from the data: {variant}"
    by_variant = snapshot_df.set_index(["variant", "position_primary", "cohort"])
    primary, played = by_variant.loc["primary"], by_variant.loc["played_only"]
    assert (played["n_dispersion"] == primary["n_dispersion"] - primary["n_no_game"]).all()
    assert (by_variant.loc["year_percentile"]["n_dispersion"] == primary["n_dispersion"]).all()
    return snapshot_df


# Fog per cell ----------------------------------------------------------------------------------


def fog_cells(resolve_df):
    rows = []
    for outcome_field in cfg.OUTCOME_FIELDS:
        labeled_df = resolve_df.assign(y=fog.outcome(resolve_df, outcome_field))
        for group in cfg.POSITION_GROUPS:
            for cohort in COHORTS:
                cell_df = labeled_df[(labeled_df["position_primary"] == group) & (labeled_df["cohort"] == cohort)]
                columns, _ = fog.fit_and_score(cell_df, cfg.FOG_MODELS["M2"], cell_seed(1900, cohort, group))
                rows.append({"outcome_field": outcome_field, "position_primary": group, "cohort": cohort, **columns})
    return pd.DataFrame(rows).assign(
        flag_small_segment=lambda d: (d["n_drafted"] < cfg.MIN_SEGMENT_N) | (d["n_undrafted"] < cfg.MIN_SEGMENT_N))


# Cell-level regression ---------------------------------------------------------------------------


def design(cells_df):
    """Intercept, fog, then fixed effects for the position groups and cohorts present (first level dropped),
    so a bootstrap draw that misses a level keeps a full-rank design."""
    dummies = pd.get_dummies(cells_df[["position_primary", "cohort"]].astype(str), drop_first=True, dtype=float)
    return np.column_stack([np.ones(len(cells_df)), cells_df["fog"].to_numpy(dtype=float), dummies.to_numpy()])


def wls_fog_coef(cells_df):
    """Weighted least-squares fog coefficient; NaN if fog is not identified (its column lies in the span
    of the fixed effects, e.g. every position drawn in one cohort only)."""
    X = design(cells_df)
    root_w = np.sqrt(cells_df["n_dispersion"].to_numpy(dtype=float))
    Xw, yw = X * root_w[:, None], cells_df["dispersion"].to_numpy(dtype=float) * root_w
    if np.linalg.matrix_rank(Xw) != np.linalg.matrix_rank(np.delete(Xw, 1, axis=1)) + 1:
        return np.nan
    return float(np.linalg.lstsq(Xw, yw, rcond=None)[0][1])


def hc3_fit(cells_df):
    """Point estimate with HC3 standard error and a one-sided p-value for coefficient > 0 from the t
    distribution with the residual degrees of freedom (32 cells - 12 parameters = 20)."""
    fit = sm.WLS(cells_df["dispersion"].to_numpy(dtype=float), design(cells_df),
                 weights=cells_df["n_dispersion"].to_numpy(dtype=float)).fit(cov_type="HC3")
    coef, se, df_resid = float(fit.params[1]), float(fit.bse[1]), int(fit.df_resid)
    return {"coef_fog": coef, "se_hc3": se, "df_resid": df_resid,
            "p_one_sided_hc3": float(stats.t.sf(coef / se, df_resid))}


def cell_bootstrap(cells_df, n_boot, seed, by_position=False):
    """Fog coefficient in n_boot resamples of the cells drawn with replacement: iid over all cells
    (primary, D-044) or within each position group (reading sensitivity)."""
    rng = np.random.default_rng(seed)
    groups = cells_df["position_primary"].to_numpy()
    draws = np.empty(n_boot)
    for b in range(n_boot):
        if by_position:
            rows = np.concatenate([rng.choice(np.flatnonzero(groups == g), (groups == g).sum())
                                   for g in cfg.POSITION_GROUPS])
        else:
            rows = rng.integers(0, len(cells_df), len(cells_df))
        draws[b] = wls_fog_coef(cells_df.iloc[rows])
    return draws


def permuted_fog(cells_df, rng):
    """Fog shuffled across the cohorts within each position group (null of no within-position link)."""
    values, groups = cells_df["fog"].to_numpy().copy(), cells_df["position_primary"].to_numpy()
    for g in cfg.POSITION_GROUPS:
        idx = np.flatnonzero(groups == g)
        values[idx] = rng.permutation(values[idx])
    return cells_df.assign(fog=values)


def permutation_null(cells_df, n_perm, seed):
    rng = np.random.default_rng(seed)
    return np.array([wls_fog_coef(permuted_fog(cells_df, rng)) for _ in range(n_perm)])


def resolve_row(cells_df, variant, spec, by_position=False):
    fit = hc3_fit(cells_df)
    assert np.isclose(fit["coef_fog"], wls_fog_coef(cells_df), atol=1e-10), "numpy and statsmodels WLS differ"
    # Same seeds for every variant: paired cell draws and permutations across variants.
    boot = cell_bootstrap(cells_df, cfg.N_BOOT_RESOLVE, [cfg.SEED_MODEL, 1921 if by_position else 1920],
                          by_position)
    null = permutation_null(cells_df, cfg.N_PERM_RESOLVE, [cfg.SEED_MODEL, 1930])
    identified = boot[~np.isnan(boot)]
    share_positive = float((identified > 0).mean())
    boot_lo, boot_hi = fog.percentile_interval(boot)
    return {"variant": variant, "reading": spec["reading"], "outcome_field": spec["outcome_field"],
            "dispersion_sample": spec["sample"], "percentile_within": spec["percentile_within"],
            "bootstrap": "cells within position group" if by_position else "cells iid",
            "n_cells": len(cells_df), "n_dispersion": int(cells_df["n_dispersion"].sum()), **fit,
            "boot_share_positive": share_positive, "coef_boot_lo": boot_lo, "coef_boot_hi": boot_hi,
            "boot_unidentified": int(np.isnan(boot).sum()),
            "null_percentile": float((null <= fit["coef_fog"]).mean()),
            "null_p_one_sided": float((null >= fit["coef_fog"]).mean()),
            "null_p95": float(np.percentile(null, 95)),
            "meets_pass_rule": share_positive >= cfg.RESOLVE_PASS_SHARE,
            "decides_pass": variant == "primary" and not by_position}, boot


# Post hoc power reading (D-046; reported, no rule) ----------------------------------------------


def fixed_effect_residual_variance(values, cells_df):
    """Variance of `values` left after the position and cohort fixed effects (unweighted, df-corrected):
    the variation that identifies the fog coefficient."""
    X = np.delete(design(cells_df), 1, axis=1)
    residuals = values - X @ np.linalg.lstsq(X, values, rcond=None)[0]
    return float(residuals @ residuals / (len(values) - np.linalg.matrix_rank(X)))


def reliability(values, lo, hi, cells_df):
    """Share of the within-fixed-effects variance that is not estimation noise; the noise of a cell is its
    95 % interval width / 3.92, averaged as a variance (classical errors-in-variables reading)."""
    resid_var = fixed_effect_residual_variance(np.asarray(values, dtype=float), cells_df)
    error_var = float(np.mean(((np.asarray(hi) - np.asarray(lo)) / (2 * 1.96)) ** 2))
    return resid_var, error_var, max(0.0, 1 - error_var / resid_var)


def power_row(cells_df, row, boot, primary_row, primary_boot):
    fog_resid, fog_error, fog_rel = reliability(cells_df["fog"], cells_df["fog_lo"], cells_df["fog_hi"], cells_df)
    disp_resid, disp_error, disp_rel = reliability(cells_df["dispersion"], cells_df["dispersion_lo"],
                                                   cells_df["dispersion_hi"], cells_df)
    # Pass rule ~ one-sided 10 % level (share >= 0.90); 80 % power.
    mde = (stats.norm.ppf(cfg.RESOLVE_PASS_SHARE) + stats.norm.ppf(0.8)) * row["se_hc3"]
    is_primary = row["variant"] == "primary"
    # Same cell draws in every variant, so the difference is paired.
    diff_lo, diff_hi = (np.nan, np.nan) if is_primary else fog.percentile_interval(primary_boot - boot)
    return {"variant": row["variant"], "reading": "post hoc (D-046)", "fog_resid_var": fog_resid,
            "fog_error_var": fog_error, "reliability_fog": fog_rel, "dispersion_resid_var": disp_resid,
            "dispersion_error_var": disp_error, "reliability_dispersion": disp_rel,
            "max_observable_partial_r": float(np.sqrt(fog_rel * disp_rel)), "mde_80": float(mde),
            "coef_diff_primary_minus_variant": np.nan if is_primary else primary_row["coef_fog"] - row["coef_fog"],
            "diff_lo": diff_lo, "diff_hi": diff_hi}


def main():
    sample_df = fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS)
    resolve_df = sample_df[sample_df["year"].between(*cfg.RESOLVE_YEARS)].reset_index(drop=True)
    resolve_df = resolve_df.assign(cohort=cohort_labels(resolve_df["year"]))
    assert resolve_df["cohort"].notna().all()
    print(f"Resolve sample {cfg.RESOLVE_YEARS}: {len(resolve_df)} rows, "
          f"{int((resolve_df['drafted'] == 'Y').sum())} drafted (corrected), "
          f"{int((resolve_df['drafted_raw'] == 'Y').sum())} drafted (supplied)")

    career_df, problems = career_values()
    if career_df is None:
        print("FALLBACK: dispersion from the snapshot (" + "; ".join(problems) + ")")
        dispersion_df = snapshot_cells(resolve_df)
    else:
        dispersion_df = dispersion_cells(valued_drafted(resolve_df, career_df))
        write_snapshot(dispersion_df, resolve_df)

    fog_df = fog_cells(resolve_df)
    cells_df = pd.concat(
        [fog_df[fog_df["outcome_field"] == spec["outcome_field"]].merge(
            dispersion_df[dispersion_df["variant"] == variant], on=["position_primary", "cohort"], how="inner",
            validate="one_to_one")
         for variant, spec in VARIANTS.items()], ignore_index=True)
    assert len(cells_df) == len(VARIANTS) * len(cfg.POSITION_GROUPS) * len(COHORTS)
    primary_df = cells_df[cells_df["variant"] == "primary"]
    assert (primary_df["n_dispersion"] >= cfg.RESOLVE_MIN_DRAFTED).all(), "a cell has too few drafted players"
    print(f"Drafted players per cell: {primary_df['n_dispersion'].min()}-{primary_df['n_dispersion'].max()}; "
          f"cells with fewer than {cfg.MIN_SEGMENT_N} undrafted: "
          f"{int((primary_df['n_undrafted'] < cfg.MIN_SEGMENT_N).sum())}")

    results = {variant: resolve_row(cells_df[cells_df["variant"] == variant], variant, spec)
               for variant, spec in VARIANTS.items()}
    results["primary_stratified_bootstrap"] = resolve_row(
        primary_df, "primary_stratified_bootstrap", {**VARIANTS["primary"], "reading": "reading sensitivity (D-044)"},
        by_position=True)
    test_df = pd.DataFrame([row for row, _ in results.values()])
    primary_row, primary_boot = results["primary"]
    power_df = pd.DataFrame([power_row(cells_df[cells_df["variant"] == variant], row, boot, primary_row, primary_boot)
                             for variant, (row, boot) in results.items() if variant in VARIANTS])

    cell_columns = ["variant", "outcome_field", "position_primary", "cohort", "n", "n_drafted", "n_undrafted",
                    "flag_small_segment", "auc", "auc_lo", "auc_hi", "auc_repeat_sd", "fog", "fog_lo", "fog_hi",
                    "n_dispersion", "n_no_game", "dispersion", "dispersion_lo", "dispersion_hi"]
    cells_df[cell_columns].round(6).to_csv(CELLS_TABLE, index=False)
    test_df.round(6).to_csv(TEST_TABLE, index=False)
    power_df.round(6).to_csv(POWER_TABLE, index=False)
    print(f"Wrote {CELLS_TABLE.name} ({len(cells_df)} rows), {TEST_TABLE.name} ({len(test_df)} rows), "
          f"{POWER_TABLE.name} ({len(power_df)} rows)")
    print(test_df.round(3).T.to_string())
    print(power_df.round(4).T.to_string())


if __name__ == "__main__":
    main()
