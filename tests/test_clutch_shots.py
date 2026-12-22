"""python -m tests.test_clutch_shots : /shots?with_clutch=1 marks shots taken in clutch time."""
import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
from fastapi.testclient import TestClient
import app.main as m
from app.db import conn, init_db
fails = 0
def check(n, v):
    global fails
    print(("PASS " if v else "FAIL ") + n); fails += 0 if v else 1
with TestClient(m.app) as c:
    init_db()
    with conn() as k:
        k.execute("INSERT INTO games(game_id,start_utc,status,home,away,home_score,away_score) VALUES('g1','2026-11-01T00:00:00Z',3,'BOS','MIA',100,98)")
        P = "INSERT INTO plays(game_id,action_number,period,clock,team,person_id,player,action_type,description,score_home,score_away) VALUES(?,?,?,?,?,?,?,?,?,?,?)"
        k.execute(P, ("g1", 1, 1, "PT10M00.00S", "BOS", 1, "A", "2pt", "made", 2, 0))
        k.execute(P, ("g1", 2, 4, "PT06M00.00S", "BOS", 1, "A", "2pt", "made", 90, 90))   # not clutch: more than 5:00 left
        k.execute(P, ("g1", 3, 4, "PT04M00.00S", "BOS", 1, "A", "2pt", "made", 92, 90))   # clutch (margin 0 before)
        k.execute(P, ("g1", 4, 4, "PT03M00.00S", "MIA", 2, "B", "3pt", "miss", 92, 90))   # clutch (margin 2)
        k.execute(P, ("g1", 5, 4, "PT02M00.00S", "BOS", 1, "A", "2pt", "made", 110, 90))  # margin before 2 -> still clutch itself
        k.execute(P, ("g1", 6, 4, "PT01M00.00S", "BOS", 1, "A", "2pt", "made", 112, 90))  # margin 20 before: not clutch
        S = "INSERT INTO shots(game_id,action_number,period,clock,team,person_id,player,x,y,made,is_three) VALUES(?,?,?,?,?,?,?,?,?,?,?)"
        for a, per, clk, tm, mk in [(1, 1, "PT10M00.00S", "BOS", 1), (2, 4, "PT06M00.00S", "BOS", 1), (3, 4, "PT04M00.00S", "BOS", 1), (4, 4, "PT03M00.00S", "MIA", 0), (6, 4, "PT01M00.00S", "BOS", 1)]:
            k.execute(S, ("g1", a, per, clk, tm, 1, "A", 0, 10, mk, 0))
    r = c.get("/shots?team=ALL&game_id=g1").json()
    check("S1 without the flag there is no clutch field", all(x.get("clutch") is None for x in r) and len(r) == 5)
    r = c.get("/shots?team=ALL&game_id=g1&with_clutch=1").json()
    flags = {(x["period"], x["clock"]): x["clutch"] for x in r}
    check("S2 early game and 6:00 left are not clutch", flags[(1, "PT10M00.00S")] == 0 and flags[(4, "PT06M00.00S")] == 0)
    check("S3 close play inside 5:00 is clutch, both teams", flags[(4, "PT04M00.00S")] == 1 and flags[(4, "PT03M00.00S")] == 1)
    check("S4 once the lead is over 5 it is no longer clutch", flags[(4, "PT01M00.00S")] == 0)
print("ALL PASSED" if not fails else f"{fails} FAILED"); raise SystemExit(1 if fails else 0)
