"""python -m tests.test_teamyears : season-by-season team history."""
import os, tempfile
tmp = tempfile.mkdtemp(); os.environ["DB_PATH"] = os.path.join(tmp, "t.db")
from app import teamyears as TY
from fastapi.testclient import TestClient
ok = 0
def check(n, c):
    global ok
    print(("PASS " if c else "FAIL ") + n); ok += bool(c); assert c, n
REC = [
 {"TEAM_CITY": "Boston", "TEAM_NAME": "Celtics", "YEAR": "2023-24", "WINS": 64, "LOSSES": 18, "CONF_RANK": 1, "CONF_COUNT": 15, "PO_WINS": 16, "PO_LOSSES": 3, "NBA_FINALS_APPEARANCE": "LEAGUE CHAMPION"},
 {"TEAM_CITY": "Boston", "TEAM_NAME": "Celtics", "YEAR": "2021-22", "WINS": 51, "LOSSES": 31, "CONF_RANK": 2, "CONF_COUNT": 15, "PO_WINS": 16, "PO_LOSSES": 8, "NBA_FINALS_APPEARANCE": "FINALS APPEARANCE"},
 {"TEAM_CITY": "Boston", "TEAM_NAME": "Celtics", "YEAR": "2022-23", "WINS": 57, "LOSSES": 25, "CONF_RANK": 2, "CONF_COUNT": 15, "PO_WINS": 11, "PO_LOSSES": 9, "NBA_FINALS_APPEARANCE": "N/A"},
 {"TEAM_CITY": "Boston", "TEAM_NAME": "Celtics", "YEAR": "2014-15", "WINS": 40, "LOSSES": 42, "CONF_RANK": 7, "CONF_COUNT": 15, "PO_WINS": 0, "PO_LOSSES": 4, "NBA_FINALS_APPEARANCE": "N/A"},
 {"TEAM_CITY": "Boston", "TEAM_NAME": "Celtics", "YEAR": "2013-14", "WINS": 25, "LOSSES": 57, "CONF_RANK": 13, "CONF_COUNT": 15, "PO_WINS": 0, "PO_LOSSES": 0, "NBA_FINALS_APPEARANCE": "N/A"},
 {"TEAM_CITY": "Seattle", "TEAM_NAME": "SuperSonics", "YEAR": "x"}, ]
r = TY.convert(REC)
check("Y1 sorted oldest first, junk rows dropped", [x["season"] for x in r] == ["2013-14", "2014-15", "2021-22", "2022-23", "2023-24"])
check("Y2 results: champion / finals / playoffs / missed", [x["result"] for x in r] == ["missed", "playoffs", "finals", "playoffs", "champion"])
check("Y3 a 0-4 sweep still counts as making the playoffs", r[1]["result"] == "playoffs" and (r[1]["po_w"], r[1]["po_l"]) == (0, 4))
check("Y4 win pct, seed, year (ending)", r[4]["pct"] == round(64 / 82, 3) and r[4]["seed"] == 1 and r[4]["year"] == 2024 and r[4]["conf_n"] == 15)
check("Y5 missing seed is None, not 0", TY.convert([{"YEAR": "2000-01", "WINS": 1, "LOSSES": 1, "CONF_RANK": 0}])[0]["seed"] is None)
calls = {"n": 0}
def f(a):
    calls["n"] += 1; return r
check("Y6 first call fetches, second uses the cache", TY.rows("BOS", now=1000, fetch=f) == r and TY.rows("BOS", now=2000, fetch=f) == r and calls["n"] == 1)
def boom(a): raise RuntimeError("blocked")
check("Y7 a stale cache is refreshed after a day", TY.rows("BOS", now=1000 + TY.TTL + 5, fetch=f) == r and calls["n"] == 2)
check("Y8 failure keeps the last good list and backs off", TY.rows("BOS", now=1000 + 3 * TY.TTL, fetch=boom) == r and TY.rows("BOS", now=1000 + 3 * TY.TTL + 10, fetch=f) == r and calls["n"] == 2)
check("Y9 no data at all is an empty list, not an error", TY.rows("ZZZ", now=5, fetch=boom) == [])
import app.main as m
c = TestClient(m.app)
TY._cache["LAL"] = {"at": 9e12, "rows": r}
check("Y10 /team/LAL/years serves the list", c.get("/team/LAL/years").json()[0]["season"] == "2013-14")
check("Y11 unknown team is a 400", c.get("/team/ZZZ/years").status_code == 400)
print("ALL PASSED", ok)
