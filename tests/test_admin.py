"""python -m tests.test_admin : the admin endpoints (guard, status, caches, integrity)."""
import os, tempfile, json
d = tempfile.mkdtemp()
os.environ["DB_PATH"] = os.path.join(d, "t.db")
os.environ.pop("SYNC_PASSCODE", None)
from fastapi.testclient import TestClient
import app.main as m
from app import passcode, admin
passcode.ENV_FILE = os.path.join(d, "nope.env") and __import__("pathlib").Path(d) / "nope.env"
c = TestClient(m.app)
fails = 0
def check(n, v):
    global fails
    print(("PASS " if v else "FAIL ") + n); fails += 0 if v else 1
with TestClient(m.app) as c:      # runs init_db
    r = c.get("/admin/status", headers={"x-forwarded-for": "1.2.3.4"})
    check("A1 no passcode and arrives through the tunnel -> refused", r.status_code == 403)
    check("A2 TestClient is not loopback, so refused too", c.get("/admin/status").status_code == 403)
    os.environ["SYNC_PASSCODE"] = "pw"
    check("A3 passcode set, none sent -> 401", c.get("/admin/status").status_code == 401)
    H = {"x-passcode": "pw"}
    r = c.get("/admin/status", headers=H); j = r.json()
    check("A4 status ok with passcode", r.status_code == 200 and j["db"]["tables"]["games"] == 0 and j["security"]["passcode_set"] is True)
    check("A5b status has no passcode value", '"pw"' not in json.dumps(j))
    (admin.DB.parent / "pseason_1_x.json").write_text("{}"); (admin.DB.parent / "keep.json").write_text("{}")
    check("A6 cache file counted", c.get("/admin/status", headers=H).json()["caches"]["files"] == 1)
    r = c.post("/admin/clear-caches", headers=H).json()
    check("A7 clear removes cache files only", r["files_removed"] == 1 and (admin.DB.parent / "keep.json").exists() and not (admin.DB.parent / "pseason_1_x.json").exists())
    check("A8 integrity", c.post("/admin/integrity", headers=H).json()["result"] == "ok")
    check("A9 admin writes need POST", c.get("/admin/clear-caches", headers=H).status_code == 405)
print("ALL PASSED" if not fails else f"{fails} FAILED"); raise SystemExit(1 if fails else 0)
