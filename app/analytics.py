"""Team analytics from stored play-by-play: scoring runs, quarter fingerprint, leverage-weighted scoring."""
from .config import current_season
from .db import conn
from .stints import _elapsed
from .teams import _finals

SQL = "SELECT period,clock,team,person_id,player,score_home,score_away FROM plays WHERE game_id=? AND score_home IS NOT NULL AND score_away IS NOT NULL ORDER BY action_number"

def _iter(team, season, season_type):
    """Yield (game, side_is_home, steps) for each finished game; steps = [(elapsed, period, our, their, play_team, pid, player)] in order,
    with the running score from the team's point of view. A leading (0, 1, 0, 0) row is not included."""
    season = season or current_season()
    fin = [g for g in _finals(season, season_type) if team in (g["home"], g["away"])]
    with conn() as c:
        for g in fin:
            home = g["home"] == team
            steps = []
            for r in c.execute(SQL, (g["game_id"],)):
                t = _elapsed(r["period"], r["clock"])
                try:
                    h, a = int(r["score_home"]), int(r["score_away"])
                except (TypeError, ValueError):
                    continue
                if t is None:
                    continue
                steps.append((float(t), int(r["period"]), h if home else a, a if home else h, r["team"], r["person_id"], r["player"]))
            if len(steps) >= 3:
                yield g, home, steps

def _meta(g, home, team):
    us, them = (g["home_score"], g["away_score"]) if home else (g["away_score"], g["home_score"])
    return {"id": g["game_id"], "date": g["date"], "opp": g["away"] if home else g["home"], "home": home, "win": us > them, "us": us, "them": them}

def runs(team, season=None, season_type="regular"):
    """Biggest unanswered scoring run for and against the team in each game, plus season top lists."""
    out = []
    for g, home, steps in _iter(team, season, season_type):
        best = {"for": None, "against": None}
        po, pt, cur, start, who = 0, 0, 0, 0.0, None
        for t, per, o, th, _, _, _ in steps:
            do, dt = o - po, th - pt
            po, pt = o, th
            if (do > 0) == (dt > 0):          # nothing scored, or both changed at once (data glitch)
                continue
            side = "for" if do > 0 else "against"
            pts = do if do > 0 else dt
            if side != who:
                who, cur, start = side, 0, t
            cur += pts
            if best[side] is None or cur > best[side]["pts"]:
                best[side] = {"pts": cur, "start": round(start), "end": round(t), "period": per}
        m = _meta(g, home, team)
        m["for"], m["against"] = best["for"], best["against"]
        out.append(m)
    out.sort(key=lambda x: (x["date"], x["id"]))
    def top(k):
        return sorted([dict(x[k], id=x["id"], date=x["date"], opp=x["opp"], home=x["home"]) for x in out if x[k]], key=lambda r: -r["pts"])[:6]
    n = len(out)
    return {"team": team, "games": out, "top_for": top("for"), "top_against": top("against"),
            "avg_for": round(sum((x["for"] or {"pts": 0})["pts"] for x in out) / n, 1) if n else None,
            "avg_against": round(sum((x["against"] or {"pts": 0})["pts"] for x in out) / n, 1) if n else None}

def quarters(team, season=None, season_type="regular"):
    """Average points for / against in each quarter (overtime pooled) and how often the team leads or wins each one."""
    labels = ["Q1", "Q2", "Q3", "Q4", "OT"]
    acc = {l: {"f": 0, "a": 0, "n": 0, "won": 0, "lost": 0} for l in labels}
    games = []
    for g, home, steps in _iter(team, season, season_type):
        end = {}
        for _, per, o, th, *_ in steps:
            end[per] = (o, th)
        pers = sorted(end)
        pf, pa, row = 0, 0, {}
        ot_f = ot_a = 0
        for p in pers:
            o, th = end[p]
            f, a = o - pf, th - pa
            pf, pa = o, th
            if p <= 4:
                row[labels[p - 1]] = (f, a)
            else:
                ot_f += f; ot_a += a
        if ot_f or ot_a:
            row["OT"] = (ot_f, ot_a)
        for l, (f, a) in row.items():
            q = acc[l]; q["f"] += f; q["a"] += a; q["n"] += 1; q["won"] += f > a; q["lost"] += f < a
        games.append(dict(_meta(g, home, team), q={l: f - a for l, (f, a) in row.items()}))
    res = []
    for l in labels:
        q = acc[l]
        if q["n"]:
            res.append({"q": l, "games": q["n"], "for": round(q["f"] / q["n"], 1), "against": round(q["a"] / q["n"], 1),
                        "margin": round((q["f"] - q["a"]) / q["n"], 1), "won": q["won"], "lost": q["lost"]})
    games.sort(key=lambda x: (x["date"], x["id"]))
    return {"team": team, "quarters": res, "games": games}

def _weight(margin, frac):
    """How much a basket matters: highest when the game is close and late."""
    return (1 - min(abs(margin), 20) / 20) * (0.35 + 0.65 * frac) + 0.05

def leverage(team, season=None, season_type="regular"):
    """Each player's points, and the same points weighted by game situation (index 1.0 = an average basket for this team)."""
    pts = {}
    total_raw = total_w = 0.0
    for g, home, steps in _iter(team, season, season_type):
        last = steps[-1][0] or 1
        po = pt = 0
        for t, per, o, th, pteam, pid, name in steps:
            d = o - po
            m_before = po - pt
            po, pt = o, th
            if d <= 0 or pteam != team or pid is None:
                continue
            w = _weight(m_before, min(1.0, t / last))
            r = pts.setdefault(int(pid), {"pid": int(pid), "name": name or "", "pts": 0, "w": 0.0, "clutchish": 0})
            r["pts"] += d; r["w"] += d * w
            total_raw += d; total_w += d * w
    if not total_raw:
        return {"team": team, "players": [], "avg": None}
    k = total_raw / total_w
    rows = []
    for r in pts.values():
        if r["pts"] < 20:
            continue
        rows.append({"pid": r["pid"], "name": r["name"], "pts": r["pts"], "wpts": round(r["w"] * k, 1), "index": round(r["w"] * k / r["pts"], 2)})
    rows.sort(key=lambda r: -r["pts"])
    return {"team": team, "players": rows[:15], "avg": 1.0}
