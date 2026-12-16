import asyncio, time
import httpx
from .config import LEAGUE_SUBREDDIT, TEAM_SUBREDDITS, TRACKED_TEAMS, REDDIT_UA, HIDDEN_FLAIRS, REDDIT_REFRESH_SECONDS, REDDIT_LISTING

async def check_subreddit(client: httpx.AsyncClient, sub: str):
    """Ask Reddit whether r/<sub> exists and is readable.
    Returns (ok, detail). ok is None when the check itself could not run (e.g. rate limited)."""
    r = await client.get(f"https://www.reddit.com/r/{sub}/about.json", follow_redirects=False)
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

LEAGUE_KEY = "ALL"   # cache key of the league-wide feed (r/nba)

async def refresh(team: str):
    sub = LEAGUE_SUBREDDIT if team == LEAGUE_KEY else TEAM_SUBREDDITS.get(team)
    if not sub:
        return
    url = f"https://www.reddit.com/r/{sub}/{REDDIT_LISTING}.json?limit=50" + ("&t=day" if REDDIT_LISTING == "top" else "")
    async with httpx.AsyncClient(headers={"User-Agent": REDDIT_UA}, timeout=20) as c:
        r = await c.get(url); r.raise_for_status()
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
    await verify_tracked()
    while True:
        for team in [LEAGUE_KEY, *TRACKED_TEAMS]:
            try:
                await refresh(team)
            except Exception as e:
                print("reddit error", team, repr(e))
            await asyncio.sleep(2)  # be polite between subreddits
        await asyncio.sleep(REDDIT_REFRESH_SECONDS)
