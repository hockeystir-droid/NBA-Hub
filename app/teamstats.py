"""League-wide team stats for the team page's Stats tab: every team, four measures, three per-modes.

One stats.nba.com call per (season, type, measure, per-mode), cached in memory (15 minutes for the current season, 30 days for
past ones) and in a small JSON file so a restart does not need the network. [] when the data cannot be had; the page says so.
"""
import json, logging, time
from pathlib import Path

from . import config

DB_PATH = getattr(config, "DB_PATH", "celtics.db")
log = logging.getLogger("celtics.teamstats")

TYPES = {"regular": "Regular Season", "playoffs": "Playoffs"}
PERS = {"pg": "PerGame", "tot": "Totals", "p100": "Per100Possessions"}
# key, NBA column, label, kind (n1 = 1 decimal, n0 = integer, pct = fraction shown as %, r = 0.000 rate), higher is better
MEASURES = {
    "base": ("Base", True, [
        ("gp", "GP", "GP", "n0", True), ("w", "W", "W", "n0", True), ("l", "L", "L", "n0", False), ("wpct", "W_PCT", "W%", "pct", True),
        ("pts", "PTS", "PTS", "n1", True), ("fgm", "FGM", "FGM", "n1", True), ("fga", "FGA", "FGA", "n1", True), ("fgp", "FG_PCT", "FG%", "pct", True),
        ("tpm", "FG3M", "3PM", "n1", True), ("tpa", "FG3A", "3PA", "n1", True), ("tpp", "FG3_PCT", "3P%", "pct", True),
        ("ftm", "FTM", "FTM", "n1", True), ("fta", "FTA", "FTA", "n1", True), ("ftp", "FT_PCT", "FT%", "pct", True),
        ("oreb", "OREB", "OREB", "n1", True), ("dreb", "DREB", "DREB", "n1", True), ("reb", "REB", "REB", "n1", True),
        ("ast", "AST", "AST", "n1", True), ("tov", "TOV", "TOV", "n1", False), ("stl", "STL", "STL", "n1", True), ("blk", "BLK", "BLK", "n1", True),
        ("pf", "PF", "PF", "n1", False), ("pm", "PLUS_MINUS", "+/-", "n1", True)]),
    "adv": ("Advanced", False, [
        ("gp", "GP", "GP", "n0", True), ("w", "W", "W", "n0", True), ("l", "L", "L", "n0", False),
        ("ortg", "OFF_RATING", "ORtg", "n1", True), ("drtg", "DEF_RATING", "DRtg", "n1", False), ("net", "NET_RATING", "Net", "n1", True),
        ("pace", "PACE", "Pace", "n1", True), ("efg", "EFG_PCT", "eFG%", "pct", True), ("ts", "TS_PCT", "TS%", "pct", True),
        ("astp", "AST_PCT", "AST%", "pct", True), ("astto", "AST_TO", "AST/TO", "n2", True), ("orebp", "OREB_PCT", "OREB%", "pct", True),
        ("drebp", "DREB_PCT", "DREB%", "pct", True), ("rebp", "REB_PCT", "REB%", "pct", True), ("tovp", "TM_TOV_PCT", "TOV%", "pct", False), ("pie", "PIE", "PIE", "pct", True)]),
    "ff": ("Four Factors", False, [
        ("gp", "GP", "GP", "n0", True), ("w", "W", "W", "n0", True), ("l", "L", "L", "n0", False),
        ("efg", "EFG_PCT", "eFG%", "pct", True), ("fta", "FTA_RATE", "FTA rate", "r", True), ("tovp", "TM_TOV_PCT", "TOV%", "pct", False), ("orebp", "OREB_PCT", "OREB%", "pct", True),
        ("oefg", "OPP_EFG_PCT", "Opp eFG%", "pct", False), ("ofta", "OPP_FTA_RATE", "Opp FTA rate", "r", False), ("otov", "OPP_TOV_PCT", "Opp TOV%", "pct", True), ("oorb", "OPP_OREB_PCT", "Opp OREB%", "pct", False)]),
    "opp": ("Opponent", True, [
        ("gp", "GP", "GP", "n0", True), ("w", "W", "W", "n0", True), ("l", "L", "L", "n0", False),
        ("pts", "OPP_PTS", "Opp PTS", "n1", False), ("fgp", "OPP_FG_PCT", "Opp FG%", "pct", False), ("tpm", "OPP_FG3M", "Opp 3PM", "n1", False), ("tpp", "OPP_FG3_PCT", "Opp 3P%", "pct", False),
        ("ftm", "OPP_FTM", "Opp FTM", "n1", False), ("reb", "OPP_REB", "Opp REB", "n1", False), ("ast", "OPP_AST", "Opp AST", "n1", False),
        ("tov", "OPP_TOV", "Opp TOV", "n1", True), ("stl", "OPP_STL", "Opp STL", "n1", True), ("blk", "OPP_BLK", "Opp BLK", "n1", True)]),
}
CURRENT_TTL, PAST_TTL, RETRY = 15 * 60, 30 * 86400, 300
_cache: dict = {}


def _file(key):
    return Path(str(DB_PATH)).with_name("teamstats_%s.json" % "_".join(key))


def _abbr_map():
    from nba_api.stats.static import teams as st
    return {t["id"]: t["abbreviation"] for t in st.get_teams()}


def _fetch(season, stype, measure, per):
    from nba_api.stats.endpoints import leaguedashteamstats
    df = leaguedashteamstats.LeagueDashTeamStats(
        season=season, season_type_all_star=TYPES[stype], measure_type_detailed_defense=MEASURES[measure][0],
        per_mode_detailed=PERS[per], timeout=30).league_dash_team_stats.get_data_frame()
    return convert(df.to_dict("records"), measure, _abbr_map())


def convert(records, measure, abbr):
    cols = MEASURES[measure][2]
    out = []
    for r in records:
        a = abbr.get(int(r.get("TEAM_ID") or 0))
        if not a:
            continue
        v = {}
        for k, c, _l, _kind, _hi in cols:
            x = r.get(c)
            try:
                v[k] = None if x is None else round(float(x), 4)
            except (TypeError, ValueError):
                v[k] = None
        out.append({"abbr": a, "name": r.get("TEAM_NAME") or a, "v": v})
    return out


def get(season, stype="regular", measure="base", per="pg", current=None, now=None, fetch=None):
    """-> {"season","type","measure","per","cols":[{k,label,kind,hi}],"teams":[...]}; teams == [] when unavailable."""
    if stype not in TYPES or measure not in MEASURES or per not in PERS:
        raise ValueError("bad parameter")
    use_per = MEASURES[measure][1]
    per = per if use_per else "pg"
    cols = [{"k": k, "label": l, "kind": kind, "hi": hi} for k, _c, l, kind, hi in MEASURES[measure][2]]
    head = {"season": season, "type": stype, "measure": measure, "per": per, "per_applies": use_per, "cols": cols}
    key = (season, stype, measure, per)
    now = now if now is not None else time.time()
    ttl = CURRENT_TTL if (current is None or season == current) else PAST_TTL
    c = _cache.setdefault(key, {})
    if c.get("teams") and now - c["at"] < ttl:
        return dict(head, teams=c["teams"])
    if c.get("fail") and now - c["fail"] < RETRY:
        return dict(head, teams=c.get("teams", []))
    try:
        data = (fetch or _fetch)(season, stype, measure, per)
        if not data:
            raise ValueError("empty")
        c.update(at=now, teams=data, fail=0)
        try:
            _file(key).write_text(json.dumps({"at": now, "teams": data}))
        except OSError:
            pass
    except Exception as e:
        log.warning("team stats unavailable: %s", e)
        c["fail"] = now
        if not c.get("teams"):
            try:
                saved = json.loads(_file(key).read_text())
                c.update(at=saved["at"], teams=saved["teams"])
            except (OSError, ValueError, KeyError):
                pass
    return dict(head, teams=c.get("teams", []))
