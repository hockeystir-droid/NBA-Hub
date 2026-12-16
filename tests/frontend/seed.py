"""Seeds /tmp/fe.db with 12 simulated games (BOS + MIA/NYK/CHI) for the browser smoke test."""
import os, sys, random, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
LEAGUE = bool(os.environ.get("SEED_LEAGUE"))          # SEED_LEAGUE=1 -> /tmp/fe_league.db with the league slate + grid index (for smoke_league.js)
DBF, STF = ("/tmp/fe_league.db", "/tmp/fe_league_static") if LEAGUE else ("/tmp/fe.db", "/tmp/fe_static")
os.environ["DB_PATH"] = DBF; os.environ["TRACKED_TEAMS"] = "BOS,MIA,NYK,CHI"
if os.path.exists(DBF): os.remove(DBF)
from app import db
from app.stints import compute_and_save
from tests.simfeed import simulate
db.init_db()
rnd = random.Random(3)
opps = ["MIA", "NYK", "CHI"]
names = ["Alvarez", "Brooks", "Chen", "Diallo", "Evans", "Foster", "Grant", "Hughes", "Ito", "Jones"]
feeds = []
for gi in range(12):
    gid = f"002260{gi + 1:04d}"; opp = opps[gi % 3]
    actions, box, truth = simulate(gi)
    box["awayTeam"]["teamTricode"] = opp
    compute_and_save(gid, actions, box)       # opens its own connection, so run it before the big transaction
    feeds.append((gi, gid, opp, box, truth, actions))
with db.conn() as c:
    for gi, gid, opp, box, truth, actions in feeds:
        c.execute("INSERT INTO games(game_id,start_utc,status,home,away,home_score,away_score,finalized,periods) VALUES(?,?,3,'BOS',?,?,?,1,?)",
                  (gid, f"2026-11-{gi + 1:02d}T00:30:00Z", opp, box["homeTeam"]["score"], box["awayTeam"]["score"], json.dumps({"home": [30] * 4, "away": [25] * 4})))
        for side, team in (("homeTeam", "BOS"), ("awayTeam", opp)):
            for p in box[side]["players"]:
                pid = p["personId"]; sec = truth["secs"].get(pid, 0)
                if not sec: continue
                k = (pid % 100)  # skill level 1..10
                fga = int(sec / 60 * (0.28 + 0.03 * k) * (0.8 + rnd.random() * .4)); fgm = int(fga * (0.40 + 0.015 * k + rnd.random() * .06))
                fg3a = int(fga * (0.25 + rnd.random() * .2)); fg3m = int(fg3a * (0.3 + rnd.random() * .1)); fta = int(fga * (0.15 + rnd.random() * .2)); ftm = int(fta * .78)
                pts = 2 * fgm + fg3m + ftm
                c.execute("""INSERT INTO player_games(game_id,person_id,player,team,minutes,seconds,pts,reb,ast,stl,blk,tov,fgm,fga,fg3m,fg3a,ftm,fta,oreb,dreb,pm)
                             VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                          (gid, pid, f"{names[k % 10]} {team}{pid}", team, f"PT{sec // 60}M{sec % 60}.00S", sec, pts, rnd.randint(1, 3 + k // 2), rnd.randint(0, 2 + k // 3),
                           rnd.randint(0, 2), rnd.randint(0, 1 + k // 5), rnd.randint(0, 4), fgm, fga, fg3m, fg3a, ftm, fta, rnd.randint(0, 2), rnd.randint(1, 3 + k // 2),
                           truth["pf"].get(pid, 0) - truth["pa"].get(pid, 0)))
                c.execute("INSERT OR REPLACE INTO players(person_id,name,jersey,position,team) VALUES(?,?,?,?,?)", (pid, f"{names[k % 10]} {team}{pid}", str(k), "GFC"[k % 3], team))
        if gi < 2:   # play-by-play for the Game-Flow worm
            for a in actions:
                c.execute("""INSERT OR IGNORE INTO plays(game_id,action_number,period,clock,team,person_id,player,action_type,sub_type,description,score_home,score_away,lineup)
                             VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""", (gid, a["actionNumber"], a["period"], a["clock"], "BOS" if a.get("teamId") == 1 else (opp if a.get("teamId") else None),
                                                                      a.get("personId"), None, a["actionType"], a.get("subType"), "", a["scoreHome"], a["scoreAway"], ""))
        # realistic shots for the shot-chart views: zone mix, coordinates and make rates by player skill
        import math
        for pid in range(1, 11):
            skill = pid / 10
            for k in range(rnd.randint(5, 12)):
                r0 = rnd.random()
                if r0 < .30: ang, rad, three = rnd.uniform(0, math.pi), rnd.uniform(0, 35), 0                     # rim
                elif r0 < .42: ang, rad, three = rnd.uniform(.9, 2.2), rnd.uniform(45, 110), 0                    # paint
                elif r0 < .60: ang, rad, three = rnd.uniform(.35, 2.8), rnd.uniform(130, 215), 0                  # mid-range
                elif r0 < .70: ang, rad, three = rnd.choice([0.05, math.pi - 0.05]), rnd.uniform(236, 246), 1     # corner 3
                else: ang, rad, three = rnd.uniform(.5, 2.64), rnd.uniform(245, 285), 1                           # above the break
                x, y = rad * math.cos(ang), rad * math.sin(ang)
                if three and r0 < .70: x, y = (236 if x > 0 else -236), rnd.uniform(0, 80)
                p_make = (0.66 if r0 < .30 else .44 if r0 < .42 else .40 if r0 < .60 else .36 if three else .4) + (skill - .5) * .12
                c.execute("INSERT OR IGNORE INTO shots(game_id,action_number,period,clock,team,person_id,player,x,y,made,is_three,lineup,assist_id) VALUES(?,?,?,?,'BOS',?,?,?,?,?,?,'',?)",
                          (gid, pid * 100 + k, rnd.randint(1, 4), f"PT{rnd.randint(0, 11):02d}M{rnd.randint(0, 59):02d}.00S", pid, f"{names[pid % 10]} BOS{pid}", round(x, 1), round(y, 1),
                           int(rnd.random() < p_make), three, rnd.choice([None, None, (pid % 10) + 1])))
    for i, opp in enumerate(["ORL", "DET"]):
        c.execute("INSERT INTO games(game_id,start_utc,status,home,away) VALUES(?,?,1,?,?)", (f"002260{50 + i:04d}", f"2026-12-{20 + i}T00:30:00Z", "BOS" if i else opp, opp if i else "BOS"))
if LEAGUE:
    # ---- league slate for the League tab (dates are relative to the real ET date, because /league/home looks at "today") ----
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    now_et = datetime.now(ZoneInfo("America/New_York")); utc = lambda dt: dt.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
    at = lambda days, hh: now_et.replace(hour=hh, minute=0, second=0, microsecond=0) + timedelta(days=days)
    league = [  # id, when, status, home, away, hs, as, periods, tracked box?
        ("0022600901", at(0, 19), 2, "DEN", "LAL", 54, 50, None),
        ("0022600902", at(0, 22), 1, "PHX", "SAC", None, None, None),
        ("0022600903", at(-1, 19), 3, "OKC", "GSW", 120, 118, {"home": [30, 30, 30, 30], "away": [28, 30, 30, 30]}),   # untracked, no box stored
        ("0022600904", at(-1, 20), 3, "BOS", "MIA", 112, 104, {"home": [28, 25, 30, 29], "away": [22, 27, 26, 29]}),     # tracked, box stored below
        ("0022600905", at(-3, 19), 3, "DAL", "UTA", 101, 99, {"home": [25, 25, 25, 26], "away": [25, 25, 25, 24]}),
    ]
    with db.conn() as c:
        for gid, when, status, h, a, hs, as_, per in league:
            c.execute("INSERT INTO games(game_id,start_utc,status,home,away,home_score,away_score,finalized,periods,period,clock) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                      (gid, utc(when), status, h, a, hs, as_, int(status == 3), json.dumps(per) if per else None, 3 if status == 2 else None, "PT04M10.00S" if status == 2 else None))
        for pid, nm, team, pts, reb, ast, fgm, fga in ((1, "Alvarez BOS1", "BOS", 31, 11, 10, 11, 20), (2, "Brooks BOS2", "BOS", 18, 5, 3, 7, 15), (801, "Hero MIA", "MIA", 45, 6, 4, 16, 25)):
            c.execute("""INSERT OR REPLACE INTO player_games(game_id,person_id,player,team,minutes,seconds,pts,reb,ast,stl,blk,tov,fgm,fga,fg3m,fg3a,ftm,fta,oreb,dreb,pf,pm)
                         VALUES('0022600904',?,?,?,'PT34M00.00S',2040,?,?,?,1,0,2,?,?,3,8,4,5,1,?,2,5)""", (pid, nm, team, pts, reb, ast, fgm, fga, reb - 1))
            c.execute("INSERT OR REPLACE INTO players(person_id,name,jersey,position,team) VALUES(?,?,?,?,?)", (pid, nm, "1", "G", team))
    with db.conn() as c:   # a finished untracked game that already has both box scores (so the Away | Home | Both toggle has data)
        for pid, nm, team, pts in ((701, "Dallas One", "DAL", 27), (702, "Dallas Two", "DAL", 14), (711, "Utah One", "UTA", 30), (712, "Utah Two", "UTA", 9)):
            c.execute("""INSERT OR REPLACE INTO player_games(game_id,person_id,player,team,minutes,seconds,pts,reb,ast,stl,blk,tov,fgm,fga,fg3m,fg3a,ftm,fta,oreb,dreb,pf,pm)
                         VALUES('0022600905',?,?,?,'PT30M00.00S',1800,?,5,4,1,0,2,8,15,2,5,2,2,1,4,2,0)""", (pid, nm, team, pts))
            c.execute("INSERT OR REPLACE INTO players(person_id,name,jersey,position,team) VALUES(?,?,?,?,?)", (pid, nm, "1", "G", team))
    # an offline Immaculate Grid index of invented players (real teams so the team squares have answers); the real one comes from scripts/build_grid_index.py
    rg = random.Random(9); T = sorted({"ATL", "BOS", "BKN", "CHA", "CHI", "CLE", "DAL", "DEN", "DET", "GSW", "HOU", "IND", "LAC", "LAL", "MEM", "MIA", "MIL", "MIN", "NOP", "NYK", "OKC", "ORL", "PHI", "PHX", "POR", "SAC", "SAS", "TOR", "UTA", "WAS"})
    gi = []
    for i in range(900):
        stars = rg.random() < .25
        gi.append({"id": 90000 + i, "name": f"{rg.choice(['Zoran','Jalen','Marcus','Ömer','Tomás','Dario','Kofi','Ivan'])} {rg.choice(['Test','Sample','Fixture','Placeholder'])}{i}", "teams": rg.sample(T, rg.randint(1, 4)),
                   "seasons_20ppg": rg.randint(0, 6) if stars else 0, "seasons_10rpg": rg.randint(0, 4) if rg.random() < .2 else 0, "seasons_10apg": rg.randint(0, 3) if rg.random() < .1 else 0,
                   "seasons_200_3pm": rg.randint(0, 5) if rg.random() < .2 else 0, "club_50_40_90": rg.random() < .02, "career_20k_pts": stars and rg.random() < .3, "career_10k_reb": rg.random() < .03,
                   "awards": [a for a, pr in (("MVP", .02), ("DPOY", .03), ("All-NBA", .15), ("All-Star", .25)) if rg.random() < pr], "rarity_weight": round(rg.random(), 2)})
    gi[0].update(name="Ömer Diacritic", teams=["BOS"], awards=["All-Star"])   # accent folding in the search box

# static assets for the page to resolve: a real logo for BOS, avatars for a few players, no mascot (exercises the fallback)
from pathlib import Path
from PIL import Image
st = Path(STF); (st / "logos").mkdir(parents=True, exist_ok=True); (st / "avatars").mkdir(parents=True, exist_ok=True); (st / "mascots").mkdir(parents=True, exist_ok=True)
(st / "logos" / "BOS.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="4" fill="#007a33"/></svg>')
for pid in range(1, 11): Image.new("RGBA", (256, 256), (0, 122, 51, 255)).save(st / "avatars" / f"{pid}.png")
if LEAGUE:
    (st / "data").mkdir(exist_ok=True); (st / "data" / "grid_index.json").write_text(json.dumps(gi, ensure_ascii=False))
print("seeded")
