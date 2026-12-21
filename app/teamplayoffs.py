"""A team's playoff run for one season, series by series (opponent, round, games and scores), from the NBA game finder.

One call per team and season. Games are grouped into series by the playoff game id (004 + season + 00 + round + series + game);
for old seasons whose ids do not follow that pattern the games are grouped by opponent and numbered in order. Past seasons never
change, so they are kept for a month (memory + a JSON file); the current season is refreshed after ten minutes."""
import json, logging, re, time
from datetime import datetime
from pathlib import Path

from . import config

DB_PATH = getattr(config, "DB_PATH", "celtics.db")
log = logging.getLogger("celtics.teamplayoffs")
TTL_CURRENT, TTL_PAST, RETRY = 600, 30 * 86400, 300
ROUNDS = {1: "First Round", 2: "Conference Semifinals", 3: "Conference Finals", 4: "NBA Finals"}
_cache: dict = {}

def _file(key):
    return Path(str(DB_PATH)).with_name("tm_po_" + re.sub(r"[^0-9A-Za-z-]", "_", key) + ".json")

def _i(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0

def _date(s):
    for f in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%b %d, %Y"):
        try:
            return datetime.strptime(str(s).strip()[:19 if "T" in str(s) else None], f).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return None

def series_from_games(records: list[dict], season: str) -> list[dict]:
    """LeagueGameFinder records (playoff games of one team) -> series, in playing order."""
    games = []
    for r in records or []:
        m = re.match(r"^([A-Z]{2,3})\s+(vs\.|@)\s+([A-Z]{2,3})$", str(r.get("MATCHUP") or "").strip())
        d, gid = _date(r.get("GAME_DATE")), str(r.get("GAME_ID") or "")
        if not m or not d or not gid:
            continue
        us, pm = _i(r.get("PTS")), r.get("PLUS_MINUS")
        games.append({"id": gid, "date": d, "opp": m.group(3), "home": m.group(2) == "vs.", "win": str(r.get("WL") or "").upper() == "W",
                      "us": us, "them": us - _i(pm) if pm is not None and str(pm) not in ("", "nan") else None})
    games.sort(key=lambda g: (g["date"], g["id"]))
    by: dict = {}
    for g in games:
        ok = re.fullmatch(r"004\d{2}00\d{3}", g["id"]) is not None
        key = g["id"][:9] if ok else "opp:" + g["opp"]
        by.setdefault(key, []).append(g)
    year = int(season[:4]) + 1 if season[:4].isdigit() else 2100
    out = []
    for n, (key, gs) in enumerate(sorted(by.items(), key=lambda kv: kv[1][0]["date"]), 1):
        rnd = int(key[7]) if not key.startswith("opp:") and key[7] in "1234" else min(n, 4)
        w = sum(1 for g in gs if g["win"]); l = len(gs) - w
        need = 3 if (rnd == 1 and year < 2003) else 4
        status = "won" if w >= need else "lost" if l >= need else "live"
        out.append({"round": rnd, "name": ROUNDS[rnd], "opp": gs[0]["opp"], "w": w, "l": l, "status": status, "games": [{k: v for k, v in g.items() if k != "opp"} for g in gs]})
    return out

def _fetch(abbr: str, season: str) -> list[dict]:
    from nba_api.stats.endpoints import leaguegamefinder
    from nba_api.stats.static import teams
    t = teams.find_team_by_abbreviation(abbr)
    if not t:
        return []
    df = leaguegamefinder.LeagueGameFinder(team_id_nullable=t["id"], season_nullable=season, season_type_nullable="Playoffs", league_id_nullable="00", timeout=30).league_game_finder_results.get_data_frame()
    return series_from_games(df.to_dict("records"), season)

def playoffs(abbr: str, season: str, current: str | None = None, now=None, fetch=None) -> dict:
    now = now if now is not None else time.time()
    key = f"{abbr}|{season}"
    ttl = TTL_CURRENT if season == current else TTL_PAST
    c = _cache.setdefault(key, {})
    if c.get("series") is not None and now - c["at"] < ttl:
        return {"season": season, "series": c["series"]}
    if c.get("fail") and now - c["fail"] < RETRY:
        return {"season": season, "series": c.get("series") or []}
    try:
        series = (fetch or _fetch)(abbr, season)
        c.update(at=now, series=series, fail=0)
        if season != current:
            try:
                _file(key).write_text(json.dumps({"at": now, "series": series}))
            except OSError:
                pass
        return {"season": season, "series": series}
    except Exception as e:
        log.warning("playoff run unavailable for %s: %s", key, e)
        c["fail"] = now
        if c.get("series") is None:
            try:
                saved = json.loads(_file(key).read_text())
                c.update(at=saved["at"], series=saved["series"])
            except (OSError, ValueError, KeyError):
                pass
        return {"season": season, "series": c.get("series") or []}
