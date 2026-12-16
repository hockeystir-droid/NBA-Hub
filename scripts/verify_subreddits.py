"""Check every entry in config.TEAM_SUBREDDITS against Reddit.

Run from the project root, on a normal home/residential connection:
    export REDDIT_UA="celtics-hub/0.1 (by u/yourname)"
    python -m scripts.verify_subreddits

Exit code 0 = all good, 1 = at least one entry needs fixing. A name can exist and still be the
wrong team, so read the description column too.
"""
import asyncio, sys
import httpx
from app.config import TEAM_SUBREDDITS, NBA_TEAMS, REDDIT_UA
from app.reddit import check_subreddit

async def main() -> int:
    bad = 0
    missing = sorted(NBA_TEAMS - set(TEAM_SUBREDDITS))
    if missing:
        print("No subreddit configured for:", ", ".join(missing)); bad += len(missing)
    async with httpx.AsyncClient(headers={"User-Agent": REDDIT_UA}, timeout=20) as c:
        for team in sorted(TEAM_SUBREDDITS):
            sub = TEAM_SUBREDDITS[team]
            for attempt in range(3):
                try:
                    ok, detail = await check_subreddit(c, sub)
                except Exception as e:
                    ok, detail = None, repr(e)
                if ok is None and "rate limited" in detail:
                    await asyncio.sleep(10 * (attempt + 1)); continue
                break
            mark = {True: "OK     ", False: "FIX    ", None: "UNKNOWN"}[ok]
            if ok is not True: bad += 1
            print(f"{mark} {team}  r/{sub:<18} {detail}")
            await asyncio.sleep(2)
    print(f"\n{30 - bad if bad <= 30 else 0} of 30 look good" if bad else "\nAll 30 look good")
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
