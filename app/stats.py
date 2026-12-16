"""Per-game / per-75 / per-100 rates, shooting, impact metrics and percentile ranks.

Everything is derived from the stored box scores (player_games) and shots, scoped to a season and
season type. Per-possession rates use the player's *estimated* on-court possessions:
    team possessions in the game x (player seconds / (team seconds / 5))
which is how Basketball-Reference scales per-100 stats; exact on-court possessions would need
play-by-play stint tracking.
"""
import time
from collections import defaultdict
from .config import TRACKED_TEAMS, game_scope
from .db import conn
from . import rates
from .rates import div

STAT6 = ("pts", "reb", "ast", "stl", "blk", "tov")
RIM_UNITS = 40          # shot coordinates are tenths of a foot: 40 = 4 ft from the rim center
MIN_POOL = 5            # no percentiles from a pool smaller than this
_TTL = 60
_cache: dict = {}

# (key, section, lower_is_better). Percentiles are oriented so that higher is always better.
METRICS = [(k, "per_game", k == "tov") for k in STAT6] + \
          [(k, "shooting", False) for k in ("fg_pct", "three_pct", "ft_pct", "efg_pct", "ts_pct", "rim_freq",
                                             "rim_fg_pct", "mid_freq", "mid_fg_pct", "three_rate", "ftr")] + \
          [(k, "impact", k == "tov_pct") for k in ("usg_pct", "ast_pct", "reb_pct", "tov_pct", "net_rtg", "on_off")]

def _rows(sql, args=()):
    with conn() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]

def _new_acc(name):
    z = lambda: dict.fromkeys(rates.FIELDS, 0)
    return {"name": name, "gp": 0, "rgp": 0, "sec": 0, "tot": z(), "rt": z(), "on_poss": 0.0, "used": 0.0,
            "used_den": 0.0, "ast_den": 0.0, "reb_den": 0.0, "pm": 0, "pm_poss": 0.0,
            "pm_all": 0, "shots": 0, "rim_att": 0, "rim_made": 0, "mid_att": 0, "mid_made": 0}

def _build(season, season_type):
    sc, sa = game_scope(season, season_type)
    prow = _rows(f"""SELECT game_id, person_id, player, team, seconds, pts, reb, ast, stl, blk, tov, fgm, fga,
        fg3m, fg3a, ftm, fta, oreb, dreb, pm FROM player_games WHERE {sc}""", sa)
    by_game = defaultdict(lambda: defaultdict(list))
    for r in prow:
        by_game[r["game_id"]][r["team"]].append(r)

    acc, team_tot = {}, defaultdict(lambda: {"margin": 0.0, "poss": 0.0})
    for teams in by_game.values():
        tot = {tm: rates.team_totals(rs) for tm, rs in teams.items()}
        for tm, rs in teams.items():
            opp = next((o for o in teams if o != tm), None) if len(teams) == 2 else None
            T, O = tot[tm], (tot[opp] if opp else None)
            # rate stats need both teams' rows, with offensive/defensive rebounds and minutes on every row
            ok = bool(O) and T["sec"] > 0 and O["sec"] > 0 and all(
                r["oreb"] is not None and r["dreb"] is not None and r["seconds"] for rr in teams.values() for r in rr)
            poss = rates.possessions(T, O) if ok else 0.0
            if ok:
                team_tot[tm]["margin"] += T["pts"] - O["pts"]
                team_tot[tm]["poss"] += poss
            for r in rs:
                a = acc.setdefault((r["person_id"], tm), _new_acc(r["player"]))
                a["gp"] += 1
                a["sec"] += r["seconds"] or 0
                a["pm_all"] += r["pm"] or 0
                for k in rates.FIELDS:
                    a["tot"][k] += r[k] or 0
                if not ok:
                    continue
                share = r["seconds"] / (T["sec"] / 5)           # fraction of the game on court
                a["rgp"] += 1
                a["on_poss"] += poss * share
                for k in rates.FIELDS:
                    a["rt"][k] += r[k] or 0
                a["used"] += r["fga"] + 0.44 * r["fta"] + r["tov"]
                a["used_den"] += (T["fga"] + 0.44 * T["fta"] + T["tov"]) * share
                a["ast_den"] += share * T["fgm"] - r["fgm"]
                a["reb_den"] += share * (T["reb"] + O["reb"])
                if r["pm"] is not None:
                    a["pm"] += r["pm"]
                    a["pm_poss"] += poss * share

    for s in _rows(f"SELECT person_id, team, x, y, is_three, made FROM shots WHERE {sc}", sa):
        a = acc.get((s["person_id"], s["team"]))
        if not a or s["x"] is None or s["y"] is None:
            continue
        a["shots"] += 1
        if (s["x"] ** 2 + s["y"] ** 2) ** 0.5 <= RIM_UNITS:
            a["rim_att"] += 1; a["rim_made"] += s["made"] or 0
        elif not s["is_three"]:
            a["mid_att"] += 1; a["mid_made"] += s["made"] or 0

    return [_finalize(pid, tm, a, team_tot[tm]) for (pid, tm), a in acc.items()]

def _finalize(pid, team, a, tt):
    gp, t, r = a["gp"], a["tot"], a["rt"]
    per = lambda src, k, scale: round(src[k] / a["on_poss"] * scale, 1) if a["on_poss"] else None
    net = round(a["pm"] / a["pm_poss"] * 100, 1) if a["pm_poss"] else None
    off_poss = tt["poss"] - a["pm_poss"]
    on_off = round(net - (tt["margin"] - a["pm"]) / off_poss * 100, 1) if net is not None and off_poss >= 100 else None
    return {
        "id": pid, "name": a["name"], "team": team, "gp": gp, "rate_gp": a["rgp"],
        "min": round(a["sec"] / gp / 60, 1),
        "per_game": {k: round(t[k] / gp, 1) for k in STAT6},
        "per_75": {k: per(r, k, 75) for k in STAT6},
        "per_100": {k: per(r, k, 100) for k in STAT6},
        "shooting": {
            "fg_pct": div(t["fgm"], t["fga"]), "three_pct": div(t["fg3m"], t["fg3a"]), "ft_pct": div(t["ftm"], t["fta"]),
            "efg_pct": div(t["fgm"] + 0.5 * t["fg3m"], t["fga"]), "ts_pct": div(t["pts"], 2 * (t["fga"] + 0.44 * t["fta"])),
            "rim_freq": div(a["rim_att"], a["shots"]), "rim_fg_pct": div(a["rim_made"], a["rim_att"]),
            "mid_freq": div(a["mid_att"], a["shots"]), "mid_fg_pct": div(a["mid_made"], a["mid_att"]),
            "three_rate": div(t["fg3a"], t["fga"]), "ftr": div(t["fta"], t["fga"]),
        },
        "impact": {
            "usg_pct": div(a["used"], a["used_den"]), "ast_pct": div(r["ast"], a["ast_den"]) if a["ast_den"] > 0 else None,
            "reb_pct": div(r["reb"], a["reb_den"]), "tov_pct": div(t["tov"], t["fga"] + 0.44 * t["fta"] + t["tov"]),
            "net_rtg": net, "on_off": on_off,
        },
        "_raw": {**{k: t[k] / gp for k in ("pts", "reb", "ast", "stl", "blk", "tov", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta")},
                 "min": a["sec"] / gp / 60, "pm": a["pm_all"] / gp, "poss": a["on_poss"] / a["rgp"] if a["rgp"] else None},
        "_elig": {"three_pct": t["fg3a"] / gp >= 1.0, "ft_pct": t["fta"] / gp >= 1.0,
                  "rim_fg_pct": a["rim_att"] >= 25, "mid_fg_pct": a["mid_att"] >= 25},
    }

def _table(season, season_type):
    key = (season, season_type)
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < _TTL:
        return hit[1]
    table = _build(season, season_type)
    _cache[key] = (time.time(), table)
    return table

def player_stats(team, season, season_type, min_gp=5, min_mpg=10.0, pool="tracked"):
    """Returns (items, info). team = tricode or 'ALL'. Percentiles rank a player against qualified players
    in the pool: 'tracked' = players on TRACKED_TEAMS (the whole league once you track all 30),
    'all' = every player in stored box scores (opponents then only have games against tracked teams)."""
    table = _table(season, season_type)
    in_pool = [e for e in table if pool == "all" or e["team"] in TRACKED_TEAMS]
    qual = lambda e: e["gp"] >= min_gp and e["min"] >= min_mpg
    ranked = [e for e in in_pool if qual(e)]
    values = {}
    if len(ranked) >= MIN_POOL:
        for key, sec, _ in METRICS:
            values[key] = sorted(e[sec][key] for e in ranked
                                 if e[sec].get(key) is not None and e["_elig"].get(key, True))
    if team == "ALL":
        chosen = in_pool
    elif pool == "all" or team in TRACKED_TEAMS:
        chosen = [e for e in table if e["team"] == team]
    else:
        chosen = []
    out = []
    for e in sorted(chosen, key=lambda e: -e["per_game"]["pts"]):
        pct = {}
        if values and qual(e):
            for key, sec, lower_better in METRICS:
                v = e[sec].get(key)
                if v is None or not e["_elig"].get(key, True) or not values.get(key):
                    continue
                p = rates.pct_rank(v, values[key])
                pct[key] = 100 - p if lower_better else p
        item = {k: v for k, v in e.items() if not k.startswith("_")}
        item.update(pct=pct, qualified=qual(e))
        out.append(item)
    teams = sorted({e["team"] for e in ranked})
    info = f"pool={pool}; qualified={len(ranked)}; teams={len(teams)}; min_gp={min_gp}; min_mpg={min_mpg}"
    return out, info


def league_rows(season, season_type, min_gp=1, pool="tracked"):
    """Per-game averages for every player in the pool, in the shape the front end's Stats tab expects
    (it multiplies by gp to rebuild totals). `net` = on-court net rating, `poss` = on-court possessions per game."""
    out = []
    for e in _table(season, season_type):
        if e["gp"] < min_gp or (pool != "all" and e["team"] not in TRACKED_TEAMS):
            continue
        raw = e["_raw"]
        out.append({"id": e["id"], "name": e["name"], "team": e["team"], "gp": e["gp"],
                    **{k: round(v, 3) for k, v in raw.items() if k not in ("poss",)},
                    "net": e["impact"]["net_rtg"], "poss": round(raw["poss"], 2) if raw["poss"] else None})
    return sorted(out, key=lambda r: -r["pts"])
