"""Last Game MVP: the team's highest Hollinger Game Score in its latest completed box score."""
from .config import game_scope
from .db import conn

def game_score(r: dict) -> float:
    """Hollinger Game Score: PTS + 0.4 FGM - 0.7 FGA - 0.4 (FTA - FTM) + 0.7 OREB + 0.3 DREB + STL + 0.7 AST + 0.7 BLK - 0.4 PF - TOV.
    Boxes saved before rebounds were split (or before fouls were stored) fall back to 0.4 x REB and 0 fouls
    until the background re-fetch fills them in."""
    g = lambda k: r.get(k) or 0
    if r.get("oreb") is None or r.get("dreb") is None:
        boards = 0.4 * g("reb")
    else:
        boards = 0.7 * g("oreb") + 0.3 * g("dreb")
    return (g("pts") + 0.4 * g("fgm") - 0.7 * g("fga") - 0.4 * (g("fta") - g("ftm")) + boards
            + g("stl") + 0.7 * g("ast") + 0.7 * g("blk") - 0.4 * g("pf") - g("tov"))

def team_mvp(team: str, season: str, season_type: str):
    """dict for GET /home, or None when the team has no completed game with a stored box score in scope."""
    sc, sa = game_scope(season, season_type, "ga.game_id")
    with conn() as c:
        g = c.execute(f"""SELECT ga.game_id, ga.home, ga.away FROM games ga
                          WHERE ga.status=3 AND (ga.home=? OR ga.away=?) AND {sc}
                            AND EXISTS (SELECT 1 FROM player_games p WHERE p.game_id=ga.game_id AND p.team=?)
                          ORDER BY ga.start_utc DESC LIMIT 1""", (team, team, *sa, team)).fetchone()
        if not g:
            return None
        rows = [dict(r) for r in c.execute(
            """SELECT person_id, player, pts, reb, ast, stl, blk, tov, fgm, fga, ftm, fta, oreb, dreb, pf, pm, seconds
               FROM player_games WHERE game_id=? AND team=?""", (g["game_id"], team))]
    best = max(rows, key=lambda r: (game_score(r), r["pts"] or 0, r["seconds"] or 0))
    return {"person_id": best["person_id"], "name": best["player"], "team": team,
            "pts": best["pts"] or 0, "reb": best["reb"] or 0, "ast": best["ast"] or 0,
            "stl": best["stl"] or 0, "blk": best["blk"] or 0, "pm": best["pm"] or 0,
            "game_score": round(game_score(best), 1), "game_id": g["game_id"],
            "opp": g["away"] if g["home"] == team else g["home"]}
