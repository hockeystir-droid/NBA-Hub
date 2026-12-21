"""Pre-game matchup for ANY game in the stored schedule: records, last five, rest, season head-to-head.

Everything comes from the stored scoreboard/schedule (the same games table that feeds team pages), so it works for all 30 teams.
The page adds league ranks and a rough win-chance estimate from the NBA team-stats feed.
"""
from datetime import date

from . import teams as T
from .config import current_season
from .db import conn
from .timeutil import et_date


def season_of(game_id: str):
    """('2026-27', 'regular') from an NBA game id like 0022600407; None when it does not look like one."""
    if not (isinstance(game_id, str) and len(game_id) == 10 and game_id.isdigit()):
        return None
    yy = int(game_id[3:5]); y = 2000 + yy
    kind = {"2": "regular", "4": "playoffs", "5": "playin"}.get(game_id[2])
    if not kind:
        return None
    return f"{y}-{(y + 1) % 100:02d}", kind


def _d(s):
    try:
        y, m, d = (int(x) for x in str(s).split("-")); return date(y, m, d)
    except (TypeError, ValueError):
        return None


def side(team, game, table, home):
    r = table.get(team) or {"w": 0, "l": 0, "hw": 0, "hl": 0, "aw": 0, "al": 0, "pf": 0, "pa": 0, "log": []}
    rec = T._rec(r)
    log = r["log"]
    gd = _d(et_date(game["start_utc"]))
    ld = _d(log[-1]["date"]) if log else None
    gap = (gd - ld).days if gd and ld else None
    return {"team": team, "home": home, "record": rec,
            "last5": [{"id": x["id"], "date": x["date"], "opp": x["opp"], "home": x["home"], "us": x["us"], "them": x["them"], "win": x["win"]} for x in log[-5:]][::-1],
            "rest": None if gap is None else max(0, gap - 1), "b2b": gap == 1}


def preview(game: dict, finals: list) -> dict:
    """game: games row (game_id, start_utc, status, home, away, scores). finals: completed games (teams._finals shape)."""
    gd = et_date(game["start_utc"])
    before = [g for g in finals if g.get("date") and gd and g["date"] < gd and g["game_id"] != game["game_id"]]
    table = T._table(before)
    h, a = game["home"], game["away"]
    meet = [g for g in before if {g["home"], g["away"]} == {h, a}]
    h2h = [{"id": g["game_id"], "date": g["date"], "home": g["home"], "away": g["away"], "home_score": g["home_score"], "away_score": g["away_score"]} for g in sorted(meet, key=lambda g: g["date"])]
    return {"id": game["game_id"], "status": game["status"], "start_utc": game["start_utc"], "date": gd, "home": side(h, game, table, True), "away": side(a, game, table, False),
            "h2h": h2h, "home_h2h_wins": sum(1 for g in meet if (g["home"] == h and g["home_score"] > g["away_score"]) or (g["away"] == h and g["away_score"] > g["home_score"])),
            "away_h2h_wins": sum(1 for g in meet if (g["home"] == a and g["home_score"] > g["away_score"]) or (g["away"] == a and g["away_score"] > g["home_score"]))}


def for_game(game_id: str):
    with conn() as c:
        g = c.execute("SELECT game_id,start_utc,status,home,away,home_score,away_score FROM games WHERE game_id=?", (game_id,)).fetchone()
    if not g:
        return None
    g = dict(g)
    s = season_of(game_id) or (current_season(), "regular")
    return preview(g, T._finals(*s))
