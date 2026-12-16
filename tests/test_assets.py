"""python -m tests.test_assets : Last Game MVP, static asset hosting, logo/avatar scripts."""
import os, tempfile, json
tmp = tempfile.mkdtemp()
os.environ["DB_PATH"] = os.path.join(tmp, "t.db"); os.environ["STATIC_DIR"] = os.path.join(tmp, "static")
from pathlib import Path
import httpx
from PIL import Image, ImageDraw
from fastapi.testclient import TestClient
from app import db, config, mvp
import app.main as m
config.current_season = lambda today=None: "2026-27"; m.current_season = config.current_season
db.init_db()
STATIC = Path(os.environ["STATIC_DIR"])

# 1. Hollinger Game Score against a hand calculation
line = dict(pts=30, fgm=11, fga=20, ftm=6, fta=8, oreb=2, dreb=7, stl=2, ast=6, blk=1, pf=3, tov=2)
assert round(mvp.game_score(line), 2) == 26.8
assert round(mvp.game_score({**line, "oreb": None, "dreb": None, "reb": 9, "pf": None}), 2) == round(26.8 - 1.4 - 2.1 + 0.4 * 9 + 1.2, 2)   # fallback for old boxes
print("1 game score ok (26.8)")

# 2. MVP = best Game Score among the team's players in its latest completed game, even in a loss
def game(gid, date, status=3, home="BOS", away="MIA"):
    with db.conn() as c:
        c.execute("INSERT INTO games(game_id,start_utc,status,home,away,home_score,away_score) VALUES(?,?,?,?,?,100,110)", (gid, date, status, home, away))
def put(gid, team, pid, name, **k):
    row = dict(pts=0, reb=0, ast=0, stl=0, blk=0, tov=0, fgm=0, fga=0, ftm=0, fta=0, oreb=0, dreb=0, pf=0, pm=0, seconds=1800); row.update(k)
    with db.conn() as c:
        c.execute("""INSERT INTO player_games(game_id,person_id,player,team,minutes,seconds,pts,reb,ast,stl,blk,tov,fgm,fga,fg3m,fg3a,ftm,fta,oreb,dreb,pm,pf)
                     VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,0,0,?,?,?,?,?,?)""",
                  (gid, pid, name, team, "PT30M00.00S", row["seconds"], row["pts"], row["reb"], row["ast"], row["stl"], row["blk"], row["tov"],
                   row["fgm"], row["fga"], row["ftm"], row["fta"], row["oreb"], row["dreb"], row["pm"], row["pf"]))
game("0022600001", "2026-11-01T00:30:00Z")                        # older game, different star
put("0022600001", "BOS", 1, "Old Star", pts=50, fgm=20, fga=25, ftm=10, fta=10, dreb=5)
game("0022600002", "2026-11-03T00:30:00Z")                        # latest completed: a loss, 100-110
put("0022600002", "BOS", 2, "Volume Scorer", pts=30, fgm=11, fga=30, ftm=8, fta=10, dreb=3, tov=4)       # inefficient: 30+4.4-21-1.2+.9-4 = 9.1
put("0022600002", "BOS", 3, "Efficient Big", pts=22, fgm=9, fga=12, ftm=4, fta=4, oreb=4, dreb=9, blk=3, ast=4, pf=2, pm=-6)
put("0022600002", "MIA", 9, "Their Star", pts=45, fgm=18, fga=22, ftm=9, fta=9, dreb=8)                 # higher score, but not Boston
game("0022600099", "2026-12-20T00:00:00Z", status=1)               # scheduled, must be ignored
client = TestClient(m.app)
h = client.get("/home").json()
assert h["mvp"]["person_id"] == 3 and h["mvp"]["name"] == "Efficient Big" and h["mvp"]["game_id"] == "0022600002", h["mvp"]
assert h["mvp"]["opp"] == "MIA" and (h["mvp"]["pts"], h["mvp"]["reb"], h["mvp"]["ast"], h["mvp"]["pm"]) == (22, 0, 4, -6)
assert h["mvp"]["game_score"] == round(mvp.game_score(dict(pts=22, fgm=9, fga=12, ftm=4, fta=4, oreb=4, dreb=9, blk=3, ast=4, pf=2)), 1)
assert client.get("/home?team=MIA").json()["mvp"]["person_id"] == 9
assert client.get("/home?season_type=playoffs").json()["mvp"] is None and client.get("/home?season=2025-26").json()["mvp"] is None
print("2 /home mvp: best Game Score on the team in the latest completed game (even in a loss), per team and per season")

# 3. static hosting
(STATIC / "logos" / "BOS.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>')
Image.new("RGBA", (256, 256), (0, 128, 0, 255)).save(STATIC / "avatars" / "3.png")
r = client.get("/static/logos/BOS.svg"); assert r.status_code == 200 and "svg" in r.headers["content-type"]
r = client.get("/static/avatars/3.png"); assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.headers.get("etag")
assert client.get("/static/avatars/999.png").status_code == 404 and client.get("/static/mascots/BOS.png").status_code == 404
assert client.get("/static/../app/config.py").status_code in (404, 400) and client.get("/static/%2e%2e/app/config.py").status_code in (404, 400)
assert (STATIC / "mascots").is_dir() and (STATIC / "avatars" / "raw").is_dir()
print("3 /static serves logos and avatars, 404s cleanly, blocks path traversal")

# 4. fetch_logos
from scripts import fetch_logos
calls = []
def handler(req):
    calls.append(str(req.url))
    if "/1610612738/" in str(req.url): return httpx.Response(200, content=b'<?xml version="1.0"?><svg xmlns="x"></svg>')
    if "/1610612748/" in str(req.url): return httpx.Response(200, content=b"<html>Access Denied</html>")
    return httpx.Response(404)
with httpx.Client(transport=httpx.MockTransport(handler)) as cl:
    d = STATIC / "logos"; (d / "BOS.svg").unlink()   # test 3 left one behind
    assert fetch_logos.fetch_logo(cl, "BOS", d) == "saved" and (d / "BOS.svg").read_bytes().startswith(b"<?xml")
    assert fetch_logos.fetch_logo(cl, "BOS", d) == "exists" and len(calls) == 1
    assert fetch_logos.fetch_logo(cl, "MIA", d) == "response was not an SVG" and not (d / "MIA.svg").exists()   # error pages are never saved
    assert fetch_logos.fetch_logo(cl, "NYK", d) == "HTTP 404"
    assert fetch_logos.fetch_logo(cl, "BOS", d, force=True) == "saved" and len(calls) == 4
print("4 logo fetcher: saves real SVGs, skips existing, rejects HTML error pages")

# 5. build_avatars on a synthetic transparent headshot
from scripts import build_avatars as ba
raw = STATIC / "avatars" / "raw" / "77.png"
img = Image.new("RGBA", (1040, 760), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
dr.ellipse((220, 520, 820, 900), fill=(0, 122, 51, 255)); dr.ellipse((380, 90, 660, 470), fill=(160, 108, 76, 255)); dr.ellipse((445, 270, 485, 300), fill=(250, 250, 250, 255))
img.save(raw)
out = STATIC / "avatars" / "77.png"
ba.render_avatar(raw, out)
a = Image.open(out); assert a.size == (256, 256) and a.mode == "RGBA"
px = a.load(); assert px[2, 2][3] == 0 and px[253, 2][3] == 0, "corners stay transparent"
dark = sum(1 for y in range(256) for x in range(256) if px[x, y][3] > 200 and sum(px[x, y][:3]) < 120)
assert dark > 800, f"ink lines/outline present ({dark} dark px)"
plain = STATIC / "avatars" / "77_plain.png"; ba.render_avatar(raw, plain, skip_filter=True)
p = Image.open(plain); assert p.size == (256, 256) and p.getpixel((128, 60))[:3] == (160, 108, 76)   # skip-filter keeps the original colors
assert ba.crop_square(Image.new("RGBA", (1040, 760))).size == (760, 760)
print("5 avatar builder: 256x256 RGBA, transparent corners, ink present; --skip-filter keeps original colors")

# 6. headshot download handling + CLI end to end (mock network, temp DB roster)
png = __import__("io").BytesIO(); img.save(png, "PNG")
def hs(req):
    pid = str(req.url).rsplit("/", 1)[1].split(".")[0]
    return httpx.Response(200, content=png.getvalue(), headers={"content-type": "image/png"}) if pid in ("11", "12") else (
        httpx.Response(200, content=b"nope", headers={"content-type": "text/html"}) if pid == "13" else httpx.Response(404))
with httpx.Client(transport=httpx.MockTransport(hs)) as cl:
    r11 = STATIC / "avatars" / "raw" / "11.png"
    assert ba.download_headshot(cl, 11, r11) == "saved" and ba.download_headshot(cl, 11, r11) == "exists"
    assert ba.download_headshot(cl, 14, STATIC / "avatars" / "raw" / "14.png") == "HTTP 404"
    assert ba.download_headshot(cl, 13, STATIC / "avatars" / "raw" / "13.png") == "not an image" and not (STATIC / "avatars" / "raw" / "13.png").exists()
with db.conn() as c:
    for pid in (11, 12, 14, 77): c.execute("INSERT OR REPLACE INTO players(person_id,name,team) VALUES(?,?,'BOS')", (pid, f"P{pid}"))
hand_made = STATIC / "avatars" / "12.png"; Image.new("RGBA", (256, 256), (1, 2, 3, 255)).save(hand_made)   # a custom portrait that must survive
real_client = httpx.Client
httpx.Client = lambda **kw: real_client(transport=httpx.MockTransport(hs), **{k: v for k, v in kw.items() if k != "transport"})
try:
    assert ba.main(["--delay", "0"]) == 0
finally:
    httpx.Client = real_client
assert Image.open(STATIC / "avatars" / "11.png").size == (256, 256) and not (STATIC / "avatars" / "14.png").exists()
assert Image.open(hand_made).getpixel((5, 5)) == (1, 2, 3, 255), "existing avatars are never overwritten without --force"
print("6 avatar CLI: downloads, stylizes, skips missing headshots and non-images, never overwrites hand-made portraits")
print("ALL PASSED")
