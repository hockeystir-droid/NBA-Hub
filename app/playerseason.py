"""One player's season, game by game, for ANY player (not only the tracked teams): box rows from the NBA game log and every shot
attempt from the shot chart feed, converted to the shapes the Celtics pages already use (/stats/games rows and /shots rows).

Two stats.nba.com calls per player and season, cached for an hour in memory and in one JSON file per player; each call can fail
on its own, and whatever arrived is served."""
import json, logging, re, time
from datetime import datetime
from pathlib import Path

from . import config

DB_PATH = getattr(config, "DB_PATH", "celtics.db")
log = logging.getLogger("celtics.playerseason")
TTL = 3600
RETRY = 300
_cache: dict = {}   # "pid|season|type" -> {"at", "data", "fail"}

def _file(key):
    return Path(str(DB_PATH)).with_name("pseason_" + re.sub(r"[^0-9A-Za-z-]", "_", key) + ".json")

def _i(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0

def _date(s):
    for f in ("%b %d, %Y", "%Y-%m-%d", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(str(s).strip().title() if "," in str(s) else str(s).strip(), f).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return None

def games_and_rows(log_rows: list[dict], scores=None) -> tuple[list[dict], list[dict]]:
    """Game log -> (games, box rows). scores: {game_id: (home, away, home_score, away_score)} from the stored league scores, when known."""
    games, rows = [], []
    for r in log_rows or []:
        gid, d = str(r.get("Game_ID") or r.get("GAME_ID") or ""), _date(r.get("GAME_DATE"))
        m = str(r.get("MATCHUP") or "")
        mm = re.match(r"^([A-Z]{2,3})\s+(vs\.|@)\s+([A-Z]{2,3})$", m.strip())
        if not gid or not d or not mm:
            continue
        team, home, opp = mm.group(1), mm.group(2) == "vs.", mm.group(3)
        win = str(r.get("WL") or "").upper() == "W"
        us = them = None
        sc = (scores or {}).get(gid)
        if sc:
            h, a, hs, as_ = sc
            us, them = (hs, as_) if h == team else (as_, hs)
        games.append({"id": gid, "date": d, "team": team, "opp": opp, "home": home, "win": win, "us": us, "them": them})
        mn = r.get("MIN")
        try:
            mins = float(mn) if not isinstance(mn, str) or ":" not in mn else int(mn.split(":")[0]) + int(mn.split(":")[1]) / 60
        except (TypeError, ValueError):
            mins = 0.0
        rows.append({"game": gid, "min": round(mins, 2), "pts": _i(r.get("PTS")), "reb": _i(r.get("REB")), "ast": _i(r.get("AST")), "stl": _i(r.get("STL")),
                     "blk": _i(r.get("BLK")), "tov": _i(r.get("TOV")), "fgm": _i(r.get("FGM")), "fga": _i(r.get("FGA")), "fg3m": _i(r.get("FG3M")),
                     "fg3a": _i(r.get("FG3A")), "ftm": _i(r.get("FTM")), "fta": _i(r.get("FTA")), "pm": _i(r.get("PLUS_MINUS"))})
    order = {g["id"]: i for i, g in enumerate(sorted(games, key=lambda g: g["date"]))}
    games.sort(key=lambda g: g["date"])
    rows.sort(key=lambda r: order[r["game"]])
    return games, rows

def shots(records: list[dict]) -> list[dict]:
    out = []
    for r in records or []:
        try:
            x, y = float(r["LOC_X"]), float(r["LOC_Y"])
        except (KeyError, TypeError, ValueError):
            continue
        if x != x or y != y:
            continue
        mr, sr = _i(r.get("MINUTES_REMAINING")), _i(r.get("SECONDS_REMAINING"))
        out.append({"x": x, "y": y, "made": 1 if _i(r.get("SHOT_MADE_FLAG")) else 0, "is_three": 1 if "3PT" in str(r.get("SHOT_TYPE") or "") else 0,
                    "period": _i(r.get("PERIOD")), "clock": f"{mr}:{sr:02d}", "game_id": str(r.get("GAME_ID") or ""), "seq": _i(r.get("GAME_EVENT_ID"))})
    return out

def _scores(game_ids):
    try:
        from .db import conn
        ids = list(game_ids)
        if not ids:
            return {}
        with conn() as c:
            q = "SELECT game_id, home, away, home_score, away_score FROM games WHERE home_score IS NOT NULL AND game_id IN (%s)" % ",".join("?" * len(ids))
            return {r["game_id"]: (r["home"], r["away"], r["home_score"], r["away_score"]) for r in c.execute(q, ids)}
    except Exception as e:
        log.debug("scores unavailable: %s", e)
        return {}

def _fetch(pid: str, season: str, season_type: str) -> dict:
    from nba_api.stats.endpoints import playergamelog, shotchartdetail
    out: dict = {}
    try:
        g = playergamelog.PlayerGameLog(player_id=pid, season=season, season_type_all_star=season_type, timeout=30).player_game_log.get_data_frame().to_dict("records")
        games, rows = games_and_rows(g, _scores([str(r.get("Game_ID")) for r in g]))
        out.update(games=games, rows=rows)
    except Exception as e:
        log.warning("game log %s %s: %s", pid, season, e)
    try:
        sc = shotchartdetail.ShotChartDetail(team_id=0, player_id=pid, season_nullable=season, season_type_all_star=season_type, context_measure_simple="FGA", timeout=30)
        out["shots"] = shots(sc.shot_chart_detail.get_data_frame().to_dict("records"))
    except Exception as e:
        log.warning("shot chart %s %s: %s", pid, season, e)
    return out

def season_data(pid: str, season: str, season_type="Regular Season", now=None, fetch=None) -> dict:
    now = now if now is not None else time.time()
    key = f"{pid}|{season}|{season_type}"
    c = _cache.setdefault(key, {})
    if c.get("data") and now - c["at"] < TTL:
        return c["data"]
    if c.get("fail") and now - c["fail"] < RETRY:
        return c.get("data", {})
    try:
        data = (fetch or _fetch)(pid, season, season_type)
        if not data or ("games" not in data and "shots" not in data):
            raise RuntimeError("nothing came back")
        c.update(at=now, data=data, fail=0)
        try:
            _file(key).write_text(json.dumps({"at": now, "data": data}))
        except OSError:
            pass
        return data
    except Exception as e:
        log.warning("player season unavailable for %s: %s", key, e)
        c["fail"] = now
        if not c.get("data"):
            try:
                saved = json.loads(_file(key).read_text())
                c.update(at=saved["at"], data=saved["data"])
            except (OSError, ValueError, KeyError):
                pass
        return c.get("data", {})
