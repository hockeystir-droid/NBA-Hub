"""League standings (with the playoff / play-in picture) and the NBA Cup (formerly the In-Season Tournament): group tables,
the knockout rounds read from the league schedule, and a static history of past Cups.

Standings and Cup group tables come from stats.nba.com (nba_api); the knockout games come from the league schedule JSON the poller
already uses. Everything is cached for a few minutes; if a refresh fails the last good copy is served."""
import logging, re, time

log = logging.getLogger("celtics.standings")
TTL = 300
_cache: dict = {}

CONF = {"East": "E", "West": "W"}

def _team_abbr_by_id() -> dict:
    from nba_api.stats.static import teams as _t
    return {t["id"]: t["abbreviation"] for t in _t.get_teams()}

def _i(v, d=0):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return d

def _f(v):
    try:
        f = float(v)
        return f if f == f else None
    except (TypeError, ValueError):
        return None

def _s(v):
    return "" if v is None or str(v).lower() in ("nan", "none") else str(v).strip()

def clinch(ind: str) -> str:
    """'x' playoffs, 'y' division, 'z' top seed, 'p' play-in, 'o' eliminated, '' none. The feed writes things like ' - x' or 'pi'."""
    t = re.sub(r"[^a-z]", "", _s(ind).lower())
    for k in ("z", "y", "x", "p", "e", "o"):
        if t.endswith(k) or t == k:
            return "o" if k == "e" else k
    return ""

def standings_rows(records: list[dict], ids: dict) -> dict:
    """LeagueStandingsV3 records -> {'East': [...], 'West': [...]} sorted by conference seed."""
    out = {"East": [], "West": []}
    for r in records or []:
        conf = _s(r.get("Conference"))
        if conf not in out:
            continue
        w, l = _i(r.get("WINS")), _i(r.get("LOSSES"))
        out[conf].append({
            "abbr": ids.get(_i(r.get("TeamID")), ""), "name": (_s(r.get("TeamCity")) + " " + _s(r.get("TeamName"))).strip(), "division": _s(r.get("Division")),
            "seed": _i(r.get("PlayoffRank")), "w": w, "l": l, "pct": _f(r.get("WinPCT")) if _f(r.get("WinPCT")) is not None else (w / (w + l) if w + l else 0),
            "gb": _s(r.get("ConferenceGamesBack")), "home": _s(r.get("HOME")), "road": _s(r.get("ROAD")), "l10": _s(r.get("L10")),
            "streak": _s(r.get("strCurrentStreak")), "conf_rec": _s(r.get("ConferenceRecord")), "diff": _f(r.get("DiffPointsPG")),
            "pf": _f(r.get("PointsPG")), "pa": _f(r.get("OppPointsPG")), "clinch": clinch(r.get("ClinchIndicator"))})
    for k in out:
        out[k].sort(key=lambda x: (x["seed"] or 99, -x["pct"]))
    return out

# ---- NBA Cup --------------------------------------------------------------------------------------------------

def cup_groups(records: list[dict]) -> list[dict]:
    """ISTStandings records -> [{group, conference, teams:[...]}] in group order, teams by group rank."""
    groups: dict = {}
    for r in records or []:
        g = _s(r.get("istGroup"))
        if not g:
            continue
        games = []
        for n in range(1, 5):
            opp = _s(r.get(f"opponentTeamAbbreviation{n}"))
            if opp:
                games.append({"opp": opp, "loc": _s(r.get(f"location{n}")), "status": _i(r.get(f"gameStatus{n}")), "text": _s(r.get(f"gameStatusText{n}")),
                              "outcome": _s(r.get(f"outcome{n}")).upper()[:1], "id": _s(r.get(f"gameId{n}"))})
        groups.setdefault(g, {"group": g, "conference": _s(r.get("conference")), "teams": []})["teams"].append({
            "abbr": _s(r.get("teamAbbreviation")), "name": (_s(r.get("teamCity")) + " " + _s(r.get("teamName"))).strip(), "w": _i(r.get("wins")), "l": _i(r.get("losses")),
            "rank": _i(r.get("istGroupRank")), "wild": _i(r.get("istWildcardRank")), "ko": _i(r.get("istKnockoutRank")), "diff": _i(r.get("diff")),
            "pts": _i(r.get("pts")), "opp_pts": _i(r.get("oppPts")), "group_clinched": bool(_i(r.get("clinchedIstGroup"))), "wild_clinched": bool(_i(r.get("clinchedIstWildcard"))),
            "ko_clinched": bool(_i(r.get("clinchedIstKnockout"))), "games": games})
    out = sorted(groups.values(), key=lambda g: (g["conference"], g["group"]))
    for g in out:
        g["teams"].sort(key=lambda t: (t["rank"] or 99, -t["diff"]))
    return out

def stage_of(g: dict) -> str | None:
    """Cup stage of a schedule game from its labels: 'group', 'QF', 'SF', 'Final', or None when it is not a Cup game."""
    t = " ".join(str(g.get(k) or "") for k in ("gameLabel", "gameSubLabel", "seriesText")).lower()
    if not any(k in t for k in ("cup", "in-season", "tournament")):
        return None
    if "quarter" in t:
        return "QF"
    if "semi" in t:
        return "SF"
    if "championship" in t or re.search(r"\bfinal\b", t):
        return "Final"
    return "group"

def cup_knockout(schedule: list[dict]) -> list[dict]:
    """Knockout games (quarterfinal, semifinal, championship) from the league schedule, oldest first."""
    out = []
    for g in schedule or []:
        st = stage_of(g)
        if st in (None, "group"):
            continue
        h, a = g.get("homeTeam") or {}, g.get("awayTeam") or {}
        status = _i(g.get("gameStatus"), 1)
        out.append({"id": _s(g.get("gameId")), "stage": st, "date": _s(g.get("gameDateTimeUTC"))[:10] or _s(g.get("gameDateEst"))[:10], "status": status,
                    "home": _s(h.get("teamTricode")), "away": _s(a.get("teamTricode")),
                    "hs": _i(h.get("score")) if status >= 2 else None, "as": _i(a.get("score")) if status >= 2 else None, "text": _s(g.get("gameStatusText"))})
    order = {"QF": 0, "SF": 1, "Final": 2}
    out.sort(key=lambda x: (order[x["stage"]], x["date"], x["id"]))
    return out

# Past Cups (static). Sources: NBA.com / ESPN / Wikipedia. The 2026 knockout scores are as ESPN lists them.
CUP_HISTORY = [
    {"season": "2023-24", "champion": "LAL", "runner_up": "IND", "score": "123\u2013109", "date": "2023-12-09", "venue": "T-Mobile Arena, Las Vegas", "mvp": "LeBron James"},
    {"season": "2024-25", "champion": "MIL", "runner_up": "OKC", "score": "97\u201381", "date": "2024-12-17", "venue": "T-Mobile Arena, Las Vegas", "mvp": "Giannis Antetokounmpo"},
    {"season": "2025-26", "champion": "NYK", "runner_up": "SAS", "score": "124\u2013113", "date": "2025-12-16", "venue": "T-Mobile Arena, Las Vegas", "mvp": "Jalen Brunson"},
    {"season": "2026-27", "champion": "BOS", "runner_up": "SAS", "score": "94\u201384", "date": "2026-12-11", "venue": "Hinkle Fieldhouse, Indianapolis", "mvp": "Jayson Tatum",
     "path": [{"stage": "QF", "date": "2026-12-05", "winner": "BOS", "loser": "DET", "score": "117\u2013103"}, {"stage": "SF", "date": "2026-12-08", "winner": "BOS", "loser": "ATL", "score": "111\u201397"}]},
]

def history() -> list[dict]:
    return list(reversed(CUP_HISTORY))

# ---- fetch + cache --------------------------------------------------------------------------------------------

def _cached(key, fn, now=None):
    now = now if now is not None else time.time()
    c = _cache.setdefault(key, {})
    if c.get("data") is not None and now - c["at"] < TTL:
        return c["data"]
    try:
        c.update(at=now, data=fn())
    except Exception as e:
        log.warning("%s unavailable: %s", key, e)
        if c.get("data") is None:
            return None
        c["at"] = now - TTL + 60   # keep serving the last copy, retry in a minute
    return c["data"]

def standings(season: str, now=None, fetch=None) -> dict | None:
    def go():
        if fetch:
            return fetch(season)
        from nba_api.stats.endpoints import leaguestandingsv3
        recs = leaguestandingsv3.LeagueStandingsV3(season=season, season_type="Regular Season", timeout=30).standings.get_data_frame().to_dict("records")
        return standings_rows(recs, _team_abbr_by_id())
    return _cached("standings|" + season, go, now)

def cup(season: str, now=None, fetch_groups=None, fetch_schedule=None) -> dict | None:
    def go():
        if fetch_groups:
            groups = fetch_groups(season)
        else:
            from nba_api.stats.endpoints import iststandings
            groups = cup_groups(iststandings.ISTStandings(season=season, timeout=30).standings.get_data_frame().to_dict("records"))
        try:
            if fetch_schedule:
                sched = fetch_schedule()
            else:
                from . import nba_client
                sched = nba_client.season_schedule()
            ko = cup_knockout(sched)
        except Exception as e:
            log.warning("cup knockout schedule unavailable: %s", e)
            ko = []
        return {"season": season, "groups": groups, "knockout": ko}
    return _cached("cup|" + season, go, now)
