"""Download the official NBA team logos (SVG) into static/logos/{ABBR}.svg.

    python -m scripts.fetch_logos                 # all 30 teams
    python -m scripts.fetch_logos --teams BOS,MIA # just these
    python -m scripts.fetch_logos --force         # re-download existing files

Run on a normal home connection. Team ids come from nba_api's bundled team list (no network needed for that).
"""
import argparse, sys, time
import httpx
from app.config import NBA_TEAMS, STATIC_DIR
from app.nba_client import team_id

URL = "https://cdn.nba.com/logos/nba/{team_id}/primary/L/logo.svg"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64; rv:130.0) Firefox/130.0", "Referer": "https://www.nba.com/"}

def fetch_logo(client: httpx.Client, abbr: str, dest_dir=None, force=False) -> str:
    """Returns 'saved', 'exists' or an error string. Only real SVG responses are written."""
    dest = (dest_dir or STATIC_DIR / "logos") / f"{abbr}.svg"
    if dest.exists() and not force:
        return "exists"
    tid = team_id(abbr)
    if tid is None:
        return "unknown team"
    r = client.get(URL.format(team_id=tid))
    if r.status_code != 200:
        return f"HTTP {r.status_code}"
    if b"<svg" not in r.content[:2000]:      # an HTML error page must never be saved as a logo
        return "response was not an SVG"
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".svg.tmp")
    tmp.write_bytes(r.content)
    tmp.replace(dest)
    return "saved"

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--teams", help="comma-separated tricodes (default: all 30)")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--delay", type=float, default=0.5, help="seconds between requests")
    a = ap.parse_args(argv)
    teams = sorted({t.strip().upper() for t in a.teams.split(",")}) if a.teams else sorted(NBA_TEAMS)
    bad = [t for t in teams if t not in NBA_TEAMS]
    if bad:
        print("unknown teams:", ", ".join(bad)); return 2
    failures = 0
    with httpx.Client(headers=HEADERS, timeout=30, follow_redirects=True) as client:
        for t in teams:
            try:
                res = fetch_logo(client, t, force=a.force)
            except httpx.HTTPError as e:
                res = f"network error: {e!r}"
            failures += res not in ("saved", "exists")
            print(f"{t}: {res}")
            if res == "saved":
                time.sleep(a.delay)
    print(f"\n{len(teams) - failures} of {len(teams)} logos in place")
    return 1 if failures else 0

if __name__ == "__main__":
    sys.exit(main())
