"""python -m tests.test_passcode : one passcode guards starred players, notes and game streaks."""
import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
os.environ.pop("SYNC_PASSCODE", None)
from fastapi.testclient import TestClient
import app.main as m
from app import passcode as P
c = TestClient(m.app)
ok = 0
def check(n, v):
    global ok
    print(("PASS " if v else "FAIL ") + n); ok += bool(v); assert v, n
GUARDED = [("get", "/stars"), ("post", "/stars/sync"), ("get", "/notes"), ("post", "/notes/sync"), ("get", "/gamesync"), ("post", "/gamesync/sync")]
def hit(method, path, headers=None):
    body = {"changes": {}} if method == "post" and "gamesync" in path or method == "post" and "notes" in path else ({"stars": {}} if method == "post" else None)
    return c.request(method.upper(), path, headers=headers or {}, json=body)
check("P1 with no passcode set, everything stays open", all(hit(*g).status_code != 401 for g in GUARDED) and c.get("/auth/status").json() == {"required": False})
os.environ["SYNC_PASSCODE"] = "hunter two"
check("P2 status says a passcode is required (and never reveals it)", c.get("/auth/status").json() == {"required": True})
check("P3 all six endpoints refuse a request with no passcode", all(hit(*g).status_code == 401 for g in GUARDED))
P._fails.clear()
check("P4 and a wrong one", all(hit(*g, headers={"X-Passcode": "nope"}).status_code == 401 for g in GUARDED[:3]))
P._fails.clear()
good = {"X-Passcode": "hunter two"}
check("P5 the right passcode opens every endpoint", all(hit(*g, headers=good).status_code != 401 for g in GUARDED))
check("P6 /auth/check accepts the right one only", c.get("/auth/check", headers=good).status_code == 200 and c.get("/auth/check").status_code == 401)
check("P7 the passcode is compared exactly (case, spaces)", c.get("/auth/check", headers={"X-Passcode": "Hunter two"}).status_code == 401 and c.get("/auth/check", headers={"X-Passcode": "hunter two "}).status_code == 401)
P._fails.clear()
t = [1000.0]; P._now = lambda: t[0]
codes = [c.get("/auth/check", headers={"X-Passcode": "x%d" % i}).status_code for i in range(P.MAX_FAILS + 2)]
check("P8 after too many wrong tries the address is locked out (429)", codes[:P.MAX_FAILS] == [401] * P.MAX_FAILS and codes[-1] == 429)
check("P9 locked out means even the right passcode is refused for now", c.get("/auth/check", headers=good).status_code == 429)
t[0] += P.WINDOW + 1
check("P10 and it clears after the window passes", c.get("/auth/check", headers=good).status_code == 200)
P._fails.clear()
r = c.get("/auth/check", headers={"X-Passcode": "x", "X-Forwarded-For": "9.9.9.9"})
for i in range(P.MAX_FAILS):
    c.get("/auth/check", headers={"X-Passcode": "x", "X-Forwarded-For": "9.9.9.9"})
check("P11 lockouts are per address: another address is unaffected", c.get("/auth/check", headers={**good, "X-Forwarded-For": "9.9.9.9"}).status_code == 429 and c.get("/auth/check", headers={**good, "X-Forwarded-For": "8.8.8.8"}).status_code == 200)
r = c.options("/stars/sync", headers={"Origin": "http://x.test", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "x-passcode,content-type"})
check("P12 the preflight allows the X-Passcode header", r.status_code == 200 and "x-passcode" in r.headers.get("access-control-allow-headers", "").lower())
os.environ.pop("SYNC_PASSCODE")
# the server does not load .env itself, so the passcode is read from the file when the environment has none
envf = os.path.join(tempfile.mkdtemp(), ".env")
P.ENV_FILE = __import__("pathlib").Path(envf)
check("P13 no .env file and no variable: open", c.get("/auth/status").json() == {"required": False})
open(envf, "w").write("OPENAI_API_KEY=abc\n# SYNC_PASSCODE=commented\nSYNC_PASSCODE=old\nSYNC_PASSCODE='from file'\n")
check("P14 a passcode in .env is honoured (last line wins, quotes stripped)", c.get("/auth/status").json() == {"required": True} and c.get("/auth/check", headers={"X-Passcode": "from file"}).status_code == 200 and c.get("/auth/check", headers={"X-Passcode": "old"}).status_code == 401)
import time as _t; _t.sleep(0.01); open(envf, "w").write("SYNC_PASSCODE=changed\n"); os.utime(envf, (_t.time() + 5, _t.time() + 5))
P._fails.clear()
check("P15 editing .env takes effect without a restart", c.get("/auth/check", headers={"X-Passcode": "changed"}).status_code == 200)
check("P16 a real environment variable wins over the file", (os.environ.__setitem__("SYNC_PASSCODE", "env-wins") or True) and c.get("/auth/check", headers={"X-Passcode": "env-wins"}).status_code == 200)
os.environ.pop("SYNC_PASSCODE")
print(f"ALL {ok} PASSED")
