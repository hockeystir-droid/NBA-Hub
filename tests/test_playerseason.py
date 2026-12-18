"""python -m tests.test_playerseason : any player's game log and shots, converted to the shapes the Celtics pages use."""
import os, tempfile
tmp = tempfile.mkdtemp(); os.environ["DB_PATH"] = os.path.join(tmp, "t.db")
from app import playerseason as PS
from fastapi.testclient import TestClient
ok = 0
def check(n, c):
    global ok
    print(("PASS " if c else "FAIL ") + n); ok += bool(c); assert c, n
def g(gid, date, matchup, wl, mn, pts):
    return {"Game_ID": gid, "GAME_DATE": date, "MATCHUP": matchup, "WL": wl, "MIN": mn, "PTS": pts, "REB": 5, "AST": 4, "STL": 1, "BLK": 0, "TOV": 2, "FGM": 8, "FGA": 17, "FG3M": 2, "FG3A": 6, "FTM": 3, "FTA": 4, "PLUS_MINUS": -4}
LOG = [g("0022500101", "DEC 14, 2025", "MIA vs. NYK", "W", 33, 28), g("0022500090", "DEC 10, 2025", "MIA @ BOS", "L", "31:30", 19), g("x", "bad", "MIA @ BOS", "W", 1, 1), g("0022500080", "DEC 08, 2025", "garbage", "W", 1, 1)]
games, rows = PS.games_and_rows(LOG, {"0022500101": ("MIA", "NYK", 110, 104)})
check("S1 bad rows dropped, games sorted oldest first", [x["id"] for x in games] == ["0022500090", "0022500101"])
check("S2 home/away, opponent, win from the matchup text", games[1]["home"] and games[1]["opp"] == "NYK" and games[1]["win"] and not games[0]["home"] and games[0]["opp"] == "BOS" and not games[0]["win"])
check("S3 score is oriented to the player's team when the league store has it, else None", (games[1]["us"], games[1]["them"]) == (110, 104) and games[0]["us"] is None)
check("S4 box rows use the Celtics page keys; minutes accept 31:30", rows[1]["min"] == 33 and abs(rows[0]["min"] - 31.5) < .01 and rows[1]["pts"] == 28 and rows[1]["fg3a"] == 6 and rows[1]["pm"] == -4)
sh = PS.shots([{"LOC_X": -120, "LOC_Y": 80, "SHOT_MADE_FLAG": 1, "SHOT_TYPE": "3PT Field Goal", "PERIOD": 2, "MINUTES_REMAINING": 5, "SECONDS_REMAINING": 7, "GAME_ID": "0022500101", "GAME_EVENT_ID": 44},
               {"LOC_X": 0, "LOC_Y": 5, "SHOT_MADE_FLAG": 0, "SHOT_TYPE": "2PT Field Goal", "PERIOD": 1, "MINUTES_REMAINING": 11, "SECONDS_REMAINING": 0, "GAME_ID": "0022500101"}, {"LOC_X": None}, {"LOC_X": "a", "LOC_Y": 1}])
check("S5 shots: coordinates, made, three, period, clock; junk dropped", len(sh) == 2 and sh[0] == {"x": -120.0, "y": 80.0, "made": 1, "is_three": 1, "period": 2, "clock": "5:07", "game_id": "0022500101", "seq": 44} and sh[1]["is_three"] == 0 and sh[1]["clock"] == "11:00")
n = {"c": 0}
def f(pid, season, t):
    n["c"] += 1; return {"games": games, "rows": rows, "shots": sh}
check("S6 cached for an hour per player and season", PS.season_data("5", "2025-26", now=100, fetch=f)["shots"] == sh and PS.season_data("5", "2025-26", now=200, fetch=f) and n["c"] == 1 and PS.season_data("5", "2024-25", now=200, fetch=f) and n["c"] == 2)
def boom(*a): raise RuntimeError("blocked")
check("S7 failure keeps the last good data; nothing at all is {}", PS.season_data("5", "2025-26", now=100 + 3 * PS.TTL, fetch=boom)["games"] == games and PS.season_data("6", "2025-26", now=5, fetch=boom) == {})
check("S8 a partial answer (game log only) is still served", PS.season_data("7", "2025-26", now=1, fetch=lambda *a: {"games": games, "rows": rows}).get("games") == games)
import app.main as m
c = TestClient(m.app)
PS._cache["88|2025-26|Regular Season"] = {"at": 9e12, "data": {"games": games, "rows": rows, "shots": sh}}
check("S9 /player/88/season serves it", len(c.get("/player/88/season?season=2025-26").json()["shots"]) == 2)
check("S10 bad id or season is a 400", c.get("/player/abc/season").status_code == 400 and c.get("/player/5/season?season=junk").status_code == 400)
print("ALL PASSED", ok)
