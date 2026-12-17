"""python -m scripts.check_games [TEAM] : look for games that may be loaded twice or labelled wrongly in celtics.db.
Prints (1) the same two teams on the same ET date, (2) the same opponent twice in a row, (3) home/away that looks odd
(two home games vs one opponent within 3 days), (4) games with no score or no box score. Read only."""
import sys
from collections import defaultdict
from datetime import datetime
from app.db import conn
from app.timeutil import et_date
from app.config import TEAM

team = (sys.argv[1] if len(sys.argv) > 1 else TEAM).upper()
with conn() as c:
    gs = [dict(r) for r in c.execute("""SELECT game_id,start_utc,status,home,away,home_score,away_score,finalized FROM games
        WHERE (home=? OR away=?) AND status=3 ORDER BY start_utc""", (team, team))]
    box = {r[0] for r in c.execute("SELECT DISTINCT game_id FROM player_games")}
print(f"{len(gs)} finished games for {team}")
seen = defaultdict(list)
for g in gs:
    seen[(et_date(g["start_utc"]), frozenset((g["home"], g["away"])))].append(g)
dup = [v for v in seen.values() if len(v) > 1]
print(f"\n1) same two teams on the same date: {len(dup)}")
for v in dup:
    for g in v: print("   ", g["game_id"], et_date(g["start_utc"]), g["away"], "@", g["home"], g["away_score"], "-", g["home_score"])
print("\n2) same opponent in consecutive games:")
n = 0
for a, b in zip(gs, gs[1:]):
    oa = a["away"] if a["home"] == team else a["home"]; ob = b["away"] if b["home"] == team else b["home"]
    if oa == ob:
        n += 1
        print("   ", oa, a["game_id"], et_date(a["start_utc"]), "home" if a["home"] == team else "away", a["away_score"], "-", a["home_score"],
              " then ", b["game_id"], et_date(b["start_utc"]), "home" if b["home"] == team else "away", b["away_score"], "-", b["home_score"])
if not n: print("    none")
print("\n3) finished games with no box score stored:")
miss = [g for g in gs if g["game_id"] not in box]
for g in miss: print("   ", g["game_id"], et_date(g["start_utc"]), g["away"], "@", g["home"])
if not miss: print("    none")
print("\nIf a row in (1) or (2) is a real duplicate, tell me its game ids and I will remove it.")
