"""Step 07: build the team codebook from the hand-written spec plus statistics computed on the
shipped dataset, and fail if the spec and the dataset do not use the same variable names (R-S2).

Inputs: docs/data/codebook_spec.csv (definitions, written by hand), data/processed/
nfl_combine_analysis_ready.csv, outputs/tables/recode_log.csv, data/reference/*.csv, and
docs/data/analysis_outputs_spec.csv with the Phase 3 to 5 tables in outputs/tables (columns of every listed
table must match the spec, rule 9). run_all.py runs this step last for that reason.
Outputs: deliverables/codebook/team_codebook.xlsx and team_codebook.md (same content).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd  # noqa: E402

from src.utils import config  # noqa: E402

from src.utils.config import (  # noqa: E402
    DRAFT_PICKS_URL,
    EXPECTED_DRAFT_PICKS,
    EXPECTED_RESOLVE_PICKS,
    RESOLVE_YEARS,
    SOURCE_COLUMNS,
    SOURCE_TO_BASE,
)
from src.utils.io import write_xlsx  # noqa: E402
from src.utils.paths import (
    CODEBOOK_DIR,
    DELIVERABLES_DIR,
    DOCS_DIR,
    PROCESSED_DIR,
    REFERENCE_DIR,
    TABLES_DIR,
)  # noqa: E402

SPEC = DOCS_DIR / "data" / "codebook_spec.csv"
OUTPUTS_SPEC = DOCS_DIR / "data" / "analysis_outputs_spec.csv"
PARAMETERS_SPEC = DOCS_DIR / "data" / "analysis_parameters_spec.csv"
MANIFESTS = [DELIVERABLES_DIR / "presentation" / "number_manifest.csv",
             DELIVERABLES_DIR / "executive_summary" / "number_manifest.csv"]
DATASET_CSV = PROCESSED_DIR / "nfl_combine_analysis_ready.csv"
CODEBOOK_XLSX = CODEBOOK_DIR / "team_codebook.xlsx"
CODEBOOK_MD = CODEBOOK_DIR / "team_codebook.md"
MAX_LISTED_CATEGORIES = 12

PROFILE = [
    ("Team", "AlphaHawk, Lehigh University (College of Business), Graduate division; 4th STHM Sport Analytics "
     "Competition 2026"),
    ("Dataset", "nfl_combine_analysis_ready.csv / .xlsx (data/processed/)"),
    (
        "Built by",
        "python run_all.py (steps src/build/00-07); every value traces to the supplied file or to X-01",
    ),
    (
        "Source file",
        "NFL_Combine_Since_2000.xlsx, NFL Combine Dataset (Isaak Sipple), supplied by the organizers",
    ),
    ("Coverage", "2000-2026; 2021 = pro-day results (no Combine held)"),
    ("Unit of observation", "One recorded player entry for a Combine or pro-day year"),
    ("Rows", "8,968 (all source rows kept; analyses use rows with exclude_any == False)"),
    (
        "External data",
        "X-01 nflverse draft_picks (data from Pro-Football-Reference), used only to correct "
        "draft fields (and, as cell aggregates, for the Resolve test); only derived values are shipped, the raw "
        "download is rebuilt by src/build/01_fetch_external.py. X-02 Wikipedia draft pages: validation only (A-04 "
        "spot-check), nothing joined into the dataset. X-04 rookie contract of the 2026 No. 1 pick: context for "
        "the break-even only. X-05 published cost figures (GSA, IRS, BTS and scouting sources): cost per "
        "scout-day only. X-06 CollegeFootballData.com games and venues: fall feasibility only, derived rows "
        "shipped. X-07 public pro-day and Combine reports: validation only, shipped as codes and URLs. None of "
        "X-04 to X-07 is joined into the dataset; details in the section External sources",
    ),
    (
        "Population",
        "Recorded NFL Combine or pro-day participants (limited to a season), not the full population of "
        "college players eligible for the draft",
    ),
    (
        "Outcome caveat",
        "Draft selection and position are organizational outcomes; they do not measure NFL "
        "performance, career value or scouting efficiency. The drafting team shows a selection relationship, "
        "not scouting attention or spending",
    ),
]
MISSING_CODES = pd.DataFrame(
    [
        (
            "DNP",
            "six test columns (*_raw)",
            "Did not participate: result unavailable. The data does not say why.",
            "Typed column missing, dnp_<test> = True, row kept; the dataset value is never 0. z-scores stay missing. "
            "In the fog models (method spec section 4) the missing z-score enters as 0, the reference mean, "
            "together with dnp_<test> = True in M2 and MC, so the indicator carries the non-participation "
            "(missing-indicator method); M1 (tests without DNP indicators) uses the same 0 with no indicator, "
            "and MD uses the indicators alone. Rows with all six DNP are kept (flag_all_dnp).",
        ),
        (
            "NA",
            "team_raw, round_raw, pick_raw",
            "Not applicable: player not drafted (source coding).",
            "Asserted to appear exactly when drafted_raw == 'N' before conversion; corrected team/round/pick are "
            "empty when drafted == 'N'. Never a numeric result.",
        ),
        (
            "empty cell",
            "all typed and derived columns",
            "Missing in the shipped CSV/XLSX.",
            "Meaning per variable in the column missing_convention (DNP, undrafted, small cell, excluded row).",
        ),
        (
            "other text",
            "all source columns",
            "None found: no blanks, no stray whitespace, no other codes.",
            "Checked by src/build/raw_checks.py at every run; the pipeline stops if one appears.",
        ),
    ],
    columns=["code", "where", "meaning", "handling"],
)


def build_external_sources(dataset_df):
    """R-B8 inside the codebook: keys, match quality, coverage, timing and restrictions of X-01, X-02, X-04 to X-07."""
    tiers = dataset_df["draft_match_tier"].value_counts()
    # Every drafted row carries an existing external pick (one unverified_raw row keeps its raw pick).
    matched = int((dataset_df["drafted"] == "Y").sum())
    tier_text = ", ".join(f"{tier} {count:,}" for tier, count in tiers.sort_index().items())
    low, high = RESOLVE_YEARS
    resolve_drafted = int(dataset_df.query("~exclude_any and ~is_specialist and @low <= year <= @high")["drafted"]
                          .eq("Y").sum())
    rows = [
        ("Source", "X-01 nflverse draft_picks release (data from Pro-Football-Reference)"),
        (
            "Access",
            f"{DRAFT_PICKS_URL}; access date and checksums in data/external/MANIFEST.md; "
            "fetched and checked by src/build/01_fetch_external.py",
        ),
        (
            "Fields used",
            "season, round, pick, team, player name, position, college for the draft fields; w_av and games of the "
            "2000-2019 classes for the Resolve test only (src/analysis/18_resolve_test.py, method spec 10.2): joined to "
            "drafted rows on the reconciled year + pick, used inside the step and never written to the dataset; a "
            "missing w_av (= no NFL game, missing exactly when games is missing) counts as 0 (assumption A-09)",
        ),
        (
            "Matching keys",
            "Rows coded Y: year + overall pick, confirmed by name, school and position checks. Other rows: "
            "year + normalized name + school key, then year + last name + school with nickname/prefix first name and "
            "compatible position; weaker pairs only with a signed row in data/reference/draft_overrides.csv",
        ),
        (
            "Match quality",
            f"draft_match_tier counts: {tier_text}. Each external pick is used at most once; "
            "(year, pick) is unique among drafted rows",
        ),
        (
            "Coverage",
            f"{matched:,} of {EXPECTED_DRAFT_PICKS:,} external picks 2000-2026 are linked to a supplied row; "
            f"the other {EXPECTED_DRAFT_PICKS - matched:,} are assumed to be players without a Combine/pro-day record "
            "(assumption A-04, DQ-06). Resolve test: the "
            f"{resolve_drafted:,} drafted analysis rows of the {low}-{high} classes are linked to {resolve_drafted:,} of "
            f"the {EXPECTED_RESOLVE_PICKS:,} external picks of those classes (every drafted row has its w_av record)",
        ),
        (
            "Temporal alignment",
            "same-year match only: draft season = Combine/pro-day year of the supplied record. w_av is a career total "
            "as read on the access date (2026-11-02, pinned by RESOLVE_SUBSET_SHA256), so the 2015-2019 classes have "
            "shorter careers; the percentile within position x cohort and the cohort fixed effects offset this only "
            "in part (the draft-year percentile sensitivity gives the same result)",
        ),
        (
            "Variables derived",
            "drafted, team, round, pick, round_slot, in_client_band, franchise_current, "
            "franchise_abbr, draft_match_tier, draft_recode_type, flag_draft_recoded, flag_name_merge_copy, "
            "flag_raw_pick_wrong, flag_school_disagrees_external",
        ),
        (
            "Redistribution",
            "nflverse labels the data CC-BY 4.0; the underlying data is governed by the Sports "
            "Reference terms (no scraping, no use for prompting AI models). Only the derived draft fields above are "
            "shipped (in the dataset and in data/external/draft_match_snapshot.csv, the step 04 replay file with the "
            "derived draft columns per source row next to the supplied name, school and position; no external names), "
            "the 12 external college spellings mapped to supplied school labels in "
            "data/reference/external_college_aliases.csv, plus the aggregate data/external/client_band_coverage_snapshot.csv (external client-band pick "
            "counts per era x position group for check C13 and, since Phase 5, the full_draft weight sensitivity of step 24, "
            "D-068; no names or player values) and "
            "data/external/resolve_dispersion_snapshot.csv (dispersion per position x cohort cell for the Resolve test, "
            "aggregates derived from Approximate Value; shipping confirmed by Tom at the Phase 4 gate, D-059) with its meta file; w_av and games are not shipped; the raw download is not shipped and is rebuilt by the "
            "fetch script",
        ),
        # X-02 (validation only, D-051, D-053, D-056, D-060): nothing from it enters the dataset.
        ("X-02 source", "Wikipedia '<year> NFL draft' articles, one pinned revision per year (last revision before "
                        "2026-11-04), read through the MediaWiki API by src/validation/a04_fetch_wikipedia.py "
                        "(not part of run_all; needs the network)"),
        ("X-02 use and keys", "A-04 hand spot-check of a seeded sample of 40 rows (37 recoded draft rows stratified by "
                              "draft_match_tier, 3 top-scored undrafted DL rows of 2022-26): drafted rows compared on "
                              "year + overall pick, then name and college; undrafted rows by name within the year's "
                              "selections; a school difference alone is a flag (D-053)"),
        ("X-02 match quality and coverage", "Pick counts read from all 20 pages equal the X-01 counts per season; "
                                            "40 of 40 rows agree (3 nickname and 3 school cases resolved by hand with "
                                            "the linked player articles); Tom checked 10 rows himself; result table "
                                            "outputs/tables/a04_spot_check.csv"),
        ("X-02 temporal alignment", "Same draft year as the supplied record; revisions pinned at 2026-11-04 "
                                    "(revision IDs in the check sheet)"),
        ("X-02 redistribution", "CC BY-SA 4.0. Only agreement flags, verdicts and revision IDs ship "
                                "(data/reference/validation/a04_spot_check.csv); the Wikipedia values stay internal "
                                "(docs/data/a04_wikipedia_values_INTERNAL.csv and the raw downloads are not shipped)"),
        # X-04 (D-078): one reported figure, context for the break-even only; nothing is joined to the dataset.
        ("X-04 source", "Reported four-year rookie contract of the 2026 No. 1 overall pick, USD 57,271,500 "
                        "(Pereles 2026-07-28, CBS Sports contract tracker citing Spotrac; signing confirmed by NFL.com), "
                        "read 2026-11-05, typed into src/utils/config.py as PICK1_CONTRACT_USD"),
        ("X-04 use, keys and match quality", "Divides the break-even dollar value of pick 1 in "
                                             "allocation_break_even.csv (anchor_ratio_* columns, A-14 (d)); a single "
                                             "figure, no matching key, no join"),
        ("X-04 temporal alignment and redistribution", "2026 draft; the first pilot draft is 2028 and rookie-scale "
                                                       "amounts rise with the cap, so it is a conservative reference. "
                                                       "A reported fact cited with its source; no data table copied"),
        # X-05: published cost figures for the budget (D-063, D-064, A-06, A-11).
        ("X-05 source", "GSA FY2027 CONUS per diem (Federal Register 2026-09-10), IRS standard mileage rate "
                        "(from 2026-07-01), BTS Q1 2025 average domestic round-trip fare, area-scout pay range "
                        "(Stratton 2018, small survey), department budget context (Bechta 2011, nominal 2011 "
                        "dollars), fall road nights (Rothstein 2020, ESPN); references in "
                        "docs/research/literature_brief.md"),
        ("X-05 use, keys and match quality", "Typed constants in src/utils/config.py feeding the cost columns of "
                                             "allocation_budget.csv and allocation_break_even.csv (step 24); single "
                                             "figures, no matching key, no join"),
        ("X-05 temporal alignment and redistribution", "Federal and IRS rates match the first pilot cycle; airfare "
                                                       "2025; Stratton and Bechta are older nominal figures, labeled "
                                                       "as such; federal rates are a benchmark, not NFL practice "
                                                       "(A-06). Reported facts cited with their sources"),
        # X-06 (D-083): CollegeFootballData schedules for the fall calendar of the pilot (step 26).
        ("X-06 source", "CollegeFootballData.com API (Data provided by CollegeFootballData.com): /games regular "
                        "season, all divisions, fall seasons 2021-2025; /teams and /venues for coordinates and time "
                        "zones; accessed 2026-11-06 with a free key (kept in .env, never committed); URLs, access "
                        "date and SHA-256 per file in data/external/cfbd_manifest.json"),
        ("X-06 use, keys and match quality", "Planning aid only (pilot_fall_calendar.csv, "
                                             "pilot_fall_calendar_example.csv; A-15). Key: school_clean -> CFBD "
                                             "school via data/reference/cfbd_school_crosswalk.csv (158 schools of "
                                             "2022-2026: 148 exact, 3 CFBD alternate names, 6 manual, 1 without a "
                                             "CFBD program), then the CFBD team id that plays in that season. Match "
                                             "quality: share of listed school-years with an in-window game and a "
                                             "location, 0.989 to 1.000 per roster year (target 0.95, asserted); "
                                             "unmatched school-years are film-only"),
        ("X-06 temporal alignment and redistribution", "Roster year Y uses fall season Y-1, Aug 1 to the Sunday "
                                                       "after Thanksgiving, dates in the venue's local time zone (a "
                                                       "longitude band when CFBD has none, 1.5% of games pooled, 0 to 3.1% per season). CFBD "
                                                       "terms section 5 forbid redistributing API data as a "
                                                       "standalone dataset: raw responses stay git-ignored in "
                                                       "data/external/raw_downloads/cfbd/; only derived route "
                                                       "metrics and the example calendar (dates, project school "
                                                       "labels, counts, miles) ship; replay without the cache "
                                                       "via data/external/fall_calendar_snapshot_meta.json"),
        # X-07 (D-085 item 7): public pro-day and Combine reports, checked by hand (step 27).
        ("X-07 source", "Public reports of draft-year pro-day and Combine testing (school athletics pages, NFL.com "
                        "and club pages, news reports that state the number), found by a fixed web search under "
                        "docs/methods/proday_check_protocol.md; Sports Reference sites are not used"),
        ("X-07 use, keys and match quality", "Validation only (proday_check.csv): whether each missing common test of "
                                             "40 sampled client-band picks of 2025-26 has a public number. Key: the project "
                                             "KEY (year, first_raw, last_raw, school_raw, position_raw) to the player "
                                             "named on the page; 8 random rows checked again by a second person "
                                             "(second_check_agreement)"),
        ("X-07 temporal alignment and redistribution", "Draft years 2025 and 2026, numbers from the draft-year spring "
                                                       "(January to April) only. Shipped: codes (pro_day, combine, "
                                                       "not_found), one source URL and the check date per row in "
                                                       "data/reference/validation/proday_check.csv; the numbers are "
                                                       "never recorded"),
    ]
    return pd.DataFrame(rows, columns=["field", "description"])


def describe_column(values):
    non_missing = values.dropna()
    if pd.api.types.is_float_dtype(non_missing) and (non_missing % 1 == 0).all():
        non_missing = non_missing.astype(int)  # integer columns with empty cells are read as float
    stats = {
        "n_non_missing": len(non_missing),
        "n_missing": int(values.isna().sum()),
        "n_distinct": non_missing.nunique(),
    }
    if pd.api.types.is_bool_dtype(values):
        stats["observed_values"] = f"True {int(values.sum())} / False {int((~values).sum())}"
    elif pd.api.types.is_numeric_dtype(values) and non_missing.nunique() > MAX_LISTED_CATEGORIES:
        stats["observed_values"] = (
            f"min {non_missing.min():g}, median {non_missing.median():g}, max {non_missing.max():g}"
        )
    elif non_missing.nunique() <= MAX_LISTED_CATEGORIES:
        counts = non_missing.value_counts().sort_index()
        stats["observed_values"] = "; ".join(f"{k} ({v})" for k, v in counts.items())
    else:
        stats["observed_values"] = (
            f"{non_missing.nunique()} distinct values, e.g. {non_missing.iloc[0]}"
        )
    return stats


def to_markdown(table_df):
    header = "| " + " | ".join(table_df.columns) + " |"
    rule = "|" + "---|" * len(table_df.columns)
    rows = [
        "| " + " | ".join(str(v).replace("|", "/").replace("\n", " ") for v in row) + " |"
        for row in table_df.fillna("").itertuples(index=False)
    ]
    return "\n".join([header, rule] + rows)


def main():
    spec_df = pd.read_csv(SPEC, dtype=str, keep_default_na=False)
    dataset_df = pd.read_csv(DATASET_CSV, low_memory=False, keep_default_na=False, na_values=[""])
    # *_raw columns hold source codes such as "NA" and "DNP"; keep them as text.
    for column in [c for c in dataset_df.columns if c.endswith("_raw")]:
        dataset_df[column] = pd.read_csv(
            DATASET_CSV, usecols=[column], dtype=str, keep_default_na=False
        )[column]

    spec_names, dataset_names = list(spec_df["variable"]), list(dataset_df.columns)
    only_spec, only_data = set(spec_names) - set(dataset_names), set(dataset_names) - set(
        spec_names
    )
    if only_spec or only_data or not spec_df["variable"].is_unique:
        print(
            f"Codebook out of sync. Only in spec: {sorted(only_spec)}. Only in dataset: {sorted(only_data)}"
        )
        sys.exit(1)

    stats_df = pd.DataFrame(
        [{"variable": c, **describe_column(dataset_df[c])} for c in dataset_names]
    )
    variables_df = spec_df.merge(stats_df, on="variable", how="left", validate="one_to_one")
    variables_df = variables_df.set_index("variable").loc[dataset_names].reset_index()

    crosswalk_df = pd.DataFrame(
        [
            {
                "source_variable": source,
                "raw_column": f"{SOURCE_TO_BASE[source]}_raw",
                "analysis_columns": ", ".join(
                    variables_df.loc[
                        variables_df["source_variable"]
                        .str.split(", ")
                        .map(lambda s, src=source: src in s)
                        & ~variables_df["variable"].str.endswith("_raw"),
                        "variable",
                    ]
                ),
            }
            for source in SOURCE_COLUMNS
        ]
    )
    recode_log_df = pd.read_csv(TABLES_DIR / "recode_log.csv")
    reference = {
        name: pd.read_csv(REFERENCE_DIR / f"{name}.csv", dtype=str, keep_default_na=False)
        for name in ["position_crosswalk", "school_crosswalk", "franchise_crosswalk", "cfbd_school_crosswalk"]
    }
    outputs_df = pd.read_csv(OUTPUTS_SPEC, dtype=str, keep_default_na=False)
    out_of_sync = {}
    for table, table_df in outputs_df.groupby("table", sort=False):
        table_columns = list(pd.read_csv(TABLES_DIR / f"{table}.csv", nrows=0).columns)
        if table_columns != table_df["column"].tolist():
            out_of_sync[table] = sorted(set(table_columns) ^ set(table_df["column"]))
    if out_of_sync or (outputs_df["definition"].str.strip() == "").any():
        print(f"Analysis outputs out of sync with {OUTPUTS_SPEC.name}: {out_of_sync}")
        sys.exit(1)
    # Every config constant shown in the deck or the summary needs a definition (R-S1); values come from config.
    parameters_df = pd.read_csv(PARAMETERS_SPEC, dtype=str, keep_default_na=False)
    shown = set().union(*[
        pd.read_csv(path, dtype=str, keep_default_na=False).query("table == 'config'")["column"]
        for path in MANIFESTS if path.exists()
    ])
    if shown - set(parameters_df["parameter"]) or not parameters_df["parameter"].is_unique:
        print(f"Parameters shown in deliverables without a definition: {sorted(shown - set(parameters_df['parameter']))}")
        sys.exit(1)
    parameters_df.insert(1, "value", parameters_df["parameter"].map(lambda name: str(getattr(config, name))))
    profile_df = pd.DataFrame(PROFILE, columns=["field", "description"])
    external_df = build_external_sources(dataset_df)
    overrides_df = pd.read_csv(REFERENCE_DIR / "draft_overrides.csv", dtype=str, keep_default_na=False)

    CODEBOOK_DIR.mkdir(parents=True, exist_ok=True)
    write_xlsx(
        CODEBOOK_XLSX,
        {
            "profile": profile_df,
            "variables": variables_df,
            "source_crosswalk": crosswalk_df,
            "missing_values": MISSING_CODES,
            "recodes_exclusions": recode_log_df,
            "external_sources": external_df,
            "signed_draft_overrides": overrides_df,
            "analysis_outputs": outputs_df,
            "analysis_parameters": parameters_df,
            **reference,
        },
    )
    sections = [
        "# Team codebook: NFL Combine analysis-ready dataset",
        "Generated by src/build/07_build_codebook.py from docs/data/codebook_spec.csv and the shipped dataset. "
        "Do not edit by hand. The xlsx version has the same content plus the full crosswalk tables.",
        "## Dataset profile",
        to_markdown(profile_df),
        "## Source variables: crosswalk to dataset columns (R-B3)",
        to_markdown(crosswalk_df),
        "## Missing-value codes (R-B5)",
        to_markdown(MISSING_CODES),
        "## Variables (R-B1, R-B6)",
        to_markdown(variables_df),
        "## Recodes, flags and exclusions with row counts (R-B7)",
        to_markdown(recode_log_df),
        "## Category consolidations (R-B4)",
        "Full tables: data/reference/position_crosswalk.csv, school_crosswalk.csv, franchise_crosswalk.csv "
        "(also sheets in team_codebook.xlsx).",
        to_markdown(reference["position_crosswalk"]),
        to_markdown(reference["franchise_crosswalk"]),
        "School labels to CollegeFootballData schools (X-06, step 26; full table in "
        "data/reference/cfbd_school_crosswalk.csv and the xlsx sheet): the rows that are not exact name matches.",
        to_markdown(reference["cfbd_school_crosswalk"].query("method != 'exact'")),
        "## Signed draft review decisions (R-B7)",
        "Weak draft matches are applied only after Tom's signature (data/reference/draft_overrides.csv); "
        "reasons in plain words, without third-party player names.",
        to_markdown(overrides_df),
        "## External sources (R-B8)",
        to_markdown(external_df),
        "Full register: docs/logs/external_sources.md.",
        "## Analysis outputs (Phases 3 to 5, rule 9)",
        "Columns of the tables in outputs/tables written by src/analysis/10-26 (method spec v2; Phase 5 steps 24 to 26; post hoc steps and "
        "subgroups are labeled in each table description, e.g. D-038, D-039, D-050, D-057, D-061). "
        "Pre-registered values carry n and an interval or a rank probability; the calibration tables of step 16 are point "
        "values for a sensitivity check; see docs/methods/method_spec.md.",
        to_markdown(outputs_df),
        "## Analysis parameters shown in the deliverables (R-S1)",
        "Constants from src/utils/config.py that appear as numbers in the deck or the executive summary "
        "(number manifests, table 'config'); values are read from config at build time. Basis gives the decision "
        "(D-xxx) or assumption (A-xx) and whether the value is evidence, an assumption or a judgment.",
        to_markdown(parameters_df),
    ]
    CODEBOOK_MD.write_text("\n\n".join(sections) + "\n", encoding="utf-8")
    print(f"Codebook: {len(variables_df)} variables, names identical to the dataset.")
    print(f"Wrote {CODEBOOK_XLSX.name} and {CODEBOOK_MD.name}")


if __name__ == "__main__":
    main()
