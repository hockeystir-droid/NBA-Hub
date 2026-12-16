"""Shared fake game feed: a simulated game with second-by-second ground truth."""
import random
from app.stints import period_len

def simulate(seed):
    r = random.Random(seed)
    H, A = list(range(1, 11)), list(range(101, 111))
    onh, ona = H[:5], A[:5]
    box = {"homeTeam": {"teamId": 1, "teamTricode": "BOS", "players": [{"personId": p, "starter": "1" if p in onh else "0"} for p in H]},
           "awayTeam": {"teamId": 2, "teamTricode": "MIA", "players": [{"personId": p, "starter": "1" if p in ona else "0"} for p in A]}}
    actions, n = [], 0
    truth = {"secs": {}, "pf": {}, "pa": {}, "pairs": {}, "h": 0, "a": 0}
    sh = sa = 0
    def act(period, rem, **kw):
        nonlocal n
        n += 1
        actions.append({"actionNumber": n, "period": period, "clock": f"PT{rem // 60:02d}M{rem % 60:02d}.00S",
                        "scoreHome": str(sh), "scoreAway": str(sa), **kw})
    for period in range(1, 6):                       # 4 quarters + 1 overtime
        plen = period_len(period)
        for rem in range(plen, -1, -1):
            if rem < plen:                            # the second that just ended belongs to the lineups on court now
                for p in onh + ona:
                    truth["secs"][p] = truth["secs"].get(p, 0) + 1
                if r.random() < 0.05:                # a basket at this clock
                    pts = r.choice([1, 2, 2, 3]); home = r.random() < .5
                    if home: sh += pts; truth["h"] += pts
                    else: sa += pts; truth["a"] += pts
                    for p in onh: truth["pf" if home else "pa"][p] = truth["pf" if home else "pa"].get(p, 0) + pts
                    for p in ona: truth["pa" if home else "pf"][p] = truth["pa" if home else "pf"].get(p, 0) + pts
                    act(period, rem, actionType="2pt", teamId=1 if home else 2, personId=(onh if home else ona)[0])
            if 0 < rem < plen and r.random() < 0.04: # then substitutions at that same clock (1-3 swaps)
                for _ in range(r.randint(1, 3)):
                    on, bench, tid = ((onh, H, 1) if r.random() < .5 else (ona, A, 2))
                    out = r.choice(on); inn = r.choice([p for p in bench if p not in on])
                    on.remove(out); on.append(inn)
                    act(period, rem, actionType="substitution", subType="out", teamId=tid, personId=out)
                    act(period, rem, actionType="substitution", subType="in", teamId=tid, personId=inn)
            if rem == 0 and period < 5 and False:
                pass
        act(period, 0, actionType="period", subType="end")
    box["homeTeam"]["score"], box["awayTeam"]["score"] = sh, sa
    return actions, box, truth

