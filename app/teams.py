"""Team pages: record, standings, recent results and schedule for any of the 30 teams, from the stored schedule and scores."""
from .config import game_scope, current_season
from .db import conn
from .timeutil import et_date
from . import teamhistory as TH

def _finals(season, season_type):
    """Completed games, one per date and pair of teams (the same game can reach the table under two ids)."""
    sc, sa = game_scope(season, season_type)
    with conn() as c:
        rs = [dict(r) for r in c.execute(
            f"SELECT game_id,start_utc,home,away,home_score,away_score FROM games WHERE status=3 AND home_score IS NOT NULL AND away_score IS NOT NULL AND {sc} ORDER BY start_utc", sa)]
    best = {}
    for g in rs:
        d = et_date(g["start_utc"])
        g["date"] = d
        if not d:
            continue
        k = (d, frozenset((g["home"], g["away"])))
        w = (g["home_score"] + g["away_score"], g["game_id"])
        if k not in best or w > best[k][0]:
            best[k] = (w, g["game_id"])
    return [g for g in rs if g["date"] and best[(g["date"], frozenset((g["home"], g["away"])))][1] == g["game_id"]]

def _table(games):
    t = {}
    for g in games:
        for me, opp, pf, pa, home in ((g["home"], g["away"], g["home_score"], g["away_score"], True), (g["away"], g["home"], g["away_score"], g["home_score"], False)):
            r = t.setdefault(me, {"w": 0, "l": 0, "hw": 0, "hl": 0, "aw": 0, "al": 0, "pf": 0, "pa": 0, "log": []})
            win = pf > pa
            r["w" if win else "l"] += 1
            r[("h" if home else "a") + ("w" if win else "l")] += 1
            r["pf"] += pf; r["pa"] += pa
            r["log"].append({"id": g["game_id"], "date": g["date"], "opp": opp, "home": home, "us": pf, "them": pa, "win": win})
    return t

def _streak(log):
    if not log:
        return ""
    last, n = log[-1]["win"], 0
    for x in reversed(log):
        if x["win"] != last:
            break
        n += 1
    return f"{'W' if last else 'L'}{n}"

def _rec(r):
    gp = r["w"] + r["l"]
    last10 = r["log"][-10:]
    return {"w": r["w"], "l": r["l"], "pct": round(r["w"] / gp, 3) if gp else None, "home": f"{r['hw']}-{r['hl']}", "away": f"{r['aw']}-{r['al']}",
            "l10": f"{sum(x['win'] for x in last10)}-{sum(not x['win'] for x in last10)}", "streak": _streak(r["log"]),
            "ppg": round(r["pf"] / gp, 1) if gp else None, "opp_ppg": round(r["pa"] / gp, 1) if gp else None,
            "net": round((r["pf"] - r["pa"]) / gp, 1) if gp else None}

def team_page(team, season=None, season_type="regular", today=None):
    season = season or current_season()
    t = _table(_finals(season, season_type))
    mine = t.get(team) or {"w": 0, "l": 0, "hw": 0, "hl": 0, "aw": 0, "al": 0, "pf": 0, "pa": 0, "log": []}
    conf = TH.conference(team)
    order = sorted(TH.CONF[conf], key=lambda x: (-(t[x]["w"] / max(1, t[x]["w"] + t[x]["l"])) if x in t else 0, -(t[x]["w"] if x in t else 0), x))
    standings = [{"team": x, "w": t.get(x, {}).get("w", 0), "l": t.get(x, {}).get("l", 0), "streak": _streak(t[x]["log"]) if x in t else ""} for x in order]
    top = standings[0] if standings else None
    for i, s in enumerate(standings):
        s["rank"] = i + 1
        s["gb"] = ((top["w"] - s["w"]) + (s["l"] - top["l"])) / 2 if top else 0
    sc, sa = game_scope(season, season_type)
    with conn() as c:
        up = [dict(r) for r in c.execute(f"""SELECT game_id,start_utc,home,away FROM games WHERE status=1 AND (home=? OR away=?) AND {sc}
                ORDER BY start_utc LIMIT 6""", (team, team, *sa))]
    sched = [{"id": g["game_id"], "date": et_date(g["start_utc"]), "start_utc": g["start_utc"], "opp": g["away"] if g["home"] == team else g["home"], "home": g["home"] == team} for g in up]
    rank = next((s["rank"] for s in standings if s["team"] == team), None)
    return {"team": team, "season": season, "season_type": season_type, "record": _rec(mine), "conf_rank": rank,
            "standings": standings, "results": list(reversed(mine["log"][-10:])), "upcoming": sched, "history": TH.history(team)}


def schedule(team, season=None, season_type="regular"):
    """Every game of the season for one team, oldest first: finals with score and running record, then unplayed games."""
    season = season or current_season()
    fin = [g for g in _finals(season, season_type) if team in (g["home"], g["away"])]
    done_ids = {g["game_id"] for g in fin}
    done_keys = {(g["date"], frozenset((g["home"], g["away"]))) for g in fin}
    out, w, l = [], 0, 0
    for g in fin:
        home = g["home"] == team
        us, them = (g["home_score"], g["away_score"]) if home else (g["away_score"], g["home_score"])
        win = us > them
        w, l = w + win, l + (not win)
        out.append({"id": g["game_id"], "date": g["date"], "start_utc": g["start_utc"], "opp": g["away"] if home else g["home"], "home": home,
                    "status": "final", "us": us, "them": them, "win": win, "rec": f"{w}-{l}"})
    sc, sa = game_scope(season, season_type)
    with conn() as c:
        rest = [dict(r) for r in c.execute(
            f"SELECT game_id,start_utc,status,home,away FROM games WHERE status!=3 AND (home=? OR away=?) AND {sc} ORDER BY start_utc", (team, team, *sa))]
    seen = set()
    for g in rest:
        d = et_date(g["start_utc"])
        k = (d, frozenset((g["home"], g["away"])))
        if not d or k in done_keys or k in seen or g["game_id"] in done_ids:
            continue
        seen.add(k)
        out.append({"id": g["game_id"], "date": d, "start_utc": g["start_utc"], "opp": g["away"] if g["home"] == team else g["home"],
                    "home": g["home"] == team, "status": "live" if g["status"] == 2 else "upcoming"})
    out.sort(key=lambda x: (x["start_utc"] or "", x["id"]))
    return {"team": team, "season": season, "season_type": season_type, "games": out, "played": len(fin), "remaining": len(out) - len(fin)}



def flows(team, season=None, season_type="regular", points=60):
    """Lead-over-time line for each finished game of the team (its score minus the opponent's), downsampled to
    `points` evenly spaced moments. Returns {games:[{id,date,opp,home,win,us,them,min,max,series:[lead,...],secs}]}."""
    from .stints import _elapsed
    season = season or current_season()
    out = []
    fin = [g for g in _finals(season, season_type) if team in (g["home"], g["away"])]
    with conn() as c:
        for g in fin:
            rows = c.execute("SELECT period,clock,score_home,score_away FROM plays WHERE game_id=? AND score_home IS NOT NULL AND score_away IS NOT NULL ORDER BY action_number", (g["game_id"],)).fetchall()
            pts = [(0.0, 0)]
            for r in rows:
                t = _elapsed(r["period"], r["clock"])
                if t is None:
                    continue
                try:
                    h, a = int(r["score_home"]), int(r["score_away"])
                except (TypeError, ValueError):
                    continue
                pts.append((float(t), (h - a) if g["home"] == team else (a - h)))
            if len(pts) < 3:
                continue
            pts.sort(key=lambda x: x[0])
            total = pts[-1][0]
            if total <= 0:
                continue
            series, j = [], 0
            for i in range(points + 1):
                t = total * i / points
                while j + 1 < len(pts) and pts[j + 1][0] <= t:
                    j += 1
                series.append(pts[j][1])
            home = g["home"] == team
            us, them = (g["home_score"], g["away_score"]) if home else (g["away_score"], g["home_score"])
            out.append({"id": g["game_id"], "date": g["date"], "opp": g["away"] if home else g["home"], "home": home, "win": us > them,
                        "us": us, "them": them, "min": min(p[1] for p in pts), "max": max(p[1] for p in pts), "series": series, "secs": total})
    out.sort(key=lambda x: (x["date"], x["id"]))
    return {"team": team, "season": season, "season_type": season_type, "points": points, "games": out}
