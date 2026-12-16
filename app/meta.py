"""Game list with opponent, coach, rest days and result, for the game-selection tool."""
from datetime import datetime
from .config import game_scope
from .db import conn
from .timeutil import et_date

def games_meta(team: str, season: str, season_type: str):
    sc, sa = game_scope(season, season_type)
    with conn() as c:
        gs = [dict(r) for r in c.execute(
            f"""SELECT game_id,start_utc,home,away,home_score,away_score,home_coach,away_coach FROM games
               WHERE status=3 AND (home=? OR away=?) AND home_score IS NOT NULL AND {sc}
               ORDER BY start_utc""", (team, team, *sa))]
        coaches = {r["team"]: r["name"] for r in c.execute("SELECT team,name FROM coaches")}
    out, prev = [], None
    for g in gs:
        home = g["home"] == team
        opp = g["away"] if home else g["home"]
        us, them = (g["home_score"], g["away_score"]) if home else (g["away_score"], g["home_score"])
        d = et_date(g["start_utc"])
        rest = None
        if prev and d:
            rest = (datetime.fromisoformat(d).date() - datetime.fromisoformat(prev).date()).days - 1
        prev = d or prev
        out.append({"id": g["game_id"], "date": d, "opp": opp, "home": home, "us": us, "them": them,
                    "win": us > them, "margin": us - them, "rest": rest, "coach": (g["home_coach"] if opp == g["home"] else g["away_coach"]) or coaches.get(opp, "")})
    return out
