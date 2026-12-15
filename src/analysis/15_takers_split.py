"""Step 15 (post hoc, D-038): era comparison split by whether a row has all three common-battery results.

Input: data/processed/nfl_combine_analysis_ready.csv (analysis sample), outputs/tables/fog_by_year.csv.
Outputs:
- outputs/tables/takers_split.csv: pooled AUC per period and subgroup (all rows, with and without
  `has_common_battery`), both outcome fields
- outputs/tables/takers_split_change.csv: change from each earlier period to 2022-26 per subgroup
- outputs/tables/takers_share.csv: share of rows without the common battery per era, year and 2022-26
  position group, with client-band picks and the share with no recorded result (all six tests DNP)
- outputs/tables/takers_split_interaction.csv (post hoc, D-061): change without the battery minus change with it
  (both M2) to 2022-26, against 2000-16, 2017-20 and 2017-21
Not pre-registered: the red-team pass of 2026-11-03 proposed it and Tom adopted it as a labeled post hoc
analysis. The split conditions on test participation, which changed over time, so a subgroup is not the
same population in every period; the file does not say why a result is missing.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from statsmodels.stats.proportion import proportion_confint  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import TABLES_DIR  # noqa: E402

SPLIT_TABLE = TABLES_DIR / "takers_split.csv"
CHANGE_TABLE = TABLES_DIR / "takers_split_change.csv"
SHARE_TABLE = TABLES_DIR / "takers_share.csv"
INTERACTION_TABLE = TABLES_DIR / "takers_split_interaction.csv"
INTERACTION_BASES = [cfg.EARLY_ERA, "2017-2020", cfg.TRAINING_ERA]  # D-061: the 2017+ bases share one recording regime
# Rows with the battery are compared on the common battery (MC) and on M2; rows without it on M2.
# without_battery_some_result (post hoc, D-057, from the Qwen review AI-056): rows without the battery that have at
# least one recorded result. Rows with no recorded result are almost absent before 2017, so this subgroup keeps one
# meaning across eras. It is appended last so the seeds of the earlier subgroups do not change.
SUBGROUPS = [("all", None, "M2"), ("with_battery", True, "MC"), ("with_battery", True, "M2"),
             ("without_battery", False, "M2"), ("without_battery_some_result", False, "M2")]
PARTITION = ["with_battery", "without_battery"]  # subgroups that split the sample once


def split_periods():
    """The three eras, the two halves of 2000-16 (2011 CBA split) and 2017-21 without the pro days."""
    periods = dict(cfg.ERAS)
    periods.update({k: v for k, v in cfg.ERAS_FINE.items() if v[1] <= cfg.ERAS[cfg.EARLY_ERA][1]})
    first, last = cfg.ERAS[cfg.TRAINING_ERA]
    periods[f"{first}-{cfg.PRO_DAY_YEAR - 1}"] = (first, cfg.PRO_DAY_YEAR - 1)
    assert last == cfg.PRO_DAY_YEAR
    return periods


def pooled_aucs(sample_df, periods):
    rows, draws = [], {}
    for outcome_field in cfg.OUTCOME_FIELDS:
        labeled_df = sample_df.assign(y=fog.outcome(sample_df, outcome_field))
        for p_idx, (period, (first, last)) in enumerate(periods.items()):
            period_df = labeled_df[labeled_df["year"].between(first, last)]
            for s_idx, (subgroup, has_battery, model) in enumerate(SUBGROUPS):
                sub_df = period_df if has_battery is None else period_df[period_df["has_common_battery"] == has_battery]
                if subgroup == "without_battery_some_result":
                    sub_df = sub_df[~sub_df["flag_all_dnp"]]
                seed = [cfg.SEED_MODEL, 300 + p_idx, s_idx]
                columns, scores = fog.fit_and_score(sub_df, cfg.FOG_MODELS[model], seed,
                                                    position_groups=cfg.POSITION_GROUPS)
                draws[(outcome_field, period, subgroup, model)] = fog.bootstrap_auc(
                    sub_df["y"].to_numpy(dtype=bool), scores, cfg.N_BOOT, seed)[:, 0]
                rows.append({"period": period, "subgroup": subgroup, "model": model,
                             "outcome_field": outcome_field, **columns})
    return pd.DataFrame(rows), draws


def changes(split_df, draws):
    rows = []
    indexed = split_df.set_index(["outcome_field", "period", "subgroup", "model"])
    for (outcome_field, period, subgroup, model), r in indexed.iterrows():
        if period == cfg.PRIORITY_ERA:
            continue
        to = indexed.loc[(outcome_field, cfg.PRIORITY_ERA, subgroup, model)]
        lo, hi = fog.percentile_interval(draws[(outcome_field, cfg.PRIORITY_ERA, subgroup, model)]
                                         - draws[(outcome_field, period, subgroup, model)])
        rows.append({"period_from": period, "period_to": cfg.PRIORITY_ERA, "subgroup": subgroup, "model": model,
                     "outcome_field": outcome_field, "n_from": r["n"], "n_to": to["n"], "auc_from": r["auc"],
                     "auc_to": to["auc"], "auc_diff": to["auc"] - r["auc"], "auc_diff_lo": lo, "auc_diff_hi": hi})
    return pd.DataFrame(rows)


def interactions(split_df, draws):
    """Difference in era change between the disjoint subgroups without and with the battery (both M2).

    The two subgroups are bootstrapped independently (disjoint rows), so the interval comes from the difference of
    the existing draws. Reading fixed before the run (D-061).
    """
    indexed = split_df.set_index(["outcome_field", "period", "subgroup", "model"])
    rows = []
    for outcome_field in cfg.OUTCOME_FIELDS:
        for base in INTERACTION_BASES:
            def change(subgroup):
                key_to, key_from = ((outcome_field, p, subgroup, "M2") for p in (cfg.PRIORITY_ERA, base))
                return (indexed.loc[key_to, "auc"] - indexed.loc[key_from, "auc"], draws[key_to] - draws[key_from],
                        indexed.loc[key_from, "n"], indexed.loc[key_to, "n"])
            without, with_ = change("without_battery"), change("with_battery")
            lo, hi = fog.percentile_interval(without[1] - with_[1])
            same_regime = base != cfg.EARLY_ERA  # 2017-20 and 2017-21 share the 2022-26 recording regime more closely
            interaction = without[0] - with_[0]
            if hi < 0 and same_regime:
                reading = "drop specific to rows without the battery (interval below 0)"
            elif hi < 0:
                reading = ("larger drop among rows without the battery against this base; the base has a different "
                           "recording regime, so it is not read as specific to that group")
            else:
                reading = "no detectable difference between the subgroups' changes"
            if same_regime and hi >= 0:
                reading += "; against this same-regime base the pooled drop is consistent with a composition shift"
            rows.append({"period_from": base, "period_to": cfg.PRIORITY_ERA, "outcome_field": outcome_field,
                         "n_from_without": without[2], "n_to_without": without[3], "n_from_with": with_[2],
                         "n_to_with": with_[3], "change_without": without[0], "change_with": with_[0],
                         "interaction": interaction, "interaction_lo": lo, "interaction_hi": hi,
                         "same_recording_regime": same_regime, "reading": f"post hoc (D-061): {reading}"})
    return pd.DataFrame(rows)


def share_rows(level, group_df, key):
    without = ~group_df["has_common_battery"]
    lo, hi = proportion_confint(int(without.sum()), len(group_df), method="wilson")
    return {"level": level, "key": str(key), "n": len(group_df), "n_without_battery": int(without.sum()),
            "share_without_battery": without.mean(), "share_lo": lo, "share_hi": hi,
            "client_band_picks": int(group_df["in_client_band"].sum()),
            "client_band_picks_without_battery": int((group_df["in_client_band"] & without).sum()),
            "n_no_result": int(group_df["flag_all_dnp"].sum()), "share_no_result": group_df["flag_all_dnp"].mean(),
            "client_band_picks_no_result": int((group_df["in_client_band"] & group_df["flag_all_dnp"]).sum()),
            **band_share(group_df, without), **band_share(group_df, without, "drafted_raw")}


def band_share(group_df, without, outcome_field="drafted"):
    # Share of client-band picks without the battery, with a 95 % Wilson interval (rule 7; D-069). The supplied-field
    # version (D-099) uses the hybrid band of fog.client_band (supplied Drafted = Y and corrected round_slot 20-32);
    # its columns carry the suffix _raw and are appended after the corrected-field columns.
    band = fog.client_band(group_df, outcome_field)
    band_n = int(band.sum())
    gap_n = int((band & without.to_numpy()).sum())
    lo, hi = proportion_confint(gap_n, band_n, method="wilson") if band_n else (float("nan"), float("nan"))
    columns = {"band_share_without_battery": gap_n / band_n if band_n else float("nan"),
               "band_share_lo": lo, "band_share_hi": hi}
    if outcome_field == "drafted":
        return columns
    return {"client_band_picks_raw": band_n, "client_band_picks_without_battery_raw": gap_n,
            **{f"{k}_raw": v for k, v in columns.items()}}


def shares(sample_df):
    year_auc = (pd.read_csv(TABLES_DIR / "fog_by_year.csv").query("outcome_field == 'drafted'")
                .set_index("year")["auc"])
    rows = [share_rows("era", g, k) for k, g in sample_df.groupby("era")]
    rows += [{**share_rows("year", g, k), "auc_year_m2": year_auc.loc[k]} for k, g in sample_df.groupby("year")]
    priority_df = sample_df[sample_df["era"] == cfg.PRIORITY_ERA]
    rows += [share_rows(f"position_{cfg.PRIORITY_ERA}", g, k) for k, g in priority_df.groupby("position_primary")]
    return pd.DataFrame(rows)


def main():
    sample_df = fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS)
    sample_df = sample_df.assign(in_client_band=sample_df["in_client_band"].astype(bool),
                                 flag_all_dnp=sample_df["flag_all_dnp"].astype(bool))
    assert not (sample_df["flag_all_dnp"] & sample_df["has_common_battery"]).any()
    split_df, draws = pooled_aucs(sample_df, split_periods())
    change_df = changes(split_df, draws)
    interaction_df = interactions(split_df, draws)
    share_df = shares(sample_df)

    era_n = split_df.query("subgroup in @PARTITION and model == 'M2' and period in @cfg.ERAS")
    assert (era_n.groupby("outcome_field")["n"].sum() == cfg.ANALYSIS_SAMPLE_ROWS).all()
    assert share_df.query("level == 'era'")["n"].sum() == cfg.ANALYSIS_SAMPLE_ROWS
    # D-057: rows without the battery minus those with some result are exactly the rows with no recorded result.
    era_split = split_df.query("model == 'M2' and period in @cfg.ERAS").set_index(["outcome_field", "period", "subgroup"])["n"]
    for (field, period), n_no_result in [((f, k), n) for f in cfg.OUTCOME_FIELDS
                                         for k, n in share_df.query("level == 'era'").set_index("key")["n_no_result"].items()]:
        assert era_split[(field, period, "without_battery")] - era_split[(field, period, "without_battery_some_result")] \
            == n_no_result, (field, period)

    split_df.round(6).to_csv(SPLIT_TABLE, index=False)
    change_df.round(6).to_csv(CHANGE_TABLE, index=False)
    share_df.round(6).to_csv(SHARE_TABLE, index=False)
    interaction_df.round(6).to_csv(INTERACTION_TABLE, index=False)
    print(f"Wrote {SPLIT_TABLE.name} ({len(split_df)} rows), {CHANGE_TABLE.name} ({len(change_df)} rows), "
          f"{SHARE_TABLE.name} ({len(share_df)} rows)")
    print(split_df.query("outcome_field == 'drafted'")[["period", "subgroup", "model", "n", "auc", "auc_lo", "auc_hi"]]
          .round(3).to_string(index=False))
    print(change_df.query("outcome_field == 'drafted'").round(3).to_string(index=False))
    print(interaction_df.round(3).to_string(index=False))
    years_df = share_df.query("level == 'year'").assign(year=lambda d: d["key"].astype(int)).query("year >= 2017")
    print("corr(year AUC, share without battery), 2017-26:",
          round(float(np.corrcoef(years_df["auc_year_m2"], years_df["share_without_battery"])[0, 1]), 3))
    print(share_df.query("level != 'year'").round(3).to_string(index=False))


if __name__ == "__main__":
    main()
