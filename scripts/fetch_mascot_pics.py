"""Download the mascot pictures listed on nba.com/news/nba-team-mascots into a folder, named {ABBR}.jpg/png.

    python -m scripts.fetch_mascot_pics                     # -> ~/Desktop/mascot_pics
    python -m scripts.fetch_mascot_pics --out ~/Desktop/mascot_pics --force

26 teams have a mascot on that page (BKN, GSW, LAL, NYK do not). Files that already exist are skipped. The image links come from
scripts/mascot_sources.json; if some come back 403/404 the links have expired and the file needs refreshing from the page.
Then style them like the player portraits:   python -m scripts.build_mascot --folder ~/Desktop/mascot_pics --force
The pictures belong to the NBA and its teams; this is for your own private project.
"""
import argparse, json, sys, time
from pathlib import Path
import httpx

SRC = Path(__file__).with_name("mascot_sources.json")
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
           "Referer": "https://www.nba.com/"}
EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/gif": ".gif"}

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="~/Desktop/mascot_pics"); ap.add_argument("--force", action="store_true")
    ap.add_argument("--sources", default=str(SRC)); ap.add_argument("--delay", type=float, default=0.7)
    a = ap.parse_args(argv)
    out = Path(a.out).expanduser(); out.mkdir(parents=True, exist_ok=True)
    items = json.loads(Path(a.sources).read_text())
    got = skipped = failed = 0
    with httpx.Client(headers=HEADERS, timeout=30, follow_redirects=True) as c:
        for it in items:
            abbr = it["abbr"]
            if not a.force and any(out.glob(f"{abbr}.*")):
                skipped += 1; continue
            try:
                r = c.get(it["url"])
                ctype = r.headers.get("content-type", "").split(";")[0].strip().lower()
                if r.status_code != 200 or ctype not in EXT:
                    print(f"{abbr:<4} failed: HTTP {r.status_code} {ctype or 'no content-type'}"); failed += 1; continue
                (out / f"{abbr}{EXT[ctype]}").write_bytes(r.content)
                print(f"{abbr:<4} saved  {it['mascot']}  ({len(r.content) // 1024} KB)"); got += 1
            except httpx.HTTPError as e:
                print(f"{abbr:<4} failed: {e!r}"); failed += 1
            time.sleep(a.delay)
    print(f"\n{got} saved, {skipped} already there, {failed} failed -> {out}")
    return 0 if not failed else 1

if __name__ == "__main__":
    sys.exit(main())
