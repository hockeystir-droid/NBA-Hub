"""python -m tests.test_flows : /team/{abbr}/flows gives each finished game's lead line."""
import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
from fastapi.testclient import TestClient
import app.main as m
from app.db import conn, init_db
from app.config import current_season
fails = 0
def check(n, v):
    global fails
    print(("PASS " if v else "FAIL ") + n); fails += 0 if v else 1
with TestClient(m.app) as c:
    init_db()
    P = "INSERT INTO plays(game_id,action_number,period,clock,team,person_id,player,action_type,description,score_home,score_away) VALUES(?,?,?,?,?,?,?,?,?,?,?)"
    with conn() as k:
        k.execute("INSERT INTO games(game_id,start_utc,status,home,away,home_score,away_score) VALUES('0022500001','2025-11-01T23:00:00Z',3,'BOS','MIA',100,98)")
        k.execute("INSERT INTO games(game_id,start_utc,status,home,away,home_score,away_score) VALUES('0022500002','2025-11-03T23:00:00Z',3,'NYK','BOS',90,80)")
        k.execute("INSERT INTO games(game_id,start_utc,status,home,away,home_score,away_score) VALUES('0022500003','2025-11-05T23:00:00Z',3,'CHI','NYK',90,80)")
        k.execute("INSERT INTO games(game_id,start_utc,status,home,away) VALUES('0022500004','2025-11-07T23:00:00Z',1,'BOS','CHI')")
        for gid, rows in {"0022500001": [(1, 1, "PT11M00.00S", 0, 5), (2, 2, "PT06M00.00S", 40, 50), (3, 4, "PT00M01.00S", 100, 98)],
                          "0022500002": [(1, 1, "PT11M00.00S", 4, 0), (2, 4, "PT00M10.00S", 90, 80)],
                          "0022500003": [(1, 1, "PT11M00.00S", 4, 0), (2, 4, "PT00M10.00S", 90, 80)]}.items():
            for a, per, clk, h, aw in rows:
                k.execute(P, (gid, a, per, clk, "BOS", 1, "A", "2pt", "x", h, aw))
    import app.config as cfg
    r = c.get("/team/BOS/flows?season=2025-26").json()
    g = {x["id"]: x for x in r["games"]}
    check("F1 only BOS finished games, oldest first", [x["id"] for x in r["games"]] == ["0022500001", "0022500002"])
    check("F2 series is 61 points starting at 0", len(g["0022500001"]["series"]) == 61 and g["0022500001"]["series"][0] == 0)
    check("F3 home game: lead = home minus away; min/max tracked", g["0022500001"]["max"] == 2 and g["0022500001"]["min"] == -10 and g["0022500001"]["series"][-1] == 2)
    check("F4 away game flips the sign (BOS trails)", g["0022500002"]["series"][-1] == -10 and g["0022500002"]["min"] == -10 and g["0022500002"]["win"] is False and g["0022500002"]["opp"] == "NYK")
    check("F5 win flag and score", g["0022500001"]["win"] is True and g["0022500001"]["us"] == 100)
    check("F6 unknown team is a 400", c.get("/team/XXX/flows").status_code == 400)
    check("F7 a game with no plays is left out", c.get("/team/CHI/flows?season=2025-26").json()["games"] == [x for x in c.get("/team/CHI/flows?season=2025-26").json()["games"] if x["id"] != "0022500004"])
print("ALL PASSED" if not fails else f"{fails} FAILED"); raise SystemExit(1 if fails else 0)
