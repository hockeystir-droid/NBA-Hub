"""Starred players, kept on the server so every device sees the same favorites.

One shared list (this hub has one owner). Each player is stored as (on, at): on = 1 starred / 0 un-starred, at = the
millisecond the change was made on whichever device made it. A sync merges by last change wins, so unstarring on the phone
is not undone by an older laptop. Un-starred entries stay as small tombstones so that other devices learn about them."""
import re, time
from pydantic import BaseModel, Field
from .db import conn

MAX = 1000
_ID = re.compile(r"^\d{1,10}$")

class StarSync(BaseModel):
    changes: dict[str, list[int]] = Field(default_factory=dict, max_length=MAX)   # person_id -> [on, at_ms]

def _ensure(c):
    c.execute("CREATE TABLE IF NOT EXISTS stars(person_id TEXT PRIMARY KEY, on_ INTEGER NOT NULL, at INTEGER NOT NULL)")

def state() -> dict:
    with conn() as c:
        _ensure(c)
        return {r["person_id"]: [r["on_"], r["at"]] for r in c.execute("SELECT person_id,on_,at FROM stars")}

def sync(p: StarSync, now_ms: int | None = None) -> dict:
    """Merge the device's list into the server's (newest change per player wins) and return the merged state."""
    now = int(time.time() * 1000) if now_ms is None else now_ms
    clean = {}
    for pid, v in p.changes.items():
        if not _ID.match(pid) or len(v) != 2 or v[0] not in (0, 1) or not 0 < v[1] <= now + 86_400_000:
            continue                                    # ignore anything malformed or dated far in the future
        clean[pid] = (v[0], v[1])
    with conn() as c:
        _ensure(c)
        have = {r["person_id"]: (r["on_"], r["at"]) for r in c.execute("SELECT person_id,on_,at FROM stars")}
        for pid, (on, at) in clean.items():
            if pid not in have and len(have) >= MAX:
                continue
            if pid not in have or at > have[pid][1]:
                c.execute("INSERT INTO stars(person_id,on_,at) VALUES(?,?,?) ON CONFLICT(person_id) DO UPDATE SET on_=excluded.on_, at=excluded.at", (pid, on, at))
                have[pid] = (on, at)
        # forget very old un-stars so the table stays small
        cutoff = now - 90 * 86_400_000
        c.execute("DELETE FROM stars WHERE on_=0 AND at<?", (cutoff,))
        return {r["person_id"]: [r["on_"], r["at"]] for r in c.execute("SELECT person_id,on_,at FROM stars")}
