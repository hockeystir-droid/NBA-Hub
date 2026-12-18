"""A franchise's season-by-season history (record, conference seed, playoff record, how far it got), from stats.nba.com.

One call per team (nba_api TeamYearByYearStats), cached for a day in memory and in a small JSON file next to the database, so a
restart does not need the network. When the call fails the list is empty and the page simply leaves that section out."""
import json, logging, time
from pathlib import Path

from . import config

DB_PATH = getattr(config, "DB_PATH", "celtics.db")
log = logging.getLogger("celtics.teamyears")
TTL = 24 * 3600
RETRY = 600
_cache: dict = {}   # abbr -> {"at", "rows", "fail"}

def _file(abbr):
    return Path(str(DB_PATH)).with_name(f"team_years_{abbr}.json")

def _fetch(abbr: str) -> list[dict]:
    from nba_api.stats.endpoints import teamyearbyyearstats
    from nba_api.stats.static import teams
    t = teams.find_team_by_abbreviation(abbr)
    if not t:
        return []
    df = teamyearbyyearstats.TeamYearByYearStats(team_id=t["id"], per_mode_simple="Totals", timeout=30).team_stats.get_data_frame()
    return convert(df.to_dict("records"))

def _int(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0

def convert(records: list[dict]) -> list[dict]:
    """One row per season, oldest first. result: champion | finals | playoffs | missed."""
    out = []
    for r in records:
        season = str(r.get("YEAR") or "")
        if not season[:4].isdigit():
            continue
        w, l = int(r.get("WINS") or 0), int(r.get("LOSSES") or 0)
        pw, pl = int(r.get("PO_WINS") or 0), int(r.get("PO_LOSSES") or 0)
        fin = str(r.get("NBA_FINALS_APPEARANCE") or "").upper()
        result = "champion" if "CHAMP" in fin else "finals" if "FINALS" in fin else "playoffs" if pw + pl > 0 else "missed"
        rank = r.get("CONF_RANK")
        out.append({"season": season, "year": int(season[:4]) + 1, "name": f'{r.get("TEAM_CITY") or ""} {r.get("TEAM_NAME") or ""}'.strip(),
                    "w": w, "l": l, "pct": round(w / (w + l), 3) if w + l else None,
                    "seed": _int(rank) or None,
                    "conf_n": int(r.get("CONF_COUNT") or 0) or None, "po_w": pw, "po_l": pl, "result": result})
    out.sort(key=lambda x: x["season"])
    return out

def rows(abbr: str, now=None, fetch=None) -> list[dict]:
    now = now if now is not None else time.time()
    c = _cache.setdefault(abbr, {})
    if c.get("rows") and now - c["at"] < TTL:
        return c["rows"]
    if c.get("fail") and now - c["fail"] < RETRY:
        return c.get("rows", [])
    try:
        data = (fetch or _fetch)(abbr)
        c.update(at=now, rows=data, fail=0)
        try:
            _file(abbr).write_text(json.dumps({"at": now, "rows": data}))
        except OSError:
            pass
        return data
    except Exception as e:
        log.warning("team years unavailable for %s: %s", abbr, e)
        c["fail"] = now
        if not c.get("rows"):
            try:
                saved = json.loads(_file(abbr).read_text())
                c.update(at=saved["at"], rows=saved["rows"])
            except (OSError, ValueError, KeyError):
                pass
        return c.get("rows", [])
