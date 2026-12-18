"""python -m tests.test_avatars : portraits for every NBA player are made on first request, then served as files."""
import os, tempfile
tmp = tempfile.mkdtemp()
os.environ["DB_PATH"] = os.path.join(tmp, "t.db"); os.environ["STATIC_DIR"] = os.path.join(tmp, "static")
from pathlib import Path
from PIL import Image
from fastapi.testclient import TestClient
import app.main as m
from app import avatars
c = TestClient(m.app)
calls = {"dl": 0, "render": 0}
def fake_dl(client, pid, raw):
    calls["dl"] += 1
    if pid == 999999: return "HTTP 404"
    if pid == 888888: raise RuntimeError("network down")
    raw.parent.mkdir(parents=True, exist_ok=True); Image.new("RGBA", (1040, 760), (200, 50, 50, 255)).save(raw); return "saved"
def fake_render(raw, out):
    calls["render"] += 1; out.parent.mkdir(parents=True, exist_ok=True); Image.new("RGBA", (256, 256), (10, 120, 60, 255)).save(out)
avatars.HOOK_FETCH, avatars.HOOK_RENDER = fake_dl, fake_render
A = Path(os.environ["STATIC_DIR"]) / "avatars"; A.mkdir(parents=True, exist_ok=True)
Image.new("RGBA", (256, 256), (1, 2, 3, 255)).save(A / "1.png")                    # demo avatar with a short id
Image.new("RGBA", (256, 256), (9, 9, 9, 255)).save(A / "1628369.png")              # an existing (hand-made / Celtics) portrait
r = c.get("/static/avatars/1.png");       assert r.status_code == 200 and r.headers["content-type"] == "image/png", "short demo id still served"
r = c.get("/static/avatars/1628369.png"); assert r.status_code == 200 and calls["dl"] == 0, "existing portraits never trigger a download"
r = c.get("/static/avatars/203999.png");  assert r.status_code == 200 and r.headers["content-type"] == "image/png" and (A / "203999.png").exists()
assert calls == {"dl": 1, "render": 1} and "max-age" in r.headers["cache-control"]
c.get("/static/avatars/203999.png");      assert calls["dl"] == 1, "second request is a plain file"
assert c.get("/static/avatars/999999.png").status_code == 404 and c.get("/static/avatars/999999.png").status_code == 404 and calls["dl"] == 2, "no-headshot players are remembered"
assert c.get("/static/avatars/888888.png").status_code == 404 and not (A / "888888.png").exists(), "a failed download leaves no file"
n = calls["dl"]; c.get("/static/avatars/888888.png"); assert calls["dl"] == n, "failures back off"
avatars._miss["888888"] = (0, 1); assert c.get("/static/avatars/888888.png").status_code == 404 and calls["dl"] == n + 1, "and are retried later"
for bad in ("abc.png", "12.png", "..%2Fsecret.png", "203999.txt", "1628369.PNG"):
    assert c.get("/static/avatars/" + bad).status_code == 404, bad
assert c.get("/static/avatars/raw/203999.png").status_code == 200, "raw headshots still reachable as plain static files"
assert avatars.ensure("12345678901") is None and avatars.ensure("../x") is None
print("avatars: on-demand portraits ok. ALL PASSED")
