"""League-wide per-player season averages (every NBA player, not just tracked teams).

Feeds the Stats tab's league-average line. One stats.nba.com call per season and type, cached in memory for six hours
(and in a small JSON file so a restart does not need the network). If the call fails the list is empty and the front end
falls back to the Celtics average, clearly labelled. Rows match LeagueRow (per-game numbers)."""
import json, logging, time
from pathlib import Path

from . import config

DB_PATH = getattr(config, "DB_PATH", "celtics.db")   # tolerant: older config.py copies may lack it

log = logging.getLogger("celtics.leagueavg")
TTL = 6 * 3600          # fresh for six hours
RETRY = 600             # after a failure wait ten minutes before asking again
_cache: dict = {}       # (season, type) -> {"at": ts, "rows": [...], "fail": ts}
_TYPES = {"regular": "Regular Season", "playoffs": "Playoffs", "playin": "PlayIn"}


def _file(key):
    return Path(str(DB_PATH)).with_name(f"league_nba_{key[0]}_{key[1]}.json")


def _fetch(season: str, stype: str) -> list[dict]:
    """Totals for every player; converted to per-game rows. Column names are nba_api's LeagueDashPlayerStats."""
    from nba_api.stats.endpoints import leaguedashplayerstats
    df = leaguedashplayerstats.LeagueDashPlayerStats(
        season=season, season_type_all_star=_TYPES[stype], per_mode_detailed="Totals", timeout=30
    ).league_dash_player_stats.get_data_frame()
    return convert(df.to_dict("records"))


def convert(records: list[dict]) -> list[dict]:
    out = []
    for r in records:
        gp = int(r.get("GP") or 0)
        if gp <= 0:
            continue
        g = lambda k: round(float(r.get(k) or 0) / gp, 3)
        out.append({"id": int(r["PLAYER_ID"]), "name": r.get("PLAYER_NAME") or "", "team": r.get("TEAM_ABBREVIATION") or "",
                    "gp": gp, "min": g("MIN"), "pts": g("PTS"), "reb": g("REB"), "ast": g("AST"), "stl": g("STL"),
                    "blk": g("BLK"), "tov": g("TOV"), "fgm": g("FGM"), "fga": g("FGA"), "fg3m": g("FG3M"),
                    "fg3a": g("FG3A"), "ftm": g("FTM"), "fta": g("FTA"), "pm": g("PLUS_MINUS"), "net": None, "poss": None})
    return out


def rows(season: str, season_type: str = "regular", now=None, fetch=None) -> list[dict]:
    """Per-game rows for every NBA player; [] when the data cannot be had right now."""
    if season_type not in _TYPES or season == "all":
        return []
    key, now = (season, season_type), (now if now is not None else time.time())
    c = _cache.setdefault(key, {})
    if c.get("rows") and now - c["at"] < TTL:
        return c["rows"]
    if c.get("fail") and now - c["fail"] < RETRY:
        return c.get("rows", [])
    try:
        data = (fetch or _fetch)(season, season_type)
        c.update(at=now, rows=data, fail=0)
        try:
            _file(key).write_text(json.dumps({"at": now, "rows": data}))
        except OSError:
            pass
        return data
    except Exception as e:                       # network, rate limit, column change: never break the page
        log.warning("league averages unavailable: %s", e)
        c["fail"] = now
        if not c.get("rows"):
            try:
                saved = json.loads(_file(key).read_text())
                c.update(at=saved["at"], rows=saved["rows"])
            except (OSError, ValueError, KeyError):
                pass
        return c.get("rows", [])
