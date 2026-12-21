"""Private notes on players, kept on the server so every device shows the same ones (same idea as app/stars.py).

One shared set (this hub has one owner). Each player holds (text, at): the note and the millisecond it was last edited on whichever
device edited it. A sync merges by last edit wins. A note cleared to empty stays as a small tombstone so other devices learn it was deleted."""
import re, time
from pydantic import BaseModel, Field
from .db import conn

MAX_NOTES, MAX_LEN = 500, 2000
_ID = re.compile(r"^\d{1,10}$")


class NoteSync(BaseModel):
    changes: dict[str, list] = Field(default_factory=dict, max_length=MAX_NOTES)   # person_id -> [text, at_ms]


def _ensure(c):
    c.execute("CREATE TABLE IF NOT EXISTS notes(person_id TEXT PRIMARY KEY, text TEXT NOT NULL, at INTEGER NOT NULL)")


def _state(c):
    return {r["person_id"]: [r["text"], r["at"]] for r in c.execute("SELECT person_id,text,at FROM notes")}


def state() -> dict:
    with conn() as c:
        _ensure(c)
        return _state(c)


def sync(p: NoteSync, now_ms: int | None = None) -> dict:
    """Merge the device's notes into the server's (newest edit per player wins) and return the merged state."""
    now = int(time.time() * 1000) if now_ms is None else now_ms
    clean = {}
    for pid, v in p.changes.items():
        if not _ID.match(pid) or not isinstance(v, list) or len(v) != 2 or not isinstance(v[0], str) or isinstance(v[1], bool) or not isinstance(v[1], int):
            continue
        if not 0 < v[1] <= now + 86_400_000:
            continue                                    # ignore anything malformed or dated far in the future
        clean[pid] = (v[0].replace("\x00", "")[:MAX_LEN], v[1])
    with conn() as c:
        _ensure(c)
        have = {r["person_id"]: (r["text"], r["at"]) for r in c.execute("SELECT person_id,text,at FROM notes")}
        for pid, (text, at) in clean.items():
            if pid not in have and len(have) >= MAX_NOTES:
                continue
            if pid not in have or at > have[pid][1]:
                c.execute("INSERT INTO notes(person_id,text,at) VALUES(?,?,?) ON CONFLICT(person_id) DO UPDATE SET text=excluded.text, at=excluded.at", (pid, text, at))
                have[pid] = (text, at)
        c.execute("DELETE FROM notes WHERE text='' AND at<?", (now - 90 * 86_400_000,))
        return _state(c)
