"""Step 26: real-schedule fall calendar of the pilot (Phase 5 gate, D-083; A-15; X-06 CollegeFootballData).

Planning aid for one question the round-7 judge raised (AI-086, point 3): can one cross-checker deliver the
100 pilot days in one fall, given where the treated school-years play? It is a recommendation input, not a
finding (rule 5). For each roster year Y in 2022-26 it takes the club list and the stratified school-year
assignment of step 25, the planned days per treated school-year (school_year_days, no travel share) and the
real fall Y-1 regular-season schedule from CFBD, and runs a fixed weekly route rule (A-15):
- each week is Monday to Saturday away, Sunday at home; a pure travel day counts inside the 100 days
- weeks with a game of a treated school-year with days left: among those games, the one whose driving
  range (ROUTE_RADIUS_MILES around the site) holds the most remaining planned days is the game day (one game
  day serves both teams); the day before it is a campus day
  at the home team if it is treated with days left, otherwise a travel-only day; every other day is a
  campus day at the treated school-year with the most remaining days within ROUTE_RADIUS_MILES of the game
  site (the scout stays at a school-year while it has days left and is in range), or a film day for the school-year with the most remaining days if none is in range
- weeks without such a game (August camp): six campus days around the school-year with the most remaining
  days, by the same radius rule around it
- one round-trip flight per week away; the route stops when the 100 days are used or no planned day is left
Outputs in outputs/tables:
- pilot_fall_calendar.csv: per roster year and pooled, the mean and 5th/50th/95th percentile across
  ROUTE_DRAWS assignments of each route metric (days by type, delivery shares, flights, miles, K4 checks)
  plus the match quality of the list to CFBD schedules
- pilot_fall_calendar_example.csv: one seeded draw for the 2026 roster in fall 2025, one row per day away
  (date, day type, school, listed prospects, miles from the previous stop); derived rows only
Raw API responses stay in data/external/raw_downloads/cfbd/ (git-ignored; CFBD terms section 5 forbid
redistributing them). data/external/cfbd_manifest.json records URLs (no key), access date and checksums.
Replay: without the cache (and without a key) the step checks data/external/fall_calendar_snapshot_meta.json
(fingerprints of code, constants, crosswalk, club list and the two output tables) and exits 0. Setting
CFBD_OFFLINE=1 makes the step behave as if no key were present (used to test the replay).
"""

import hashlib
import importlib
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.analysis import fog  # noqa: E402
from src.utils import config as cfg  # noqa: E402
from src.utils.paths import (  # noqa: E402
    CFBD_CROSSWALK,
    CFBD_MANIFEST,
    CFBD_RAW_DIR,
    ENV_FILE,
    FALL_CALENDAR_META,
    TABLES_DIR,
)

pilot = importlib.import_module("src.analysis.25_pilot_power")

CALENDAR_TABLE = TABLES_DIR / "pilot_fall_calendar.csv"
EXAMPLE_TABLE = TABLES_DIR / "pilot_fall_calendar_example.csv"
EXAMPLE_ROSTER_YEAR = 2026
EARTH_RADIUS_MILES = 3958.8
DAY_TYPES = ("campus", "game", "film", "travel_only")


# Fetch and cache -------------------------------------------------------------------------------------------

def roster_years():
    lo, hi = (int(y) for y in cfg.PRIORITY_ERA.split("-"))
    return list(range(lo, hi + 1))


def cache_files():
    files = {"teams": ("/teams", {}), "venues": ("/venues", {})}
    for year in roster_years():
        season = year - 1
        files[f"games_{season}"] = ("/games", {"year": season, "seasonType": cfg.CFBD_SEASON_TYPE})
    return files


def fetch_cache():
    """Download the CFBD responses that are missing from the cache. The key is read from .env inside this
    function and only sent in the Authorization header; it is never printed or written."""
    import requests
    from dotenv import dotenv_values

    if os.environ.get("CFBD_OFFLINE") == "1":  # test switch: behave as a reviewer without a key
        return False
    key = dotenv_values(ENV_FILE).get("CFBD_API_KEY") if ENV_FILE.exists() else None
    if not key:
        return False
    CFBD_RAW_DIR.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers["Authorization"] = f"Bearer {key}"
    for name, (endpoint, params) in cache_files().items():
        path = CFBD_RAW_DIR / f"{name}.json"
        if path.exists():
            continue
        response = session.get(cfg.CFBD_BASE_URL + endpoint, params=params, timeout=120)
        if response.status_code != 200:
            raise SystemExit(f"CFBD {endpoint} {params}: HTTP {response.status_code}")
        path.write_bytes(response.content)
        print(f"fetched {name}: {len(response.json())} records")
    write_manifest()
    return True


def write_manifest():
    entries = []
    for name, (endpoint, params) in cache_files().items():
        path = CFBD_RAW_DIR / f"{name}.json"
        query = "&".join(f"{k}={v}" for k, v in params.items())
        entries.append({"file": f"raw_downloads/cfbd/{path.name}",
                        "url": cfg.CFBD_BASE_URL + endpoint + (f"?{query}" if query else ""),
                        "accessed": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).date().isoformat(),
                        "records": len(json.loads(path.read_bytes())),
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    manifest = {"source": "CollegeFootballData.com API (X-06)", "attribution": "Data provided by CollegeFootballData.com",
                "terms": "https://collegefootballdata.com/terms (section 5: no redistribution of API data as a "
                         "standalone dataset; raw files are git-ignored)", "files": entries}
    CFBD_MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def cache_complete():
    return all((CFBD_RAW_DIR / f"{name}.json").exists() for name in cache_files())


def check_cache():
    """The cache must be the one recorded in the manifest (no silent refresh)."""
    manifest = json.loads(CFBD_MANIFEST.read_text(encoding="utf-8"))
    recorded = {Path(e["file"]).name: e["sha256"] for e in manifest["files"]}
    for name in cache_files():
        path = CFBD_RAW_DIR / f"{name}.json"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == recorded[path.name], \
            f"{path.name} differs from the manifest; delete the cache and re-fetch to refresh"


# Schedules and locations -----------------------------------------------------------------------------------

def thanksgiving_sunday(season):
    first = date(season, 11, 1)
    thursday = first + timedelta(days=(3 - first.weekday()) % 7 + 21)
    return thursday + timedelta(days=3)


def fall_days(season):
    """Monday-to-Saturday dates from Aug 1 to the Sunday after Thanksgiving, grouped by Monday-start week."""
    start, end = date(season, *cfg.FALL_WINDOW_START), thanksgiving_sunday(season)
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    days = [d for d in days if d.weekday() < cfg.ROUTE_DAYS_PER_WEEK]
    weeks = {}
    for d in days:
        weeks.setdefault(d - timedelta(days=d.weekday()), []).append(d)
    return weeks


def team_ids(teams, crosswalk_df, games, season):
    """cfbd_school -> the team id that plays in that season's games (CFBD repeats some school names); if two
    ids play, the one with a classification wins."""
    playing = {g["homeId"] for g in games} | {g["awayId"] for g in games}
    ids = {}
    for school in crosswalk_df["cfbd_school"].dropna():
        hits = [t for t in teams if t["school"] == school and t["id"] in playing]
        if len(hits) > 1:
            hits = [t for t in hits if t.get("classification")]
        assert len(hits) <= 1, f"{school}: ambiguous CFBD team in {season}"
        if hits:
            ids[school] = hits[0]
    return ids


def longitude_zone(lon):
    """Coarse US time zone from longitude, used only when CFBD gives no time zone for the venue or the home
    team (many Division II and III venues). It only matters for games that end after local midnight UTC."""
    if lon is None:
        return None
    for bound, zone in cfg.FALL_LONGITUDE_ZONES:
        if float(lon) >= bound:
            return zone
    return cfg.FALL_LONGITUDE_ZONES[-1][1]


def season_games(games, venues, teams_by_id, season):
    """Regular-season games in the fall window with local date and game-site coordinates (venue, else the
    home team's location). Local date uses the venue's time zone (home team's if the venue has none, else a
    longitude band)."""
    window = fall_days(season)
    first, last = min(window), max(max(v) for v in window.values())
    rows = []
    for g in games:
        venue = venues.get(g.get("venueId")) or {}
        home = (teams_by_id.get(g["homeId"]) or {}).get("location") or {}
        lat, lon = venue.get("latitude"), venue.get("longitude")
        if lat is None or lon is None:
            lat, lon = home.get("latitude"), home.get("longitude")
        tz_source = "venue" if venue.get("timezone") else ("home_team" if home.get("timezone") else "longitude")
        tz = venue.get("timezone") or home.get("timezone") or longitude_zone(lon)
        if g.get("startDate") is None or lat is None or tz is None:
            continue
        if (venue.get("countryCode") or "US") != "US":  # e.g., a week-0 game abroad: no campus in range
            continue
        start = datetime.fromisoformat(g["startDate"].replace("Z", "+00:00"))
        local = start.astimezone(ZoneInfo(tz)).date()
        if first <= local <= last and local.weekday() < cfg.ROUTE_DAYS_PER_WEEK:
            rows.append({"date": local, "home_id": g["homeId"], "away_id": g["awayId"], "lat": float(lat),
                         "lon": float(lon), "neutral": bool(g.get("neutralSite")), "tz_source": tz_source})
    return pd.DataFrame(rows)


def miles(lat1, lon1, lat2, lon2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dlat, dlon = p2 - p1, np.radians(np.asarray(lon2) - np.asarray(lon1))
    a = np.sin(dlat / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * np.arcsin(np.sqrt(a))


def year_setup(y_df, crosswalk_df, raw, season):
    """Per roster year: school-years in cluster order with their location and team id, and the in-window
    games that involve at least one listed school-year."""
    teams, venues = raw["teams"], {v["id"]: v for v in raw["venues"]}
    games = raw[f"games_{season}"]
    teams_by_id = {t["id"]: t for t in teams}
    ids = team_ids(teams, crosswalk_df, games, season)
    sy_df = (y_df.groupby("school_clean", sort=False).size().rename("listed").reset_index()
             .merge(crosswalk_df[["school_clean", "cfbd_school", "method"]], on="school_clean", how="left",
                    validate="one_to_one", indicator=True))
    assert sy_df["_merge"].eq("both").all(), "listed school missing from cfbd_school_crosswalk.csv"
    team = [ids.get(s) if isinstance(s, str) else None for s in sy_df["cfbd_school"]]
    location = [(t.get("location") or {}) if t else {} for t in team]
    sy_df = sy_df.assign(team_id=[t["id"] if t else -1 for t in team],
                         lat=[loc.get("latitude") for loc in location],
                         lon=[loc.get("longitude") for loc in location])
    games_df = season_games(games, venues, teams_by_id, season)
    index_of = {tid: i for i, tid in enumerate(sy_df["team_id"]) if tid != -1}
    games_df = games_df.assign(home=games_df["home_id"].map(index_of).fillna(-1).astype(int),
                               away=games_df["away_id"].map(index_of).fillna(-1).astype(int))
    games_df = games_df.query("home >= 0 or away >= 0").reset_index(drop=True)
    has_games = set(games_df["home"]) | set(games_df["away"])
    sy_df = sy_df.assign(matched=[i in has_games and pd.notna(lat) for i, lat in enumerate(sy_df["lat"])])
    return sy_df.drop(columns="_merge"), games_df


# Route heuristic -------------------------------------------------------------------------------------------

def route(sy_df, games_df, planned, season, log=False):
    """One fall for one assignment. planned: planned days per school-year (0 for control). Returns the
    metrics and, if log, one row per day away."""
    remaining = planned.astype(float).copy()
    matched = sy_df["matched"].to_numpy()
    lat, lon = sy_df["lat"].to_numpy(dtype=float), sy_df["lon"].to_numpy(dtype=float)
    counts = {k: 0 for k in DAY_TYPES}
    onsite, film = np.zeros(len(remaining)), np.zeros(len(remaining))
    part_days = 0
    campus_hit, game_hit = np.zeros(len(remaining), bool), np.zeros(len(remaining), bool)
    flights, driven, used, rows, control_games = 0, 0.0, 0, [], 0
    treated = planned > 0
    games_by_date = {d: g for d, g in games_df.groupby("date")} if len(games_df) else {}

    def nearest_open(site_lat, site_lon, current):
        """Stay at the current school-year while it has days left and is in range (no back and forth),
        otherwise the in-range school-year with the most remaining days."""
        open_ = matched & (remaining > 1e-9)
        if not open_.any():
            return -1
        dist = np.where(open_, miles(site_lat, site_lon, np.nan_to_num(lat), np.nan_to_num(lon)), np.inf)
        if current >= 0 and dist[current] <= cfg.ROUTE_RADIUS_MILES:
            return current
        cand = np.flatnonzero(dist <= cfg.ROUTE_RADIUS_MILES)
        return int(cand[np.argmax(remaining[cand])]) if len(cand) else -1

    for monday, days in fall_days(season).items():
        if used >= cfg.ALLOC_N_BASE or remaining.max() <= 1e-9:
            break
        week_games = pd.concat([games_by_date[d] for d in days if d in games_by_date]) if any(
            d in games_by_date for d in days) else pd.DataFrame()
        game = None
        if len(week_games):
            # the game must involve a treated school-year with days left; among those, the game whose
            # driving range holds the most remaining planned days (A-15)
            home_i, away_i = week_games["home"].to_numpy(), week_games["away"].to_numpy()
            own = (np.where(home_i >= 0, remaining[np.clip(home_i, 0, None)], 0)
                   + np.where(away_i >= 0, remaining[np.clip(away_i, 0, None)], 0))
            open_ = matched & (remaining > 1e-9)
            dist = miles(week_games["lat"].to_numpy()[:, None], week_games["lon"].to_numpy()[:, None],
                         np.nan_to_num(lat)[None, :], np.nan_to_num(lon)[None, :])
            area = ((dist <= cfg.ROUTE_RADIUS_MILES) & open_[None, :]) @ remaining
            score = np.where(own > 1e-9, area, -1.0)
            if score.max() > 1e-9:
                game = week_games.iloc[int(np.argmax(score))]
        if game is not None:
            site = (game["lat"], game["lon"])
        else:
            anchor = int(np.argmax(np.where(matched, remaining, -1)))
            if remaining[anchor] <= 1e-9 or not matched[anchor]:
                anchor = -1
            site = (lat[anchor], lon[anchor]) if anchor >= 0 else None
        flights += 1
        position, current = None, -1
        for d in days:
            if used >= cfg.ALLOC_N_BASE or remaining.max() <= 1e-9:
                break
            kind, at = "film", -1
            if game is not None and d == game["date"]:
                listed = [int(i) for i in (game["home"], game["away"]) if i >= 0]
                teams = [i for i in listed if treated[i]]
                control_games += len(teams) < len(listed)  # a listed control team on the field (spillover)
                kind = "game"
                for i in teams:
                    onsite[i] += min(1.0, remaining[i])
                    remaining[i] = max(0.0, remaining[i] - 1)
                    game_hit[i] = True
                stop = (game["lat"], game["lon"])
                at = teams
            elif game is not None and d == game["date"] - timedelta(days=1):
                home = int(game["home"])
                if home >= 0 and remaining[home] > 1e-9 and not game["neutral"]:
                    kind, at = "campus", home
                else:
                    kind, stop = "travel_only", (game["lat"], game["lon"])
            elif site is not None:
                at = nearest_open(site[0], site[1], current)
                kind = "campus" if at >= 0 else "film"
            if kind == "campus":
                part_days += remaining[at] < 1
                onsite[at] += min(1.0, remaining[at])
                remaining[at] = max(0.0, remaining[at] - 1)
                campus_hit[at] = True
                stop, current = (lat[at], lon[at]), at
            elif kind == "film":
                at = int(np.argmax(remaining))
                part_days += remaining[at] < 1
                film[at] += min(1.0, remaining[at])
                remaining[at] = max(0.0, remaining[at] - 1)
                stop = None
            step = 0.0
            if stop is not None:
                if position is not None:
                    step = float(miles(position[0], position[1], stop[0], stop[1]))
                position = stop
            driven += step
            counts[kind] += 1
            used += 1
            if log:
                where = at if isinstance(at, list) else ([at] if at >= 0 else [])
                rows.append({"date": d.isoformat(), "weekday": d.strftime("%a"), "day_type": kind,
                             "school_clean": " / ".join(sy_df["school_clean"].iloc[where]) if where else "",
                             "listed_prospects": int(sy_df["listed"].iloc[where].sum()) if where else 0,
                             "miles_from_previous_stop": round(step, 1)})
    metrics = {"days_used": used, **{f"days_{k}": v for k, v in counts.items()},
               "film_share": counts["film"] / used, "travel_only_share": counts["travel_only"] / used,
               "share_planned_days_delivered_on_site": onsite.sum() / planned.sum(),
               "share_planned_days_delivered_on_film": film.sum() / planned.sum(),
               "days_part_visit": part_days,
               "share_treated_school_years_with_campus_day": campus_hit[treated].mean(),
               "share_treated_school_years_with_game": game_hit[treated].mean(),
               "share_treated_school_years_seen_on_site": (campus_hit | game_hit)[treated].mean(),
               "share_unseen_with_under_1_planned_day": float((planned[treated & ~(campus_hit | game_hit)] < 1).mean())
               if (treated & ~(campus_hit | game_hit)).any() else 0.0,
               "planned_days_left_at_end": float(remaining.sum()),
               "round_trip_flights": flights, "miles_driven": driven,
               "game_days_with_listed_control_team": control_games,
               "film_within_cap": counts["film"] / used <= cfg.PILOT_FILM_SHARE_CAP,
               "travel_only_within_cap": counts["travel_only"] / used <= cfg.PILOT_TRAVEL_ONLY_CAP,
               "treated_school_years": int(treated.sum()),
               "treated_school_years_matched": float(matched[treated].mean())}
    return metrics, rows


# Fingerprints and main -------------------------------------------------------------------------------------

def fingerprint(list_df):
    constants = {k: getattr(cfg, k) for k in ("ROUTE_DRAWS", "ROUTE_RADIUS_MILES", "ROUTE_DAYS_PER_WEEK",
                                              "FALL_WINDOW_START", "ALLOC_N_BASE", "PILOT_FILM_SHARE_CAP",
                                              "PILOT_TRAVEL_ONLY_CAP", "FALL_LONGITUDE_ZONES",
                                              "SEED_MODEL", "PRIORITY_ERA", "CFBD_SEASON_TYPE")}
    sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
    return {"code_sha256": sha(Path(__file__).read_bytes()),
            "step25_code_sha256": sha(Path(pilot.__file__).read_bytes()),
            "crosswalk_sha256": sha(CFBD_CROSSWALK.read_bytes()),
            "list_sha256": sha(list_df.to_csv(index=False).encode()),
            "constants": json.loads(json.dumps(constants))}


def replay(list_df):
    assert FALL_CALENDAR_META.exists(), "no cache, no key and no fall_calendar_snapshot_meta.json"
    meta = json.loads(FALL_CALENDAR_META.read_text(encoding="utf-8"))
    outputs = meta.pop("outputs_sha256")
    assert meta == fingerprint(list_df), "fall calendar snapshot is stale: code, constants, crosswalk or list changed"
    for name, sha in outputs.items():
        assert hashlib.sha256((TABLES_DIR / name).read_bytes()).hexdigest() == sha, f"{name} was edited"
    print(f"REPLAY: no CFBD cache; {', '.join(outputs)} match the snapshot fingerprint (X-06).")


def match_metrics(sy_df, games_df):
    """Match quality of the list to CFBD schedules (deterministic, the same in every draw)."""
    return {"listed_school_years": len(sy_df), "listed_school_years_matched_share": sy_df["matched"].mean(),
            "listed_prospects_matched_share": (sy_df["listed"] * sy_df["matched"]).sum() / sy_df["listed"].sum(),
            "games_in_window_with_listed_team": len(games_df),
            "games_time_zone_from_longitude_share": games_df["tz_source"].eq("longitude").mean()}


def summarize(year_label, season, metric_rows, fixed):
    df = pd.DataFrame(metric_rows).astype(float)
    rows = [{"roster_year": year_label, "fall_season": season, "metric": m, "mean": df[m].mean(),
             "p05": df[m].quantile(0.05), "p50": df[m].quantile(0.50), "p95": df[m].quantile(0.95),
             "draws": len(df)} for m in df.columns]
    for m, v in fixed.items():
        rows.append({"roster_year": year_label, "fall_season": season, "metric": m, "mean": v, "p05": v,
                         "p50": v, "p95": v, "draws": len(df)})
    return rows


def main():
    sample_df = fog.load_analysis_sample(cfg.ANALYSIS_SAMPLE_ROWS)
    tiers_df = pd.read_csv(TABLES_DIR / "priority_tiers.csv")
    # the same club list as step 25 (same seed), so the route works on the simulated pilot's rosters
    list_df, size = pilot.club_lists(sample_df, tiers_df, np.random.default_rng([cfg.SEED_MODEL, 25, 4]))
    if not cache_complete() and not fetch_cache():
        replay(list_df)
        return
    if not CFBD_MANIFEST.exists():
        write_manifest()
    check_cache()
    raw = {name: json.loads((CFBD_RAW_DIR / f"{name}.json").read_bytes()) for name in cache_files()}
    crosswalk_df = (pd.read_csv(CFBD_CROSSWALK, dtype=str, keep_default_na=False)
                    .assign(cfbd_school=lambda d: d["cfbd_school"].where(d["cfbd_school"] != "", None)))
    assert crosswalk_df["school_clean"].is_unique, "crosswalk keys repeat"
    tiers = tiers_df.query("outcome_field == @pilot.FIELD").set_index("position_primary").loc[size.index]
    rng = np.random.default_rng([cfg.SEED_MODEL, 26, 1])
    out_rows, pooled, example, sy_all, games_all = [], [], None, [], []
    for year, y_df in list_df.groupby("year"):
        season = int(year) - 1
        y_df = y_df.sort_values(["school_clean", "position_primary"]).reset_index(drop=True)
        sy_df, games_df = year_setup(y_df, crosswalk_df, raw, season)
        cluster = y_df.groupby("school_clean", sort=False).ngroup().to_numpy()
        strata = np.array([pilot.stratum_of(v) for v in np.bincount(cluster)])
        treat = pilot.assign_clusters(strata, cfg.ROUTE_DRAWS, rng)
        planned, _ = pilot.school_year_days(y_df, treat, tiers, 0.0)
        assert np.allclose(planned.sum(axis=1), cfg.ALLOC_N_BASE), "planned days differ from N"
        metric_rows = []
        for k in range(cfg.ROUTE_DRAWS):
            metrics, _ = route(sy_df, games_df, planned[k], season)
            assert metrics["days_used"] <= cfg.ALLOC_N_BASE, "route uses more than N days"
            metric_rows.append(metrics)
        unmatched = sy_df.loc[~sy_df["matched"], "school_clean"].tolist()
        print(f"{year} (fall {season}): {len(sy_df)} listed school-years, {len(games_df)} games, "
              f"matched {sy_df['matched'].mean():.3f}; unmatched (film-only): {unmatched}")
        assert sy_df["matched"].mean() >= cfg.CFBD_MATCH_TARGET, f"{year}: match share below target"
        out_rows += summarize(str(year), season, metric_rows, match_metrics(sy_df, games_df))
        pooled += metric_rows
        sy_all.append(sy_df)
        games_all.append(games_df)
        if int(year) == EXAMPLE_ROSTER_YEAR:
            draw = np.random.default_rng([cfg.SEED_MODEL, 26, 2])
            one = pilot.assign_clusters(strata, 1, draw)
            one_planned, _ = pilot.school_year_days(y_df, one, tiers, 0.0)
            _, log_rows = route(sy_df, games_df, one_planned[0], season, log=True)
            example = pd.DataFrame(log_rows).assign(roster_year=int(year), fall_season=season)
    out_rows += summarize(f"pooled {cfg.PRIORITY_ERA}", "", pooled,
                          match_metrics(pd.concat(sy_all), pd.concat(games_all)))
    calendar_df = pd.DataFrame(out_rows)
    calendar_df.round(6).to_csv(CALENDAR_TABLE, index=False)
    example = example[["roster_year", "fall_season", "date", "weekday", "day_type", "school_clean",
                       "listed_prospects", "miles_from_previous_stop"]]
    example.to_csv(EXAMPLE_TABLE, index=False)
    meta = {**fingerprint(list_df), "outputs_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                                       for p in (CALENDAR_TABLE, EXAMPLE_TABLE)}}
    FALL_CALENDAR_META.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    show = calendar_df[calendar_df["roster_year"].str.startswith("pooled")]
    print(show.round(3).to_string(index=False))
    print(example["day_type"].value_counts().to_string())
    print(f"Wrote {CALENDAR_TABLE.name} ({len(calendar_df)} rows), {EXAMPLE_TABLE.name} ({len(example)} rows)")


if __name__ == "__main__":
    main()
