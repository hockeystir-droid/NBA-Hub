"""League averages: conversion to per-game rows, caching, failure fallback, endpoint shape. Run: PYTHONPATH=. python -m tests.test_leagueavg"""
import os, tempfile
os.environ.setdefault("DB_PATH", os.path.join(tempfile.mkdtemp(), "t.db"))
from app import leagueavg as la

ok = 0
def check(n, c):
    global ok
    print(("PASS " if c else "FAIL ") + n); ok += bool(c); assert c, n

rec = [{"PLAYER_ID": 1, "PLAYER_NAME": "A B", "TEAM_ABBREVIATION": "LAL", "GP": 10, "MIN": 300, "PTS": 250, "REB": 60, "AST": 40,
        "STL": 10, "BLK": 5, "TOV": 20, "FGM": 90, "FGA": 190, "FG3M": 30, "FG3A": 80, "FTM": 40, "FTA": 50, "PLUS_MINUS": 25},
       {"PLAYER_ID": 2, "PLAYER_NAME": "Zero", "TEAM_ABBREVIATION": "LAL", "GP": 0}]
r = la.convert(rec)
check("L1 players with 0 GP dropped", len(r) == 1)
check("L2 totals become per-game", r[0]["pts"] == 25 and r[0]["min"] == 30 and r[0]["pm"] == 2.5 and r[0]["fga"] == 19)
check("L3 shape matches LeagueRow", {"id", "name", "team", "gp", "min", "pts", "fg3a", "net", "poss"} <= set(r[0]))

calls = []
def good(s, t): calls.append(1); return r
la._cache.clear()
a = la.rows("2026-27", "regular", now=1000, fetch=good); b = la.rows("2026-27", "regular", now=2000, fetch=good)
check("L4 cached inside six hours (one fetch)", len(calls) == 1 and a == b)
la.rows("2026-27", "regular", now=1000 + la.TTL + 1, fetch=good)
check("L5 refetch after the cache expires", len(calls) == 2)
def bad(s, t): raise RuntimeError("blocked")
la._cache.clear()
for f in la._TYPES: pass
x = la.rows("2031-32", "regular", now=5, fetch=bad)
check("L6 failure returns an empty list, never raises", x == [])
n = []
def counting(s, t): n.append(1); raise RuntimeError("x")
la.rows("2031-32", "regular", now=10, fetch=counting)
check("L7 no hammering after a failure (10 min back-off)", len(n) == 0)
check("L8 stale rows served when the refresh fails", la.rows("2026-27", "regular", now=1000 + 2 * la.TTL, fetch=bad) == r)
check("L9 'all' seasons and unknown types give nothing", la.rows("all") == [] and la.rows("2026-27", "bogus") == [])

from fastapi.testclient import TestClient
from app.main import app
la._cache.clear(); la._cache[("2026-27", "regular")] = {"at": 9e12, "rows": r, "fail": 0}
c = TestClient(app).get("/league/nba?season=2026-27")
check("L10 endpoint returns the rows", c.status_code == 200 and c.json()[0]["pts"] == 25)
check("L11 endpoint validates season", TestClient(app).get("/league/nba?season=bad").status_code == 422)
print("ALL PASSED", ok)
