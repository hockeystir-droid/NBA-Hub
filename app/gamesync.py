"""Streaks and daily results for the Games tab, kept on the server so every device shows the same ones (same idea as app/notes.py).

One shared set (this hub has one owner). Keys are "s|<game>" (a game's stats) and "d|<game>|<YYYY-MM-DD>" (one day's result). Each holds
(json_text, at): the record and the millisecond it was last changed on whichever device changed it. A sync merges by last change wins."""
import re, time
from pydantic import BaseModel, Field
from .db import conn

MAX_KEYS, MAX_LEN, KEEP_DAYS = 800, 4000, 120
_KEY = re.compile(r"^(s\|[a-z]{3,16}|d\|[a-z]{3,16}\|\d{4}-\d{2}-\d{2})$")


class GameSync(BaseModel):
    changes: dict[str, list] = Field(default_factory=dict, max_length=MAX_KEYS)   # key -> [json_text, at_ms]


def _ensure(c):
    c.execute("CREATE TABLE IF NOT EXISTS gamesync(k TEXT PRIMARY KEY, v TEXT NOT NULL, at INTEGER NOT NULL)")


def _state(c):
    return {r["k"]: [r["v"], r["at"]] for r in c.execute("SELECT k,v,at FROM gamesync")}


def state() -> dict:
    with conn() as c:
        _ensure(c)
        return _state(c)


def sync(p: GameSync, now_ms: int | None = None) -> dict:
    """Merge the device's records into the server's (newest change per key wins) and return the merged state."""
    now = int(time.time() * 1000) if now_ms is None else now_ms
    clean = {}
    for k, v in p.changes.items():
        if not _KEY.match(k) or not isinstance(v, list) or len(v) != 2 or not isinstance(v[0], str) or isinstance(v[1], bool) or not isinstance(v[1], int):
            continue
        if not 0 < v[1] <= now + 86_400_000:
            continue
        clean[k] = (v[0].replace("\x00", "")[:MAX_LEN], v[1])
    cutoff = time.strftime("%Y-%m-%d", time.gmtime(now / 1000 - KEEP_DAYS * 86400))
    with conn() as c:
        _ensure(c)
        have = {r["k"]: (r["v"], r["at"]) for r in c.execute("SELECT k,v,at FROM gamesync")}
        for k, (v, at) in clean.items():
            if k.startswith("d|") and k[-10:] < cutoff:
                continue
            if k not in have and len(have) >= MAX_KEYS:
                continue
            if k not in have or at > have[k][1]:
                c.execute("INSERT INTO gamesync(k,v,at) VALUES(?,?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v, at=excluded.at", (k, v, at))
                have[k] = (v, at)
        for k in [k for k in have if k.startswith("d|") and k[-10:] < cutoff]:
            c.execute("DELETE FROM gamesync WHERE k=?", (k,))
        return _state(c)
