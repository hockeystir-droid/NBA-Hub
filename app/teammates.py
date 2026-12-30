"""Who played with whom, for the teammate-path game.

Two players are teammates when they appeared in a game for the same team in the same season. The graph is built once from NBA
game logs (nba_api LeagueGameLog, player mode, one call per season) and saved next to the database as teammates_graph.json, so
the game never needs the network. Building takes a few minutes and runs in the background (Admin page -> Build teammate data).

File format (compact on purpose):
  {"v":1,"built":unix,"from":1996,"seasons":["1996-97",...],"players":{"pid":["Name",minutes]},"stints":[[pid,"BOS","2023-24"],...]}"""
import json, logging, threading, time
from pathlib import Path

from . import config

DB_PATH = getattr(config, "DB_PATH", "celtics.db")
FIRST_YEAR = int(getattr(config, "TEAMMATES_FROM", 1996))
log = logging.getLogger("celtics.teammates")
_lock = threading.Lock()
STATE = {"running": False, "done": 0, "total": 0, "msg": "", "failed": []}

def _file() -> Path:
    return Path(str(DB_PATH)).with_name("teammates_graph.json")

def season_label(y: int) -> str:
    return f"{y}-{str(y + 1)[-2:]}"

def season_list(now=None) -> list[str]:
    t = time.gmtime(now if now is not None else time.time())
    last = t.tm_year if t.tm_mon >= 10 else t.tm_year - 1   # a season starts in October
    return [season_label(y) for y in range(FIRST_YEAR, last + 1)]

def _fetch_season(season: str) -> list[dict]:
    from nba_api.stats.endpoints import leaguegamelog
    df = leaguegamelog.LeagueGameLog(season=season, player_or_team_abbreviation="P", season_type_all_star="Regular Season", timeout=90).league_game_log.get_data_frame()
    return df.to_dict("records")

def fold(season: str, records: list[dict], players: dict, stints: set) -> None:
    """Add one season's game-log rows to the player table and the (player, team, season) set."""
    for r in records:
        try:
            pid = str(int(r["PLAYER_ID"]))
            team = str(r["TEAM_ABBREVIATION"])
            mins = float(r.get("MIN") or 0)
        except (KeyError, TypeError, ValueError):
            continue
        if mins <= 0 or not team:
            continue
        p = players.setdefault(pid, [str(r.get("PLAYER_NAME") or pid), 0])
        p[1] += round(mins)
        stints.add((pid, team, season))

def build(seasons=None, fetch=None, pause=1.2, now=None) -> dict:
    """Blocking build. `fetch(season)` returns game-log rows (tests pass a fake). Seasons that fail are skipped and listed."""
    fetch = fetch or _fetch_season
    seasons = seasons or season_list(now)
    players, stints, failed = {}, set(), []
    STATE.update(running=True, done=0, total=len(seasons), msg="Starting", failed=[])
    for i, s in enumerate(seasons):
        STATE.update(done=i, msg=f"Reading {s}")
        ok = False
        for attempt in range(3):
            try:
                fold(s, fetch(s), players, stints)
                ok = True
                break
            except Exception as e:   # noqa: BLE001 - the NBA site throttles; wait and retry
                log.warning("teammates %s attempt %d failed: %s", s, attempt + 1, e)
                time.sleep(pause * (attempt + 2) if pause else 0)
        if not ok:
            failed.append(s)
        if pause:
            time.sleep(pause)
    done = [s for s in seasons if s not in failed]
    out = {"v": 1, "built": int(time.time()), "from": FIRST_YEAR, "seasons": done, "players": players,
           "stints": sorted([list(x) for x in stints], key=lambda x: (x[2], x[1], x[0]))}
    if done:
        tmp = _file().with_suffix(".tmp")
        tmp.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
        tmp.replace(_file())
    STATE.update(running=False, done=len(seasons), msg=("Done" if done else "Nothing could be read from the NBA site"), failed=failed)
    return {"seasons": len(done), "players": len(players), "stints": len(stints), "failed": failed}

def start_background(**kw) -> bool:
    with _lock:
        if STATE["running"]:
            return False
        STATE.update(running=True, msg="Queued")
    threading.Thread(target=lambda: build(**kw), daemon=True, name="teammates-build").start()
    return True

def status() -> dict:
    f = _file()
    info = {"ready": f.exists(), **STATE}
    if f.exists():
        try:
            info["built"] = int(f.stat().st_mtime)
            info["size"] = f.stat().st_size
        except OSError:
            pass
    return info

def load() -> dict | None:
    f = _file()
    if not f.exists():
        return None
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
