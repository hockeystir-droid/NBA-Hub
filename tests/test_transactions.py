"""python -m tests.test_transactions : transactions feed: shapes, classification, cleaning, caching, failure fallback, endpoint."""
import os, tempfile
from datetime import date
tmp = tempfile.mkdtemp(); os.environ["DB_PATH"] = os.path.join(tmp, "t.db")
from app import transactions as T
ok = 0
def check(name, cond, d=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f"  [{d}]" if d and not cond else ""))
    assert cond, name
    ok += 1
TODAY = date(2026, 12, 21)
cols = ["GROUP_SORT", "TRANSACTION_TYPE", "TRANSACTION_DESCRIPTION", "TRANSACTION_DATE", "TRANSACTION_ID", "TEAM_ID", "TEAM_SLUG", "PLAYER_ID", "PLAYER_SLUG"]
rows = [[1, "Signing", "Boston Celtics signed guard Jane Doe to a two-way contract.", "2026-12-20T00:00:00", 11, 1610612738, "celtics", 111, "jane-doe"],
        [2, "Trade", "Knicks traded forward Max Roe to Miami for a 2029 second-round pick.", "2026-12-19T00:00:00", 12, 1610612752, "knicks", 222, "max-roe"],
        [3, "Signing", "Miami Heat waived guard Sam Poe.", "2026-12-19T00:00:00", 13, 1610612748, "heat", 333, "sam-poe"],
        [4, "Assignment", "Boston Celtics assigned Al Moe to the Maine Celtics.", "2026-12-18T00:00:00", 14, 1610612738, "celtics", 444, "al-moe"],
        [5, "Other", "Chicago Bulls released center Bo Foe.", "2026-12-17", 15, 1610612741, "bulls", 555, "bo-foe"],
        [6, "Signing", "Old news", "2024-01-02T00:00:00", 16, 1610612738, "celtics", 1, "x"],
        [7, "Signing", "", "2026-12-16T00:00:00", 17, 1610612738, "celtics", 1, "x"],
        [8, "Signing", "No date", "", 18, 1610612738, "celtics", 1, "x"],
        [9, "Signing", "Duplicate id of 11", "2026-12-20T00:00:00", 11, 1610612738, "celtics", 111, "jane-doe"]]
IDS = {1610612738: "BOS", 1610612752: "NYK", 1610612748: "MIA", 1610612741: "CHI"}
SL = {"celtics": "BOS"}
out = T.convert({"NBA_Player_Movement": {"columns": cols, "rows": rows}}, IDS, SL, TODAY)
check("X1 keeps the 5 good rows: drops old, no description, no date and duplicate ids", [x["id"] for x in out] == ["11", "12", "13", "14", "15"], str([x["id"] for x in out]))
check("X2 newest first, date trimmed to YYYY-MM-DD", [x["date"] for x in out] == ["2026-12-20", "2026-12-19", "2026-12-19", "2026-12-18", "2026-12-17"])
check("X3 types: signing, trade, waiver (type says Signing but text says waived), assignment, release (type says Other)", [x["type"] for x in out] == ["Signing", "Trade", "Waiver", "Assignment", "Release"], str([x["type"] for x in out]))
check("X4 team from id; player id and a readable name from the slug", out[0]["team"] == "BOS" and out[0]["pid"] == 111 and out[0]["player"] == "Jane Doe")
d = [{"transaction_type": "Signing", "TRANSACTION_DESCRIPTION": "Dict row signed.", "TRANSACTION_DATE": "2026-12-01", "TEAM_SLUG": "celtics", "PLAYER_ID": 0}]
o2 = T.convert({"NBA_Player_Movement": {"rows": d}}, IDS, SL, TODAY)
check("X5 dict rows work; team falls back to the slug; player id 0 means none; missing id gets a stable one", o2[0]["team"] == "BOS" and o2[0]["pid"] is None and o2[0]["id"].startswith("2026-12-01|"))
o3 = T.convert({"resultSets": [{"headers": cols, "rowSet": rows[:2]}]}, IDS, SL, TODAY)
check("X6 the resultSets layout works too", len(o3) == 2)
check("X7 unknown shapes and garbage give an empty list, not an error", T.convert({"x": 1}, IDS, SL, TODAY) == [] and T.convert(None, IDS, SL, TODAY) == [] and T.convert("nope", IDS, SL, TODAY) == [] and T.convert({"NBA_Player_Movement": {"columns": ["a"], "rows": [[1, 2]]}}, IDS, SL, TODAY) == [])
check("X8 classification edge cases", T.kind("", "Cavaliers claimed X off waivers") == "Waiver" and T.kind("", "Lakers exercised team option on Y") == "Signing" and T.kind("", "recalled Z from the G League") == "Assignment" and T.kind("", "named a coach") == "Other")
calls = []
def fake():
    calls.append(1); return out
g = T.get(now=1000, fetch=fake)
check("X9 get returns items and fetch time", len(g["items"]) == 5 and g["fetched"] == 1000)
T.get(now=1000 + 600, fetch=fake)
check("X10 cached for 30 minutes", len(calls) == 1)
T.get(now=1000 + 2000, fetch=fake)
check("X11 refreshed after that", len(calls) == 2)
def boom():
    raise RuntimeError("down")
g = T.get(now=1000 + 9000, fetch=boom)
check("X12 a failed refresh serves the last good copy", len(g["items"]) == 5)
T._cache.clear()
g = T.get(now=2, fetch=boom)
check("X13 after a restart the copy saved on disk is used", len(g["items"]) == 5)
T._cache.clear(); os.remove(T._file())
g = T.get(now=3, fetch=boom)
check("X14 nothing saved and nothing reachable gives an empty list", g["items"] == [])
from fastapi.testclient import TestClient
from app import main
T._cache.clear(); T._fetch = lambda: out
c = TestClient(main.app)
r = c.get("/league/transactions").json()
check("X15 endpoint returns the items", len(r["items"]) == 5 and "fetched" in r)
r = c.get("/league/transactions?team=BOS&type=Signing").json()
check("X16 endpoint filters by team and type", [x["id"] for x in r["items"]] == ["11"], str(r))
r = c.get("/league/transactions?limit=2").json()
check("X17 limit trims the list", len(r["items"]) == 2 and c.get("/league/transactions?limit=0").status_code == 422)
check("X18 bad team or type is rejected", c.get("/league/transactions?team=ZZZZ").status_code == 422 and c.get("/league/transactions?type=Nope").status_code == 422)
print(ok, "checks")
