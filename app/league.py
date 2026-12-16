"""League homepage data: full-slate scoreboard, league stat leaders, and the Surprise Stat of the Day."""
import json
from datetime import datetime, timedelta
from .config import game_scope
from .db import conn
from .mvp import game_score
from .timeutil import et_date, ET

LEADER_COLS = {"PTS": "pts", "REB": "reb", "AST": "ast", "3PM": "fg3m", "STOCKS": "(COALESCE(stl,0)+COALESCE(blk,0))"}

def et_today(now=None) -> str:
    return (now or datetime.now(ET)).astimezone(ET).date().isoformat()

def _day_label(d: str, today: str) -> str:
    if d == today: return "Today"
    t = datetime.fromisoformat(today).date(); x = datetime.fromisoformat(d).date()
    if x == t - timedelta(days=1): return "Yesterday"
    if x == t + timedelta(days=1): return "Tomorrow"
    return x.strftime("%a %b ") + str(x.day)

def _periods(raw):
    try:
        p = json.loads(raw or "{}")
    except (ValueError, TypeError):
        return None
    h, a = p.get("home") or [], p.get("away") or []
    return {"home": [x or 0 for x in h], "away": [x or 0 for x in a]} if h and a else None

def scoreboard(season, season_type, today=None, days_back=6, limit=60):
    """Games grouped by ET date, newest first: Today, Yesterday, then the recent slate. Live games sort first."""
    today = today or et_today()
    sc, sa = game_scope(season, season_type, "g.game_id")
    first = (datetime.fromisoformat(today).date() - timedelta(days=days_back)).isoformat()
    with conn() as c:
        rs = [dict(r) for r in c.execute(f"""SELECT g.game_id, g.start_utc, g.status, g.home, g.away, g.home_score, g.away_score,
                   g.period, g.clock, g.periods,
                   EXISTS(SELECT 1 FROM player_games p WHERE p.game_id=g.game_id) AS has_box
                 FROM games g WHERE {sc} ORDER BY g.start_utc DESC""", sa)]
    days: dict[str, list] = {}
    for r in rs:
        d = et_date(r["start_utc"])
        if not d or d < first or d > today:
            continue
        days.setdefault(d, []).append({
            "game_id": r["game_id"], "start_utc": r["start_utc"], "status": r["status"], "home": r["home"], "away": r["away"],
            "home_score": r["home_score"], "away_score": r["away_score"], "period": r["period"], "clock": r["clock"],
            "periods": _periods(r["periods"]), "has_box": bool(r["has_box"])})
    out, n = [], 0
    for d in sorted(days, reverse=True):
        gs = sorted(days[d], key=lambda g: (0 if g["status"] == 2 else 1, g["start_utc"] or ""))
        gs = gs[:max(0, limit - n)]; n += len(gs)
        if gs: out.append({"date": d, "label": _day_label(d, today), "games": gs})
    return {"today": today, "days": out}

def leaders(season, season_type, min_gp=3, top=5):
    """Per-game leaders across every stored box score (tracked teams, plus any game opened on demand)."""
    sc, sa = game_scope(season, season_type, "g.game_id")
    out = {}
    with conn() as c:
        for key, expr in LEADER_COLS.items():
            out[key] = [dict(r) for r in c.execute(f"""SELECT g.person_id AS id, g.player, g.team, ROUND(AVG({expr}),1) AS value, COUNT(*) AS gp
                FROM player_games g JOIN games ga ON ga.game_id=g.game_id
                WHERE ga.status=3 AND {sc} AND g.minutes IS NOT NULL GROUP BY g.person_id, g.team
                HAVING gp>=? ORDER BY value DESC, gp DESC LIMIT ?""", (*sa, min_gp, top))]
    return out

def surprise_stat(season, season_type, today=None):
    """One data-driven anomaly from the most recent completed game day: the rarest of a triple-double, a 40-point night,
    a hot-shooting outlier or the best Hollinger Game Score. Deterministic, so everyone sees the same card."""
    today = today or et_today()
    sc, sa = game_scope(season, season_type, "ga.game_id")
    with conn() as c:
        games = [dict(r) for r in c.execute(f"""SELECT ga.game_id, ga.start_utc, ga.home, ga.away FROM games ga
            WHERE ga.status=3 AND {sc} AND EXISTS(SELECT 1 FROM player_games p WHERE p.game_id=ga.game_id)
            ORDER BY ga.start_utc DESC""", sa)]
        games = [g for g in games if et_date(g["start_utc"]) <= today]
        if not games:
            return None
        day = et_date(games[0]["start_utc"]); ids = [g["game_id"] for g in games if et_date(g["start_utc"]) == day]
        opp = {g["game_id"]: g for g in games}
        rows = [dict(r) for r in c.execute(
            f"""SELECT game_id, person_id, player, team, pts, reb, ast, stl, blk, tov, fgm, fga, ftm, fta, oreb, dreb, pf, seconds
                FROM player_games WHERE minutes IS NOT NULL AND game_id IN ({','.join('?' * len(ids))})""", ids)]
    cands = []
    for r in rows:
        g = opp[r["game_id"]]; vs = g["away"] if g["home"] == r["team"] else g["home"]
        line = f'{r["pts"] or 0} pts, {r["reb"] or 0} reb, {r["ast"] or 0} ast'
        base = {"person_id": r["person_id"], "name": r["player"], "team": r["team"], "opp": vs, "game_id": r["game_id"], "date": day}
        gs = round(game_score(r), 1)
        tp = sum(1 for k in ("pts", "reb", "ast", "stl", "blk") if (r[k] or 0) >= 10)
        if tp >= 3:
            cands.append({**base, "kind": "triple-double", "rarity": 5 + (r["pts"] or 0) / 100,
                          "headline": f'{r["player"]} had a triple-double', "detail": f"{line} against {vs}. Game Score {gs}."})
        if (r["pts"] or 0) >= 40:
            cands.append({**base, "kind": "40-point game", "rarity": 4 + (r["pts"] - 40) / 20,
                          "headline": f'{r["player"]} scored {r["pts"]}', "detail": f"{line} against {vs}. Game Score {gs}."})
        if (r["fga"] or 0) >= 10 and (r["fgm"] or 0) / r["fga"] >= .75:
            cands.append({**base, "kind": "hot shooting", "rarity": 3.5 + r["fgm"] / r["fga"],
                          "headline": f'{r["player"]} shot {r["fgm"]}-for-{r["fga"]}',
                          "detail": f'{100 * r["fgm"] / r["fga"]:.0f}% from the field, about {100 * r["fgm"] / r["fga"] - 47:.0f} points of FG% above a typical 47% night. {line}.'})
        cands.append({**base, "kind": "best game", "rarity": gs / 10, "game_score": gs,
                      "headline": f'{r["player"]} had the best Game Score of the night', "detail": f"Game Score {gs}: {line} against {vs}."})
    if not cands:
        return None
    best = max(cands, key=lambda x: (x["rarity"], x["person_id"]))
    best["rarity"] = round(best["rarity"], 2)
    return best
