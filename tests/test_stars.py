"""python -m tests.test_stars : starred players shared between devices (last change wins)."""
import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
from fastapi.testclient import TestClient
import app.main as m
from app import stars as S
c = TestClient(m.app)
ok = 0
def check(n, v):
    global ok
    print(("PASS " if v else "FAIL ") + n); ok += bool(v); assert v, n
NOW = 1_800_000_000_000
check("A1 empty to start", c.get("/stars").json() == {})
r = S.sync(S.StarSync(changes={"1628369": [1, NOW], "203507": [1, NOW + 5]}), now_ms=NOW + 10)
check("A2 first device stars two players", r == {"1628369": [1, NOW], "203507": [1, NOW + 5]})
r = S.sync(S.StarSync(changes={"1628369": [0, NOW + 100]}), now_ms=NOW + 200)
check("A3 a newer un-star wins and stays as a tombstone", r["1628369"] == [0, NOW + 100] and r["203507"][0] == 1)
r = S.sync(S.StarSync(changes={"1628369": [1, NOW + 50]}), now_ms=NOW + 300)
check("A4 an older star from a slow device does not undo the un-star", r["1628369"] == [0, NOW + 100])
r = S.sync(S.StarSync(changes={"1628369": [1, NOW + 400]}), now_ms=NOW + 500)
check("A5 a newer star brings it back", r["1628369"] == [1, NOW + 400])
bad = {"abc": [1, NOW], "12": [2, NOW], "13": [1], "14": [1, 0], "15": [1, NOW + 10 * 86_400_000], "../x": [1, NOW], "99999999999": [1, NOW]}
r = S.sync(S.StarSync(changes=bad), now_ms=NOW + 600)
check("A6 malformed ids, flags and dates are ignored", set(r) == {"1628369", "203507"})
r = S.sync(S.StarSync(changes={}), now_ms=NOW + 700)
check("A7 an empty sync just reads", len(r) == 2)
old = S.sync(S.StarSync(changes={"777": [0, NOW]}), now_ms=NOW + 91 * 86_400_000)
check("A8 old tombstones are cleaned out", "777" not in old)
check("A9 HTTP: POST then GET agree", c.post("/stars/sync", json={"changes": {"42": [1, int(__import__("time").time() * 1000)]}}).status_code == 200 and "42" in c.get("/stars").json())
check("A10 HTTP: junk body is a 422, not a crash", c.post("/stars/sync", json={"changes": "x"}).status_code == 422)
big = {str(i): [1, NOW + i] for i in range(1001)}
check("A11 more than 1000 entries is refused", c.post("/stars/sync", json={"changes": big}).status_code == 422)
print("ALL PASSED", ok)
