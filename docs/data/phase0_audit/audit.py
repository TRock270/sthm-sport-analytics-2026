"""Read-only data-quality audit of NFL_Combine_Since_2000.xlsx (STHM Sport Analytics case).

Usage (from any folder):
    python3 -I audit.py <path/to/NFL_Combine_Since_2000.xlsx> [<folder with external pick lists>]

Never writes to the source file. Writes everything next to this script:
    audit_output.txt            full printed log (every count quoted in data_audit_findings.md)
    tables/*.csv                detail tables (flags, crosswalks, DNP structure, ...)

Pseudocode
    1. load raw file as strings/objects (keep 'NA'/'DNP' literal), build numeric copy (DNP -> NaN)
    2. inventory codes and storage types
    3. schools: spelling-variant crosswalk, size bins
    4. measures: ranges, storage, precision, position-specific z, domain bounds
    5. draft fields: Drafted vs NA, duplicate (Year, Pick), round/pick order, name-merge copies
    6. coverage vs actual draft sizes
    7. names: suffixes, punctuation, same-name rows
    8. DNP structure
    9. 2021 pro-day year
   10. other anomalies
   11. optional: external missing-pick lists (Wikipedia / PFR) matched to rows coded Drafted = N
   12. crosswalk tables (position, franchise, school)
"""

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 40)
pd.set_option("display.max_rows", 400)

HERE = Path(__file__).resolve().parent
TABLES = HERE / "tables"
TABLES.mkdir(exist_ok=True)

TESTS = ["40-yd Dash", "Vertical Jump", "Bench Press", "Broad Jump", "3-Cone Drill", "20-yd Shuttle"]
MEASURES = ["Height", "Weight"] + TESTS
ID_COLS = ["First", "Last", "Position", "School", "Year"]
SHOW_COLS = ID_COLS + ["Height", "Weight", "40-yd Dash", "Bench Press", "Drafted", "Team", "Round", "Pick"]
SPECIALISTS = ["K", "P", "LS"]
Z_THRESHOLD = 4
MIN_GROUP_N_FOR_Z = 30
NAME_SUFFIX = r"\s+(?:Jr\.?|Sr\.?|II|III|IV|V)$"

# Total selections per draft. Sources: Wikipedia "<year> NFL draft" pages / Pro-Football-Reference.
# 2015, 2021, 2024, 2025, 2026 were re-confirmed during this audit; the rest are reference values to re-verify.
ACTUAL_PICKS = {2000: 254, 2001: 246, 2002: 261, 2003: 262, 2004: 255, 2005: 255, 2006: 255, 2007: 255,
                2008: 252, 2009: 256, 2010: 255, 2011: 254, 2012: 253, 2013: 254, 2014: 256, 2015: 256,
                2016: 253, 2017: 253, 2018: 256, 2019: 254, 2020: 255, 2021: 259, 2022: 262, 2023: 259,
                2024: 257, 2025: 257, 2026: 257}

# ---------------------------------------------------------------- position crosswalk
# raw label -> (fine, primary, coarse, rationale)
POSITION_CROSSWALK = {
    "QB":    ("QB", "QB", "QB", "Stable label all years"),
    "RB":    ("RB", "RB", "OFF_SKILL", "Stable label all years"),
    "FB":    ("FB", "RB", "OFF_SKILL", "FB label fades out after 2016 (0-2/yr); merged with RB in primary so the back group is year-consistent"),
    "WR":    ("WR", "WR", "OFF_SKILL", "Stable label all years"),
    "CB/WR": ("CB", "DB", "DB", "Single two-way player (Travis Hunter 2025, drafted R1 #2); NFL deployed him at both, assign to CB/DB and flag"),
    "TE":    ("TE", "TE", "OFF_SKILL", "Stable label all years"),
    "OT":    ("OT", "OL", "OL", "Absent in 2020 (all linemen coded OL)"),
    "OG":    ("G", "OL", "OL", "Renamed G from 2024; absent 2019-2021"),
    "G":     ("G", "OL", "OL", "Successor of OG (2024+)"),
    "C":     ("C", "OL", "OL", "Absent 2019-2020"),
    "OL":    ("OL_unspecified", "OL", "OL", "Generic label 2018-2021 (2019 = mostly interior; 2020 = all OL)"),
    "DT":    ("DT", "DL", "FRONT7", "Absent 2019-2020"),
    "DE":    ("DE", "DL", "FRONT7", "Hand-down ends; fades out by 2025; heavier than EDGE in overlap years (269 vs 254 lb)"),
    "DL":    ("DL_unspecified", "DL", "FRONT7", "Generic label 2016, 2019-2021"),
    "EDGE":  ("EDGE", "DL", "FRONT7", "From 2018; absorbs some 3-4 OLB who were OLB before 2018 -> DL/LB boundary moves; use FRONT7 as check"),
    "ILB":   ("ILB", "LB", "FRONT7", "2000-2018 only"),
    "OLB":   ("OLB", "LB", "FRONT7", "2000-2018 (+6 in 2021); mixes 4-3 OLB and 3-4 edge rushers"),
    "LB":    ("LB_unspecified", "LB", "FRONT7", "Generic label from 2018"),
    "CB":    ("CB", "DB", "DB", "Stable label all years"),
    "S":     ("S", "DB", "DB", "Until 2022; renamed SAF from 2024"),
    "SAF":   ("S", "DB", "DB", "Successor of S (2024+)"),
    "DB":    ("DB_unspecified", "DB", "DB", "Generic label 2018, 2021, 2023 (2023 DB = safeties: no S/SAF rows that year)"),
    "K":     ("K", "ST", "ST", "Specialist"),
    "P":     ("P", "ST", "ST", "Specialist"),
    "LS":    ("LS", "ST", "ST", "Specialist; only from 2006"),
}

# ---------------------------------------------------------------- franchise crosswalk
FRANCHISE_CURRENT = {
    "Oakland Raiders": ("Las Vegas Raiders", "LV", "Relocated to Las Vegas Jan-2020; label used 2000-2019"),
    "San Diego Chargers": ("Los Angeles Chargers", "LAC", "Relocated Jan-2017; label used 2000-2016"),
    "St. Louis Rams": ("Los Angeles Rams", "LAR", "Relocated Jan-2016; label used 2000-2015"),
    "Washington Redskins": ("Washington Commanders", "WAS", "Renamed Jul-2020; label used 2000-2019"),
    "Washington Football Team": ("Washington Commanders", "WAS", "Interim name 2020-2021 seasons; label used for 2020 and 2021 drafts (the Apr-2020 draft predates the rename)"),
    "Houston Texans": ("Houston Texans", "HOU", "Expansion franchise; first draft 2002 (no 2000-2001 rows, correct)"),
}
FRANCHISE_ABBR = {
    "Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL", "Buffalo Bills": "BUF",
    "Carolina Panthers": "CAR", "Chicago Bears": "CHI", "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE",
    "Dallas Cowboys": "DAL", "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
    "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAX", "Kansas City Chiefs": "KC",
    "Las Vegas Raiders": "LV", "Los Angeles Chargers": "LAC", "Los Angeles Rams": "LAR", "Miami Dolphins": "MIA",
    "Minnesota Vikings": "MIN", "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
    "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT", "San Francisco 49ers": "SF",
    "Seattle Seahawks": "SEA", "Tampa Bay Buccaneers": "TB", "Tennessee Titans": "TEN", "Washington Commanders": "WAS",
}

# ---------------------------------------------------------------- school crosswalk
# Explicit aliases (raw -> clean, reason). Applied after the generic abbreviation rules below.
SCHOOL_ALIASES = {
    "Wisconsinâ€“Whitewater": ("Wisconsin-Whitewater", "encoding (mojibake of en dash)"),
    "Boston Col.": ("Boston College", "abbreviation"),
    "Ala-Birmingham": ("UAB", "abbreviation"),
    "Alabama-Birmingham": ("UAB", "alias"),
    "Ark-Pine Bluff": ("Arkansas-Pine Bluff", "abbreviation"),
    "University of Arkansas at Pine Bluff": ("Arkansas-Pine Bluff", "alias"),
    "La-Monroe": ("Louisiana-Monroe", "abbreviation"),
    "Louisiana-Lafayette": ("Louisiana", "rename (UL Lafayette brands as Louisiana since 2017)"),
    "Louisiana St": ("LSU", "alias"),
    "Central Florida": ("UCF", "alias"),
    "Texas-El Paso": ("UTEP", "alias"),
    "Texas-San Antonio": ("UTSA", "alias"),
    "California-Davis": ("UC Davis", "alias"),
    "Tenn-Chattanooga": ("Chattanooga", "abbreviation"),
    "Tennessee-Chattanooga": ("Chattanooga", "alias"),
    "Southern Mississippi": ("Southern Miss", "alias"),
    "Miami": ("Miami (FL)", "ambiguous label used 2020+; rosters (Cam Ward, Bubba Bolden, K.J. Osborn...) are Miami (FL)"),
    "Miami (Ohio)": ("Miami (OH)", "alias"),
    "NW State (LA)": ("Northwestern State", "abbreviation"),
    "Northwestern St. (LA)": ("Northwestern State", "abbreviation"),
    "SE Louisiana": ("Southeastern Louisiana", "abbreviation"),
    "Southeast Missouri": ("Southeast Missouri State", "alias"),
    "Southeast Missouri St.": ("Southeast Missouri State", "abbreviation"),
    "Middle Tenn. St.": ("Middle Tennessee", "abbreviation"),
    "Middle Tennessee State": ("Middle Tennessee", "alias"),
    "Central Missouri St.": ("Central Missouri", "abbreviation + rename (2006)"),
    "Central Missouri State": ("Central Missouri", "rename (2006)"),
    "Missouri Western State": ("Missouri Western", "rename (2005)"),
    "Monmouth (NJ)": ("Monmouth", "alias"),
    "Sam Houston St.": ("Sam Houston", "abbreviation + rename (2023)"),
    "Sam Houston State": ("Sam Houston", "rename (2023)"),
    "Stephen F. Austin St.": ("Stephen F. Austin", "abbreviation"),
    "Southern Utah St.": ("Southern Utah", "non-existent variant"),
    "Duluth/University of Minnesota": ("Minnesota-Duluth", "alias"),
    "Kutztown Pennsylvania": ("Kutztown", "alias"),
    "Fayetteville St. University": ("Fayetteville State", "abbreviation"),
    "Malone University (Ohio)": ("Malone", "alias"),
    "Culver-Stockton College": ("Culver-Stockton", "alias"),
    "Houston Christian University": ("Houston Christian", "alias (formerly Houston Baptist)"),
    "Charleston": ("Charleston (WV)", "ambiguous; John Cominsky 2019 = University of Charleston (WV)"),
    "Dixie State": ("Utah Tech", "rename (2022) - optional"),
    "Humboldt State": ("Cal Poly Humboldt", "rename (2022) - optional"),
    "Texas A&M-Commerce": ("East Texas A&M", "rename (2025) - optional"),
}
SCHOOL_ABBREVIATION_RULES = [  # (pattern, replacement, reason) applied only if no explicit alias
    (r"^East\. ", "Eastern ", "abbreviation"),
    (r"^West\. ", "Western ", "abbreviation"),
    (r" St\.$", " State", "abbreviation"),
]


def section(title):
    print("\n" + "=" * 100 + f"\n{title}\n" + "=" * 100)


def load_raw(path):
    raw_df = pd.read_excel(path, dtype=object, keep_default_na=False)
    return raw_df


def to_numeric_measures(raw_df):
    """DNP -> NaN, everything else to float. Raw file untouched."""
    return raw_df[MEASURES].apply(lambda s: pd.to_numeric(s.where(s != "DNP"), errors="coerce"))


def strip_name(name):
    return re.sub(r"[^a-z]", "", re.sub(NAME_SUFFIX, "", name).lower())


def clean_school(raw):
    if raw in SCHOOL_ALIASES:
        return SCHOOL_ALIASES[raw]
    for pattern, repl, reason in SCHOOL_ABBREVIATION_RULES:
        if re.search(pattern, raw):
            return re.sub(pattern, repl, raw), reason
    return raw, ""


def year_span(years):
    years = sorted(set(years))
    runs, start, prev = [], years[0], years[0]
    for y in years[1:]:
        if y != prev + 1:
            runs.append(f"{start}-{prev}" if start != prev else f"{start}")
            start = y
        prev = y
    runs.append(f"{start}-{prev}" if start != prev else f"{start}")
    return ", ".join(runs)


def period_of(year):
    return np.select([year <= 2016, year <= 2021], ["2000-16", "2017-21"], "2022-26")


def draft_bucket(raw_df):
    return pd.Series(np.where(raw_df.Drafted == "N", "UDFA", "R" + raw_df.Round.astype(str)), index=raw_df.index)


def zscore_flags(player_df, group_col, measures, threshold, min_n):
    """Rows whose value is > threshold SD from its group mean (groups with >= min_n non-missing)."""
    flags = []
    for measure in measures:
        grouped = player_df.groupby(group_col)[measure]
        n = grouped.transform("count")
        z = (player_df[measure] - grouped.transform("mean")) / grouped.transform("std")
        hit = (z.abs() > threshold) & (n >= min_n)
        for idx in player_df.index[hit]:
            flags.append({**player_df.loc[idx, ID_COLS].to_dict(), "group_basis": group_col,
                          "group": player_df.loc[idx, group_col], "measure": measure,
                          "value": player_df.loc[idx, measure], "z": round(z[idx], 2), "row": idx + 2})
    return pd.DataFrame(flags)


def main(xlsx_path, ext_dir=None):
    raw_df = load_raw(xlsx_path)
    num_df = to_numeric_measures(raw_df)
    raw_df = raw_df.assign(excel_row=raw_df.index + 2)  # header is row 1
    pos = raw_df.Position.map({k: v for k, v in POSITION_CROSSWALK.items()})
    player_df = raw_df[ID_COLS + ["Drafted", "Round", "Pick", "excel_row"]].join(num_df).assign(
        fine=pos.str[0], primary=pos.str[1], coarse=pos.str[2], period=period_of(raw_df.Year))
    dnp = raw_df[TESTS].eq("DNP")

    # ------------------------------------------------------------------ 0
    section("0. INVENTORY")
    print("shape", raw_df.shape)
    for col in raw_df.columns.drop("excel_row"):
        types = raw_df[col].map(lambda v: type(v).__name__).value_counts().to_dict()
        strings = raw_df[col][raw_df[col].map(lambda v: isinstance(v, str))]
        codes = strings.value_counts().to_dict() if strings.nunique() <= 3 else f"{strings.nunique()} distinct strings"
        print(f"{col:15s} nunique={raw_df[col].nunique():5d} types={types} string-codes={codes}")
    text_cols = ["First", "Last", "Position", "School", "Team"]
    for col in text_cols:
        s = raw_df[col]
        print(f"{col:9s} leading/trailing ws={int((s != s.str.strip()).sum())} double-space={int(s.str.contains('  ').sum())} "
              f"empty={int((s.str.strip() == '').sum())} non-ascii={int(s.map(lambda v: any(ord(c) > 127 for c in v)).sum())}")
    print("Drafted x NA pattern:\n", pd.crosstab(raw_df.Drafted, [raw_df.Team.eq("NA"), raw_df.Round.eq("NA"), raw_df.Pick.eq("NA")]))
    print("rows per year:", raw_df.Year.value_counts().sort_index().to_dict())

    # ------------------------------------------------------------------ 1 schools
    section("1. SCHOOLS")
    school_map = {s: clean_school(s) for s in raw_df.School.unique()}
    raw_df["school_clean"] = raw_df.School.map(lambda s: school_map[s][0])
    changed = {k: v for k, v in school_map.items() if v[0] != k}
    print("raw unique", raw_df.School.nunique(), "| clean unique", raw_df.school_clean.nunique(),
          "| raw labels recoded", len(changed), "| rows affected", int(raw_df.School.isin(changed).sum()))
    school_xw = (raw_df.groupby("School").agg(n=("Year", "size"), years=("Year", year_span))
                 .reset_index().rename(columns={"School": "school_raw"}))
    school_xw["school_clean"] = school_xw.school_raw.map(lambda s: school_map[s][0])
    school_xw["reason"] = school_xw.school_raw.map(lambda s: school_map[s][1])
    school_xw["n_clean_total"] = school_xw.school_clean.map(raw_df.school_clean.value_counts())
    school_xw = school_xw.sort_values(["school_clean", "school_raw"])
    school_xw.to_csv(TABLES / "school_crosswalk.csv", index=False)
    merged_groups = school_xw.groupby("school_clean").filter(lambda g: len(g) > 1 or (g.school_raw != g.school_clean).any())
    print(merged_groups.to_string(index=False))
    print("abbreviated 'St.' labels by year (scheme change):")
    st_abbrev = raw_df.School.str.contains(r"St\.", regex=True)
    print(st_abbrev.groupby(raw_df.Year).sum().to_dict())
    bins = [0, 4, 19, np.inf]
    labels = ["<5", "5-19", "20+"]
    for col in ["School", "school_clean"]:
        counts = raw_df[col].value_counts()
        binned = pd.cut(counts, bins=bins, labels=labels)
        print(col, "schools per size bin:", binned.value_counts().reindex(labels).to_dict(),
              "| rows per bin:", counts.groupby(binned, observed=False).sum().reindex(labels).to_dict())

    # ------------------------------------------------------------------ 2 numeric
    section("2. NUMERIC PLAUSIBILITY")
    print(num_df.describe(percentiles=[0.001, 0.01, 0.5, 0.99, 0.999]).T.round(2).to_string())
    for col in TESTS:
        ints = raw_df[col][raw_df[col].map(lambda v: isinstance(v, int))]
        print(f"{col:14s} stored-as-int={len(ints):5d} int values={sorted(ints.unique())[:12]}{'...' if ints.nunique() > 12 else ''}")
    hundredths = (num_df * 100).round() % 100
    for col in MEASURES:
        v = num_df[col].dropna()
        h = hundredths[col].dropna()
        print(f"{col:14s} n={len(v):5d} whole={int((h == 0).sum()):5d} half={int((h == 50).sum()):5d} "
              f"other={int(((h != 0) & (h != 50)).sum()):5d}")
    vert = num_df["Vertical Jump"]
    off_half = vert[((vert * 2) - (vert * 2).round()).abs() > 1e-9]
    print("vertical not on 0.5 grid:\n", raw_df.loc[off_half.index, SHOW_COLS + ["Vertical Jump"]].to_string())
    forty = num_df["40-yd Dash"]
    last_digit = ((forty * 100).round() % 10)
    share_0_5 = last_digit.isin([0, 5]).where(forty.notna()).groupby(raw_df.Year).mean().round(3)
    print("40-yd share of times ending in 0 or 5 (uniform = 0.20):", share_0_5.to_dict())
    print("40-yd exact whole seconds:", forty[(forty - forty.round()).abs() < 1e-9].value_counts().to_dict())
    print("40 frequency 4.95-5.05:", forty.round(2).value_counts().reindex(np.round(np.arange(4.95, 5.055, 0.01), 2)).to_dict())

    z_coarse = zscore_flags(player_df, "primary", MEASURES, Z_THRESHOLD, MIN_GROUP_N_FOR_Z)
    z_fine = zscore_flags(player_df, "Position", MEASURES, Z_THRESHOLD, MIN_GROUP_N_FOR_Z)
    z_all = pd.concat([z_coarse, z_fine]).sort_values(["Year", "Last", "measure"])
    z_all.to_csv(TABLES / "numeric_outlier_flags_z4.csv", index=False)
    print(f"|z|>{Z_THRESHOLD} within primary group: {len(z_coarse)} flags / {z_coarse.row.nunique()} rows;"
          f" within raw position: {len(z_fine)} flags / {z_fine.row.nunique()} rows;"
          f" union rows: {z_all.row.nunique()}")
    print(z_all.drop_duplicates(["row", "measure"]).sort_values("z").to_string(index=False))

    # domain bounds (combine-era records/physiology) -> anything outside is impossible or a data error
    domain_bounds = {"Height": (64, 82), "Weight": (140, 400), "40-yd Dash": (4.20, 6.10),
                     "Vertical Jump": (17, 47), "Bench Press": (0, 51), "Broad Jump": (70, 148),
                     "3-Cone Drill": (6.20, 9.30), "20-yd Shuttle": (3.70, 5.70)}
    outside = {c: int((~num_df[c].between(*b) & num_df[c].notna()).sum()) for c, b in domain_bounds.items()}
    print("values outside domain bounds:", outside)
    # position-specific plausibility rules
    rules = {
        "OL weight < 270": (player_df.primary == "OL") & (player_df.Weight < 270),
        "OL height < 72": (player_df.primary == "OL") & (player_df.Height < 72),
        "non-OL/DL/TE weight > 300": (~player_df.primary.isin(["OL", "DL"])) & (player_df.Weight > 300),
        "DB/WR weight > 240": player_df.primary.isin(["DB", "WR"]) & (player_df.Weight > 240),
        "3-cone faster than shuttle + 2.0 s": (player_df["3-Cone Drill"] - player_df["20-yd Shuttle"]) < 2.0,
        "3-cone slower than shuttle + 4.0 s": (player_df["3-Cone Drill"] - player_df["20-yd Shuttle"]) > 4.0,
    }
    rule_rows = []
    for name, mask in rules.items():
        print(f"rule [{name}]: {int(mask.sum())}")
        if mask.any():
            print(raw_df.loc[mask, SHOW_COLS].to_string())
            rule_rows.append(raw_df.loc[mask, ["excel_row"] + SHOW_COLS].assign(rule=name))
    if rule_rows:
        pd.concat(rule_rows).to_csv(TABLES / "position_rule_flags.csv", index=False)
    # multivariate: identical measurement vectors on different people
    has40 = player_df.dropna(subset=["40-yd Dash"])
    same_vec = has40[has40.duplicated(MEASURES, keep=False)].sort_values(MEASURES)
    print("identical 8-measure vectors (40 present):\n", same_vec[ID_COLS + MEASURES].to_string())

    # ------------------------------------------------------------------ 3 draft fields
    section("3. DRAFT FIELDS: duplicates and round/pick order")
    drafted_df = raw_df[raw_df.Drafted == "Y"].assign(Round=lambda d: d.Round.astype(int), Pick=lambda d: d.Pick.astype(int))
    print("Round values:", sorted(drafted_df.Round.unique()), "Pick range:", drafted_df.Pick.min(), drafted_df.Pick.max())
    dup_pick = drafted_df[drafted_df.duplicated(["Year", "Pick"], keep=False)].sort_values(["Year", "Pick"])
    print(f"duplicate (Year, Pick): {dup_pick.groupby(['Year', 'Pick']).ngroups} pairs / {len(dup_pick)} rows")
    print(dup_pick[["excel_row"] + SHOW_COLS].to_string(index=False))
    dup_pick.to_csv(TABLES / "duplicate_year_pick.csv", index=False)
    # Round must be non-decreasing in Pick within a year. The smallest set of rows whose removal restores
    # order = rows outside the longest non-decreasing subsequence (LNDS) of Round sorted by Pick.
    culprits, collateral = [], 0
    for year, g in drafted_df.groupby("Year"):
        g = g.sort_values(["Pick", "Round"])
        rounds = g.Round.to_numpy()
        best_len, prev = np.ones(len(rounds), int), np.full(len(rounds), -1)
        for i in range(len(rounds)):
            for j in range(i):
                if rounds[j] <= rounds[i] and best_len[j] + 1 > best_len[i]:
                    best_len[i], prev[i] = best_len[j] + 1, j
        keep, i = set(), int(best_len.argmax())
        while i != -1:
            keep.add(i)
            i = prev[i]
        out_of_order = g.iloc[[k for k in range(len(g)) if k not in keep]]
        if len(out_of_order):
            r = rounds
            collateral += int(((r < np.maximum.accumulate(r)) | (r > np.minimum.accumulate(r[::-1])[::-1])).sum()) - len(out_of_order)
            culprits.append(out_of_order)
    culprits = pd.concat(culprits)
    print("round/pick order violations - minimal culprit rows (LNDS complement):")
    print(culprits[["excel_row"] + SHOW_COLS].to_string(index=False))
    print("other rows a naive monotonic check would also flag (collateral):", collateral)
    print("round boundaries (min/max pick) around the violations:")
    for year in culprits.Year.unique():
        print(year, drafted_df[drafted_df.Year == year].groupby("Round").Pick.agg(["min", "max", "count"]).T.to_dict())

    raw_df["first_key"] = raw_df.First.map(strip_name)
    raw_df["last_key"] = raw_df.Last.map(strip_name)
    same_info = raw_df[(raw_df.Drafted == "Y")]
    same_info = same_info[same_info.duplicated(["first_key", "last_key", "Team", "Round", "Pick"], keep=False)]
    same_info = same_info.sort_values(["last_key", "first_key", "Year"])
    print(f"same name + identical Team/Round/Pick on different rows (name-based draft merge): {len(same_info)} rows /"
          f" {same_info.groupby(['first_key', 'last_key']).ngroups} names")
    print(same_info[["excel_row"] + SHOW_COLS].to_string(index=False))
    same_info.to_csv(TABLES / "name_merge_draft_copies.csv", index=False)

    # ------------------------------------------------------------------ 4 coverage
    section("4. DRAFT COVERAGE vs ACTUAL DRAFT SIZE")
    cov = (drafted_df.groupby("Year").agg(drafted_rows=("Pick", "size"), distinct_picks=("Pick", "nunique"),
                                          max_pick=("Pick", "max"), r1_rows=("Round", lambda r: int((r == 1).sum())))
           .assign(actual_picks=lambda d: d.index.map(ACTUAL_PICKS),
                   coverage=lambda d: (d.distinct_picks / d.actual_picks).round(3),
                   rows_in_year=raw_df.Year.value_counts().sort_index(),
                   drafted_rate=lambda d: (d.drafted_rows / d.rows_in_year).round(3)))
    print(cov.to_string())
    print("overall coverage:", round(cov.distinct_picks.sum() / cov.actual_picks.sum(), 3))
    cov.to_csv(TABLES / "draft_coverage_by_year.csv")
    missing_picks = {y: [p for p in range(1, ACTUAL_PICKS[y] + 1) if p not in set(g.Pick)] for y, g in drafted_df.groupby("Year")}
    pd.Series({y: ",".join(map(str, m)) for y, m in missing_picks.items()}, name="missing_pick_numbers").to_csv(TABLES / "missing_pick_numbers_by_year.csv")
    print("missing R1 picks by year:", {y: [p for p in m if p <= 32] for y, m in missing_picks.items() if any(p <= 32 for p in m)})

    # ------------------------------------------------------------------ 5 names
    section("5. NAMES")
    has_suffix = raw_df.Last.str.contains(NAME_SUFFIX, regex=True)
    print("suffix in Last:", int(has_suffix.sum()), raw_df.Last[has_suffix].str.extract(r"(\S+)$")[0].value_counts().to_dict())
    print("suffix rows by year:", raw_df.Year[has_suffix].value_counts().sort_index().to_dict())
    print("suffix in First:", int(raw_df.First.str.contains(NAME_SUFFIX, regex=True).sum()))
    for col in ["First", "Last"]:
        for ch, label in [(".", "period"), ("'", "apostrophe"), ("-", "hyphen"), (" ", "space")]:
            m = raw_df[col].str.contains(re.escape(ch))
            print(f"{col} {label}: {int(m.sum())} e.g. {raw_df.loc[m, col].head(6).tolist()}")
    dotted = raw_df.First.str.fullmatch(r"(?:[A-Z]\.){2}")
    undotted = raw_df.First.str.fullmatch(r"[A-Z]{2}")
    print("initials with dots (D.J.):", int(dotted.sum()), "by year", raw_df.Year[dotted].value_counts().sort_index().to_dict())
    print("initials without dots (DJ):", int(undotted.sum()), "by year", raw_df.Year[undotted].value_counts().sort_index().to_dict())
    print("apostrophe dropped variant e.g. DAnte:", raw_df.loc[raw_df.First.str.match(r"^[A-Z][A-Z][a-z]") & ~undotted, ["First", "Last", "Year"]].to_string())
    same_year = raw_df[raw_df.duplicated(["first_key", "last_key", "Year"], keep=False)].sort_values(["last_key", "first_key"])
    print(f"same normalized name within a year: {len(same_year)} rows")
    print(same_year[["excel_row"] + SHOW_COLS].to_string(index=False))
    multi = raw_df[raw_df.duplicated(["first_key", "last_key"], keep=False)]
    multi = multi[multi.groupby(["first_key", "last_key"]).Year.transform("nunique") > 1]
    print(f"names appearing in >1 year: {multi.groupby(['first_key', 'last_key']).ngroups} names / {len(multi)} rows")
    same_school = multi[multi.duplicated(["first_key", "last_key", "school_clean"], keep=False)].sort_values(["last_key", "Year"])
    print("same name + same school in different years (re-entry or father/son):")
    print(same_school[["excel_row"] + SHOW_COLS].to_string(index=False))
    multi.sort_values(["last_key", "first_key", "Year"]).to_csv(TABLES / "same_name_multiple_years.csv", index=False)

    # ------------------------------------------------------------------ 6 DNP
    section("6. DNP STRUCTURE")
    print("DNP % by year:\n", (dnp.groupby(raw_df.Year).mean() * 100).round(1).to_string())
    (dnp.groupby(raw_df.Year).mean() * 100).round(1).to_csv(TABLES / "dnp_pct_by_year.csv")
    dnp_pos_period = (dnp.groupby([player_df.primary, player_df.period]).mean() * 100).round(1)
    print("DNP % by primary group x period:\n", dnp_pos_period.unstack().to_string())
    dnp_pos_period.to_csv(TABLES / "dnp_pct_by_group_period.csv")
    (dnp.groupby([raw_df.Position, raw_df.Year]).mean() * 100).round(1).to_csv(TABLES / "dnp_pct_by_rawposition_year.csv")
    bucket = draft_bucket(raw_df)
    print("40-yd DNP % by period x draft bucket:\n", (dnp["40-yd Dash"].groupby([player_df.period, bucket]).mean() * 100).round(1).unstack().to_string())
    r1 = bucket == "R1"
    print("R1 DNP % by period:\n", (dnp[r1].groupby(player_df.period[r1]).mean() * 100).round(1).to_string())
    print("non-R1 DNP % by period:\n", (dnp[~r1].groupby(player_df.period[~r1]).mean() * 100).round(1).to_string())
    only_40 = ~dnp["40-yd Dash"] & dnp[TESTS[1:]].all(axis=1)
    print("rows with ONLY a 40 (other five DNP) by period:", only_40.groupby(player_df.period).agg(["sum", "mean"]).round(3).to_dict())
    print("  by year:", only_40.groupby(raw_df.Year).sum().to_dict())
    print("  share of only-40 rows that are K/P/LS by period:",
          raw_df.Position[only_40].isin(SPECIALISTS).groupby(player_df.period[only_40]).mean().round(2).to_dict())
    kp = raw_df.Position.isin(["K", "P"])
    print("K/P with a 40 time by period:", (~dnp["40-yd Dash"][kp]).groupby(player_df.period[kp]).mean().round(3).to_dict())
    pre = player_df.period == "2000-16"
    print("pre-2017 40 heaping (0/5 last digit) only-40 rows vs full-workout rows:",
          round(last_digit[pre & only_40].isin([0, 5]).mean(), 3), round(last_digit[pre & ~only_40 & forty.notna()].isin([0, 5]).mean(), 3))
    all_dnp = dnp.all(axis=1)
    print(f"all six DNP: {int(all_dnp.sum())} rows, drafted {int((all_dnp & (raw_df.Drafted == 'Y')).sum())}, "
          f"non-specialists {int((all_dnp & ~raw_df.Position.isin(SPECIALISTS)).sum())}")
    print("  by year:", all_dnp.groupby(raw_df.Year).sum().to_dict())
    print("  by draft bucket:", bucket[all_dnp].value_counts().to_dict())
    print("  share of R1 picks all-DNP by period:", all_dnp[r1].groupby(player_df.period[r1]).mean().round(3).to_dict())
    print("  by primary group x drafted:\n", pd.crosstab(player_df.primary[all_dnp], raw_df.Drafted[all_dnp]).to_string())
    raw_df.loc[all_dnp, ["excel_row"] + SHOW_COLS].to_csv(TABLES / "all_six_dnp_rows.csv", index=False)
    n_tests = (~dnp).sum(axis=1)
    print("number of tests completed, % by period:\n", (pd.crosstab(player_df.period, n_tests, normalize="index") * 100).round(1).to_string())

    # ------------------------------------------------------------------ 7 2021
    section("7. 2021 PRO-DAY YEAR")
    is21 = raw_df.Year == 2021
    yr_label = np.where(is21, "2021", "other")
    print("rows", int(is21.sum()), "drafted", int((raw_df.Drafted[is21] == "Y").sum()),
          "rate", round((raw_df.Drafted[is21] == "Y").mean(), 3), "| other years mean rows", round(raw_df[~is21].groupby("Year").size().mean(), 1))
    print("primary group share:\n", pd.crosstab(player_df.primary, yr_label, normalize="columns").round(3).to_string())
    print("drafted rate by primary group:\n", (raw_df.Drafted == "Y").groupby([player_df.primary, yr_label]).mean().unstack().round(2).to_string())
    print("raw positions 2021:", raw_df.Position[is21].value_counts().to_dict())
    print("test availability (non-DNP share):\n", pd.DataFrame({"2021": (~dnp[is21]).mean(), "other": (~dnp[~is21]).mean()}).round(3).to_string())
    print("schools in 2021:", raw_df.School[is21].nunique(), "| R1 rows in 2021:", int(((raw_df.Round == 1) & is21).sum()))
    med = player_df[player_df.Drafted == "Y"].groupby(["primary", np.where(player_df.Year[player_df.Drafted == "Y"] == 2021, "2021", "other")])[TESTS].median()
    print("median test results, DRAFTED players only (2021 vs other years):\n", med.round(2).to_string())

    # ------------------------------------------------------------------ 8 other
    section("8. OTHER ANOMALIES")
    st = raw_df.Position.isin(SPECIALISTS)
    print("specialists:", int(st.sum()), "| with >=1 test:", int((~dnp[st]).any(axis=1).sum()))
    print((~dnp[st]).groupby(raw_df.Position[st]).sum().to_string())
    print("CB/WR row:\n", raw_df.loc[raw_df.Position == "CB/WR", SHOW_COLS].to_string())
    print("position x year counts:\n", pd.crosstab(raw_df.Position, raw_df.Year).to_string())
    pd.crosstab(raw_df.Position, raw_df.Year).to_csv(TABLES / "position_by_year.csv")
    print("team x year (label usage):")
    team_years = raw_df[raw_df.Team != "NA"].groupby("Team").Year.agg(year_span)
    print(team_years.to_string())

    # ------------------------------------------------------------------ 9 external
    if ext_dir:
        section("9. EXTERNAL CHECK: picks missing from the data vs rows coded Drafted = N")
        ext_dir = Path(ext_dir)
        summary = []
        for path in sorted(ext_dir.glob("missing*_*.txt")):
            year = int(re.search(r"(\d{4})", path.name).group(1))
            ext_df = pd.read_csv(path, sep="|", header=None).iloc[:, :4]
            ext_df.columns = ["ext_pick", "ext_name", "ext_pos", "ext_college"]
            stripped = ext_df.ext_name.str.replace(NAME_SUFFIX, "", regex=True)
            ext_df["last_key"] = stripped.str.rsplit(" ", n=1).str[1].map(strip_name)
            ext_df["first_initial"] = ext_df.ext_name.str[0].str.lower()
            year_rows = raw_df[(raw_df.Year == year) & (raw_df.Drafted == "N")].assign(first_initial=lambda d: d.First.str[0].str.lower())
            # Yes, many_to_many on purpose: (last name, first initial) is only a candidate key (e.g. two D. Johnsons);
            # candidates are then confirmed by school agreement below and reviewed by hand in the log.
            cand = ext_df.merge(year_rows[["last_key", "first_initial", "excel_row", "First", "Last", "Position", "School", "school_clean"]],
                                on=["last_key", "first_initial"], how="inner", validate="many_to_many")
            # keep candidates whose school agrees (after cleaning both sides loosely)
            loose = lambda s: re.sub(r"[^a-z]", "", s.lower().replace("state", "st").replace("ole miss", "mississippi").replace("ucf", "centralflorida"))
            cand["school_agrees"] = [loose(a)[:6] == loose(b)[:6] or loose(a)[:6] == loose(c)[:6]
                                     for a, b, c in zip(cand.ext_college, cand.School, cand.school_clean)]
            confirmed = cand[cand.school_agrees]
            summary.append({"year": year, "external_missing_picks": len(ext_df), "rows_coded_N_but_drafted": len(confirmed),
                            "distinct_players": confirmed.ext_pick.nunique(), "r1_among_them": int((confirmed.ext_pick <= 32).sum())})
            print(f"-- {year}: {len(ext_df)} picks absent from data; {confirmed.ext_pick.nunique()} of them present as Drafted=N rows")
            print(confirmed.drop(columns=["last_key", "first_initial"]).to_string(index=False))
            confirmed.assign(year=year).to_csv(TABLES / f"external_drafted_but_coded_N_{year}.csv", index=False)
        print(pd.DataFrame(summary).to_string(index=False))

    # ------------------------------------------------------------------ 10 crosswalks
    section("10. CROSSWALK TABLES")
    pos_xw = (raw_df.groupby("Position").agg(n=("Year", "size"), years_seen=("Year", year_span),
                                             drafted_rate=("Drafted", lambda d: round((d == "Y").mean(), 3)),
                                             mean_weight=("Weight", lambda w: round(pd.to_numeric(w).mean(), 1)))
              .reset_index().rename(columns={"Position": "position_raw"}))
    pos_xw[["position_fine", "position_primary", "position_coarse", "rationale"]] = pd.DataFrame(
        pos_xw.position_raw.map(POSITION_CROSSWALK).tolist(), index=pos_xw.index)
    pos_xw = pos_xw.sort_values(["position_primary", "position_raw"])
    pos_xw.to_csv(TABLES / "position_crosswalk.csv", index=False)
    print(pos_xw.to_string(index=False))
    print("rows per primary group by year:\n", pd.crosstab(player_df.primary, raw_df.Year).to_string())

    team_xw = (raw_df[raw_df.Team != "NA"].groupby("Team").agg(n_picks=("Year", "size"), years_seen=("Year", year_span))
               .reset_index().rename(columns={"Team": "team_raw"}))
    team_xw["franchise_current"] = team_xw.team_raw.map(lambda t: FRANCHISE_CURRENT.get(t, (t,))[0])
    team_xw["franchise_abbr"] = team_xw.franchise_current.map(FRANCHISE_ABBR)
    team_xw["note"] = team_xw.team_raw.map(lambda t: FRANCHISE_CURRENT.get(t, ("", "", ""))[2])
    team_xw = pd.concat([team_xw, pd.DataFrame([{"team_raw": "NA", "n_picks": int((raw_df.Team == "NA").sum()), "years_seen": "2000-2026",
                                                 "franchise_current": "(undrafted)", "franchise_abbr": "", "note": "Not applicable: Drafted = N"}])])
    team_xw.to_csv(TABLES / "franchise_crosswalk.csv", index=False)
    print(team_xw.to_string(index=False))
    print("franchises after crosswalk:", team_xw.franchise_current.nunique() - 1)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
