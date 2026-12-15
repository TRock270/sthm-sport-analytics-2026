"""Step 14: priority ranking for 2022-26 (method spec v2, sections 1, 6 and 8).

Inputs: the analysis-ready dataset and the tables of steps 10, 12 and 13. Outputs:
- outputs/tables/priority_ranking.csv: the 8 position groups of 2022-26 per outcome field; top-3-eligible
  segments ranked by shrunk fog, demoted segments in their own rows with the reason
- outputs/figures/fog_map.png/.svg
Rule (D-014): a segment must pass the stakes floor, have at least 30 drafted and 30 undrafted rows
and at most 50 % era-fallback z-scores; eligible segments are ranked by fog_shrunk alone. If check C10
fails or tau2 = 0, the section 9 fallback applies and the table says so in `section9_fallback`.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import FIGURES_DIR, TABLES_DIR  # noqa: E402

RANKING_TABLE = TABLES_DIR / "priority_ranking.csv"
FIGURE = FIGURES_DIR / "fog_map"
COLUMNS = (
    ["era", "position_primary", "outcome_field", "n", "n_drafted", "n_undrafted", "share_z_fallback",
     "flag_small_segment", "client_band_picks", "stakes_shrunk", "stakes_lo", "stakes_hi", "s_min", "eligible",
     "top3_eligible", "demotion_reason", "auc", "auc_lo", "auc_hi", "auc_refit_lo", "auc_refit_hi",
     "se_ratio_refit_to_oof", "interval_used", "fog", "fog_lo_shown", "fog_hi_shown", "auc_shrunk", "fog_shrunk",
     "fog_shrunk_lo", "fog_shrunk_hi", "p_top3", "p_top3_eligible", "rank_priority", "volume_rank_eligible",
     "in_fog_top3", "in_volume_top3", "topk_overlap_fog_volume", "section9_fallback"]
)


def refit_intervals(sample_df, flags_df, outcome_field):
    """Refit out-of-bag interval (D-033) for every stakes-eligible segment's M2 AUC."""
    rows = []
    for group in flags_df.loc[flags_df["eligible"], "position_primary"]:
        segment_df = sample_df[(sample_df["era"] == cfg.PRIORITY_ERA) & (sample_df["position_primary"] == group)]
        y = fog.outcome(segment_df, outcome_field)
        X = fog.feature_matrix(segment_df, cfg.FOG_MODELS["M2"])
        draws = fog.refit_oob_auc(X, y, cfg.C_RIDGE, cfg.N_BOOT_REFIT, fog.segment_seed(cfg.PRIORITY_ERA, group))
        lo, hi = fog.percentile_interval(draws)
        rows.append({"position_primary": group, "auc_refit_lo": lo, "auc_refit_hi": hi,
                     "refit_logit_se": float(np.nanstd(fog.logit(draws), ddof=1))})
    return pd.DataFrame(rows, columns=["position_primary", "auc_refit_lo", "auc_refit_hi", "refit_logit_se"])


def section9_status(checks_df, pooling_df, outcome_field):
    c10 = checks_df[(checks_df["check_id"] == "C10") & (checks_df["metric"] == "sd_segment_auc_single_repeat")
                    & (checks_df["outcome_field"] == outcome_field)].iloc[0]
    c10_fails = not c10["value"] > c10["value_hi"]  # observed spread vs 95th percentile of the null
    tau2 = pooling_df[(pooling_df["model"] == "M2") & (pooling_df["outcome_field"] == outcome_field)
                      & (pooling_df["era"] == cfg.PRIORITY_ERA)]["tau2"].iloc[0]
    reasons = (["C10 fails"] if c10_fails else []) + (["tau2 = 0 in 2022-26"] if tau2 == 0 else [])
    if reasons:
        return "applies (" + ", ".join(reasons) + "): position ranking not supported; scout-days follow client-band volume"
    return f"does not apply (C10 holds, tau2 = {tau2:.4f})"


def ranking_for_field(sample_df, fog_df, stakes_df, checks_df, pooling_df, outcome_field):
    flags_df = fog.priority_flags(fog_df, stakes_df, outcome_field)
    ranked_df = flags_df.merge(refit_intervals(sample_df, flags_df, outcome_field), on="position_primary",
                               how="left", validate="one_to_one")
    # Deliverables show the wider of the two AUC intervals (method spec section 6).
    oof_width = ranked_df["auc_hi"] - ranked_df["auc_lo"]
    refit_width = ranked_df["auc_refit_hi"] - ranked_df["auc_refit_lo"]
    use_refit = refit_width > oof_width
    ranked_df = ranked_df.assign(
        se_ratio_refit_to_oof=ranked_df["refit_logit_se"] / ranked_df["auc_logit_se"],
        interval_used=np.where(use_refit, "refit_oob", "oof_score"),
        fog_lo_shown=fog.fog_from_auc(np.where(use_refit, ranked_df["auc_refit_hi"], ranked_df["auc_hi"])),
        fog_hi_shown=fog.fog_from_auc(np.where(use_refit, ranked_df["auc_refit_lo"], ranked_df["auc_lo"])),
    )
    eligible = ranked_df["top3_eligible"]
    ranked_df["rank_priority"] = pd.Series(pd.NA, index=ranked_df.index, dtype="Int64")
    ranked_df.loc[eligible, "rank_priority"] = fog.rank_by_fog(ranked_df.loc[eligible, "fog_shrunk"])
    ranked_df["volume_rank_eligible"] = pd.Series(pd.NA, index=ranked_df.index, dtype="Int64")
    ranked_df.loc[eligible, "volume_rank_eligible"] = (
        ranked_df.loc[eligible, "stakes_shrunk"].rank(ascending=False, method="min").astype(int).to_numpy()
    )
    # p_top3 among the top-3-eligible segments only, from their posterior normals (logit-AUC scale).
    ranked_df["p_top3_eligible"] = np.nan
    if eligible.sum() > cfg.K_TOP and ranked_df.loc[eligible, "auc_shrunk_logit_sd"].gt(0).all():
        p_top3, _, _ = fog.rank_draws(fog.logit(ranked_df.loc[eligible, "auc_shrunk"].to_numpy()),
                                      ranked_df.loc[eligible, "auc_shrunk_logit_sd"].to_numpy(), cfg.N_RANK_DRAWS,
                                      cfg.K_TOP, fog.era_seed(cfg.PRIORITY_ERA))
        ranked_df.loc[eligible, "p_top3_eligible"] = p_top3
    fog_top = fog.top_k(ranked_df, "fog_shrunk", eligible)
    volume_top = fog.top_k(ranked_df, "stakes_shrunk", eligible)
    return ranked_df.assign(
        outcome_field=outcome_field,
        in_fog_top3=ranked_df["position_primary"].isin(fog_top),
        in_volume_top3=ranked_df["position_primary"].isin(volume_top),
        topk_overlap_fog_volume=len(fog_top & volume_top),
        section9_fallback=section9_status(checks_df, pooling_df, outcome_field),
    )


def plot_fog_map(ranking_df):
    """Shrunk fog per position group, 2022-26, corrected field; demoted segments in gray."""
    ink, muted, surface, series = "#0b0b0b", "#52514e", "#fcfcfb", "#2a78d6"
    plot_df = ranking_df[ranking_df["outcome_field"] == "drafted"].sort_values("fog_shrunk").reset_index(drop=True)
    fig, (ax, ax_note) = plt.subplots(1, 2, figsize=(11, 4.8), facecolor=surface, sharey=True,
                                      gridspec_kw={"width_ratios": [1.1, 1]})
    for axis in (ax, ax_note):
        axis.set_facecolor(surface)
    for i, r in plot_df.iterrows():
        color = series if r["top3_eligible"] else muted
        ax.hlines(i, r["fog_shrunk_lo"], r["fog_shrunk_hi"], color=color, linewidth=2)
        ax.plot(r["fog_shrunk"], i, "o", color=color, markersize=8)
        ax.plot(r["fog"], i, "o", markerfacecolor="none", markeredgecolor=color, markersize=6)
        note = f"shrunk AUC {r['auc_shrunk']:.2f}, n {r['n']} ({r['n_undrafted']} undrafted)"
        if not r["top3_eligible"]:
            note += f"\nnot top-3 eligible: {r['demotion_reason']}"
        else:
            note = f"descriptive rank {int(r['rank_priority'])} (not supported, C10), " + note
        ax_note.text(0, i, note, va="center", fontsize=7.5, color=ink if r["top3_eligible"] else muted)
    ax.axvline(1.0, color=muted, linewidth=0.8, linestyle=":")
    ax.text(1.0, -0.8, "coin flip", fontsize=7, color=muted, ha="center")
    ax.set_yticks(range(len(plot_df)), plot_df["position_primary"])
    ax.set_ylim(-1, len(plot_df) - 0.5)
    ax.set_xlim(0.2, 1.2)
    # Plug-in interval: era mean and tau2 are treated as known, so it is too narrow (D-043)
    ax.set_xlabel("Fog = 2 x (1 - AUC)\nfilled: shrunk, 95 % plug-in interval (too narrow); open: unshrunk",
                  color=ink, fontsize=9)
    status = plot_df["section9_fallback"].iloc[0]
    ax.set_title("Fog map 2022-26 (M2, corrected draft field). Section 9 fallback " + status.split(":")[0],
                 fontsize=10, color=ink, loc="left")
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    ax.grid(axis="x", color="#e5e4e0", linewidth=0.6)
    ax_note.axis("off")
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(FIGURE.with_suffix(".png"), dpi=200, metadata={"Software": None})
    fig.savefig(FIGURE.with_suffix(".svg"), metadata={"Date": None, "Creator": None})
    plt.close(fig)


def main():
    plt.rcParams["svg.hashsalt"] = str(cfg.SEED_MODEL)
    sample_df = fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS)
    fog_df = pd.read_csv(TABLES_DIR / "fog_by_segment.csv")
    stakes_df = pd.read_csv(TABLES_DIR / "stakes_by_segment.csv")
    checks_df = pd.read_csv(TABLES_DIR / "fog_checks.csv")
    pooling_df = pd.read_csv(TABLES_DIR / "fog_pooling.csv")
    ranking_df = pd.concat(
        [ranking_for_field(sample_df, fog_df, stakes_df, checks_df, pooling_df, field) for field in cfg.OUTCOME_FIELDS],
        ignore_index=True,
    ).sort_values(["outcome_field", "top3_eligible", "rank_priority"], ascending=[True, False, True])[COLUMNS]
    assert len(ranking_df) == len(cfg.POSITION_GROUPS) * len(cfg.OUTCOME_FIELDS)
    ranking_df.round(6).to_csv(RANKING_TABLE, index=False)
    plot_fog_map(ranking_df)
    print(f"Wrote {RANKING_TABLE.name} and {FIGURE.name}.png/.svg")
    print(ranking_df[["outcome_field", "position_primary", "top3_eligible", "rank_priority", "fog_shrunk",
                      "fog_shrunk_lo", "fog_shrunk_hi", "p_top3_eligible", "stakes_shrunk", "interval_used",
                      "se_ratio_refit_to_oof", "demotion_reason"]].round(3).to_string(index=False))
    print(ranking_df.groupby("outcome_field")[["topk_overlap_fog_volume", "section9_fallback"]].first().to_string())


if __name__ == "__main__":
    main()
