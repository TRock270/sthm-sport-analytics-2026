"""Step 13: pre-registered checks C1-C15 (method spec v2, section 9).

Inputs: the analysis-ready dataset, data/interim/10_oof_scores.parquet and the tables of steps 10-12;
for C13 the external draft record (X-01) or, when it is unavailable, the aggregate snapshot
data/external/client_band_coverage_snapshot.csv (counts per era x position group, no names).
Output: outputs/tables/fog_checks.csv, one row per check x era x segment x outcome field x variant
x metric. The `reading` column applies the reading rule written in the spec before any result was
seen, so the wording of a finding follows mechanically from it. C11 is the outcome_field column
(every check also runs on drafted_raw); ranking comparisons use the 2022-26 segments that pass the
stakes floor (Spearman) and those that are top-3 eligible (top-3 overlap), both from the primary M2.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from statsmodels.stats.multitest import multipletests  # noqa: E402
from statsmodels.stats.proportion import proportion_confint  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import (  # noqa: E402
    CLIENT_BAND_SNAPSHOT,
    DRAFT_PICKS_CSV,
    DRAFT_REPLAY_MARKER,
    INTERIM_DIR,
    TABLES_DIR,
)

OOF_SCORES = INTERIM_DIR / "10_oof_scores.parquet"
CHECKS_TABLE = TABLES_DIR / "fog_checks.csv"
EXPLANATIONS = {
    "C1": "fog differences are body type, not tests",
    "C2": "fog is only the participation pattern",
    "C3": "fog is the DNP regime (agility tests vanished after 2021)",
    "C4": "fog is driven by players who took no test",
    "C5": "fog is an artifact of dropped z-scores in small cells",
    "C6": "clubs rely more on non-Combine information",
    "C7": "complete testers are a selected group",
    "C8": "the drop is a break inside 2022-26 or at a scheme change",
    "C9": "the 40-yd trend is a back-fill artifact",
    "C10": "the position spread is noise",
    "C11": "results depend on the draft field",
    "C12": "results depend on the 2021 pro days",
    "C13": "Combine attendance differs by position",
    "C14": "fog differences reflect school exposure",
    "C15": "fog is low where a segment has many obvious early picks",
}
COLUMNS = ["check_id", "competing_explanation", "era", "position_primary", "outcome_field", "variant", "metric",
           "value", "value_lo", "value_hi", "n", "n_drafted", "n_undrafted", "rank_primary", "rank_variant",
           "reading"]


def row(check_id, metric, value, era="ALL", group="ALL", outcome_field="drafted", variant="primary", lo=np.nan,
        hi=np.nan, counts=None, reading="reported", rank_primary=np.nan, rank_variant=np.nan):
    counts = counts or {}
    return {"check_id": check_id, "competing_explanation": EXPLANATIONS[check_id], "era": era,
            "position_primary": group, "outcome_field": outcome_field, "variant": variant, "metric": metric,
            "value": value, "value_lo": lo, "value_hi": hi, "n": counts.get("n", np.nan),
            "n_drafted": counts.get("n_drafted", np.nan), "n_undrafted": counts.get("n_undrafted", np.nan),
            "rank_primary": rank_primary, "rank_variant": rank_variant, "reading": reading}


def counts_of(record):
    return {k: record[k] for k in ["n", "n_drafted", "n_undrafted"]}


def variant_fog(sample_df, models, variant, outcome_field, label=None, eras=None):
    """Segment fog plus within-era pooling for a check variant (same CV, intervals and pooling)."""
    labeled_df = sample_df.assign(y=label if label is not None else fog.outcome(sample_df, outcome_field))
    fog_df, _ = fog.fog_by_segment(labeled_df, models, eras=eras or [cfg.PRIORITY_ERA])
    pooled_df, _ = fog.pool_within_era(fog_df.assign(outcome_field=outcome_field, variant=variant))
    return pooled_df


def compare_rankings(check_id, variant, variant_df, flags_df, outcome_field, era=cfg.PRIORITY_ERA, model="M2"):
    """Per-segment fog of a variant next to the primary ranking; Spearman over the stakes-eligible
    segments and top-3 overlap over the top-3-eligible segments. Returns rows and the overlap."""
    keep = ["position_primary", "fog_shrunk", "fog_shrunk_lo", "fog_shrunk_hi", "n", "n_drafted", "n_undrafted",
            "flag_small_segment"]
    variant_era_df = variant_df[(variant_df["era"] == era) & (variant_df["model"] == model)]
    merged_df = flags_df[["position_primary", "fog_shrunk", "eligible", "top3_eligible"]].merge(
        variant_era_df[[c for c in keep if c in variant_era_df.columns]], on="position_primary",
        suffixes=("_primary", ""), how="inner", validate="one_to_one",
    )
    eligible = merged_df["eligible"]
    rank_primary = pd.Series(np.nan, index=merged_df.index)
    rank_variant = pd.Series(np.nan, index=merged_df.index)
    rank_primary[eligible] = fog.rank_by_fog(merged_df.loc[eligible, "fog_shrunk_primary"])
    rank_variant[eligible] = fog.rank_by_fog(merged_df.loc[eligible, "fog_shrunk"])
    rows = [
        row(check_id, "fog_shrunk", r["fog_shrunk"], era, r["position_primary"], outcome_field, variant,
            r["fog_shrunk_lo"], r["fog_shrunk_hi"], counts_of(r), "reported", rank_primary[i], rank_variant[i])
        for i, r in merged_df.iterrows()
    ]
    rho = fog.spearman(merged_df.loc[eligible, "fog_shrunk_primary"], merged_df.loc[eligible, "fog_shrunk"])
    top_primary = fog.top_k(merged_df, "fog_shrunk_primary", merged_df["top3_eligible"])
    top_variant = fog.top_k(merged_df, "fog_shrunk", merged_df["top3_eligible"])
    overlap = len(top_primary & top_variant)
    rows.append(row(check_id, "spearman_eligible", rho, era, "ALL", outcome_field, variant,
                    counts={"n": int(eligible.sum())}))
    rows.append(row(check_id, "top3_overlap", overlap, era, "ALL", outcome_field, variant,
                    reading=f"primary top 3: {', '.join(sorted(top_primary))}; variant: {', '.join(sorted(top_variant))}"))
    return rows, overlap


def check_c1_c2(oof_df):
    """C1: M2 vs M0 (paired); C2: M2 vs MD (paired). Every segment, both fields."""
    rows = []
    scores = oof_df.set_index(["outcome_field", "era", "position_primary", "model"]).sort_index()
    for (outcome_field, era, group), _ in oof_df.groupby(["outcome_field", "era", "position_primary"]):
        get = lambda model: scores.loc[(outcome_field, era, group, model)]  # noqa: E731
        m2, m0, md = get("M2"), get("M0"), get("MD")
        assert (m2["source_row"].to_numpy() == m0["source_row"].to_numpy()).all()
        y = m2["y"].to_numpy(dtype=bool)
        counts = {"n": len(y), "n_drafted": int(y.sum()), "n_undrafted": int((~y).sum())}
        draws = fog.bootstrap_auc(y, [m2["score"].to_numpy(), m0["score"].to_numpy(), md["score"].to_numpy()],
                                  cfg.N_BOOT, fog.segment_seed(era, group))
        auc_m2, auc_m0, auc_md = (fog.auc_rank(y, s["score"].to_numpy()) for s in (m2, m0, md))
        delta = auc_m2 - auc_m0
        lo, hi = fog.percentile_interval(draws[:, 0] - draws[:, 1])
        reading = "tests add little" if lo <= 0 else "tests add information beyond body measures"
        rows.append(row("C1", "delta_auc_tests", delta, era, group, outcome_field, lo=lo, hi=hi, counts=counts,
                        reading=reading))
        incremental = lambda a2, a0: 1 - np.maximum(0, (a2 - a0) / (1 - a0))  # noqa: E731
        inc_lo, inc_hi = fog.percentile_interval(incremental(draws[:, 0], draws[:, 1]))
        rows.append(row("C1", "fog_incremental", float(incremental(auc_m2, auc_m0)), era, group, outcome_field,
                        lo=inc_lo, hi=inc_hi, counts=counts))
        gap = auc_m2 - auc_md
        gap_lo, gap_hi = fog.percentile_interval(draws[:, 0] - draws[:, 2])
        if abs(gap) <= cfg.MD_TOLERANCE:
            reading = "participation signal"
        else:
            reading = "test results add beyond participation" if gap > 0 else "participation-only model above M2"
        rows.append(row("C2", "auc_m2_minus_md", gap, era, group, outcome_field, lo=gap_lo, hi=gap_hi,
                        counts=counts, reading=reading))
        rows.append(row("C2", "auc_md", auc_md, era, group, outcome_field, counts=counts))
    return rows


def check_c3(fog_df, change_df, flags_by_field):
    rows = []
    pooled = change_df[(change_df["scope"] == "pooled") & (change_df["interval_type"] == "oof_score_bootstrap")
                       & (change_df["era_from"] == cfg.EARLY_ERA) & (change_df["era_to"] == cfg.PRIORITY_ERA)]
    for outcome_field in cfg.OUTCOME_FIELDS:
        get = lambda model: pooled[(pooled["model"] == model) & (pooled["outcome_field"] == outcome_field)].iloc[0]  # noqa: E731
        m2, mc = get("M2"), get("MC")
        if not (m2["auc_diff"] < 0 and m2["auc_diff_hi"] < 0):
            reading = "fails: no clear pooled drop under M2"
        elif mc["auc_diff"] < 0 and mc["auc_diff_hi"] < 0:
            reading = "holds: the drop keeps its sign under the common battery and its interval excludes 0"
        else:
            reading = "weakens: word the finding as 'fewer tests taken', not 'tests tell less'"
        for model, record in [("M2", m2), ("MC", mc)]:
            rows.append(row("C3", "pooled_auc_change_2000_16_to_2022_26", record["auc_diff"], "ALL", "ALL",
                            outcome_field, model, record["auc_diff_lo"], record["auc_diff_hi"],
                            reading=reading if model == "MC" else "reported"))
        mc_rows, overlap = compare_rankings("C3", "MC", fog_df[fog_df["outcome_field"] == outcome_field],
                                            flags_by_field[outcome_field], outcome_field, model="MC")
        mc_rows[-1]["reading"] = ("ranking depends on which tests are counted" if overlap < 2
                                  else "top 3 largely shared") + f" ({mc_rows[-1]['reading']})"
        rows += mc_rows
    return rows


def ranking_check(check_id, variant, variant_df, flags_by_field, outcome_field, changed_text, same_text):
    rows, overlap = compare_rankings(check_id, variant, variant_df, flags_by_field[outcome_field], outcome_field)
    rows[-1]["reading"] = (changed_text if overlap < cfg.K_TOP else same_text) + f" ({rows[-1]['reading']})"
    return rows


def check_c4_c5_c14(sample_df, flags_by_field):
    rows = []
    year_z = [f"z_{base}" for base in cfg.TEST_BASES]
    era_z = [f"z_{base}_era" for base in cfg.TEST_BASES]
    fb_z = [f"z_{base}_fb" for base in cfg.TEST_BASES]
    swap = lambda features, new: [new[fb_z.index(f)] if f in fb_z else f for f in features]  # noqa: E731
    m2 = cfg.FOG_MODELS["M2"]
    for outcome_field in cfg.OUTCOME_FIELDS:
        tested_df = sample_df[~sample_df["flag_all_dnp"]]
        rows += ranking_check("C4", "without_all_dnp", variant_fog(tested_df, {"M2": m2}, "without_all_dnp", outcome_field),
                              flags_by_field, outcome_field, "top 3 changes without all-DNP rows", "top 3 unchanged")
        for variant, new in [("z_year_only", year_z), ("z_era_all", era_z)]:
            variant_df = variant_fog(sample_df, {"M2": swap(m2, new)}, variant, outcome_field)
            rows += ranking_check("C5", variant, variant_df, flags_by_field, outcome_field,
                                  "top 3 changes with the z-score reference", "top 3 unchanged")
        tier_models = {"M0": cfg.FOG_MODELS["M0"] + ["school_tier_high"], "M2": m2 + ["school_tier_high"]}
        tier_df = variant_fog(sample_df, tier_models, "with_school_tier", outcome_field)
        rows += ranking_check("C14", "with_school_tier", tier_df, flags_by_field, outcome_field,
                              "school mix is a caveat: top 3 changes", "top 3 unchanged")
        for _, r in tier_df[tier_df["model"] == "M0"].iterrows():
            rows.append(row("C14", "auc_m0_with_tier", r["auc"], r["era"], r["position_primary"], outcome_field,
                            "with_school_tier", r["auc_lo"], r["auc_hi"], counts_of(r)))
    # C5 counts: fallback z-scores per test and segment (all eras).
    for (era, group), segment_df in sample_df.groupby(["era", "position_primary"]):
        for base in cfg.TEST_BASES:
            rows.append(row("C5", f"n_fallback_{base}", int((segment_df[f"z_source_{base}"] == "era").sum()),
                            era, group, "all", "counts", counts={"n": len(segment_df)}))
    return rows


def check_c6_c7_c9(sample_df, pooled_df):
    rows = []
    complete = sample_df["n_tests_completed"] == len(cfg.TEST_BASES)
    for outcome_field in cfg.OUTCOME_FIELDS:
        for era in cfg.ERAS:
            era_df = sample_df[sample_df["era"] == era].assign(y=lambda d: fog.outcome(d, outcome_field))
            complete_df = era_df[complete[era_df.index]]
            columns, _ = fog.fit_and_score(complete_df, cfg.FOG_MODELS["M2"], fog.era_seed(era), cfg.POSITION_GROUPS)
            rows.append(row("C6", "pooled_auc_m2", columns["auc"], era, "ALL", outcome_field, "complete_testers",
                            columns["auc_lo"], columns["auc_hi"], counts_of(columns)))
            all_rows = pooled_df[(pooled_df["era"] == era) & (pooled_df["model"] == "M2")
                                 & (pooled_df["outcome_field"] == outcome_field)].iloc[0]
            rows.append(row("C6", "pooled_auc_m2", all_rows["auc"], era, "ALL", outcome_field, "all_rows",
                            all_rows["auc_lo"], all_rows["auc_hi"], counts_of(all_rows)))
            # C7: selection of complete testers (drafted share with Wilson interval, median pick).
            pick_column = "pick" if outcome_field == "drafted" else "pick_raw"
            for variant, group_df in [("complete_testers", complete_df), ("others", era_df[~complete[era_df.index]])]:
                drafted = group_df["y"].to_numpy(dtype=bool)
                lo, hi = proportion_confint(drafted.sum(), len(drafted), method="wilson")
                rows.append(row("C7", "drafted_share", drafted.mean(), era, "ALL", outcome_field, variant, lo, hi,
                                {"n": len(drafted), "n_drafted": int(drafted.sum()), "n_undrafted": int((~drafted).sum())}))
                picks = pd.to_numeric(group_df.loc[drafted, pick_column]).to_numpy(dtype=float)
                rng = np.random.default_rng([cfg.SEED_MODEL, 400 + list(cfg.ERAS).index(era)])
                medians = np.median(rng.choice(picks, (cfg.N_BOOT, len(picks))), axis=1)
                m_lo, m_hi = fog.percentile_interval(medians)
                rows.append(row("C7", "median_pick_drafted", float(np.median(picks)), era, "ALL", outcome_field,
                                variant, m_lo, m_hi, {"n": len(picks)}))
        # C9: 40-alone pooled per era; 2000-16 also without the forty-only rows (DQ-09 back-fill).
        forty = ["z_forty_yd_dash_fb", "dnp_forty_yd_dash"]
        for era in cfg.ERAS:
            era_df = sample_df[sample_df["era"] == era].assign(y=lambda d: fog.outcome(d, outcome_field))
            subsets = [("all_rows", era_df)]
            if era == cfg.EARLY_ERA:
                subsets.append(("without_forty_only_pre2017", era_df[~era_df["flag_forty_only_pre2017"]]))
            for variant, subset_df in subsets:
                columns, _ = fog.fit_and_score(subset_df, forty, fog.era_seed(era), cfg.POSITION_GROUPS)
                rows.append(row("C9", "pooled_auc_forty_alone", columns["auc"], era, "ALL", outcome_field, variant,
                                columns["auc_lo"], columns["auc_hi"], counts_of(columns),
                                "40-yd era comparisons use 2017+ only in any deliverable"))
    return rows


def segment_aucs_single_repeat(X, y, labels):
    aucs = []
    for group in cfg.POSITION_GROUPS:
        mask = labels == group
        scores, _ = fog.oof_scores(X[mask], y[mask], cfg.C_RIDGE, cfg.CV_SPLITS, 1, cfg.SEED_MODEL)
        aucs.append(fog.auc_rank(y[mask], scores))
    return np.array(aucs)


def check_c10(sample_df, oof_df):
    """Permutation null for the spread of the 8 segment AUCs in 2022-26 and per-group tests."""
    rows = []
    recent_df = sample_df[sample_df["era"] == cfg.PRIORITY_ERA]
    X = fog.feature_matrix(recent_df, cfg.FOG_MODELS["M2"])
    labels, years = recent_df["position_primary"].to_numpy(), recent_df["year"].to_numpy()
    for outcome_field in cfg.OUTCOME_FIELDS:
        y = fog.outcome(recent_df, outcome_field)
        observed_sd = float(np.std(segment_aucs_single_repeat(X, y, labels), ddof=1))
        rng = np.random.default_rng([cfg.SEED_MODEL, 300])
        null_sd = np.empty(cfg.N_PERM)
        for p in range(cfg.N_PERM):
            shuffled = labels.copy()
            for year in np.unique(years):
                in_year = years == year
                shuffled[in_year] = rng.permutation(shuffled[in_year])
            null_sd[p] = np.std(segment_aucs_single_repeat(X, y, shuffled), ddof=1)
        threshold = float(np.quantile(null_sd, cfg.NULL_QUANTILE))
        p_value = (1 + int((null_sd >= observed_sd).sum())) / (cfg.N_PERM + 1)
        holds = observed_sd > threshold
        rows.append(row("C10", "sd_segment_auc_single_repeat", observed_sd, cfg.PRIORITY_ERA, "ALL", outcome_field,
                        lo=float(null_sd.mean()), hi=threshold,
                        reading=("holds: spread exceeds the 95th percentile of the null" if holds else
                                 "fails: no detectable spread; section 9 fallback applies") + f" (p = {p_value:.4f})"))
        # Per group: AUC minus the mean of the other 7, from the primary out-of-fold scores.
        primary = oof_df[(oof_df["model"] == "M2") & (oof_df["outcome_field"] == outcome_field)
                         & (oof_df["era"] == cfg.PRIORITY_ERA)]
        aucs, draws = [], []
        for group in cfg.POSITION_GROUPS:
            group_df = primary[primary["position_primary"] == group]
            y_group, scores = group_df["y"].to_numpy(dtype=bool), group_df["score"].to_numpy()
            aucs.append(fog.auc_rank(y_group, scores))
            draws.append(fog.bootstrap_auc(y_group, scores, cfg.N_BOOT, fog.segment_seed(cfg.PRIORITY_ERA, group))[:, 0])
        aucs, draws = np.array(aucs), np.column_stack(draws)
        p_raw, diffs = [], []
        for g in range(len(cfg.POSITION_GROUPS)):
            others = [i for i in range(len(cfg.POSITION_GROUPS)) if i != g]
            diff_draws = draws[:, g] - draws[:, others].mean(axis=1)
            diffs.append((aucs[g] - aucs[others].mean(), *fog.percentile_interval(diff_draws)))
            tail = min((diff_draws <= 0).sum(), (diff_draws >= 0).sum())
            p_raw.append(min(1.0, 2 * (tail + 1) / (cfg.N_BOOT + 1)))
        p_holm = multipletests(p_raw, method="holm")[1]
        for g, group in enumerate(cfg.POSITION_GROUPS):
            diff, lo, hi = diffs[g]
            named = p_holm[g] < cfg.HOLM_ALPHA
            rows.append(row("C10", "auc_minus_mean_of_others", diff, cfg.PRIORITY_ERA, group, outcome_field, lo=lo,
                            hi=hi, reading=(f"different (Holm p = {p_holm[g]:.4f})" if named
                                            else f"not named as different (Holm p = {p_holm[g]:.4f})")))
        print(f"  C10 {outcome_field}: observed SD {observed_sd:.4f}, null 95th pct {threshold:.4f}, p {p_value:.4f}")
    return rows


def check_c11(fog_df, flags_by_field):
    raw_df = fog_df[fog_df["outcome_field"] == "drafted_raw"]
    rows, overlap = compare_rankings("C11", "drafted_raw", raw_df, flags_by_field["drafted"], "drafted_raw")
    rows[-1]["reading"] = ("top 3 depends on the draft field" if overlap < cfg.K_TOP else "top 3 unchanged") + \
        f" ({rows[-1]['reading']})"
    return rows


def check_c12(sample_df, fog_df):
    rows = []
    no_2021_df = sample_df[~sample_df["is_proday_2021"]]
    for outcome_field in cfg.OUTCOME_FIELDS:
        variant_df = variant_fog(no_2021_df, {"M2": cfg.FOG_MODELS["M2"]}, "without_2021", outcome_field,
                                 eras=[cfg.TRAINING_ERA])
        primary_df = fog_df[(fog_df["model"] == "M2") & (fog_df["outcome_field"] == outcome_field)
                            & (fog_df["era"] == cfg.TRAINING_ERA)]
        merged_df = primary_df[["position_primary", "fog_shrunk"]].merge(
            variant_df, on="position_primary", suffixes=("_primary", ""), validate="one_to_one")
        ranks_primary, ranks_variant = fog.rank_by_fog(merged_df["fog_shrunk_primary"]), fog.rank_by_fog(merged_df["fog_shrunk"])
        for i, r in merged_df.iterrows():
            rows.append(row("C12", "fog_shrunk", r["fog_shrunk"], cfg.TRAINING_ERA, r["position_primary"], outcome_field,
                            "without_2021", r["fog_shrunk_lo"], r["fog_shrunk_hi"], counts_of(r),
                            rank_primary=ranks_primary[i], rank_variant=ranks_variant[i]))
        rows.append(row("C12", "spearman_all_8", fog.spearman(merged_df["fog_shrunk_primary"], merged_df["fog_shrunk"]),
                        cfg.TRAINING_ERA, "ALL", outcome_field, "without_2021"))
        stakes_df = fog.stakes_by_segment(no_2021_df, outcome_field)
        rows.append(row("C12", "s_min", stakes_df["s_min"].iloc[0], cfg.TRAINING_ERA, "ALL", outcome_field,
                        "without_2021"))
        for _, r in stakes_df[stakes_df["era"] == cfg.PRIORITY_ERA].iterrows():
            rows.append(row("C12", "eligible_2022_26", float(r["eligible"]), cfg.PRIORITY_ERA, r["position_primary"],
                            outcome_field, "without_2021"))
        # Pooled M2 in 2017-21 without 2021.
        era_df = no_2021_df[no_2021_df["era"] == cfg.TRAINING_ERA].assign(y=lambda d: fog.outcome(d, outcome_field))
        columns, _ = fog.fit_and_score(era_df, cfg.FOG_MODELS["M2"], fog.era_seed(cfg.TRAINING_ERA), cfg.POSITION_GROUPS)
        rows.append(row("C12", "pooled_auc_m2", columns["auc"], cfg.TRAINING_ERA, "ALL", outcome_field, "without_2021",
                        columns["auc_lo"], columns["auc_hi"], counts_of(columns)))
    return rows


def external_client_band_counts():
    """External client-band picks per era x position group (C13). Matched picks take the file's
    position group, unmatched picks the fixed map in config. Live run: from the X-01 download, and
    the aggregate is saved as a snapshot; replay mode (D-025): from the snapshot."""
    if DRAFT_REPLAY_MARKER.exists() or not DRAFT_PICKS_CSV.exists():
        print(f"  C13: external file unavailable or changed, using {CLIENT_BAND_SNAPSHOT.name}")
        return pd.read_csv(CLIENT_BAND_SNAPSHOT)
    picks_df = pd.read_csv(DRAFT_PICKS_CSV, usecols=["season", "round", "pick", "position"], low_memory=False)
    picks_df = picks_df[picks_df["season"].between(cfg.FIRST_YEAR, cfg.LAST_YEAR)]
    assert len(picks_df) == cfg.EXPECTED_DRAFT_PICKS
    low, high = cfg.CLIENT_BAND_SLOTS
    band_df = picks_df.assign(
        round_slot=picks_df["pick"] - picks_df.groupby(["season", "round"])["pick"].transform("min") + 1
    ).query("@low <= round_slot <= @high")
    file_df = pd.read_csv(fog.DATASET_CSV, usecols=["year", "pick", "drafted", "position_primary"]).query("drafted == 'Y'")
    matched_df = band_df.merge(
        file_df.rename(columns={"year": "season"}), on=["season", "pick"], how="left", validate="one_to_one",
        indicator=True,
    )
    print(f"  C13: {len(band_df)} external client-band picks, merge {matched_df['_merge'].value_counts().to_dict()}")
    unmapped = set(matched_df.loc[matched_df["_merge"] == "left_only", "position"]) - set(cfg.C13_POSITION_MAP)
    assert not unmapped, f"nflverse positions without a C13 group: {unmapped}"
    counts_df = (
        matched_df.assign(
            position_group=matched_df["position_primary"].fillna(matched_df["position"].map(cfg.C13_POSITION_MAP)),
            era=lambda d: pd.cut(d["season"], [cfg.FIRST_YEAR - 1] + [last for _, last in cfg.ERAS.values()],
                                 labels=list(cfg.ERAS)).astype(str),
        )
        .groupby(["era", "position_group"]).size().rename("external_client_band_picks").reset_index()
    )
    counts_df.to_csv(CLIENT_BAND_SNAPSHOT, index=False)
    return counts_df


def check_c13(stakes_df):
    rows = []
    external_df = external_client_band_counts()
    file_df = stakes_df[stakes_df["outcome_field"] == "drafted"]
    coverage_df = file_df.merge(external_df.rename(columns={"position_group": "position_primary"}),
                                on=["era", "position_primary"], how="left", validate="one_to_one")
    for _, r in coverage_df.iterrows():
        share = r["client_band_picks"] / r["external_client_band_picks"]
        lo, hi = proportion_confint(r["client_band_picks"], r["external_client_band_picks"], method="wilson")
        rows.append(row("C13", "share_of_external_client_band_picks_in_sample", share, r["era"], r["position_primary"],
                        "drafted", lo=lo, hi=hi, counts={"n": int(r["external_client_band_picks"])},
                        reading="ranking statements are conditional on Combine or pro-day attendance"))
    return rows


def check_c15(sample_df, flags_by_field):
    """Client-relevant fog: client-band picks vs undrafted; other drafted rows left out."""
    rows = []
    for outcome_field in cfg.OUTCOME_FIELDS:
        drafted, band = fog.outcome(sample_df, outcome_field), fog.client_band(sample_df, outcome_field)
        keep = band | ~drafted
        client_df = sample_df[keep]
        variant_df = variant_fog(client_df, {"M2": cfg.FOG_MODELS["M2"]}, "client_band_vs_undrafted", outcome_field,
                                 label=band[keep])
        variant_df = variant_df.assign(
            flag_small_segment=(variant_df["n_drafted"] < cfg.MIN_SEGMENT_N) | (variant_df["n_undrafted"] < cfg.MIN_SEGMENT_N)
        )
        rows += ranking_check("C15", "client_band_vs_undrafted", variant_df, flags_by_field, outcome_field,
                              "top 3 differs: show the client-relevant version and revisit FOG_METRIC before Phase 4",
                              "top 3 unchanged")
        for r in rows:
            if r["check_id"] == "C15" and r["metric"] == "fog_shrunk" and r["outcome_field"] == outcome_field:
                small = variant_df.loc[variant_df["position_primary"] == r["position_primary"], "flag_small_segment"].iloc[0]
                r["reading"] = "small segment (fewer than 30 client-band picks or undrafted)" if small else "reported"
    return rows


def main():
    sample_df = fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS)
    oof_df = pd.read_parquet(OOF_SCORES)
    fog_df = pd.read_csv(TABLES_DIR / "fog_by_segment.csv")
    stakes_df = pd.read_csv(TABLES_DIR / "stakes_by_segment.csv")
    pooled_df = pd.read_csv(TABLES_DIR / "fog_pooled_by_era.csv")
    change_df = pd.read_csv(TABLES_DIR / "fog_era_change.csv")
    flags_by_field = {field: fog.priority_flags(fog_df, stakes_df, field) for field in cfg.OUTCOME_FIELDS}

    rows = []
    for name, step in [
        ("C1, C2", lambda: check_c1_c2(oof_df)),
        ("C3", lambda: check_c3(fog_df, change_df, flags_by_field)),
        ("C4, C5, C14", lambda: check_c4_c5_c14(sample_df, flags_by_field)),
        ("C6, C7, C9", lambda: check_c6_c7_c9(sample_df, pooled_df)),
        ("C10", lambda: check_c10(sample_df, oof_df)),
        ("C11", lambda: check_c11(fog_df, flags_by_field)),
        ("C12", lambda: check_c12(sample_df, fog_df)),
        ("C13", lambda: check_c13(stakes_df)),
        ("C15", lambda: check_c15(sample_df, flags_by_field)),
    ]:
        print(f"Running {name}")
        rows += step()
    rows.append(row("C8", "see fog_by_year.csv and outputs/figures/going_dark_trend", np.nan,
                    reading="reported as a figure; breaks inspected at 2018, 2021, 2024; no pass rule"))
    checks_df = pd.DataFrame(rows)[COLUMNS]
    # Reading rules apply to the corrected field; supplied-field rows are the C11 side-by-side view.
    judged = (checks_df["outcome_field"] == "drafted_raw") & (checks_df["reading"] != "reported")
    checks_df.loc[judged, "reading"] = "supplied field (C11, side by side): " + checks_df.loc[judged, "reading"]
    assert set(checks_df["check_id"]) == set(EXPLANATIONS)
    checks_df.round(6).to_csv(CHECKS_TABLE, index=False)
    print(f"Wrote {CHECKS_TABLE.name} ({len(checks_df)} rows)")
    summary_df = checks_df[(checks_df["position_primary"] == "ALL") | checks_df["reading"].str.startswith(("holds", "fails", "weakens", "different"))]
    print(summary_df[["check_id", "era", "outcome_field", "variant", "metric", "value", "value_lo", "value_hi",
                      "reading"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
