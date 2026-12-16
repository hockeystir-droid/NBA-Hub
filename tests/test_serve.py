"""python -m tests.test_serve : the backend serves the full hub at / (address injected) and the small page at /lite."""
import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
from pathlib import Path
from fastapi.testclient import TestClient
import app.main as m
c = TestClient(m.app)
r = c.get("/")
assert r.status_code == 200 and "window.CELTICS_API=location.origin" in r.text and 'id="homeView"' in r.text and r.headers["cache-control"] == "no-cache"
assert r.text.index("CELTICS_API=location.origin") < r.text.index("celticsHub.api"), "injection must run before the loader"
assert 'id="view-stats"' in c.get("/lite").text and "CELTICS_API" not in c.get("/lite").text
tmp = Path(tempfile.mkdtemp()); (tmp / "index.html").write_text("<h1>lite only</h1>")
real = m.ROOT; m.ROOT = tmp
assert "lite only" in c.get("/").text                      # no hub installed: fall back to the small page
(tmp / "index.html").unlink()
assert "API Running" in c.get("/").text and c.get("/lite").status_code == 404
m.ROOT = real
print("serve routes ok. ALL PASSED")
