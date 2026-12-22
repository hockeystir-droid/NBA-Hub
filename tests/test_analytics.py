"""python -m tests.test_analytics : /team/{abbr}/runs, /quarters, /leverage from stored plays."""
import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
from fastapi.testclient import TestClient
import app.main as m
from app.db import conn, init_db
fails = 0
def check(n, v):
    global fails
    print(("PASS " if v else "FAIL ") + n); fails += 0 if v else 1
P = "INSERT INTO plays(game_id,action_number,period,clock,team,person_id,player,action_type,description,score_home,score_away) VALUES(?,?,?,?,?,?,?,?,?,?,?)"
with TestClient(m.app) as c:
    init_db()
    G = "0022500001"
    with conn() as k:
        k.execute("INSERT INTO games(game_id,start_utc,status,home,away,home_score,away_score) VALUES(?,?,3,'BOS','MIA',20,12)", (G, "2025-11-01T23:00:00Z"))
        # BOS scores 2,2,2 (run of 6) then MIA 3, then BOS 2 in Q2, MIA 3+3 in Q3, BOS 8 more in Q4 late; final 20-12? keep scores consistent:
        rows = [(1, 1, "PT11M00.00S", "BOS", 1, "A", 2, 0), (2, 1, "PT10M00.00S", "BOS", 1, "A", 4, 0), (3, 1, "PT09M00.00S", "BOS", 2, "B", 6, 0),
                (4, 1, "PT08M00.00S", "MIA", 9, "X", 6, 3), (5, 2, "PT06M00.00S", "BOS", 2, "B", 8, 3), (6, 3, "PT06M00.00S", "MIA", 9, "X", 8, 6),
                (7, 3, "PT05M00.00S", "MIA", 9, "X", 8, 9), (8, 4, "PT05M00.00S", "BOS", 1, "A", 11, 9), (9, 4, "PT01M00.00S", "BOS", 1, "A", 20, 9), (10, 4, "PT00M01.00S", "MIA", 9, "X", 20, 12)]
        for a, per, clk, tm, pid, nm, h, aw in rows:
            k.execute(P, (G, a, per, clk, tm, pid, nm, "x", "x", h, aw))
    r = c.get("/team/BOS/runs?season=2025-26").json()
    g = r["games"][0]
    check("R1 BOS best run is 12 (11-9 up to 20-9)", g["for"]["pts"] == 12)
    check("R2 MIA best run against is 6 (3+3 then 3 more = 6)", g["against"]["pts"] == 6)
    check("R3 top lists and averages", r["top_for"][0]["pts"] == 12 and r["avg_for"] == 12.0 and r["top_for"][0]["opp"] == "MIA")
    q = c.get("/team/BOS/quarters?season=2025-26").json()
    by = {x["q"]: x for x in q["quarters"]}
    check("Q1 four quarters, Q1 BOS 6 vs 3", [x["q"] for x in q["quarters"]] == ["Q1", "Q2", "Q3", "Q4"] and by["Q1"]["for"] == 6 and by["Q1"]["against"] == 3)
    check("Q2 Q3 margin: Q3 BOS 0 vs 6 => -6; Q4 BOS 12 vs 3 => +9", by["Q3"]["margin"] == -6 and by["Q4"]["margin"] == 9 and by["Q4"]["won"] == 1)
    check("Q3 per-game quarter margins listed", q["games"][0]["q"]["Q4"] == 9)
    l = c.get("/team/BOS/leverage?season=2025-26").json()
    check("L1 players under 20 points are left out", l["players"] == [] or all(p["pts"] >= 20 for p in l["players"]))
    with conn() as k:   # make A reach 20 points in a second game
        k.execute("INSERT INTO games(game_id,start_utc,status,home,away,home_score,away_score) VALUES('0022500002','2025-11-03T23:00:00Z',3,'BOS','NYK',100,98)")
        for i in range(1, 16):
            k.execute(P, ("0022500002", i, 4 if i > 8 else 1, "PT0%dM00.00S" % (9 - i % 9), "BOS", 1, "A", "x", "x", 2 * i, 2 * i - 2 if i > 8 else 0))
    l = c.get("/team/BOS/leverage?season=2025-26").json()
    p = l["players"][0] if l["players"] else {}
    check("L2 player row has pts, weighted pts and index", p.get("pid") == 1 and p["pts"] >= 20 and "wpts" in p and p["index"] > 0)
    check("L3 index is a sane ratio around 1", all(0.05 < x["index"] < 3 for x in l["players"]))
    for e in ("runs", "quarters", "leverage"):
        check("E %s unknown team 400" % e, c.get("/team/XXX/" + e).status_code == 400)
print("ALL PASSED" if not fails else f"{fails} FAILED"); raise SystemExit(1 if fails else 0)
