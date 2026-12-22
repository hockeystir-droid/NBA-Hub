import asyncio, time
import httpx
import os
from . import config as _cfg
from .config import LEAGUE_SUBREDDIT, TEAM_SUBREDDITS, TRACKED_TEAMS, REDDIT_UA, HIDDEN_FLAIRS, REDDIT_REFRESH_SECONDS, REDDIT_LISTING
# Older copies of config.py have no Reddit sign-in settings; fall back to the environment (.env) instead of failing to start.
from pathlib import Path
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"

def _env_file(key: str) -> str:
    """The server does not load .env by itself, so read these two lines from it directly (the last one wins)."""
    val = ""
    try:
        for line in ENV_FILE.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith(key + "="):
                val = line.split("=", 1)[1].strip().strip("\"'").strip()
    except OSError:
        pass
    return val

REDDIT_CLIENT_ID = (getattr(_cfg, "REDDIT_CLIENT_ID", None) or os.getenv("REDDIT_CLIENT_ID", "") or _env_file("REDDIT_CLIENT_ID")).strip()
REDDIT_CLIENT_SECRET = (getattr(_cfg, "REDDIT_CLIENT_SECRET", None) or os.getenv("REDDIT_CLIENT_SECRET", "") or _env_file("REDDIT_CLIENT_SECRET")).strip()

def set_credentials(cid: str, secret: str):
    """Use these credentials from now on (admin page) and forget the cached token and feeds."""
    global REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET
    REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET = cid.strip(), secret.strip()
    _tok.update(v=None, exp=0.0)
    _cache.clear()

_tok = {"v": None, "exp": 0.0}

def using_oauth() -> bool:
    return bool(REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET)

async def _token(c: httpx.AsyncClient) -> str:
    """App-only OAuth token (client_credentials), cached until a minute before it expires."""
    if _tok["v"] and time.time() < _tok["exp"] - 60:
        return _tok["v"]
    r = await c.post("https://www.reddit.com/api/v1/access_token", data={"grant_type": "client_credentials"},
                     auth=(REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET))
    r.raise_for_status()
    j = r.json()
    if "access_token" not in j:
        raise RuntimeError(f"Reddit sign-in failed: {j.get('error') or j}")
    _tok["v"], _tok["exp"] = j["access_token"], time.time() + float(j.get("expires_in", 3600))
    return _tok["v"]

async def _get(c: httpx.AsyncClient, path: str, query: str = "", **kw):
    """GET a Reddit listing: the official API when credentials are set, else the anonymous .json feed."""
    q = f"?{query}" if query else ""
    if using_oauth():
        tok = await _token(c)
        return await c.get(f"https://oauth.reddit.com{path}{q}{'&' if q else '?'}raw_json=1", headers={"Authorization": f"bearer {tok}"}, **kw)
    return await c.get(f"https://www.reddit.com{path}.json{q}", **kw)

async def check_subreddit(client: httpx.AsyncClient, sub: str):
    """Ask Reddit whether r/<sub> exists and is readable.
    Returns (ok, detail). ok is None when the check itself could not run (e.g. rate limited)."""
    r = await _get(client, f"/r/{sub}/about", follow_redirects=False)
    if r.status_code == 404:
        return False, "not found"
    if r.status_code in (301, 302, 307, 308):  # Reddit sends misspelled/unknown names to a search page
        return False, f"redirects to {r.headers.get('location', '?')}"
    if r.status_code == 403:
        try:
            reason = r.json().get("reason") or "private or banned"
        except ValueError:
            reason = "private or banned"
        return False, f"forbidden ({reason})"
    if r.status_code == 429:
        return None, "rate limited"
    if r.status_code != 200:
        return None, f"HTTP {r.status_code}"
    d = r.json().get("data", {})
    if d.get("quarantine"):
        return False, "quarantined (needs opt-in, API will not return posts)"
    desc = " ".join((d.get("title") or d.get("public_description") or "").split())[:70]
    return True, f"{d.get('subscribers', '?'):,} subscribers - {desc}" if isinstance(d.get("subscribers"), int) else desc

_cache: dict[str, dict] = {}   # team -> {"at": ts, "posts": [...]}
status: dict[str, str] = {}   # team -> "ok (N posts)" or the last error, shown by /health

LEAGUE_KEY = "ALL"   # cache key of the league-wide feed (r/nba)

async def refresh(team: str):
    sub = LEAGUE_SUBREDDIT if team == LEAGUE_KEY else TEAM_SUBREDDITS.get(team)
    if not sub:
        return
    async with httpx.AsyncClient(headers={"User-Agent": REDDIT_UA}, timeout=20) as c:
        r = await _get(c, f"/r/{sub}/{REDDIT_LISTING}", "limit=50" + ("&t=day" if REDDIT_LISTING == "top" else "")); r.raise_for_status()
    posts = []
    for ch in r.json()["data"]["children"]:
        d = ch["data"]
        flair = (d.get("link_flair_text") or "").strip()
        if flair.lower() in HIDDEN_FLAIRS or d.get("over_18") or d.get("stickied"):
            continue
        posts.append({"title": d["title"], "flair": flair or "General", "score": d["score"],
                      "comments": d["num_comments"], "url": "https://reddit.com" + d["permalink"],
                      "created": d["created_utc"]})
    posts.sort(key=lambda p: p["score"], reverse=True)
    _cache[team] = {"at": time.time(), "posts": posts[:15]}
    status[team] = f"ok ({len(posts[:15])} posts)"

def get_league_posts() -> list[dict]:
    """r/nba hot posts (stickied threads and hidden flairs already filtered out)."""
    return get_posts(LEAGUE_KEY)

def get_posts(team: str) -> list[dict]:
    return _cache.get(team, {}).get("posts", [])

async def verify_tracked():
    """Log a warning for any tracked team whose subreddit name is wrong. Runs once at startup."""
    async with httpx.AsyncClient(headers={"User-Agent": REDDIT_UA}, timeout=20) as c:
        for team in TRACKED_TEAMS:
            sub = TEAM_SUBREDDITS.get(team)
            if not sub:
                print(f"reddit: no subreddit configured for {team}; its /home reddit list will be empty")
                continue
            try:
                ok, detail = await check_subreddit(c, sub)
            except Exception as e:
                print("reddit: could not verify", sub, repr(e)); continue
            if ok is False:
                print(f"reddit: WARNING r/{sub} for {team} is not usable: {detail}. Fix TEAM_SUBREDDITS in config.py")
            await asyncio.sleep(2)

async def reddit_loop():
    print("reddit: using the official API (app sign-in)" if using_oauth() else "reddit: anonymous feed (Reddit often blocks this with 403; set REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET)")
    await verify_tracked()
    while True:
        for team in [LEAGUE_KEY, *TRACKED_TEAMS]:
            try:
                await refresh(team)
            except Exception as e:
                status[team] = "error: " + repr(e)[:160]
                print("reddit error", team, repr(e))
            await asyncio.sleep(2)  # be polite between subreddits
        await asyncio.sleep(REDDIT_REFRESH_SECONDS)
