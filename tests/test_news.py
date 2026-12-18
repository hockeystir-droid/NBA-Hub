"""News feed: RSS parsing, hostile XML, dedupe, caching, fallback, endpoint. Run: PYTHONPATH=. python -m tests.test_news"""
import asyncio, os, tempfile
os.environ.setdefault("DB_PATH", os.path.join(tempfile.mkdtemp(), "t.db"))
from app import news as N

ok = 0
def check(n, c):
    global ok
    print(("PASS " if c else "FAIL ") + n); ok += bool(c); assert c, n

G = """<?xml version="1.0"?><rss version="2.0"><channel>
<item><title>Tatum scores 40 in win over Heat - ESPN</title><link>https://news.google.com/a1</link><pubDate>Fri, 18 Dec 2026 12:00:00 GMT</pubDate><source url="https://espn.com">ESPN</source></item>
<item><title>Celtics sign big man - The Athletic</title><link>https://news.google.com/a2</link><pubDate>Fri, 18 Dec 2026 15:00:00 GMT</pubDate></item>
<item><title>Bad link item</title><link>javascript:alert(1)</link><pubDate>Fri, 18 Dec 2026 15:00:00 GMT</pubDate></item>
<item><title></title><link>https://x.com/z</link></item>
<item><title>No date story</title><link>https://www.cbssports.com/n</link></item>
</channel></rss>"""
r = N.parse(G)
check("N1 parses items, drops bad links and empty titles", [i["title"] for i in r] == ["Tatum scores 40 in win over Heat", "Celtics sign big man", "No date story"])
check("N2 publisher split out of Google-style titles", r[0]["source"] == "ESPN" and r[1]["source"] == "The Athletic")
check("N3 time parsed, missing date is 0, source falls back to the site name", r[1]["ts"] > r[0]["ts"] and r[2]["ts"] == 0 and r[2]["source"] == "cbssports.com")
check("N4 hostile XML (entities) refused", N.parse('<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><rss><channel><item><title>&a;</title><link>https://a.com</link></item></channel></rss>') == [])
check("N5 garbage is not an error", N.parse("not xml at all") == [])
a = [{"title": "Same Story!", "url": "https://a", "source": "A", "ts": 5}, {"title": "Other", "url": "https://b", "source": "B", "ts": 9}]
b = [{"title": "same story", "url": "https://c", "source": "C", "ts": 7}]
m = N.merge([a, b])
check("N6 merge: newest first, same headline once across feeds", [i["title"] for i in m] == ["Other", "same story"] or [i["title"] for i in m] == ["Other", "Same Story!"])
check("N7 exclude hides stories already shown elsewhere", [i["title"] for i in N.merge([a], exclude=["Other"])] == ["Same Story!"])
check("N8 every team has a name and feeds", len(N.TEAM_FULL) == 30 and all(len(N.team_feeds(t)) == 2 for t in N.TEAM_FULL))

calls = []
async def fake(urls):
    calls.append(urls[0])
    if "Boston" in urls[0] or "Boston" in "".join(urls):
        return [{"title": "Celtics win", "url": "https://t1", "source": "X", "ts": 10}, {"title": "League wide news", "url": "https://t2", "source": "X", "ts": 9}]
    return [{"title": "League wide news", "url": "https://n1", "source": "Y", "ts": 11}, {"title": "Other news", "url": "https://n2", "source": "Y", "ts": 8}]
async def main():
    N._cache.clear()
    d = await N.get_news("BOS", now=1000, fetch=fake)
    check("N9 team stories first list, NBA list second", d["team_name"] == "Boston Celtics" and d["team_items"][0]["title"] == "Celtics win")
    check("N10 a story is never in both columns", not ({i["title"] for i in d["team_items"]} & {i["title"] for i in d["nba_items"]}))
    n = len(calls); await N.get_news("BOS", now=1500, fetch=fake)
    check("N11 cached for twenty minutes", len(calls) == n)
    await N.get_news("BOS", now=1000 + N.TTL + 5, fetch=fake)
    check("N12 refreshed after it expires", len(calls) > n)
    async def boom(urls): raise RuntimeError("blocked")
    d2 = await N.get_news("BOS", now=1000 + 3 * N.TTL, fetch=boom)
    check("N13 failed refresh keeps the last good stories", d2["team_items"][0]["title"] == "Celtics win")
    N._cache.clear()
    d3 = await N.get_news("MIA", now=5, fetch=boom)
    check("N14 no data yet and a blocked network gives empty lists, no error", d3["team_items"] == [] and d3["nba_items"] == [])
    c = len(calls); await N.get_news("MIA", now=6, fetch=fake)
    check("N15 no hammering a failing feed (5 minute back-off)", len(calls) == c)
asyncio.run(main())

from fastapi.testclient import TestClient
from app.main import app
N._cache.clear()
async def fk(urls): return [{"title": "T " + urls[0][-6:], "url": "https://t", "source": "S", "ts": 1}]
orig = N._fetch; N._fetch = fk
cl = TestClient(app)
r = cl.get("/news?team=bos")
check("N16 /news returns both lists", r.status_code == 200 and "team_items" in r.json() and "nba_items" in r.json())
check("N17 /news rejects unknown teams", cl.get("/news?team=XXX").status_code == 400)
N._fetch = orig
print("ALL PASSED", ok)
