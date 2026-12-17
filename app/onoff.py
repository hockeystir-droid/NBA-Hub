"""Per-game on/off rows built from stints, in the shape the front end reads:
players {pid,game,secs,pf,pa,qf,qa}, pairs {a,b,...}, lineups {lineup,...}, teams {game,...}.
secs = seconds on the floor, pf/pa = points for/against while there (exact, from play-by-play),
qf/qa = estimated possessions for/against = game possessions x (secs / game secs) (the same estimate for both)."""
import time
from collections import defaultdict
from itertools import combinations
from .config import game_scope
from .db import conn
from . import rates
from .stints import period_start, period_len

_TTL = 60
_cache: dict = {}

def _rows(sql, args=()):
    with conn() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]

def _iso(rem: int) -> str:
    return f"PT{rem // 60:02d}M{rem % 60:02d}.00S"

def _game_poss(team, where, args):
    """Possessions per game from both teams' box totals. Games with incomplete rebound data are skipped."""
    rows = _rows(f"""SELECT game_id, team, SUM(fga) fga, SUM(fgm) fgm, SUM(fta) fta, SUM(tov) tov, SUM(oreb) oreb, SUM(dreb) dreb,
                     COUNT(*) n, COUNT(oreb) n_o, COUNT(dreb) n_d FROM player_games
                     WHERE game_id IN (SELECT DISTINCT game_id FROM stints WHERE {where}) GROUP BY game_id, team""", args)
    by = defaultdict(dict)
    for r in rows:
        if r["n_o"] == r["n"] and r["n_d"] == r["n"]:
            by[r["game_id"]][r["team"]] = {k: r[k] or 0 for k in ("fga", "fgm", "fta", "tov", "oreb", "dreb")}
    out = {}
    for gid, t in by.items():
        if len(t) == 2 and team in t:
            out[gid] = rates.possessions(t[team], next(v for k, v in t.items() if k != team))
    return out

def build(team, season, season_type, game_id=None, with_stints=False):
    key = (team, season, season_type, game_id, with_stints)
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < _TTL:
        return hit[1]
    sc, sa = game_scope(season, season_type)
    where = f"team=? AND {sc}" + (" AND game_id=?" if game_id else "")
    args = [team, *sa] + ([game_id] if game_id else [])
    st = _rows(f"""SELECT game_id, seq, period, start_s, end_s, secs, pf, pa, lineup, opp_lineup FROM stints
                   WHERE {where} ORDER BY game_id, seq""", args)
    poss = _game_poss(team, where, args)
    by_game = defaultdict(list)
    for r in st:
        by_game[r["game_id"]].append(r)

    out = {"players": [], "pairs": [], "lineups": [], "teams": [], "stints": []}
    for gid, segs in by_game.items():
        game_secs = sum(s["secs"] for s in segs)
        q = poss.get(gid)
        w = q / game_secs if q and game_secs else None
        if with_stints:
            for s in segs:
                end_of_period = period_start(s["period"]) + period_len(s["period"])
                out["stints"].append({
                    "game_id": gid, "period": s["period"],
                    "start_clock": _iso(end_of_period - s["start_s"]), "end_clock": _iso(end_of_period - s["end_s"]),
                    "ids": [int(i) for i in s["lineup"].split("-") if i], "opp_ids": [int(i) for i in s["opp_lineup"].split("-") if i],
                    "pf": s["pf"], "pa": s["pa"],
                    "net_rtg": round(100 * (s["pf"] - s["pa"]) / (s["secs"] * w), 1) if w else None})
        if w is None:
            continue   # no complete box score yet (e.g. game still in progress): no possession estimate
        P, PR, L = (defaultdict(lambda: [0, 0, 0]) for _ in range(3))
        def add(d, k, s):
            v = d[k]; v[0] += s["secs"]; v[1] += s["pf"]; v[2] += s["pa"]
        for s in segs:
            ids = sorted(int(i) for i in s["lineup"].split("-") if i)
            for pid in ids:
                add(P, pid, s)
            for a, b in combinations(ids, 2):
                add(PR, (a, b), s)
            add(L, s["lineup"], s)
        mk = lambda v: {"secs": v[0], "pf": v[1], "pa": v[2], "qf": round(v[0] * w, 2), "qa": round(v[0] * w, 2)}
        out["teams"].append({"game": gid, **mk([game_secs, sum(s["pf"] for s in segs), sum(s["pa"] for s in segs)])})
        out["players"] += [{"pid": k, "game": gid, **mk(v)} for k, v in P.items()]
        out["pairs"] += [{"a": k[0], "b": k[1], "game": gid, **mk(v)} for k, v in PR.items()]
        out["lineups"] += [{"lineup": k, "game": gid, **mk(v)} for k, v in L.items()]
    _cache[key] = (time.time(), out)
    return out


def wowy(team, season, season_type, pids, game_ids=None):
    """On/off combinations for 1-4 players: one row per on/off pattern (2^k of them) that actually happened.
    Each stint is filed under the pattern of which chosen players were on the floor; minutes and points are exact
    (play-by-play), possessions are the same per-game estimate as /onoff. Deltas compare each row with the team's whole
    sample (same games). ortg/drtg/net are points per 100 possessions."""
    sc, sa = game_scope(season, season_type)
    where, args = f"team=? AND {sc}", [team, *sa]
    if game_ids:
        where += f" AND game_id IN ({','.join('?' * len(game_ids))})"; args += list(game_ids)
    st = _rows(f"SELECT game_id, secs, pf, pa, lineup FROM stints WHERE {where} ORDER BY game_id, seq", args)
    poss = _game_poss(team, where, args)
    game_secs = defaultdict(int)
    for r in st:
        game_secs[r["game_id"]] += r["secs"]
    pat = defaultdict(lambda: [0, 0, 0, 0.0])        # pattern -> secs, pf, pa, poss
    tot = [0, 0, 0, 0.0]
    for r in st:
        q = poss.get(r["game_id"])
        if not q or not game_secs[r["game_id"]]:
            continue
        w = q / game_secs[r["game_id"]]
        ids = {int(i) for i in r["lineup"].split("-") if i}
        key = tuple(1 if p in ids else 0 for p in pids)
        for v in (pat[key], tot):
            v[0] += r["secs"]; v[1] += r["pf"]; v[2] += r["pa"]; v[3] += r["secs"] * w
    rate = lambda pts, q: round(100 * pts / q, 1) if q else None
    T_o, T_d = rate(tot[1], tot[3]), rate(tot[2], tot[3])
    rows = []
    for key, (secs, pf, pa, q) in pat.items():
        o, d = rate(pf, q), rate(pa, q)
        rows.append({"on": [p for p, k in zip(pids, key) if k], "off": [p for p, k in zip(pids, key) if not k],
                     "secs": secs, "poss": round(q, 1), "pf": pf, "pa": pa, "ortg": o, "drtg": d,
                     "net": None if o is None else round(o - d, 1),
                     "d_ortg": None if o is None or T_o is None else round(o - T_o, 1),
                     "d_drtg": None if d is None or T_d is None else round(d - T_d, 1)})
    rows.sort(key=lambda r: (-len(r["on"]), -r["secs"]))
    return {"players": pids, "team": {"secs": tot[0], "poss": round(tot[3], 1), "ortg": T_o, "drtg": T_d,
                                      "net": None if T_o is None else round(T_o - T_d, 1)}, "rows": rows}
