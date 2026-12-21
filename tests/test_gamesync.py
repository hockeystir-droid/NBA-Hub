"""python -m tests.test_gamesync : Games streaks and daily results shared between devices (last change wins)."""
import os, tempfile, json
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
from fastapi.testclient import TestClient
import app.main as m
from app import gamesync as G
c = TestClient(m.app)
ok = 0
def check(n, v):
    global ok
    print(("PASS " if v else "FAIL ") + n); ok += bool(v); assert v, n
NOW = 1_800_000_000_000
S1 = json.dumps({"played": 3, "wins": 2, "streak": 2, "best": 2, "last": "2027-01-05", "bestScore": 4, "u": NOW})
check("G1 empty to start", c.get("/gamesync").json() == {})
r = G.sync(G.GameSync(changes={"s|crypto": [S1, NOW], "d|crypto|2027-01-05": [json.dumps({"done": True}), NOW + 1]}), now_ms=NOW + 10)
check("G2 first device saves a streak and a day", set(r) == {"s|crypto", "d|crypto|2027-01-05"})
r = G.sync(G.GameSync(changes={"s|crypto": [S1.replace('"streak": 2', '"streak": 3'), NOW + 100]}), now_ms=NOW + 200)
check("G3 a newer change wins", json.loads(r["s|crypto"][0])["streak"] == 3)
r = G.sync(G.GameSync(changes={"s|crypto": [S1.replace('"streak": 2', '"streak": 9'), NOW + 50]}), now_ms=NOW + 300)
check("G4 an older change does not overwrite", json.loads(r["s|crypto"][0])["streak"] == 3)
bad = {"x|crypto": ["{}", NOW], "s|a": ["{}", NOW], "d|crypto|2027-1-5": ["{}", NOW], "s|trivia": [5, NOW], "s|hilo": ["{}"], "s|word": ["{}", 0], "s|grid": ["{}", NOW + 10 * 86_400_000], "../x": ["{}", NOW], "s|cross": ["{}", True]}
r = G.sync(G.GameSync(changes=bad), now_ms=NOW + 400)
check("G5 malformed keys, values and times are ignored", set(r) == {"s|crypto", "d|crypto|2027-01-05"})
r = G.sync(G.GameSync(changes={"s|trivia": ["x" * 9000 + "\x00", NOW + 500]}), now_ms=NOW + 600)
check("G6 records are cut and NUL bytes dropped", len(r["s|trivia"][0]) == 4000 and "\x00" not in r["s|trivia"][0])
r = G.sync(G.GameSync(changes={"d|trivia|2020-01-01": ["{}", NOW + 700]}), now_ms=NOW + 800)
check("G7 old days are not kept", "d|trivia|2020-01-01" not in r)
r = c.post("/gamesync/sync", json={"changes": {"s|hilo": [S1, int(__import__("time").time() * 1000)]}})
check("G8 the HTTP endpoints work", r.status_code == 200 and "s|hilo" in r.json() and "s|hilo" in c.get("/gamesync").json())
check("G9 a bad body is rejected", c.post("/gamesync/sync", json={"changes": 5}).status_code == 422)
print(f"ALL {ok} PASSED")
