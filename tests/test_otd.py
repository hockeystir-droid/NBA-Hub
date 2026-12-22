"""python -m tests.test_otd : the slate and on-this-day views."""
import os, tempfile
os.environ["DB_PATH"] = tempfile.mktemp(suffix=".db")
from app import db, otd
from app.db import conn
db.init_db()
fails = 0
def check(n, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + n)
    fails += 0 if ok else 1
def add(gid, utc, h, a, hs, as_, st=3):
    with conn() as c:
        c.execute("INSERT INTO games(game_id,start_utc,status,home,away,home_score,away_score) VALUES(?,?,?,?,?,?,?)", (gid, utc, st, h, a, hs, as_))
add("1", "2025-12-22T00:30:00Z", "BOS", "MIA", 110, 100)     # 21 Dec ET
add("1b", "2025-12-22T00:30:00Z", "BOS", "MIA", 110, 100)    # duplicate id, same game
add("2", "2024-12-21T20:00:00Z", "NYK", "CHI", 99, 101)
add("3", "2026-12-21T20:00:00Z", "NYK", "CHI", None, None, 1)
add("4", "2026-12-22T20:00:00Z", "BOS", "MIA", None, None, 1)
with conn() as c:
    c.execute("INSERT INTO player_games(game_id,person_id,player,team,minutes,pts,reb,ast) VALUES('2',9,'A B','CHI','30:00',31,5,5),('2',8,'C D','CHI','20:00',10,1,1)")
s = otd.slate(["2025-12-21", "2026-12-21", "bad", "2026-12-22"])
check("S1 duplicates collapse, ET date used", len(s["2025-12-21"]) == 1)
check("S2 upcoming game on its date only", [g["game_id"] for g in s["2026-12-21"]] == ["3"] and [g["game_id"] for g in s["2026-12-22"]] == ["4"])
check("S3 bad date ignored", "bad" not in s)
o = otd.on_this_day("12-21", "2026-12-21")
check("O1 earlier years only, newest first", [g["date"] for g in o["games"]] == ["2025-12-21", "2024-12-21"])
check("O2 top scorer attached", o["games"][1]["top"]["pts"] == 31 and "top" not in o["games"][0])
check("O3 bad md", otd.on_this_day("xx", "2026-12-21")["games"] == [])
import fastapi.testclient as tc
from app.main import app
r = tc.TestClient(app).get("/onthisday?md=12-21&today=2026-12-21").json()
check("H1 endpoint", len(r["games"]) == 2)
check("H2 slate endpoint", len(tc.TestClient(app).get("/pool/slate?dates=2026-12-21").json()["2026-12-21"]) == 1)
print("ALL PASSED" if not fails else f"{fails} FAILED"); raise SystemExit(1 if fails else 0)
