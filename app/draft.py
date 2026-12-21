"""Draft classes: every pick of a draft year (stats.nba.com DraftHistory) so the app can follow a class through its careers.

Past drafts never change, so they are cached for 30 days (and saved to disk); the current year's draft for a day.
A failed fetch serves the last good copy, and an empty list when there is none."""
import json, logging, time
from pathlib import Path

from . import config

log = logging.getLogger("celtics.draft")
DB_PATH = getattr(config, "DB_PATH", "celtics.db")
CURRENT_TTL, PAST_TTL, RETRY = 86400, 30 * 86400, 300
_cache: dict = {}


def _file(year):
    return Path(str(DB_PATH)).with_name("draft_%d.json" % year)


def _i(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def _s(v):
    return "" if v is None or str(v).lower() in ("nan", "none") else str(v).strip()


def convert(records, abbr=None):
    """DraftHistory rows -> picks sorted by overall pick. Rows without a player id are dropped."""
    out = []
    for r in records or []:
        pid = _i(r.get("PERSON_ID"))
        ov = _i(r.get("OVERALL_PICK"))
        if not pid or not ov:
            continue
        tm = _s(r.get("TEAM_ABBREVIATION")) or (abbr or {}).get(_i(r.get("TEAM_ID")), "")
        out.append({"pid": pid, "name": _s(r.get("PLAYER_NAME")), "pick": ov, "round": _i(r.get("ROUND_NUMBER")), "rpick": _i(r.get("ROUND_PICK")),
                    "team": tm, "from": _s(r.get("ORGANIZATION")), "type": _s(r.get("ORGANIZATION_TYPE"))})
    out.sort(key=lambda x: x["pick"])
    return out


def _fetch(year):
    from nba_api.stats.endpoints import drafthistory
    from nba_api.stats.static import teams as st
    df = drafthistory.DraftHistory(season_year_nullable=str(year), league_id="00", timeout=30).draft_history.get_data_frame()
    return convert(df.to_dict("records"), {t["id"]: t["abbreviation"] for t in st.get_teams()})


def get(year, current_year=None, now=None, fetch=None):
    """-> {"year", "picks": [...]}; picks == [] when unavailable (or the draft has not happened)."""
    now = now if now is not None else time.time()
    ttl = CURRENT_TTL if (current_year is None or year >= current_year) else PAST_TTL
    c = _cache.setdefault(year, {})
    if c.get("picks") and now - c["at"] < ttl:
        return {"year": year, "picks": c["picks"]}
    if c.get("fail") and now - c["fail"] < RETRY:
        return {"year": year, "picks": c.get("picks", [])}
    try:
        data = (fetch or _fetch)(year)
        if not data:
            raise ValueError("empty")
        c.update(at=now, picks=data, fail=0)
        try:
            _file(year).write_text(json.dumps({"at": now, "picks": data}))
        except OSError:
            pass
    except Exception as e:
        log.warning("draft %s unavailable: %s", year, e)
        c["fail"] = now
        if not c.get("picks"):
            try:
                saved = json.loads(_file(year).read_text())
                c.update(at=saved["at"], picks=saved["picks"])
            except (OSError, ValueError, KeyError):
                pass
    return {"year": year, "picks": c.get("picks", [])}
