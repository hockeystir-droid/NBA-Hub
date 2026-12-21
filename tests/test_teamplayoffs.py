"""python -m tests.test_teamplayoffs : a team's playoff run, series by series."""
import os, tempfile
tmp = tempfile.mkdtemp(); os.environ["DB_PATH"] = os.path.join(tmp, "t.db")
from app import teamplayoffs as TP
from fastapi.testclient import TestClient
ok = 0
def check(n, c):
    global ok
    print(("PASS " if c else "FAIL ") + n); ok += bool(c); assert c, n
def g(gid, date, matchup, wl, pts, pm): return {"GAME_ID": gid, "GAME_DATE": date, "MATCHUP": matchup, "WL": wl, "PTS": pts, "PLUS_MINUS": pm}
R = [g("0042500101", "2026-04-19", "BOS vs. MIA", "W", 110, 10), g("0042500102", "2026-04-21", "BOS vs. MIA", "W", 105, 5), g("0042500103", "2026-04-24", "BOS @ MIA", "L", 98, -4), g("0042500104", "2026-04-26", "BOS @ MIA", "W", 112, 9),
     g("0042500105", "2026-04-28", "BOS vs. MIA", "W", 120, 18),
     g("0042500211", "2026-05-05", "BOS vs. NYK", "W", 100, 3), g("0042500212", "2026-05-07", "BOS vs. NYK", "L", 90, -6), g("0042500213", "2026-05-10", "BOS @ NYK", "L", 95, -2), g("0042500214", "2026-05-12", "BOS @ NYK", "L", 88, -9),
     g("0042500215", "2026-05-14", "BOS vs. NYK", "L", 101, -3), g("junk", "x", "bad", "W", 1, 1)]
S = TP.series_from_games(R, "2025-26")
check("P1 two series in playing order with rounds read from the game id", [(x["round"], x["opp"]) for x in S] == [(1, "MIA"), (2, "NYK")] and S[0]["name"] == "First Round" and S[1]["name"] == "Conference Semifinals")
check("P2 series record and result (4-1 won, 1-4 lost)", (S[0]["w"], S[0]["l"], S[0]["status"]) == (4, 1, "won") and (S[1]["w"], S[1]["l"], S[1]["status"]) == (1, 4, "lost"))
check("P3 games: home/away, score both ways, in order", S[0]["games"][2] == {"id": "0042500103", "date": "2026-04-24", "home": False, "win": False, "us": 98, "them": 102} and [x["id"][-1] for x in S[0]["games"]] == list("12345"))
live = TP.series_from_games(R[:3], "2025-26")
check("P4 an unfinished series is live", live[0]["status"] == "live" and (live[0]["w"], live[0]["l"]) == (2, 1))
old = TP.series_from_games([g("0049800011", "1999-04-24", "BOS vs. MIA", "W", 90, 3), g("0049800012", "1999-04-26", "BOS vs. MIA", "W", 91, 4), g("0049800013", "1999-04-28", "BOS @ MIA", "W", 92, 5)], "1998-99")
check("P5 odd ids group by opponent; old best-of-5 first rounds are won at 3", old[0]["status"] == "won" and old[0]["round"] == 1 and old[0]["opp"] == "MIA")
check("P6 no data -> empty", TP.series_from_games([], "2025-26") == [] and TP.series_from_games(None, "2025-26") == [])
n = {"c": 0}
def f(abbr, season): n["c"] += 1; return S
check("P7 cached; past seasons for a month, the current one for ten minutes", TP.playoffs("BOS", "2025-26", "2026-27", now=100, fetch=f)["series"] == S and TP.playoffs("BOS", "2025-26", "2026-27", now=100 + 86400 * 20, fetch=f) and n["c"] == 1 and TP.playoffs("BOS", "2026-27", "2026-27", now=100, fetch=f) and TP.playoffs("BOS", "2026-27", "2026-27", now=100 + 700, fetch=f) and n["c"] == 3)
def boom(*a): raise RuntimeError("blocked")
check("P8 failure keeps the last copy; nothing at all is an empty list", TP.playoffs("BOS", "2025-26", "2026-27", now=100 + 90 * 86400, fetch=boom)["series"] == S and TP.playoffs("LAL", "2025-26", "2026-27", now=1, fetch=boom)["series"] == [])
import app.main as m
c = TestClient(m.app)
TP._cache["BOS|2025-26"] = {"at": 9e12, "series": S}
check("P9 /team/BOS/playoffs serves it", len(c.get("/team/BOS/playoffs?season=2025-26").json()["series"]) == 2)
check("P10 bad season is a 400, bad team a 404/400", c.get("/team/BOS/playoffs?season=junk").status_code in (400, 422) and c.get("/team/ZZZ/playoffs?season=2025-26").status_code in (400, 404))
print("ALL PASSED", ok)
