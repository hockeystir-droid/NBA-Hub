"""News headlines: stories about one team, plus general NBA headlines. No account or key needed.

Sources are public RSS feeds (Google News search for a team, ESPN and Google News for the league). Each list tries its
feeds in order and keeps whichever answers. Results are cached for 20 minutes; if a refresh fails the last good list is
served, so a flaky network never empties the page. Only title, link, publisher and time are kept (headline + link out)."""
import asyncio, re, time
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus, urlparse
import xml.etree.ElementTree as ET
import httpx

TTL = 20 * 60
RETRY = 5 * 60
MAX_BYTES = 2_000_000
UA = "Mozilla/5.0 (compatible; CelticsHub/1.0; personal dashboard)"

TEAM_FULL = {"ATL": "Atlanta Hawks", "BOS": "Boston Celtics", "BKN": "Brooklyn Nets", "CHA": "Charlotte Hornets", "CHI": "Chicago Bulls",
    "CLE": "Cleveland Cavaliers", "DAL": "Dallas Mavericks", "DEN": "Denver Nuggets", "DET": "Detroit Pistons", "GSW": "Golden State Warriors",
    "HOU": "Houston Rockets", "IND": "Indiana Pacers", "LAC": "Los Angeles Clippers", "LAL": "Los Angeles Lakers", "MEM": "Memphis Grizzlies",
    "MIA": "Miami Heat", "MIL": "Milwaukee Bucks", "MIN": "Minnesota Timberwolves", "NOP": "New Orleans Pelicans", "NYK": "New York Knicks",
    "OKC": "Oklahoma City Thunder", "ORL": "Orlando Magic", "PHI": "Philadelphia 76ers", "PHX": "Phoenix Suns", "POR": "Portland Trail Blazers",
    "SAC": "Sacramento Kings", "SAS": "San Antonio Spurs", "TOR": "Toronto Raptors", "UTA": "Utah Jazz", "WAS": "Washington Wizards"}

def _google(q):
    return f"https://news.google.com/rss/search?q={quote_plus(q)}&hl=en-US&gl=US&ceid=US:en"

def team_feeds(team):
    name = TEAM_FULL[team]
    return [_google(f'"{name}" when:3d'), _google(f"{name} NBA")]

NBA_FEEDS = ["https://www.espn.com/espn/rss/nba/news", _google("NBA when:1d")]

def parse(xml_text: str, limit=30) -> list[dict]:
    """RSS 2.0 -> [{title, url, source, ts}]. Refuses documents that declare entities (hostile XML) and non-http links."""
    if re.search(r"<!(DOCTYPE|ENTITY)", xml_text[:4000], re.I):
        return []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    out = []
    for it in root.iter("item"):
        title = " ".join((it.findtext("title") or "").split())
        link = (it.findtext("link") or "").strip()
        if not title or urlparse(link).scheme not in ("http", "https"):
            continue
        src = (it.findtext("source") or "").strip()
        if not src and " - " in title:          # Google News puts the publisher at the end of the title
            title, src = title.rsplit(" - ", 1)
        elif src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        try:
            ts = parsedate_to_datetime(it.findtext("pubDate")).timestamp()
        except (TypeError, ValueError):
            ts = 0
        out.append({"title": title.strip(), "url": link, "source": src or urlparse(link).netloc.replace("www.", ""), "ts": ts})
    return out[:limit]

def _norm(t):
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()

def merge(lists: list[list[dict]], exclude=(), limit=12) -> list[dict]:
    """Newest first, one story per headline (also across lists), skipping anything in `exclude` (titles already shown)."""
    seen = {_norm(t) for t in exclude}
    items = sorted((i for l in lists for i in l), key=lambda i: -i["ts"])
    out = []
    for i in items:
        k = _norm(i["title"])
        if not k or k in seen:
            continue
        seen.add(k)
        out.append(i)
        if len(out) >= limit:
            break
    return out

_cache: dict[str, dict] = {}   # key -> {"at", "items", "fail"}
status: dict[str, str] = {}
_lock = asyncio.Lock()

async def _fetch(urls: list[str]) -> list[dict]:
    got, last = [], None
    async with httpx.AsyncClient(headers={"User-Agent": UA}, timeout=15, follow_redirects=True) as c:
        for u in urls:
            try:
                r = await c.get(u)
                r.raise_for_status()
                if len(r.content) > MAX_BYTES:
                    continue
                got.append(parse(r.text))
            except Exception as e:      # try the next feed
                last = e
    items = merge(got, limit=30)
    if not items and last:
        raise last
    return items

async def _get(key, urls, now=None, fetch=None):
    now = now if now is not None else time.time()
    c = _cache.setdefault(key, {})
    if c.get("items") and now - c["at"] < TTL:
        return c["items"]
    if c.get("fail") and now - c["fail"] < RETRY:
        return c.get("items", [])
    async with _lock:
        c = _cache[key]
        if c.get("items") and now - c["at"] < TTL:
            return c["items"]
        try:
            items = await (fetch or _fetch)(urls)
            c.update(at=now, items=items, fail=0)
            status[key] = f"ok ({len(items)} stories)"
        except Exception as e:
            c["fail"] = now
            status[key] = "error: " + repr(e)[:120]
        return c.get("items", [])

async def get_news(team: str, now=None, fetch=None) -> dict:
    team_items = await _get("team:" + team, team_feeds(team), now, fetch)
    nba_items = await _get("nba", NBA_FEEDS, now, fetch)
    mine = merge([team_items], limit=10)
    league = merge([nba_items], exclude=[i["title"] for i in mine], limit=10)
    return {"team": team, "team_name": TEAM_FULL[team], "team_items": mine, "nba_items": league}
