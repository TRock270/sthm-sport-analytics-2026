"""Step 28 (Phase 6, D-085 item 9): the deck figures for S3, S4 and S6, drawn from the analysis tables only.

- S3 (deck_s3_drafted_rate): drafted share of recorded participants per year, supplied coding vs corrected draft
  fields (draft_reconciliation_by_year.csv). The gap is a recode count, not a sampling estimate, so the figure gives
  n per year instead of an interval.
- S4 (deck_s4_missing_common_tests): share of client-band picks without the full common battery in the file, by era
  with 95% Wilson intervals, single drafts as context with their intervals (takers_share.csv).
- S6 (deck_s6_scout_days): baseline allocation of the ALLOC_N_BASE additional scout-days by position group with 95%
  intervals over the N_ALLOC_DRAWS posterior draws, one bar color: the tiers are descriptive only and not shown
  (D-087; allocation.csv, priority_tiers.csv for p_below_floor).

- ES (es_missing_common_tests): the S4 chart at executive-summary size (D-091).

S8 is a native table in the deck, so it has no figure here. Style and colors: src/viz/style.py. Every number printed
on a figure is read from its table here; the asserts stop the step if a table no longer matches the storyline
(deliverables/presentation/storyline.md). Label positions are layout choices for these figures and stay here.
Output: outputs/figures/<stem>.png (300 dpi) and .svg, byte-identical on a rebuild.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import matplotlib  # noqa: E402

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import PercentFormatter  # noqa: E402

from src.utils import config as cfg  # noqa: E402
from src.utils.paths import FIGURES_DIR, TABLES_DIR  # noqa: E402
from src.viz import style  # noqa: E402

N_YEARS = cfg.LAST_YEAR - cfg.FIRST_YEAR + 1
YEAR_TICKS = [2000, 2005, 2010, 2015, 2020, cfg.LAST_YEAR]
S3_GAP_YEARS = [2021, 2023, cfg.LAST_YEAR]  # the three gaps the S3 slide text names
STORYLINE_TOP3 = ["OL", "DB", "DL"]
STORYLINE_ORDER = STORYLINE_TOP3 + ["WR", "RB", "TE", "LB", "QB"]  # S6 chart line


def pct(x, digits=1):
    return f"{100 * x:.{digits}f}"


def short_era(era):
    return era.replace("-20", "-")  # "2000-2016" -> "2000-16"


def s3_drafted_rate():
    year_df = pd.read_csv(TABLES_DIR / "draft_reconciliation_by_year.csv").sort_values("year").set_index("year")
    n_lo, n_hi = year_df["n_rows"].min(), year_df["n_rows"].max()
    gap = year_df["difference_pts"]
    print(f"S3: {len(year_df)} years, n_rows {n_lo} to {n_hi}, gaps {gap.loc[S3_GAP_YEARS].round(1).to_dict()}")
    n_to_y, y_to_n = int(year_df["recoded_n_to_y"].sum()), int(year_df["recoded_y_to_n"].sum())
    assert len(year_df) == N_YEARS and list(gap.loc[S3_GAP_YEARS].round(1)) == [6.5, 10.0, 11.7]
    assert (n_to_y, y_to_n) == (195, 8), "S3 method line: 195 to drafted, 8 the other way"

    fig, ax = plt.subplots(figsize=style.FIGSIZE)
    years, raw, corrected = year_df.index, year_df["drafted_rate_raw"], year_df["drafted_rate_corrected"]
    ax.fill_between(years, raw, corrected, color=style.GREEN_WASH, alpha=style.WASH_ALPHA, linewidth=0)
    ax.plot(years, raw, color=style.GRAY_DARK, linewidth=2.0)
    ax.plot(years, corrected, color=style.GREEN, linewidth=2.4)
    # Gap labels: 2021 and 2023 below the supplied line, the last year above the corrected line.
    for year in S3_GAP_YEARS:
        above = year == cfg.LAST_YEAR
        y = corrected.loc[year] + 0.04 if above else raw.loc[year] - 0.045
        ax.text(year, y, f"+{gap.loc[year]:.1f}", ha="center", va="center", fontsize=style.SIZE_ANNOTATION,
                color=style.INK, fontweight="bold")
    ax.text(2021, raw.loc[2021] - 0.105, "2021: pro days,\nno Combine", ha="center", va="center",
            fontsize=style.SIZE_ANNOTATION, color=style.INK_MUTED, linespacing=1.15)
    ax.set_xlim(cfg.FIRST_YEAR - 0.5, cfg.LAST_YEAR + 1.2)
    ax.set_ylim(0.25, 0.82)
    ax.set_xticks(YEAR_TICKS)
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set_ylabel("Drafted share of recorded players")
    ax.yaxis.grid(True)
    ax.set_axisbelow(True)
    handles = [
        Line2D([0], [0], color=style.GRAY_DARK, linewidth=2.0, label="Supplied file coding"),
        Line2D([0], [0], color=style.GREEN, linewidth=2.4, label="Corrected draft fields"),
        Patch(facecolor=style.GREEN_WASH, alpha=style.WASH_ALPHA * 2, label="Gap, labeled in points"),
    ]
    ax.legend(handles=handles, loc="lower left", handlelength=1.6)
    # Caption outside the tight layout, so it does not shrink the plot.
    fig.text(0.015, 0.02, f"Records per year: {n_lo} to {n_hi}.\nThe gap is net: {n_to_y} records corrected to "
             f"drafted, {y_to_n} to undrafted.", fontsize=style.SIZE_ANNOTATION, color=style.INK_MUTED,
             ha="left", va="bottom", linespacing=1.2)
    fig.tight_layout(rect=(0, 0.14, 1, 1))
    style.save(fig, "deck_s3_drafted_rate", FIGURES_DIR)
    plt.close(fig)


def s4_missing_common_tests():
    share_df = pd.read_csv(TABLES_DIR / "takers_share.csv")
    era_df = share_df.query("level == 'era'").set_index("key")
    year_df = share_df.query("level == 'year'").assign(year=lambda d: d["key"].astype(int)).sort_values("year")
    print(f"S4: era picks {era_df['client_band_picks'].to_dict()}")
    assert list(era_df.index) == list(cfg.ERAS) and len(year_df) == N_YEARS
    assert pct(era_df.loc[cfg.PRIORITY_ERA, "band_share_without_battery"]) == "38.5"
    assert era_df.loc[cfg.PRIORITY_ERA, "client_band_picks"] == 400

    fig, ax = plt.subplots(figsize=style.FIGSIZE)
    ax.vlines(year_df["year"], year_df["band_share_lo"], year_df["band_share_hi"], color=style.GRID, linewidth=2.0)
    ax.scatter(year_df["year"], year_df["band_share_without_battery"], s=34, color=style.GRAY_CONTEXT,
               edgecolor=style.SURFACE, linewidth=1.0, zorder=3)
    # Era labels sit in the free space above the single-draft intervals, joined to their band by a thin leader.
    label_spots = {cfg.EARLY_ERA: (2008.0, 0.50, "center"), cfg.TRAINING_ERA: (2019.0, 0.50, "center"),
                   cfg.PRIORITY_ERA: (cfg.LAST_YEAR + 0.7, 0.665, "right")}
    year_hi = year_df.set_index("year")["band_share_hi"]
    for era, (start, end) in cfg.ERAS.items():
        row = era_df.loc[era]
        color = style.GREEN if era == cfg.PRIORITY_ERA else style.GRAY_DARK
        span = [start - 0.4, end + 0.4]
        ax.fill_between(span, row["band_share_lo"], row["band_share_hi"], color=color,
                        alpha=style.WASH_ALPHA + 0.06, linewidth=0, zorder=2)
        ax.plot(span, [row["band_share_without_battery"]] * 2, color=color, linewidth=3.0, zorder=4,
                solid_capstyle="butt")
        x_text, y_text, align = label_spots[era]
        label = (f"{short_era(era)}: {pct(row['band_share_without_battery'])}%\n"
                 f"[{pct(row['band_share_lo'])}, {pct(row['band_share_hi'])}], n {int(row['client_band_picks']):,}")
        ax.text(x_text, y_text, label, ha=align, va="bottom", fontsize=style.SIZE_ANNOTATION, color=style.INK,
                linespacing=1.15)
        assert y_text > year_hi.loc[start:end].max(), f"{era}: label would sit on a single-draft interval"
        x_leader = (start + end) / 2 + 0.5  # between two drafts, off the single-draft marks
        ax.plot([x_leader] * 2, [row["band_share_hi"] + 0.01, y_text - 0.01], color=style.BASELINE,
                linewidth=1.0, zorder=1)
    ax.set_xlim(cfg.FIRST_YEAR - 0.7, cfg.LAST_YEAR + 0.7)
    ax.set_ylim(0.0, 0.80)
    ax.set_xticks(YEAR_TICKS)
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax.set_ylabel("Picks in your range missing\na 40, vertical or broad jump")
    ax.yaxis.grid(True)
    ax.set_axisbelow(True)
    handles = [
        Line2D([0], [0], color=style.GRAY_DARK, linewidth=3.0, label="Era share, band = 95% interval"),
        Line2D([0], [0], marker="o", linestyle="none", markersize=7, markerfacecolor=style.GRAY_CONTEXT,
               markeredgecolor=style.SURFACE, label="Single draft, line = 95% interval"),
    ]
    ax.legend(handles=handles, loc="upper left", handlelength=1.6)
    fig.tight_layout()
    style.save(fig, "deck_s4_missing_common_tests", FIGURES_DIR)
    plt.close(fig)


def s6_scout_days():
    allocation_df = pd.read_csv(TABLES_DIR / "allocation.csv").query("is_baseline == True")
    tiers_df = pd.read_csv(TABLES_DIR / "priority_tiers.csv").query("outcome_field == 'drafted'")
    groups_df = (allocation_df[["position_primary", "days", "days_lo", "days_hi"]]
                 .merge(tiers_df[["position_primary", "p_below_floor"]], on="position_primary",
                        how="outer", validate="one_to_one", indicator=True)
                 # ties: higher upper bound first, then the lower chance of falling below the volume floor
                 .sort_values(["days", "days_hi", "p_below_floor"], ascending=[False, False, True], kind="mergesort")
                 .set_index("position_primary"))
    print(groups_df.to_string())
    assert (groups_df["_merge"] == "both").all() and sorted(groups_df.index) == sorted(cfg.POSITION_GROUPS)
    assert int(allocation_df["n_days"].iloc[0]) == cfg.ALLOC_N_BASE == groups_df["days"].sum()
    assert list(groups_df.index[:3]) == STORYLINE_TOP3
    assert sorted(allocation_df.query("in_top3 == True")["position_primary"]) == sorted(STORYLINE_TOP3)
    assert groups_df.loc["QB", "days"] == 0 and list(groups_df.index) == STORYLINE_ORDER

    order = list(groups_df.index)
    funded_df = groups_df.query("days > 0").assign(y=lambda d: [order.index(g) for g in d.index])
    fig, ax = plt.subplots(figsize=style.FIGSIZE)
    ax.barh(funded_df["y"], funded_df["days"], height=0.58, color=style.GREEN,
            edgecolor=style.SURFACE, linewidth=2.0, zorder=2)
    ax.hlines(funded_df["y"], funded_df["days_lo"], funded_df["days_hi"], color=style.INK, linewidth=1.6, zorder=3)
    for bound in ["days_lo", "days_hi"]:
        ax.vlines(funded_df[bound], funded_df["y"] - 0.12, funded_df["y"] + 0.12, color=style.INK, linewidth=1.6,
                  zorder=3)
    for _, row in funded_df.iterrows():
        ax.text(row["days_hi"] + 0.6, row["y"], f"{int(row['days'])}", ha="left", va="center",
                fontsize=style.SIZE_ANNOTATION, color=style.INK, fontweight="bold")
        ax.text(row["days_hi"] + 2.0, row["y"], f"[{int(row['days_lo'])}, {int(row['days_hi'])}]", ha="left",
                va="center", fontsize=style.SIZE_ANNOTATION, color=style.INK_MUTED)
    qb_share = pct(groups_df.loc["QB", "p_below_floor"])
    ax.text(0.3, order.index("QB"), f"0: below the minimum volume in {qb_share}% of draws", ha="left", va="center",
            fontsize=style.SIZE_ANNOTATION, color=style.INK_MUTED)
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels(order)
    ax.set_ylim(len(order) - 0.5, -0.5)  # fixed, so the QB row without a bar keeps its place
    ax.set_xlim(0, 27)
    ax.set_xticks([0, 5, 10, 15, 20, 25])
    ax.set_xlabel(f"Additional scout-days per year (of {cfg.ALLOC_N_BASE})")
    ax.xaxis.grid(True)
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", length=0)
    handles = [
        Line2D([0], [0], color=style.INK, linewidth=1.6, label=f"95% interval, {cfg.N_ALLOC_DRAWS:,} draws"),
    ]
    ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.0, 1.0), ncol=1, handlelength=1.4,
              borderaxespad=0.3, columnspacing=1.6)
    fig.tight_layout()
    style.save(fig, "deck_s6_scout_days", FIGURES_DIR)
    plt.close(fig)


def es_missing_common_tests():
    """The S4 chart at executive-summary size (ES_FIGSIZE, ES_SIZE pt): era shares with 95% Wilson bands, single
    drafts as context dots, values in the era labels. Same table and asserts as S4."""
    share_df = pd.read_csv(TABLES_DIR / "takers_share.csv")
    era_df = share_df.query("level == 'era'").set_index("key")
    year_df = share_df.query("level == 'year'").assign(year=lambda d: d["key"].astype(int)).sort_values("year")
    assert pct(era_df.loc[cfg.PRIORITY_ERA, "band_share_without_battery"]) == "38.5"

    with plt.rc_context({"font.size": style.ES_SIZE, "axes.labelsize": style.ES_SIZE, "xtick.labelsize": style.ES_SIZE,
                         "ytick.labelsize": style.ES_SIZE, "legend.fontsize": style.ES_SIZE}):
        fig, ax = plt.subplots(figsize=style.ES_FIGSIZE)
        ax.vlines(year_df["year"], year_df["band_share_lo"], year_df["band_share_hi"], color=style.GRID,
                  linewidth=1.0)
        ax.scatter(year_df["year"], year_df["band_share_without_battery"], s=9, color=style.GRAY_CONTEXT,
                   edgecolor=style.SURFACE, linewidth=0.5, zorder=3)
        # Labels above each band, clear of the single-draft intervals (asserted below).
        label_spots = {cfg.EARLY_ERA: (2008.0, 0.47), cfg.TRAINING_ERA: (2019.0, 0.53),
                       cfg.PRIORITY_ERA: (cfg.LAST_YEAR - 2.0, 0.665)}
        year_hi = year_df.set_index("year")["band_share_hi"]
        for era, (start, end) in cfg.ERAS.items():
            row = era_df.loc[era]
            color = style.GREEN if era == cfg.PRIORITY_ERA else style.GRAY_DARK
            span = [start - 0.4, end + 0.4]
            ax.fill_between(span, row["band_share_lo"], row["band_share_hi"], color=color,
                            alpha=style.WASH_ALPHA + 0.06, linewidth=0, zorder=2)
            ax.plot(span, [row["band_share_without_battery"]] * 2, color=color, linewidth=2.0, zorder=4,
                    solid_capstyle="butt")
            x_text, y_text = label_spots[era]
            label = (f"{short_era(era)}: {pct(row['band_share_without_battery'])}%\n"
                     f"[{pct(row['band_share_lo'])}, {pct(row['band_share_hi'])}], n {int(row['client_band_picks']):,}")
            ax.text(x_text, y_text, label, ha="center", va="bottom", fontsize=style.ES_SIZE, color=style.INK,
                    linespacing=1.1)
            assert y_text > year_hi.loc[start:end].max(), f"{era}: label would sit on a single-draft interval"
        ax.set_xlim(cfg.FIRST_YEAR - 0.7, cfg.LAST_YEAR + 0.7)
        ax.set_ylim(0.0, 0.80)
        ax.set_xticks([2000, 2010, 2020, cfg.LAST_YEAR])
        ax.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8])
        ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
        ax.yaxis.grid(True)
        ax.set_axisbelow(True)
        ax.tick_params(length=2)
        fig.tight_layout(pad=0.2)
        style.save(fig, "es_missing_common_tests", FIGURES_DIR)
        plt.close(fig)


def main():
    style.apply()
    s3_drafted_rate()
    s4_missing_common_tests()
    s6_scout_days()
    es_missing_common_tests()
    for path in sorted([*FIGURES_DIR.glob("deck_s*"), *FIGURES_DIR.glob("es_*")]):
        print(f"Wrote {path.name} ({path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
