"""Data for the team Preview tab: a team's roster (with bio) and where it shoots, both from NBA.com, cached.

roster(abbr, season)  -> {"players":[{id,name,num,pos,ht,wt,age,exp,school}], "coach": str|None}
shots(abbr, season, stype) -> {"total":{fga,fgm,tpa,tpm}, "bins":[[bx,by,attempts,makes]], "zones":[{z,fga,fgm,lg_fga,lg_fgm}]}
Both return empty structures when the NBA site is unreachable; the page then says so. Cached in memory and in small JSON files.
"""
import json, logging, time
from pathlib import Path

from . import config

DB_PATH = getattr(config, "DB_PATH", "celtics.db")
log = logging.getLogger("celtics.teampreview")
ROSTER_TTL, SHOTS_TTL, PAST_TTL, RETRY = 6 * 3600, 3600, 30 * 86400, 300
BIN = 25            # court bins are 2.5 ft squares (coordinates are tenths of a foot)
X0, X1, Y0, Y1 = -250, 250, -50, 400
TYPES = {"regular": "Regular Season", "playoffs": "Playoffs"}
_cache: dict = {}


def _file(kind, key):
    return Path(str(DB_PATH)).with_name("tp_%s_%s.json" % (kind, "_".join(key)))


def _tid(abbr):
    from nba_api.stats.static import teams as st
    return next((t["id"] for t in st.get_teams() if t["abbreviation"] == abbr), None)


def _num(v):
    try:
        return None if v is None or v != v else float(v)
    except (TypeError, ValueError):
        return None


def convert_roster(players, coaches):
    out = []
    for r in players:
        pid = r.get("PLAYER_ID")
        if pid is None:
            continue
        age = _num(r.get("AGE"))
        exp = r.get("EXP")
        exp = 0 if str(exp).strip().upper() == "R" else (int(_num(exp)) if _num(exp) is not None else None)
        wt = _num(r.get("WEIGHT"))
        out.append({"id": int(pid), "name": str(r.get("PLAYER") or ""), "num": str(r.get("NUM") or ""), "pos": str(r.get("POSITION") or ""),
                    "ht": str(r.get("HEIGHT") or ""), "wt": int(wt) if wt else None, "age": int(age) if age else None, "exp": exp,
                    "school": str(r.get("SCHOOL") or "")})
    coach = next((str(c.get("COACH_NAME")) for c in coaches if str(c.get("COACH_TYPE") or "").lower() == "head coach"), None)
    return {"players": out, "coach": coach}


def _fetch_roster(abbr, season):
    from nba_api.stats.endpoints import commonteamroster
    e = commonteamroster.CommonTeamRoster(team_id=_tid(abbr), season=season, timeout=30)
    return convert_roster(e.common_team_roster.get_data_frame().to_dict("records"), e.coaches.get_data_frame().to_dict("records"))


def convert_shots(rows, league):
    """rows: ShotChartDetail records. league: its league-average records (zone, FGA, FGM)."""
    bins, zones, tot = {}, {}, {"fga": 0, "fgm": 0, "tpa": 0, "tpm": 0}
    for r in rows:
        x, y = _num(r.get("LOC_X")), _num(r.get("LOC_Y"))
        if x is None or y is None:
            continue
        made = 1 if int(_num(r.get("SHOT_MADE_FLAG")) or 0) else 0
        tot["fga"] += 1; tot["fgm"] += made
        if str(r.get("SHOT_TYPE") or "").startswith("3"):
            tot["tpa"] += 1; tot["tpm"] += made
        if X0 <= x < X1 and Y0 <= y < Y1:
            k = (int((x - X0) // BIN), int((y - Y0) // BIN))
            b = bins.setdefault(k, [k[0], k[1], 0, 0]); b[2] += 1; b[3] += made
        z = str(r.get("SHOT_ZONE_BASIC") or "Other")
        zz = zones.setdefault(z, {"z": z, "fga": 0, "fgm": 0, "lg_fga": 0, "lg_fgm": 0}); zz["fga"] += 1; zz["fgm"] += made
    for r in league:
        z = str(r.get("SHOT_ZONE_BASIC") or "Other")
        if z in zones:
            zones[z]["lg_fga"] += int(_num(r.get("FGA")) or 0); zones[z]["lg_fgm"] += int(_num(r.get("FGM")) or 0)
    order = sorted(zones.values(), key=lambda z: -z["fga"])
    return {"total": tot, "bins": sorted(bins.values()), "zones": order}


def _fetch_shots(abbr, season, stype):
    from nba_api.stats.endpoints import shotchartdetail
    e = shotchartdetail.ShotChartDetail(team_id=_tid(abbr), player_id=0, season_nullable=season, season_type_all_star=TYPES[stype],
                                        context_measure_simple="FGA", timeout=45)
    return convert_shots(e.shot_chart_detail.get_data_frame().to_dict("records"), e.league_averages.get_data_frame().to_dict("records"))


def _cached(kind, key, season, current, ttl_now, fetch, empty, now):
    ttl = ttl_now if (current is None or season == current) else PAST_TTL
    c = _cache.setdefault((kind,) + key, {})
    if c.get("data") and now - c["at"] < ttl:
        return c["data"]
    if c.get("fail") and now - c["fail"] < RETRY:
        return c.get("data", empty)
    try:
        d = fetch()
        c.update(at=now, data=d, fail=0)
        try:
            _file(kind, key).write_text(json.dumps({"at": now, "data": d}))
        except OSError:
            pass
        return d
    except Exception as e:
        log.warning("team %s unavailable: %s", kind, e)
        c["fail"] = now
        if not c.get("data"):
            try:
                sv = json.loads(_file(kind, key).read_text())
                c.update(at=sv["at"], data=sv["data"])
            except (OSError, ValueError, KeyError):
                pass
        return c.get("data", empty)


def roster(abbr, season, current=None, now=None, fetch=None):
    now = now if now is not None else time.time()
    return _cached("roster", (abbr, season), season, current, ROSTER_TTL, lambda: (fetch or _fetch_roster)(abbr, season), {"players": [], "coach": None}, now)


def shots(abbr, season, stype="regular", current=None, now=None, fetch=None):
    if stype not in TYPES:
        raise ValueError("bad season type")
    now = now if now is not None else time.time()
    return _cached("shots", (abbr, season, stype), season, current, SHOTS_TTL, lambda: (fetch or _fetch_shots)(abbr, season, stype),
                   {"total": {"fga": 0, "fgm": 0, "tpa": 0, "tpm": 0}, "bins": [], "zones": []}, now)
