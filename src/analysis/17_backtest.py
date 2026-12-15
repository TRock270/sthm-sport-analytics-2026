"""Step 17: pre-registered backtest of the fog rule (method spec v2 section 10.1, D-014, D-034, D-035).

Input: data/processed/nfl_combine_analysis_ready.csv (analysis sample). Outputs:
- outputs/tables/backtest_segments.csv: per backtest, outcome field and position group the training-window
  fog, stakes and eligibility and the test-window low_share of client-band picks
- outputs/tables/backtest_rules.csv: per backtest and outcome field the score of FOG, VOLUME, UNIFORM and the
  RANDOM distribution, the pass verdict, the placebo pass rate, the FOG selection bootstrap and fog rank
  persistence
Everything the rule uses (fog, stakes, S_MIN, eligibility, yardstick and its threshold tau) is fit on the
training window only. Yardstick = pooled MC model on all training rows; a test-window client-band pick is
"ranked low" if its yardstick prediction is below tau, the training median. Score of a rule = mean
low_share over its chosen segments. FOG passes if its score is at least the 95th percentile of all RANDOM
sets of K_TOP eligible segments and strictly above VOLUME.
"""

import sys
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from joblib import Parallel, delayed  # noqa: E402
from scipy import stats  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import TABLES_DIR  # noqa: E402

SEGMENT_TABLE = TABLES_DIR / "backtest_segments.csv"
RULES_TABLE = TABLES_DIR / "backtest_rules.csv"


def window(sample_df, years):
    return sample_df[sample_df["year"].between(*years)].reset_index(drop=True)


def training_fog(train_df, outcome_field):
    """Shrunk M2 fog per position group of the training window, pooled within the window."""
    labeled_df = train_df.assign(y=fog.outcome(train_df, outcome_field))
    era = train_df["era"].iloc[0]
    fog_df, _ = fog.fog_by_segment(labeled_df, {"M2": cfg.FOG_MODELS["M2"]}, eras=[era])
    fog_df, _ = fog.pool_within_era(fog_df.assign(outcome_field=outcome_field))
    return fog_df.merge(fog.segment_profile(train_df), on=["era", "position_primary"], how="left",
                        validate="one_to_one").assign(
        flag_small_segment=lambda d: (d["n_drafted"] < cfg.MIN_SEGMENT_N) | (d["n_undrafted"] < cfg.MIN_SEGMENT_N))


def yardstick(train_df, test_df, outcome_field):
    """Common test yardstick: pooled MC fit on all training rows; returns test predictions and tau."""
    features = cfg.FOG_MODELS["MC"]
    model = fog.fit_logit(fog.feature_matrix(train_df, features, cfg.POSITION_GROUPS),
                          fog.outcome(train_df, outcome_field), cfg.C_RIDGE)
    train_pred = model.predict_proba(fog.feature_matrix(train_df, features, cfg.POSITION_GROUPS))[:, 1]
    test_pred = model.predict_proba(fog.feature_matrix(test_df, features, cfg.POSITION_GROUPS))[:, 1]
    return test_pred, float(np.median(train_pred))


def low_shares(test_df, band, ranked_low):
    """low_share per position group: ranked-low client-band picks / client-band picks (test window)."""
    groups = test_df["position_primary"].to_numpy()
    return {g: (ranked_low & band & (groups == g)).sum() / max((band & (groups == g)).sum(), 1)
            for g in cfg.POSITION_GROUPS}


def set_score(share, groups):
    # Fixed summation order: set iteration order varies with hash seeding, and the last-bit difference
    # flipped ties between FOG and its own RANDOM combination across runs.
    return float(np.mean([share[g] for g in sorted(groups, key=cfg.POSITION_GROUPS.index)]))


def rule_scores(share, fog_top, volume_top, eligible):
    random_scores = np.array([set_score(share, combo) for combo in combinations(eligible, cfg.K_TOP)])
    fog_score, volume_score = set_score(share, fog_top), set_score(share, volume_top)
    threshold = float(np.percentile(random_scores, cfg.BACKTEST_PASS_QUANTILE))
    return {"score_fog": fog_score, "score_volume": volume_score,
            "score_uniform": set_score(share, cfg.POSITION_GROUPS),
            "random_n_sets": len(random_scores), "random_mean": random_scores.mean(), "random_p95": threshold,
            "fog_percentile_in_random": float((random_scores <= fog_score + cfg.SCORE_TIE_TOL).mean()),
            "fog_passes": bool(fog_score >= threshold - cfg.SCORE_TIE_TOL
                               and fog_score > volume_score + cfg.SCORE_TIE_TOL)}


def placebo_band(test_df, band, drafted, rng):
    """Shuffle the client-band label among the test window's drafted rows within each year."""
    shuffled = band.copy()
    years = test_df["year"].to_numpy()
    for year in np.unique(years):
        idx = np.flatnonzero((years == year) & drafted)
        shuffled[idx] = rng.permutation(band[idx])
    return shuffled


def selection_draw(train_df, outcome_field, eligible, b):
    """FOG selection in one outcome-stratified resample of the training window (within each segment)."""
    rng = np.random.default_rng([cfg.SEED_MODEL, 1700, b])
    parts = []
    for _, segment_df in train_df.groupby("position_primary"):
        y = fog.outcome(segment_df, outcome_field)
        parts.append(segment_df.iloc[fog.stratified_resamples(y, 1, rng)[0]])
    fog_df = training_fog(pd.concat(parts, ignore_index=True), outcome_field)
    return fog.top_k(fog_df, "fog_shrunk", fog_df["position_primary"].isin(eligible))


def run(sample_df, name, train_years, test_era, outcome_field):
    train_df = window(sample_df, train_years)
    test_df = sample_df[sample_df["era"] == test_era].reset_index(drop=True)
    train_era = train_df["era"].iloc[0]
    fog_df = training_fog(train_df, outcome_field)
    stakes_df = fog.stakes_by_segment(train_df, outcome_field, training_era=train_era)
    flags_df = fog.priority_flags(fog_df, stakes_df, outcome_field, era=train_era)
    eligible = flags_df.loc[flags_df["top3_eligible"], "position_primary"].tolist()
    fog_top = fog.top_k(flags_df, "fog_shrunk", flags_df["top3_eligible"])
    volume_top = fog.top_k(flags_df, "stakes_shrunk", flags_df["top3_eligible"])

    test_pred, tau = yardstick(train_df, test_df, outcome_field)
    band = fog.client_band(test_df, outcome_field)
    ranked_low = test_pred < tau
    share = low_shares(test_df, band, ranked_low)
    scores = rule_scores(share, fog_top, volume_top, eligible)

    rng = np.random.default_rng([cfg.SEED_MODEL, 1800, list(cfg.BACKTESTS).index(name)])
    drafted = fog.outcome(test_df, outcome_field)
    placebo_pass = [rule_scores(low_shares(test_df, placebo_band(test_df, band, drafted, rng), ranked_low),
                                fog_top, volume_top, eligible)["fog_passes"] for _ in range(cfg.N_PLACEBO)]

    test_fog = (fog.pool_within_era(fog.fog_by_segment(test_df.assign(y=drafted), {"M2": cfg.FOG_MODELS["M2"]},
                                                       eras=[test_era])[0].assign(outcome_field=outcome_field))[0]
                .set_index("position_primary")["fog_shrunk"])
    persistence = fog.spearman(flags_df.set_index("position_primary")["fog_shrunk"].loc[cfg.POSITION_GROUPS],
                               test_fog.loc[cfg.POSITION_GROUPS])
    z, z_se = np.arctanh(persistence), 1 / np.sqrt(len(cfg.POSITION_GROUPS) - 3)

    segments_df = flags_df[["position_primary", "n", "n_drafted", "n_undrafted", "auc", "fog_shrunk", "stakes_shrunk",
                            "s_min", "eligible", "top3_eligible", "demotion_reason"]].assign(
        backtest=name, outcome_field=outcome_field, train_years=f"{train_years[0]}-{train_years[1]}",
        test_era=test_era, in_fog_top=lambda d: d["position_primary"].isin(fog_top),
        in_volume_top=lambda d: d["position_primary"].isin(volume_top),
        test_client_band_picks=lambda d: d["position_primary"].map(
            {g: int((band & (test_df["position_primary"].to_numpy() == g)).sum()) for g in cfg.POSITION_GROUPS}),
        test_low_share=lambda d: d["position_primary"].map(share), test_fog_shrunk=lambda d: d["position_primary"].map(test_fog))
    rule_row = {"backtest": name, "outcome_field": outcome_field, "train_years": f"{train_years[0]}-{train_years[1]}",
                "test_era": test_era, "n_train": len(train_df), "n_test": len(test_df), "tau": tau,
                "n_eligible": len(eligible), "fog_top": ", ".join(sorted(fog_top)),
                "volume_top": ", ".join(sorted(volume_top)), "topk_overlap_fog_volume": len(fog_top & volume_top),
                **scores, "placebo_pass_rate": float(np.mean(placebo_pass)),
                "fog_rank_persistence": persistence, "persistence_lo": float(np.tanh(z - 1.96 * z_se)),
                "persistence_hi": float(np.tanh(z + 1.96 * z_se))}
    return segments_df, rule_row, (train_df, eligible, share)


def selection_uncertainty(train_df, outcome_field, eligible, share):
    picks = Parallel(n_jobs=-1)(delayed(selection_draw)(train_df, outcome_field, eligible, b)
                                for b in range(cfg.N_BOOT_SELECTION))
    draws = np.array([set_score(share, top) for top in picks])
    lo, hi = fog.percentile_interval(draws)
    return {"selection_score_mean": draws.mean(), "selection_score_lo": lo, "selection_score_hi": hi,
            "selection_modal_top": ", ".join(sorted(pd.Series([", ".join(sorted(t)) for t in picks]).mode()[0].split(", ")))}


def main():
    sample_df = fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS)
    segment_frames, rule_rows = [], []
    for name, (train_years, test_era) in cfg.BACKTESTS.items():
        for outcome_field in cfg.OUTCOME_FIELDS:
            segments_df, rule_row, (train_df, eligible, share) = run(sample_df, name, train_years, test_era, outcome_field)
            if name == "primary" and outcome_field == "drafted":
                rule_row.update(selection_uncertainty(train_df, outcome_field, eligible, share))
            segment_frames.append(segments_df)
            rule_rows.append(rule_row)
            print(f"{name} {outcome_field}: FOG {rule_row['fog_top']} {rule_row['score_fog']:.3f}, VOLUME "
                  f"{rule_row['score_volume']:.3f}, RANDOM p95 {rule_row['random_p95']:.3f}, pass {rule_row['fog_passes']}, "
                  f"placebo {rule_row['placebo_pass_rate']:.3f}")
    segments_df, rules_df = pd.concat(segment_frames, ignore_index=True), pd.DataFrame(rule_rows)
    # The primary training fog must equal step 10 (same rows, seeds and pooling).
    step10_df = pd.read_csv(TABLES_DIR / "fog_by_segment.csv").query("model == 'M2' and era == @cfg.TRAINING_ERA")
    check_df = segments_df.query("backtest == 'primary'").merge(
        step10_df[["position_primary", "outcome_field", "fog_shrunk"]], on=["position_primary", "outcome_field"],
        suffixes=("", "_step10"), validate="one_to_one")
    assert np.allclose(check_df["fog_shrunk"], check_df["fog_shrunk_step10"], atol=1e-6)
    segments_df.round(6).to_csv(SEGMENT_TABLE, index=False)
    rules_df.round(6).to_csv(RULES_TABLE, index=False)
    print(f"Wrote {SEGMENT_TABLE.name} ({len(segments_df)} rows), {RULES_TABLE.name} ({len(rules_df)} rows)")
    print(rules_df.round(3).T.to_string())


if __name__ == "__main__":
    main()
