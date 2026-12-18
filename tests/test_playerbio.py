"""python -m tests.test_playerbio : player profile (bio, career, college, honors)."""
import os, tempfile
tmp = tempfile.mkdtemp(); os.environ["DB_PATH"] = os.path.join(tmp, "t.db")
from app import playerbio as PB
from fastapi.testclient import TestClient
ok = 0
def check(n, c):
    global ok
    print(("PASS " if c else "FAIL ") + n); ok += bool(c); assert c, n
def row(sid, team, gp, pts, **k):
    d = {"SEASON_ID": sid, "TEAM_ABBREVIATION": team, "PLAYER_AGE": 22, "GP": gp, "GS": gp, "MIN": gp * 30, "FGM": 5 * gp, "FGA": 11 * gp, "FG_PCT": .455, "FG3M": gp, "FG3A": 3 * gp,
         "FG3_PCT": .333, "FTM": 3 * gp, "FTA": 4 * gp, "FT_PCT": .75, "REB": 5 * gp, "AST": 3 * gp, "STL": gp, "BLK": gp // 2, "TOV": 2 * gp, "PTS": pts * gp}
    d.update(k); return d
REG = [row("2019-20", "BOS", 70, 20), row("2018-19", "TOT", 60, 14), row("2018-19", "LAL", 20, 10), row("2018-19", "BOS", 40, 16), row("bad", "X", 1, 1)]
S = PB.seasons(REG)
check("P1 sorted oldest first, junk dropped, TOT first inside a traded season", [(x["season"], x["team"]) for x in S] == [("2018-19", "TOT"), ("2018-19", "LAL"), ("2018-19", "BOS"), ("2019-20", "BOS")])
check("P2 per-game averages from totals", S[-1]["pts"] == 20.0 and S[-1]["reb"] == 5.0 and S[-1]["min"] == 30.0 and S[-1]["fg"] == 45.5)
check("P3 true shooting is computed", S[-1]["ts"] == round(100 * 20 / (2 * (11 + .44 * 4)), 1))
check("P4 zero games does not divide by zero", PB.line({"GP": 0, "PTS": 0})["pts"] is None)
col = PB.seasons([row("2016-17", None, 35, 15, SCHOOL_NAME="Duke")], college=True)
check("P5 college rows carry the school", col[0]["school"] == "Duke" and col[0]["pts"] == 15.0)
B = PB.bio({"DISPLAY_FIRST_LAST": "Jayson Tatum", "BIRTHDATE": "1998-03-03T00:00:00", "SCHOOL": "Duke", "COUNTRY": "USA", "HEIGHT": "6-8", "WEIGHT": "210", "JERSEY": "0", "POSITION": "Forward",
            "TEAM_ABBREVIATION": "BOS", "TEAM_CITY": "Boston", "TEAM_NAME": "Celtics", "FROM_YEAR": "2017", "TO_YEAR": "2025", "SEASON_EXP": 8, "DRAFT_YEAR": "2017", "DRAFT_ROUND": "1", "DRAFT_NUMBER": "3", "ROSTERSTATUS": "Active"})
check("P6 bio: school, draft, height, active", B["school"] == "Duke" and B["draft"] == {"year": 2017, "round": 1, "pick": 3} and B["height"] == "6-8" and B["active"] and B["born"] == "1998-03-03" and B["age"] >= 26)
check("P7 undrafted and blanks", PB.bio({"DRAFT_YEAR": "Undrafted", "SCHOOL": "", "COUNTRY": "nan"})["draft"] == {"undrafted": True} and PB.bio({"SCHOOL": ""})["school"] is None and PB.bio(None) == {})
H = PB.honors([{"DESCRIPTION": "NBA Champion", "SEASON": "2023-24"}, {"DESCRIPTION": "NBA All-Star", "SEASON": "2022-23"}, {"DESCRIPTION": "NBA All-Star", "SEASON": "2023-24"},
               {"DESCRIPTION": "NBA Player of the Week", "SEASON": "2023-24"}, {"DESCRIPTION": "All-NBA", "SEASON": "2023-24"}])
check("P8 honors keep only headline awards, counted by season, in a fixed order", [(h["name"], h["n"]) for h in H] == [("NBA Champion", 1), ("All-NBA", 1), ("All-Star", 2)])
D = PB.build([{"DISPLAY_FIRST_LAST": "A B"}], {"SeasonTotalsRegularSeason": REG, "CareerTotalsRegularSeason": [row("", "", 130, 17)], "SeasonTotalsPostSeason": [], "CareerTotalsPostSeason": [],
     "SeasonTotalsCollegeSeason": [row("2016-17", None, 35, 15, SCHOOL_NAME="Duke")], "CareerTotalsCollegeSeason": [row("", None, 35, 15)]}, [])
check("P9 build: career lines, college block, empty playoffs", D["career"]["regular"]["pts"] == 17.0 and D["career"]["playoffs"] is None and D["college"]["school"] == "Duke" and D["college"]["career"]["gp"] == 35 and D["playoffs"] == [])
check("P10 no college rows -> no college block; missing pieces are skipped", PB.build(None, {"SeasonTotalsCollegeSeason": []}, None).get("college") is None and "bio" not in PB.build(None, None, None))
n = {"c": 0}
def f(pid):
    n["c"] += 1; return D
check("P11 cached for a day", PB.profile("1", now=100, fetch=f) == D and PB.profile("1", now=200, fetch=f) == D and n["c"] == 1)
def boom(pid): raise RuntimeError("blocked")
check("P12 failure keeps the last good profile; nothing at all is {}", PB.profile("1", now=100 + 3 * PB.TTL, fetch=boom) == D and PB.profile("2", now=5, fetch=boom) == {})
import app.main as m
c = TestClient(m.app)
PB._cache["77"] = {"at": 9e12, "data": D}
check("P13 /player/77/profile serves it", c.get("/player/77/profile").json()["bio"]["name"] == "A B")
check("P14 bad id is a 400", c.get("/player/abc/profile").status_code in (400, 404, 422) and c.get("/player/../profile").status_code in (400, 404))
print("ALL PASSED", ok)
