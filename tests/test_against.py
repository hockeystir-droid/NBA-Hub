"""python -m tests.test_against : /shots?against=BOS returns the opponents' shots in BOS games."""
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
    S = "INSERT INTO shots(game_id,action_number,period,clock,team,person_id,player,x,y,made,is_three) VALUES(?,?,?,?,?,?,?,?,?,?,?)"
    with conn() as k:
        k.execute("INSERT INTO games(game_id,start_utc,status,home,away) VALUES('0022600001','2026-11-01T00:00:00Z',3,'BOS','MIA')")
        k.execute("INSERT INTO games(game_id,start_utc,status,home,away) VALUES('0022600002','2026-11-02T00:00:00Z',3,'NYK','CHI')")
        for gid, a, tm in [("0022600001", 1, "BOS"), ("0022600001", 2, "MIA"), ("0022600001", 3, "MIA"), ("0022600002", 4, "NYK")]:
            k.execute(S, (gid, a, 1, "PT10M00.00S", tm, 5, "P", 0, 10, 1, 0))
    r = c.get("/shots?against=BOS&season=2026-27").json()
    check("A1 only MIA's two shots in BOS games", len(r) == 2)
    check("A2 default stays BOS shots", len(c.get("/shots?season=2026-27").json()) == 1)
    check("A3 unknown team is 400", c.get("/shots?against=XXX").status_code == 400)
print("ALL PASSED" if not fails else f"{fails} FAILED"); raise SystemExit(1 if fails else 0)
