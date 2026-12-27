"""A player's profile: bio, college, NBA season-by-season stats (regular season and playoffs), honors and college averages.

Three stats.nba.com calls per player (CommonPlayerInfo, PlayerCareerStats, PlayerAwards), cached for a day in memory and in one small
JSON file per player next to the database. Each call can fail on its own; whatever arrived is served and the page leaves out the rest."""
import json, logging, re, time
from datetime import date
from pathlib import Path

from . import config

DB_PATH = getattr(config, "DB_PATH", "celtics.db")
log = logging.getLogger("celtics.playerbio")
TTL = 24 * 3600
RETRY = 600
_cache: dict = {}   # pid -> {"at", "data", "fail"}

def _file(pid):
    return Path(str(DB_PATH)).with_name(f"player_{pid}.json")

def _num(v):
    try:
        f = float(v)
        return f if f == f else None
    except (TypeError, ValueError):
        return None

def _pct(v):
    f = _num(v)
    return None if f is None else round(100 * f, 1)

def _per(total, gp, d=1):
    t = _num(total)
    return None if t is None or not gp else round(t / gp, d)

def line(r: dict) -> dict:
    """One stat row (season or career totals) as per-game averages plus shooting percentages."""
    gp = int(_num(r.get("GP")) or 0)
    fga, fta, pts = _num(r.get("FGA")) or 0, _num(r.get("FTA")) or 0, _num(r.get("PTS")) or 0
    return {"gp": gp, "gs": int(_num(r.get("GS")) or 0), "min": _per(r.get("MIN"), gp), "pts": _per(r.get("PTS"), gp), "reb": _per(r.get("REB"), gp),
            "ast": _per(r.get("AST"), gp), "stl": _per(r.get("STL"), gp), "blk": _per(r.get("BLK"), gp), "tov": _per(r.get("TOV"), gp), "fga": _per(r.get("FGA"), gp), "fta": _per(r.get("FTA"), gp), "pts_t": int(pts), "fg3m_t": int(_num(r.get("FG3M")) or 0),
            "fg": _pct(r.get("FG_PCT")), "fg3": _pct(r.get("FG3_PCT")), "ft": _pct(r.get("FT_PCT")),
            "ts": round(100 * pts / (2 * (fga + .44 * fta)), 1) if fga + fta else None}

def seasons(records: list[dict], college=False) -> list[dict]:
    """Per-season rows, oldest first. A traded season has a TOT row (team 'TOT') followed by one row per team."""
    out = []
    for i, r in enumerate(records or []):
        sid = str(r.get("SEASON_ID") or "")
        if not re.match(r"^\d{4}-\d{2}$", sid):
            continue
        row = {"season": sid, "age": int(_num(r.get("PLAYER_AGE")) or 0) or None, "i": i, **line(r)}
        if college:
            row["school"] = str(r.get("SCHOOL_NAME") or "")
        else:
            row["team"] = str(r.get("TEAM_ABBREVIATION") or "")
        out.append(row)
    out.sort(key=lambda x: (x["season"], 0 if x.get("team") == "TOT" else 1, x["i"]))
    for x in out:
        x.pop("i")
    return out

def bio(rec: dict | None) -> dict:
    if not rec:
        return {}
    def s(k):
        v = rec.get(k)
        return "" if v is None or str(v).lower() in ("nan", "none") else str(v).strip()
    born = s("BIRTHDATE")[:10]
    age = None
    if re.match(r"^\d{4}-\d{2}-\d{2}$", born):
        y, m, d = map(int, born.split("-"))
        t = date.today()
        age = t.year - y - ((t.month, t.day) < (m, d))
    dy, dr, dn = s("DRAFT_YEAR"), s("DRAFT_ROUND"), s("DRAFT_NUMBER")
    draft = {"year": int(dy), "round": int(dr) if dr.isdigit() else None, "pick": int(dn) if dn.isdigit() else None} if dy.isdigit() else \
            ({"undrafted": True} if dy.lower() == "undrafted" else None)
    return {"name": s("DISPLAY_FIRST_LAST"), "born": born or None, "age": age, "school": s("SCHOOL") or None, "country": s("COUNTRY") or None,
            "height": s("HEIGHT") or None, "weight": s("WEIGHT") or None, "jersey": s("JERSEY") or None, "position": s("POSITION") or None,
            "team": s("TEAM_ABBREVIATION") or None, "team_name": (s("TEAM_CITY") + " " + s("TEAM_NAME")).strip() or None,
            "from": int(s("FROM_YEAR")) if s("FROM_YEAR").isdigit() else None, "to": int(s("TO_YEAR")) if s("TO_YEAR").isdigit() else None,
            "exp": int(s("SEASON_EXP")) if s("SEASON_EXP").isdigit() else None, "draft": draft, "active": s("ROSTERSTATUS").lower() == "active"}

# exact DESCRIPTION text -> label (the raw list also has thousands of weekly and monthly awards, which are left out)
HONOR_LABELS = {"NBA Champion": "NBA Champion", "NBA Most Valuable Player": "MVP", "NBA Finals Most Valuable Player": "Finals MVP",
                "NBA Defensive Player of the Year": "Defensive Player of the Year", "NBA Rookie of the Year": "Rookie of the Year",
                "NBA Sixth Man of the Year": "Sixth Man of the Year", "NBA Most Improved Player": "Most Improved Player",
                "All-NBA": "All-NBA", "NBA All-Defensive Team": "All-Defensive", "All-Defensive Team": "All-Defensive",
                "NBA All-Rookie Team": "All-Rookie", "All-Rookie Team": "All-Rookie", "NBA All-Star": "All-Star", "All-Star": "All-Star",
                "NBA All-Star Most Valuable Player": "All-Star MVP", "NBA Scoring Champion": "Scoring Champion",
                "Olympic Gold Medal": "Olympic gold", "Olympic Silver Medal": "Olympic silver", "Olympic Bronze Medal": "Olympic bronze"}
HONOR_ORDER = ["NBA Champion", "MVP", "Finals MVP", "Defensive Player of the Year", "Rookie of the Year", "Sixth Man of the Year", "Most Improved Player",
               "Scoring Champion", "All-NBA", "All-Defensive", "All-Rookie", "All-Star", "All-Star MVP", "Olympic gold", "Olympic silver", "Olympic bronze"]

def honors(records: list[dict]) -> list[dict]:
    """[{name, n, seasons}] for the headline awards, in a fixed order."""
    by: dict = {}
    for r in records or []:
        label = HONOR_LABELS.get(str(r.get("DESCRIPTION") or "").strip())
        if label:
            by.setdefault(label, set()).add(str(r.get("SEASON") or ""))
    return [{"name": k, "n": len(by[k]), "seasons": sorted(x for x in by[k] if x)} for k in HONOR_ORDER if k in by]

def build(info, career, awards) -> dict:
    """info: list of CommonPlayerInfo records; career: dict dataset-name -> records; awards: records. Any may be None."""
    data: dict = {}
    if info:
        data["bio"] = bio(info[0])
    if career:
        reg = seasons(career.get("SeasonTotalsRegularSeason"))
        po = seasons(career.get("SeasonTotalsPostSeason"))
        col = seasons(career.get("SeasonTotalsCollegeSeason"), college=True)
        ct = lambda k: (career.get(k) or [None])[0]
        data["regular"] = reg
        data["playoffs"] = po
        data["career"] = {"regular": line(ct("CareerTotalsRegularSeason")) if ct("CareerTotalsRegularSeason") else None,
                          "playoffs": line(ct("CareerTotalsPostSeason")) if ct("CareerTotalsPostSeason") else None}
        school = (col[0]["school"] if col else None)
        data["college"] = {"school": school, "seasons": col, "career": line(ct("CareerTotalsCollegeSeason")) if ct("CareerTotalsCollegeSeason") else None} if col else None
    if awards is not None:
        data["honors"] = honors(awards)
    return data

def _fetch(pid: str) -> dict:
    from nba_api.stats.endpoints import commonplayerinfo, playercareerstats, playerawards
    info = career = awards = None
    try:
        info = commonplayerinfo.CommonPlayerInfo(player_id=pid, timeout=30).common_player_info.get_data_frame().to_dict("records")
    except Exception as e:
        log.warning("player info %s: %s", pid, e)
    try:
        c = playercareerstats.PlayerCareerStats(player_id=pid, per_mode36="Totals", timeout=30)
        career = {k: getattr(c, a).get_data_frame().to_dict("records") for k, a in [
            ("SeasonTotalsRegularSeason", "season_totals_regular_season"), ("CareerTotalsRegularSeason", "career_totals_regular_season"),
            ("SeasonTotalsPostSeason", "season_totals_post_season"), ("CareerTotalsPostSeason", "career_totals_post_season"),
            ("SeasonTotalsCollegeSeason", "season_totals_college_season"), ("CareerTotalsCollegeSeason", "career_totals_college_season")]}
    except Exception as e:
        log.warning("player career %s: %s", pid, e)
    try:
        awards = playerawards.PlayerAwards(player_id=pid, timeout=30).player_awards.get_data_frame().to_dict("records")
    except Exception as e:
        log.warning("player awards %s: %s", pid, e)
    return build(info, career, awards)

def profile(pid: str, now=None, fetch=None) -> dict:
    now = now if now is not None else time.time()
    c = _cache.setdefault(pid, {})
    if c.get("data") and now - c["at"] < TTL:
        return c["data"]
    if c.get("fail") and now - c["fail"] < RETRY:
        return c.get("data", {})
    try:
        data = (fetch or _fetch)(pid)
        if not data:
            raise RuntimeError("nothing came back")
        c.update(at=now, data=data, fail=0)
        try:
            _file(pid).write_text(json.dumps({"at": now, "data": data}))
        except OSError:
            pass
        return data
    except Exception as e:
        log.warning("player profile unavailable for %s: %s", pid, e)
        c["fail"] = now
        if not c.get("data"):
            try:
                saved = json.loads(_file(pid).read_text())
                c.update(at=saved["at"], data=saved["data"])
            except (OSError, ValueError, KeyError):
                pass
        return c.get("data", {})
