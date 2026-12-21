"""python -m tests.test_draft : draft class feed: conversion, caching, failure fallback, endpoint."""
import os, tempfile
tmp = tempfile.mkdtemp(); os.environ["DB_PATH"] = os.path.join(tmp, "t.db")
from app import draft as D
ok = 0
def check(name, cond, d=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f"  [{d}]" if d and not cond else ""))
    assert cond, name
    ok += 1
rec = [{"PERSON_ID": 2, "PLAYER_NAME": "Second", "OVERALL_PICK": 2, "ROUND_NUMBER": 1, "ROUND_PICK": 2, "TEAM_ID": 1610612738, "ORGANIZATION": "Duke", "ORGANIZATION_TYPE": "College/University"},
       {"PERSON_ID": 1, "PLAYER_NAME": "First", "OVERALL_PICK": "1", "ROUND_NUMBER": 1, "ROUND_PICK": 1, "TEAM_ABBREVIATION": "NYK", "ORGANIZATION": None},
       {"PERSON_ID": None, "PLAYER_NAME": "Ghost", "OVERALL_PICK": 3}, {"PERSON_ID": 9, "PLAYER_NAME": "Nopick", "OVERALL_PICK": None}]
out = D.convert(rec, {1610612738: "BOS"})
check("D1 sorted by overall pick; rows without a player id or pick are dropped", [p["name"] for p in out] == ["First", "Second"])
check("D2 team comes from the abbreviation or the id map; missing school is empty", out[0]["team"] == "NYK" and out[1]["team"] == "BOS" and out[0]["from"] == "" and out[1]["from"] == "Duke")
calls = []
def fake(y):
    calls.append(y); return out
g = D.get(2023, current_year=2026, now=1000, fetch=fake)
check("D3 returns the year and its picks", g["year"] == 2023 and len(g["picks"]) == 2)
D.get(2023, current_year=2026, now=1000 + 86400 * 20, fetch=fake)
check("D4 a past draft is cached for a long time", len(calls) == 1)
D.get(2023, current_year=2026, now=1000 + 86400 * 31, fetch=fake)
check("D5 and refreshed after 30 days", len(calls) == 2)
D.get(2026, current_year=2026, now=5000, fetch=fake); D.get(2026, current_year=2026, now=5000 + 90000, fetch=fake)
check("D6 the current year draft refreshes daily", calls.count(2026) == 2)
def boom(y):
    raise RuntimeError("down")
g = D.get(2023, current_year=2026, now=1000 + 86400 * 90, fetch=boom)
check("D7 a failed refresh serves the last good copy", len(g["picks"]) == 2)
g = D.get(2010, current_year=2026, now=1, fetch=boom)
check("D8 nothing saved and nothing reachable gives an empty list, not an error", g["picks"] == [])
D._cache.clear()
g = D.get(2023, current_year=2026, now=2, fetch=boom)
check("D9 after a restart the copy saved on disk is used", len(g["picks"]) == 2)
D._cache.clear(); calls.clear()
D.get(2022, current_year=2026, now=3, fetch=lambda y: [])
check("D10 an empty answer (draft not held yet) is not cached as good", D._cache[2022].get("picks") is None)
from fastapi.testclient import TestClient
from app import main
D._cache.clear()
D._fetch = lambda y: out
c = TestClient(main.app)
r = c.get("/league/draft?year=2023").json()
check("D11 endpoint returns picks", r["year"] == 2023 and len(r["picks"]) == 2)
check("D12 endpoint rejects a bad year", c.get("/league/draft?year=abc").status_code == 422 and c.get("/league/draft?year=1800").status_code == 422)
r = c.get("/league/draft").json()
check("D13 no year means the latest draft (season start year)", r["year"] >= 2025)
print(ok, "checks")
