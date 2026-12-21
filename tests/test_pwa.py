"""python -m tests.test_pwa : the install-as-an-app pieces: manifest, service worker, icons."""
import os, tempfile, json, struct
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
from pathlib import Path
from fastapi.testclient import TestClient
import app.main as m
c = TestClient(m.app)
ok = 0
def check(n, v):
    global ok
    print(("PASS " if v else "FAIL ") + n); ok += bool(v); assert v, n
r = c.get("/manifest.webmanifest")
j = r.json()
check("W1 manifest is served with the right type", r.status_code == 200 and r.headers["content-type"].startswith("application/manifest+json"))
check("W2 it has the fields an installer needs", j["name"] and j["short_name"] and j["start_url"] == "/" and j["display"] == "standalone" and j["background_color"].startswith("#") and j["theme_color"].startswith("#"))
sizes = {(i["sizes"], i["purpose"]) for i in j["icons"]}
check("W3 192, 512 and a maskable icon are listed", {("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")} <= sizes)
def png_size(b):
    return struct.unpack(">II", b[16:24])
good = True
for i in j["icons"]:
    rr = c.get(i["src"])
    w, h = png_size(rr.content) if rr.status_code == 200 else (0, 0)
    good = good and rr.status_code == 200 and f"{w}x{h}" == i["sizes"]
check("W4 every listed icon exists and is exactly the size it claims", good)
a = c.get("/static/pwa/apple-touch-icon.png")
check("W5 the iPhone home-screen icon is 180 by 180", a.status_code == 200 and png_size(a.content) == (180, 180))
r = c.get("/sw.js")
check("W6 the service worker is served from the root as JavaScript, allowed to control the whole site", r.status_code == 200 and "javascript" in r.headers["content-type"] and r.headers.get("service-worker-allowed") == "/")
src = r.text
check("W7 it never caches the API (no data paths cached, only the page and images)", "static" in src and "/stars" not in src and "/league" not in src and 'r.method !== "GET"' in src)
check("W8 the shortcut links point at real routes", all(s["url"].startswith("/#") for s in j["shortcuts"]))
html = Path(m.ROOT / "Celtics_Hub.html").read_text(encoding="utf-8")
check("W9 the page links the manifest and the iPhone icon", 'rel="manifest" href="/manifest.webmanifest"' in html and 'rel="apple-touch-icon"' in html)
print(f"ALL {ok} PASSED")
