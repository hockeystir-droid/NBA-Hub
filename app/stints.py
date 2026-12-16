"""Stints: stretches of a game where both teams' five-man units stay the same, built from play-by-play.

A stint boundary is any substitution or period change. For each stint we keep the seconds, the points
each team scored, and both lineups. /onoff turns these into per-player, per-pair and per-lineup rows.
Points are exact (running score deltas); possessions are estimated later from box-score totals.
"""
from .db import conn
from .lineups import FloorTracker
from .rates import parse_seconds

def period_start(p: int) -> int:
    return 720 * (p - 1) if p <= 4 else 2880 + 300 * (p - 5)

def period_len(p: int) -> int:
    return 720 if p <= 4 else 300

def _elapsed(p, clock):
    rem = parse_seconds(clock)
    return None if rem is None else period_start(p) + period_len(p) - rem

def _num(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None

def build_stints(actions: list[dict], box: dict) -> list[dict]:
    """actions = play-by-play feed of a *finished* game; box = its box score (starters and team ids)."""
    hid, aid = box["homeTeam"]["teamId"], box["awayTeam"]["teamId"]
    floor = FloorTracker()
    floor.seed_starters(box)
    segs: list[dict] = []
    st = {"start": 0, "period": 1, "h": 0, "a": 0}

    def flush(end):
        secs = end - st["start"]
        if secs <= 0:
            return  # zero-length (e.g. several subs at the same clock): points carry into the next stint
        if len(floor.on[hid]) == 5 and len(floor.on[aid]) == 5:
            segs.append({"seq": len(segs), "period": st["period"], "start_s": st["start"], "end_s": end, "secs": secs,
                         "home_lineup": floor.key(hid), "away_lineup": floor.key(aid), "h": st["h"], "a": st["a"]})
        st.update(start=end, h=0, a=0)

    cur_p, last_t, last_h, last_a = 1, 0, 0, 0
    for a in sorted(actions, key=lambda x: x["actionNumber"]):
        p = a.get("period") or cur_p
        if p != cur_p:
            flush(period_start(cur_p) + period_len(cur_p))
            st.update(start=period_start(p), period=p)
            cur_p, last_t = p, period_start(p)
        t = _elapsed(p, a.get("clock"))
        t = last_t if t is None else max(t, last_t)
        sh, sa = _num(a.get("scoreHome")), _num(a.get("scoreAway"))
        if sh is not None and sa is not None:
            if sh > last_h: st["h"] += sh - last_h
            if sa > last_a: st["a"] += sa - last_a
            last_h, last_a = max(sh, last_h), max(sa, last_a)
        if a.get("actionType") == "substitution":
            flush(t)
            floor.apply(a)
        last_t = t
    flush(period_start(cur_p) + period_len(cur_p))  # call only for finished games: the last period ran its full length
    return segs

def save_stints(game_id: str, segs: list[dict], home: str, away: str):
    """Two rows per stint, one from each team's point of view. Replaces any earlier rows for the game."""
    with conn() as c:
        c.execute("DELETE FROM stints WHERE game_id=?", (game_id,))
        for s in segs:
            for team, mine, theirs, pf, pa in ((home, s["home_lineup"], s["away_lineup"], s["h"], s["a"]),
                                               (away, s["away_lineup"], s["home_lineup"], s["a"], s["h"])):
                c.execute("""INSERT INTO stints(game_id,team,seq,period,start_s,end_s,secs,pf,pa,lineup,opp_lineup)
                             VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                          (game_id, team, s["seq"], s["period"], s["start_s"], s["end_s"], s["secs"], pf, pa, mine, theirs))

def compute_and_save(game_id: str, actions: list[dict], box: dict) -> int:
    segs = build_stints(actions, box)
    home, away = box["homeTeam"]["teamTricode"], box["awayTeam"]["teamTricode"]
    save_stints(game_id, segs, home, away)
    h, a = sum(s["h"] for s in segs), sum(s["a"] for s in segs)
    if (h, a) != (box["homeTeam"].get("score"), box["awayTeam"].get("score")):
        print(f"stints {game_id}: points {h}-{a} differ from final {box['homeTeam'].get('score')}-{box['awayTeam'].get('score')} "
              f"(some play-by-play rows may be missing)")
    return len(segs)
