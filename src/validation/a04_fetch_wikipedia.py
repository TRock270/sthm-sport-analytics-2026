"""A-04 hand spot-check (D-051, D-053): compare the sampled draft rows with pinned Wikipedia '<year> NFL draft' pages.

Not part of run_all.py (needs the network; validation only, nothing is joined into the dataset). For each year in the
sample, the MediaWiki API gives the last revision before cfg.A04_WIKIPEDIA_AS_OF; its rendered HTML is stored in
data/external/raw_downloads/wikipedia/ (gitignored, reused when present) and its selections table is read with
pandas.read_html. Error rule (D-053, Tom): a drafted row is wrong if Wikipedia lists another person at (year, pick);
an undrafted row is wrong if the player is listed in that year's draft; a school difference alone is a flag.

Outputs:
- data/reference/validation/a04_spot_check.csv (shipped): keys, stratum, revision id, agreement flags, verdict columns. The
  hand-filled columns claude_verdict, tom_check and note are kept when the script runs again.
- docs/data/a04_wikipedia_values_INTERNAL.csv (not shipped, CC BY-SA values): what the page lists for each row.

Usage: python -I src/validation/a04_fetch_wikipedia.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import importlib.util  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import time  # noqa: E402
from io import StringIO  # noqa: E402

import pandas as pd  # noqa: E402
import requests  # noqa: E402

from src.analysis.a04_sample import KEY, draw_sample  # noqa: E402
from src.build.cleaning import school_key  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import DOCS_DIR, EXTERNAL_RAW_DIR, INTERIM_DIR, PROCESSED_DIR, REFERENCE_DIR  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "step04", Path(__file__).resolve().parents[1] / "build" / "04_reconcile_draft.py"
)
step04 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(step04)

API = "https://en.wikipedia.org/w/api.php"
HEADERS = {"User-Agent": "STHM-analytics-validation/1.0 (research script; draft spot-check)"}
CACHE_DIR = EXTERNAL_RAW_DIR / "wikipedia"
SHEET = REFERENCE_DIR / "validation" / "a04_spot_check.csv"  # not hashed by the step 04 fingerprint
VALUES = DOCS_DIR / "data" / "a04_wikipedia_values_INTERNAL.csv"
HAND_COLUMNS = ["claude_verdict", "tom_check", "note"]
FOOTNOTE = re.compile(r"\[[^\]]*\]|[†‡*§¤#^+~]")


def get_json(params, attempts=6):
    """GET with retries: the API throttles bursts (HTTP 429); wait as long as Retry-After asks, else back off."""
    for attempt in range(1, attempts + 1):
        response = requests.get(API, params=params, headers=HEADERS, timeout=60)
        if response.ok and response.headers.get("content-type", "").startswith("application/json"):
            return response.json()
        wait = int(response.headers.get("retry-after", 0) or 0) or 30 * attempt
        print(f"    API answered {response.status_code}; attempt {attempt} of {attempts}, waiting {wait} s")
        time.sleep(wait)
    response.raise_for_status()
    raise RuntimeError("API did not return JSON")


def pinned_revision(title):
    params = {"action": "query", "prop": "revisions", "titles": title, "rvlimit": 1, "rvdir": "older",
              "rvstart": cfg.A04_WIKIPEDIA_AS_OF, "rvprop": "ids|timestamp", "format": "json", "formatversion": 2}
    page = get_json(params)["query"]["pages"][0]
    revision = page["revisions"][0]
    return revision["revid"], revision["timestamp"]


def page_html(year):
    """Rendered HTML of the pinned revision of '<year> NFL draft' (cached by year)."""
    title = f"{year} NFL draft"
    cached = sorted(CACHE_DIR.glob(f"{year}_*.json"))
    if cached:
        record = json.loads(cached[-1].read_text(encoding="utf-8"))
    else:
        revid, timestamp = pinned_revision(title)
        params = {"action": "parse", "oldid": revid, "prop": "text", "format": "json", "formatversion": 2}
        html = get_json(params)["parse"]["text"]
        record = {"title": title, "revid": revid, "timestamp": timestamp, "html": html}
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        (CACHE_DIR / f"{year}_{revid}.json").write_text(json.dumps(record), encoding="utf-8")
        time.sleep(10)  # polite to the API
    return record


def column(table_df, *names):
    matches = [c for c in table_df.columns if any(n.lower() in str(c).lower() for n in names)]
    assert matches, f"no column like {names} in {list(table_df.columns)}"
    return table_df[matches[0]]


def selections(html):
    """The largest table with pick, player and college columns: one row per pick (integer pick only)."""
    tables = [t for t in pd.read_html(StringIO(html))
              if {"pick", "player", "college"} <= {w for c in t.columns for w in re.findall(r"[a-z]+", str(c).lower())}]
    assert tables, "no selections table found"
    table_df = max(tables, key=len)
    picks_df = pd.DataFrame({
        "wiki_round": column(table_df, "Rnd", "Round").astype(str),
        "wiki_pick": pd.to_numeric(column(table_df, "Pick").astype(str).str.extract(r"(\d+)")[0], errors="coerce"),
        "wiki_team": column(table_df, "Team").astype(str),
        "wiki_player": column(table_df, "Player").astype(str).str.replace(FOOTNOTE, "", regex=True).str.strip(),
        "wiki_position": column(table_df, "Pos").astype(str),
        "wiki_college": column(table_df, "College").astype(str).str.replace(FOOTNOTE, "", regex=True).str.strip(),
    }).dropna(subset=["wiki_pick"]).astype({"wiki_pick": int})
    picks_df = picks_df[picks_df["wiki_player"].str.len() > 0].drop_duplicates("wiki_pick")
    assert picks_df["wiki_pick"].is_monotonic_increasing, "picks out of order: table misread"
    return picks_df


def college_map():
    school_df = pd.read_csv(REFERENCE_DIR / "school_crosswalk.csv", dtype=str, keep_default_na=False)
    alias_df = pd.read_csv(REFERENCE_DIR / "external_college_aliases.csv", dtype=str, keep_default_na=False)
    mapping = dict(zip(school_df["school_raw"], school_df["school_clean"]))
    mapping.update(dict(zip(alias_df["college_external"], alias_df["school_clean"])))
    return mapping


def check_row(row, picks_df, school_clean, mapping):
    """Agreement flags for one sampled row against its year's selections."""
    our_school = school_key(school_clean)
    if row["drafted"] == "Y":
        at_pick = picks_df[picks_df["wiki_pick"] == int(row["pick"])]
        if at_pick.empty:
            return {"pick_found": False, "name_agrees": False, "college_agrees": False, "listed_in_year": pd.NA,
                    "auto_verdict": "check"}, {}
        wiki = at_pick.iloc[0]
        name_ok = step04.names_match(row["first_raw"], row["last_raw"], wiki["wiki_player"])
        college_ok = school_key(mapping.get(wiki["wiki_college"], wiki["wiki_college"])) == our_school
        return {"pick_found": True, "name_agrees": name_ok, "college_agrees": college_ok, "listed_in_year": pd.NA,
                "auto_verdict": "correct" if name_ok else "check"}, wiki.to_dict()
    listed = picks_df[picks_df["wiki_player"].map(lambda p: step04.names_match(row["first_raw"], row["last_raw"], p))]
    wiki = listed.iloc[0].to_dict() if len(listed) else {}
    return {"pick_found": pd.NA, "name_agrees": pd.NA, "college_agrees": pd.NA, "listed_in_year": len(listed) > 0,
            "auto_verdict": "check" if len(listed) else "correct"}, wiki


def main():
    dataset_df = pd.read_csv(PROCESSED_DIR / "nfl_combine_analysis_ready.csv", dtype=str, keep_default_na=False)
    dataset_df = dataset_df.assign(source_row=dataset_df["source_row"].astype(int))
    oof_df = pd.read_parquet(INTERIM_DIR / "10_oof_scores.parquet")
    sample_df = draw_sample(dataset_df, oof_df)
    schools = dataset_df.assign(year=dataset_df["year"].astype(int)).set_index(KEY)["school_clean"]
    mapping = college_map()
    print(f"Sample: {len(sample_df)} rows, {sample_df['year'].nunique()} years; "
          f"strata {sample_df['stratum'].value_counts().to_dict()}")

    sheet_rows, value_rows = [], []
    for year, year_df in sample_df.groupby("year"):
        record = page_html(year)
        picks_df = selections(record["html"])
        print(f"  {year}: revision {record['revid']} ({record['timestamp']}), {len(picks_df)} picks read")
        for _, row in year_df.iterrows():
            flags, wiki = check_row(row, picks_df, schools.loc[tuple(row[KEY])], mapping)
            ids = {k: row[k] for k in KEY} | {"stratum": row["stratum"], "tom_checks": row["tom_checks"]}
            page = {"page_title": record["title"], "revision_id": record["revid"],
                    "revision_url": f"https://en.wikipedia.org/w/index.php?oldid={record['revid']}"}
            sheet_rows.append(ids | page | {"our_drafted": row["drafted"], "our_pick": row["pick"]} | flags)
            value_rows.append(ids | page | {f"wiki_{k}" if not k.startswith("wiki_") else k: v
                                            for k, v in wiki.items()})
    sheet_df = pd.DataFrame(sheet_rows).sort_values(["stratum"] + KEY).reset_index(drop=True)
    if SHEET.exists():  # keep the hand-filled columns of an earlier run
        old_df = pd.read_csv(SHEET, dtype=str, keep_default_na=False).astype({"year": int})
        sheet_df = sheet_df.merge(old_df[KEY + HAND_COLUMNS], on=KEY, how="left", validate="one_to_one")
        sheet_df[HAND_COLUMNS] = sheet_df[HAND_COLUMNS].fillna("")
    else:
        sheet_df = sheet_df.assign(**{c: "" for c in HAND_COLUMNS})
    sheet_df.to_csv(SHEET, index=False)
    pd.DataFrame(value_rows).to_csv(VALUES, index=False)
    print(sheet_df["auto_verdict"].value_counts().to_dict())
    print(f"Wrote {SHEET.name} and {VALUES.name}")


if __name__ == "__main__":
    main()
