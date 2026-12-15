"""Step 11: pooled fog by era and by year, era changes (method spec v2, sections 5-6, check C8).

Inputs: data/processed/nfl_combine_analysis_ready.csv, data/interim/10_oof_scores.parquet. Outputs:
- outputs/tables/fog_pooled_by_era.csv: pooled models (all 8 groups, position dummies) per era
- outputs/tables/fog_era_change.csv: pooled and per-segment AUC differences between eras
- outputs/tables/fog_by_year.csv: pooled M2 fitted within each year (C8; reading D-036)
- outputs/figures/going_dark_trend.png/.svg
Era differences come from independent bootstraps of the two eras (disjoint samples).
"""

import sys
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import FIGURES_DIR, INTERIM_DIR, TABLES_DIR  # noqa: E402

OOF_SCORES = INTERIM_DIR / "10_oof_scores.parquet"
POOLED_TABLE = TABLES_DIR / "fog_pooled_by_era.csv"
CHANGE_TABLE = TABLES_DIR / "fog_era_change.csv"
YEAR_TABLE = TABLES_DIR / "fog_by_year.csv"
FIGURE = FIGURES_DIR / "going_dark_trend"
TREND_MODELS = ["M1", "M2", "MC"]  # method spec section 12
REFIT_PAIR = (cfg.EARLY_ERA, cfg.PRIORITY_ERA)  # headline era change with a refit interval (D-033)


def difference_row(scope, group, model, outcome_field, era_from, era_to, draws_from, draws_to, auc_from,
                   auc_to, n_from, n_to, interval_type):
    diff_draws = draws_to - draws_from
    lo, hi = fog.percentile_interval(diff_draws)
    return {
        "scope": scope, "position_primary": group, "model": model, "outcome_field": outcome_field,
        "era_from": era_from, "era_to": era_to, "n_from": n_from, "n_to": n_to,
        "auc_from": auc_from, "auc_to": auc_to, "auc_diff": auc_to - auc_from,
        "auc_diff_lo": lo, "auc_diff_hi": hi,
        "fog_diff": -2 * (auc_to - auc_from), "fog_diff_lo": -2 * hi, "fog_diff_hi": -2 * lo,
        "interval_type": interval_type,
    }


def pooled_by_era(sample_df):
    """Pooled models per era; keeps the bootstrap and refit draws for the era differences."""
    rows, draws = [], {}
    for outcome_field in cfg.OUTCOME_FIELDS:
        for era in cfg.ERAS:
            era_df = sample_df[sample_df["era"] == era].assign(y=lambda d: fog.outcome(d, outcome_field))
            y = era_df["y"].to_numpy(dtype=bool)
            for model in TREND_MODELS:
                columns, scores = fog.fit_and_score(
                    era_df, cfg.FOG_MODELS[model], fog.era_seed(era), position_groups=cfg.POSITION_GROUPS
                )
                draws[(outcome_field, era, model, "oof")] = fog.bootstrap_auc(y, scores, cfg.N_BOOT, fog.era_seed(era))[:, 0]
                row = {"era": era, "model": model, "outcome_field": outcome_field, **columns,
                       "auc_refit_lo": np.nan, "auc_refit_hi": np.nan}
                if model == "M2" and era in REFIT_PAIR:
                    X = fog.feature_matrix(era_df, cfg.FOG_MODELS[model], cfg.POSITION_GROUPS)
                    refit = fog.refit_oob_auc(X, y, cfg.C_RIDGE, cfg.N_BOOT_REFIT, fog.era_seed(era))
                    draws[(outcome_field, era, model, "refit")] = refit
                    row["auc_refit_lo"], row["auc_refit_hi"] = fog.percentile_interval(refit)
                rows.append(row)
                print(f"  pooled {outcome_field} {era} {model}: AUC {columns['auc']:.3f} "
                      f"[{columns['auc_lo']:.3f}, {columns['auc_hi']:.3f}] n={columns['n']}")
    return pd.DataFrame(rows), draws


def era_changes(pooled_df, pooled_draws, oof_df):
    rows = []
    pooled = pooled_df.set_index(["outcome_field", "era", "model"])
    for outcome_field in cfg.OUTCOME_FIELDS:
        for model in TREND_MODELS:
            for era_from, era_to in combinations(cfg.ERAS, 2):
                a, b = pooled.loc[(outcome_field, era_from, model)], pooled.loc[(outcome_field, era_to, model)]
                rows.append(difference_row(
                    "pooled", "ALL", model, outcome_field, era_from, era_to,
                    pooled_draws[(outcome_field, era_from, model, "oof")],
                    pooled_draws[(outcome_field, era_to, model, "oof")],
                    a["auc"], b["auc"], a["n"], b["n"], "oof_score_bootstrap"))
                if model == "M2" and (era_from, era_to) == REFIT_PAIR:
                    rows.append(difference_row(
                        "pooled", "ALL", model, outcome_field, era_from, era_to,
                        pooled_draws[(outcome_field, era_from, model, "refit")],
                        pooled_draws[(outcome_field, era_to, model, "refit")],
                        a["auc"], b["auc"], a["n"], b["n"], "refit_oob_bootstrap"))
    # Per segment: the out-of-fold scores of step 10, resampled with the same segment seeds.
    for (outcome_field, model, group), group_df in oof_df[oof_df["model"].isin(TREND_MODELS)].groupby(
        ["outcome_field", "model", "position_primary"]
    ):
        by_era = {}
        for era in cfg.ERAS:
            era_df = group_df[group_df["era"] == era]
            y, scores = era_df["y"].to_numpy(dtype=bool), era_df["score"].to_numpy()
            by_era[era] = (fog.bootstrap_auc(y, scores, cfg.N_BOOT, fog.segment_seed(era, group))[:, 0],
                           fog.auc_rank(y, scores), len(y))
        for era_from, era_to in combinations(cfg.ERAS, 2):
            (d_from, a_from, n_from), (d_to, a_to, n_to) = by_era[era_from], by_era[era_to]
            rows.append(difference_row("segment", group, model, outcome_field, era_from, era_to, d_from, d_to,
                                       a_from, a_to, n_from, n_to, "oof_score_bootstrap"))
    return pd.DataFrame(rows)


def fog_by_year(sample_df):
    rows = []
    for outcome_field in cfg.OUTCOME_FIELDS:
        for year, year_df in sample_df.groupby("year"):
            year_df = year_df.assign(y=lambda d: fog.outcome(d, outcome_field))
            columns, _ = fog.fit_and_score(
                year_df, cfg.FOG_MODELS["M2"], [cfg.SEED_MODEL, int(year)], position_groups=cfg.POSITION_GROUPS
            )
            rows.append({"year": int(year), "era": year_df["era"].iloc[0], "model": "M2",
                         "outcome_field": outcome_field, **columns})
    return pd.DataFrame(rows)


def plot_trend(year_df, pooled_df):
    """Pooled M2 AUC per year with 95 % intervals; era means as reference steps; break years."""
    ink, muted, surface, series = "#0b0b0b", "#52514e", "#fcfcfb", "#2a78d6"
    fig, ax = plt.subplots(figsize=(9, 4.5), facecolor=surface)
    ax.set_facecolor(surface)
    for field, color, style, label in [("drafted", series, "-", "corrected draft field"),
                                        ("drafted_raw", muted, "--", "supplied draft field")]:
        field_df = year_df[year_df["outcome_field"] == field]
        if field == "drafted":
            ax.fill_between(field_df["year"], field_df["auc_lo"], field_df["auc_hi"], color=series, alpha=0.15,
                            linewidth=0)
        ax.plot(field_df["year"], field_df["auc"], style, color=color, linewidth=2, marker="o", markersize=4,
                label=label)
    for era, (first, last) in cfg.ERAS.items():
        era_auc = pooled_df.query("model == 'M2' and outcome_field == 'drafted' and era == @era")["auc"].iloc[0]
        ax.hlines(era_auc, first - 0.4, last + 0.4, color=ink, linewidth=1, alpha=0.6)
        ax.text((first + last) / 2, 0.88, f"{era}\nera model AUC {era_auc:.2f}", ha="center", va="top",
                fontsize=8, color=muted)
    for year in cfg.BREAK_YEARS:
        ax.axvline(year, color=muted, linewidth=0.8, linestyle=":")
    ax.axhline(0.5, color=muted, linewidth=0.8)
    ax.text(cfg.ERAS[cfg.EARLY_ERA][0], 0.505, "coin flip (AUC 0.5)", fontsize=8, color=muted)
    ax.set_ylim(0.45, 0.9)
    ax.set_xlabel("Combine / pro-day year", color=ink)
    ax.set_ylabel("AUC, drafted vs undrafted (out of fold)", color=ink)
    ax.set_title("Pooled M2 per year, 95 % intervals (corrected field); dotted lines: 2018, 2021, 2024",
                 fontsize=10, color=ink, loc="left")
    ax.legend(frameon=False, fontsize=8, loc="lower center", ncol=2)
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color="#e5e4e0", linewidth=0.6)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(FIGURE.with_suffix(".png"), dpi=200, metadata={"Software": None})
    fig.savefig(FIGURE.with_suffix(".svg"), metadata={"Date": None, "Creator": None})
    plt.close(fig)


def main():
    plt.rcParams["svg.hashsalt"] = str(cfg.SEED_MODEL)  # deterministic SVG ids
    sample_df = fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS)
    oof_df = pd.read_parquet(OOF_SCORES)
    pooled_df, pooled_draws = pooled_by_era(sample_df)
    change_df = era_changes(pooled_df, pooled_draws, oof_df)
    year_df = fog_by_year(sample_df)

    assert (pooled_df.groupby(["outcome_field", "model"])["n"].sum() == cfg.ANALYSIS_SAMPLE_ROWS).all()
    assert (year_df.groupby("outcome_field")["n"].sum() == cfg.ANALYSIS_SAMPLE_ROWS).all()
    assert len(year_df) == 2 * (cfg.LAST_YEAR - cfg.FIRST_YEAR + 1)

    pooled_df.round(6).to_csv(POOLED_TABLE, index=False)
    change_df.round(6).to_csv(CHANGE_TABLE, index=False)
    year_df.round(6).to_csv(YEAR_TABLE, index=False)
    plot_trend(year_df, pooled_df)
    print(f"Wrote {POOLED_TABLE.name}, {CHANGE_TABLE.name} ({len(change_df)} rows), {YEAR_TABLE.name}, "
          f"{FIGURE.name}.png/.svg")
    print(change_df.query("scope == 'pooled' and model == 'M2'").round(3).to_string(index=False))
    print(year_df.query("outcome_field == 'drafted'")[["year", "n", "auc", "auc_lo", "auc_hi"]].round(3)
          .to_string(index=False))


if __name__ == "__main__":
    main()
