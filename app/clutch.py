"""Clutch stats from stored play-by-play: the last 5 minutes of the 4th quarter or overtime with the score within 5.

A play counts as clutch when, just BEFORE it happens, the game is in period 4+ with 5:00 or less on the clock and the
margin is 5 or fewer. The running score is rebuilt from the scoring plays themselves (it only ever goes up), so a missing
or zeroed score field on a non-scoring play does not matter.
"""
import re

CLUTCH_SECS = 300
CLUTCH_MARGIN = 5

def _rem(clock):
    m = re.match(r"PT(\d+)M([\d.]+)S", clock or "")
    return int(m.group(1)) * 60 + float(m.group(2)) if m else None

def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None

def clutch_for_game(plays):
    """plays: dict rows of ONE game ordered by action_number. Returns (list of clutch plays, in_window: bool).
    Each clutch play is the original row plus 'margin_before' (home - away)."""
    ph = pa = 0
    out = []
    for p in plays:
        rem = _rem(p.get("clock"))
        per = p.get("period") or 0
        if per >= 4 and rem is not None and rem <= CLUTCH_SECS and abs(ph - pa) <= CLUTCH_MARGIN:
            out.append(dict(p, margin_before=ph - pa))
        h, a = _int(p.get("score_home")), _int(p.get("score_away"))
        if h is not None and h > ph:
            ph = h
        if a is not None and a > pa:
            pa = a
    return out

def _made(p):
    d = (p.get("description") or "").upper()
    return not d.startswith("MISS")

def summarize(games, plays_by_game, team):
    """games: rows (game_id, home, away, home_score, away_score, status). plays_by_game: {gid: [play rows]}.
    Returns {'team': {...}, 'players': [...]} for `team`."""
    tm = {"games": 0, "w": 0, "l": 0, "pf": 0, "pa": 0}
    P = {}
    for g in games:
        pl = plays_by_game.get(g["game_id"]) or []
        cl = clutch_for_game(pl)
        if not cl:
            continue
        tm["games"] += 1
        home = g["home"] == team
        us, them = (g["home_score"], g["away_score"]) if home else (g["away_score"], g["home_score"])
        if us is not None and them is not None:
            if us > them: tm["w"] += 1
            elif them > us: tm["l"] += 1
        seen = set()
        for p in cl:
            at = p.get("action_type")
            mine = p.get("team") == team
            made = _made(p)
            pts = 0
            if at in ("2pt", "3pt", "freethrow") and made:
                pts = 3 if at == "3pt" else 1 if at == "freethrow" else 2
                if mine: tm["pf"] += pts
                else: tm["pa"] += pts
            pid = p.get("person_id")
            if not mine or not pid or at in ("substitution", "period", "game"):
                continue
            r = P.setdefault(pid, {"id": pid, "name": p.get("player") or "#%s" % pid, "gp": 0, "pts": 0, "fgm": 0, "fga": 0,
                                   "tpm": 0, "tpa": 0, "ftm": 0, "fta": 0, "reb": 0, "tov": 0})
            if (pid, g["game_id"]) not in seen:
                seen.add((pid, g["game_id"])); r["gp"] += 1
            if at in ("2pt", "3pt"):
                r["fga"] += 1; r["fgm"] += made; r["pts"] += pts
                if at == "3pt":
                    r["tpa"] += 1; r["tpm"] += made
            elif at == "freethrow":
                r["fta"] += 1; r["ftm"] += made; r["pts"] += pts
            elif at == "rebound":
                r["reb"] += 1
            elif at == "turnover":
                r["tov"] += 1
    tm["net"] = tm["pf"] - tm["pa"]
    players = sorted(P.values(), key=lambda r: (-r["pts"], -r["fga"], r["name"]))
    return {"team": tm, "players": players}


_shot_cache: dict = {}

def clutch_shot_keys(c, game_ids):
    """{game_id: set(action_number)} of plays that happen in clutch time, for the given games (sqlite connection c). Finished games are cached."""
    out, todo = {}, []
    for g in game_ids:
        if g in _shot_cache:
            out[g] = _shot_cache[g]
        else:
            todo.append(g)
    for i in range(0, len(todo), 200):
        chunk = todo[i:i + 200]
        q = ",".join("?" * len(chunk))
        by = {g: [] for g in chunk}
        for r in c.execute(f"SELECT game_id,action_number,period,clock,score_home,score_away FROM plays WHERE game_id IN ({q}) ORDER BY game_id, action_number", chunk):
            by[r["game_id"]].append(dict(r))
        fin = {r["game_id"] for r in c.execute(f"SELECT game_id FROM games WHERE status=3 AND game_id IN ({q})", chunk)}
        for g, pl in by.items():
            out[g] = {p["action_number"] for p in clutch_for_game(pl)}
            if g in fin:
                _shot_cache[g] = out[g]
    return out
