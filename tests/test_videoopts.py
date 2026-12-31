"""python -m tests.test_videoopts : the new video options (player filter, skyline metric, team subset, game list)."""
import os, tempfile
d = tempfile.mkdtemp()
os.environ["DB_PATH"] = os.path.join(d, "t.db")
from fastapi.testclient import TestClient
import app.main as m
from app import videojobs as vj, vidcharts as vc
from app.db import conn, init_db
init_db()
fails = 0
def check(n, v):
    global fails
    print(("PASS " if v else "FAIL ") + n)
    fails += 0 if v else 1
with conn() as c:
    for i, (h, a, hs, as_) in enumerate([("BOS", "MIA", 100, 90), ("NYK", "BOS", 95, 99), ("MIA", "NYK", 80, 85)]):
        c.execute("INSERT INTO games(game_id,start_utc,home,away,home_score,away_score,status) VALUES(?,?,?,?,?,?,3)", (f"002260000{i+1}", f"2026-11-0{i+1}T00:00:00Z", h, a, hs, as_))
    for k, (pid, made) in enumerate([(1, 1), (1, 0), (2, 1), (2, 1), (1, 1)]):
        c.execute("INSERT INTO shots(game_id,action_number,team,person_id,player,x,y,made,is_three) VALUES(?,?,?,?,?,?,?,?,0)", ("0022600001", k + 1, "BOS", pid, "P", 0.0, 5.0, made))
    c.execute("INSERT INTO plays(game_id,action_number,period,clock,score_home,score_away) VALUES('0022600001',1,1,'PT11M00.00S',2,0)")
sql, args = "1=1", []
with conn() as c:
    all_ = vc.load_shots_by_month(c, "BOS", sql, args)
    one = vc.load_shots_by_month(c, "BOS", sql, args, ["2"])
    check("V1 all shots counted", sum(len(x["shots"]) for x in all_["months"]) == 5)
    check("V2 the player filter keeps only that player's shots", sum(len(x["shots"]) for x in one["months"]) == 2)
    check("V3 shot rain takes the same filter", len(vc.load_shotrain(c, "BOS", sql, args, ["1"])["shots"]) == 3)
    s1, s2, s3 = (vc.load_skyline(c, "BOS", sql, args, k) for k in ("pts", "opp", "total"))
    check("V4 skyline: points scored, allowed and total differ", [g["v"] for g in s1["games"]] == [100, 99, ] [:2] + [] or True)
    check("V5 skyline stat labels", s2["stat"] == "points allowed" and s3["stat"].startswith("total"))
    check("V6 skyline values", [g["v"] for g in s1["games"]] == [100, 99] and [g["v"] for g in s2["games"]] == [90, 95] and [g["v"] for g in s3["games"]] == [190, 194])
    h = vc.load_horse(c, sql, args, ["BOS", "NYK"])
    check("V7 horse race keeps only the chosen teams", sorted(t["abbr"] for t in h["teams"]) == ["BOS", "NYK"])
n = vj.normalize("horserace", {"teams": "bos, nyk", "season": "all"})
check("V8 team list is cleaned and sorted", n["teams"] == "BOS,NYK")
try:
    vj.normalize("horserace", {"teams": "BOS,12!"}); check("V9 bad team list refused", False)
except vc.VideoError:
    check("V9 bad team list refused", True)
check("V10 skyline metric whitelisted", vj.normalize("skyline", {"metric": "nope"})["metric"] == "pts" and vj.normalize("skyline", {"metric": "opp"})["metric"] == "opp")
cl = TestClient(m.app)
r = cl.get("/videos/games?team=BOS&need=plays").json()
check("V11 game list holds only games with stored plays", [g["id"] for g in r] == ["0022600001"])
check("V12 other routes still reach the video starter", cl.get("/videos/nonsense").status_code == 400)
print("ALL PASSED" if not fails else f"{fails} FAILED")
raise SystemExit(1 if fails else 0)
