"""python -m tests.test_notes : player notes shared between devices (last edit wins)."""
import os, tempfile, time
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
from fastapi.testclient import TestClient
import app.main as m
from app import notes as N
c = TestClient(m.app)
ok = 0
def check(n, v):
    global ok
    print(("PASS " if v else "FAIL ") + n); ok += bool(v); assert v, n
NOW = 1_800_000_000_000
check("N1 empty to start", c.get("/notes").json() == {})
r = N.sync(N.NoteSync(changes={"1628369": ["Great cutter, watch his corner threes", NOW], "203507": ["Trade target?", NOW + 5]}), now_ms=NOW + 10)
check("N2 first device saves two notes", r == {"1628369": ["Great cutter, watch his corner threes", NOW], "203507": ["Trade target?", NOW + 5]})
r = N.sync(N.NoteSync(changes={"1628369": ["Updated on the phone", NOW + 100]}), now_ms=NOW + 200)
check("N3 a newer edit wins", r["1628369"] == ["Updated on the phone", NOW + 100] and r["203507"][0] == "Trade target?")
r = N.sync(N.NoteSync(changes={"1628369": ["Stale text from a slow laptop", NOW + 50]}), now_ms=NOW + 300)
check("N4 an older edit does not overwrite", r["1628369"][0] == "Updated on the phone")
r = N.sync(N.NoteSync(changes={"1628369": ["", NOW + 400]}), now_ms=NOW + 500)
check("N5 clearing a note keeps a tombstone so other devices learn of it", r["1628369"] == ["", NOW + 400])
bad = {"abc": ["x", NOW], "12": [5, NOW], "13": ["x"], "14": ["x", 0], "15": ["x", NOW + 10 * 86_400_000], "../x": ["x", NOW], "16": ["x", True], "18": ["x", 1.5]}
r = N.sync(N.NoteSync(changes=bad), now_ms=NOW + 600)
check("N6 malformed ids, text, times and shapes are ignored", set(r) == {"1628369", "203507"})
long = "x" * 5000 + "\x00"
r = N.sync(N.NoteSync(changes={"19": [long, NOW + 700]}), now_ms=NOW + 800)
check("N7 notes are cut at 2000 characters and NUL bytes dropped", len(r["19"][0]) == 2000 and "\x00" not in r["19"][0])
r = N.sync(N.NoteSync(changes={"20": ["<script>alert(1)</script> & \"quotes\" \u00e9", NOW + 900]}), now_ms=NOW + 1000)
check("N8 odd characters are stored as written (escaping is the page's job)", r["20"][0].startswith("<script>") and "\u00e9" in r["20"][0])
old = N.sync(N.NoteSync(changes={"21": ["", NOW]}), now_ms=NOW + 91 * 86_400_000)
check("N9 old tombstones are cleaned out; live notes stay", "21" not in old and "203507" in old)
many = {str(1000 + i): ["n", NOW + 91 * 86_400_000 + i] for i in range(600)}
try:
    N.NoteSync(changes=many); capped = False
except Exception:
    capped = True
check("N10 a request with more than 500 notes is refused", capped)
check("N11 HTTP: POST then GET agree", c.post("/notes/sync", json={"changes": {"42": ["hi", int(time.time() * 1000)]}}).status_code == 200 and c.get("/notes").json()["42"][0] == "hi")
check("N12 HTTP: junk body is a 422, not a crash", c.post("/notes/sync", json={"changes": "x"}).status_code == 422)
print(ok, "checks")
