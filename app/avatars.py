"""On-demand player portraits for every NBA player, in the same hand-inked style as the Celtics avatars.

The page asks for /static/avatars/{person_id}.png. If that file exists it is served as before. If not, and the id looks like
an NBA person id, the headshot is downloaded and stylized once (scripts/build_avatars.py does the drawing), saved, and served;
every later request is a plain file. Players with no official headshot are remembered as missing for a while, so the page
falls back to initials without hammering the NBA site. Hand-made portraits dropped into static/avatars/ always win.
"""
import re, threading, time
from pathlib import Path
from app import config

STATIC_DIR = Path(config.STATIC_DIR)
ID = re.compile(r"^\d{3,10}$")
MISS_TTL = 6 * 3600       # no headshot published: ask again in six hours
ERR_TTL = 300             # network trouble: ask again in five minutes
_miss: dict = {}          # person_id -> (when, ttl)
_locks: dict = {}
_guard = threading.Lock()
_slots = threading.Semaphore(3)      # at most three downloads/stylizations at once
HOOK_FETCH = None         # tests replace these two; None = the real ones from scripts.build_avatars
HOOK_RENDER = None

def path_for(pid: str) -> Path:
    return STATIC_DIR / "avatars" / f"{pid}.png"

def _lock(pid: str) -> threading.Lock:
    with _guard:
        return _locks.setdefault(pid, threading.Lock())

def ensure(pid: str, now=None) -> Path | None:
    """The avatar file for this person id, building it if needed; None when there is no portrait to give."""
    if not ID.match(pid):
        return None
    p = path_for(pid)
    if p.exists():
        return p
    now = time.time() if now is None else now
    m = _miss.get(pid)
    if m and now - m[0] < m[1]:
        return None
    with _lock(pid):
        if p.exists():
            return p
        with _slots:
            try:
                import httpx
                from scripts import build_avatars as ba
                fetch, render = HOOK_FETCH or ba.download_headshot, HOOK_RENDER or ba.render_avatar
                raw = STATIC_DIR / "avatars" / "raw" / f"{pid}.png"
                with httpx.Client(headers=ba.HEADERS, timeout=15, follow_redirects=True) as c:
                    got = fetch(c, int(pid), raw)
                if got not in ("saved", "exists"):
                    _miss[pid] = (now, MISS_TTL)
                    return None
                render(raw, p)
                _miss.pop(pid, None)
                return p
            except Exception:
                _miss[pid] = (now, ERR_TTL)
                return None
