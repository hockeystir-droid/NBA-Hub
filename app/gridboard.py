"""Immaculate Grid leaderboard.

The board is built and played in the browser, so the server cannot replay a game. It can only check that
the numbers a finished game reports are consistent with each other, and keep one score per name per day
(the first one posted counts). That is an honor system, fine for a personal hub.

Scoring (the front end uses the same numbers):
  rarity   = sum over filled squares of a 0-100 rarity (higher = a less obvious player)  -> 0..900
  guesses  = every guess that was not a refused duplicate; up to 11 are allowed
  score    = rarity - 50 for every guess beyond the 9th                                  -> floor 0
"""
import re
from datetime import datetime, timedelta, timezone
from pydantic import BaseModel, Field
from .db import conn
from .timeutil import ET

FREE_GUESSES = 9
MAX_GUESSES = 11
EXTRA_PENALTY = 50
NAME_RE = re.compile(r"^[\w .'\-]{1,20}$")


def final_score(rarity: int, guesses: int) -> int:
    return max(0, int(rarity) - EXTRA_PENALTY * max(0, int(guesses) - FREE_GUESSES))


class GridScore(BaseModel):
    day: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    name: str = Field(min_length=1, max_length=40)
    correct: int = Field(ge=0, le=9)
    guesses: int = Field(ge=1, le=MAX_GUESSES)
    rarity: int = Field(ge=0, le=900)
    score: int = Field(ge=0, le=900)


def clean_name(name: str) -> str:
    n = re.sub(r"\s+", " ", str(name or "")).strip()
    if not NAME_RE.match(n):
        raise ValueError("name must be 1-20 characters: letters, numbers, spaces and . _ ' -")
    return n


def validate(p: GridScore) -> str:
    """Return the cleaned name, or raise ValueError with a reason a person can read."""
    name = clean_name(p.name)
    try:
        d = datetime.strptime(p.day, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("day is not a real date")
    if d > datetime.now(ET).date() + timedelta(days=1):
        raise ValueError("day is in the future")
    if p.correct > p.guesses:
        raise ValueError("more squares filled than guesses used")
    if not (p.correct == 9 or p.guesses == MAX_GUESSES):
        raise ValueError("the game is not finished (fill all 9 squares or use all 11 guesses)")
    if p.rarity > 100 * p.correct:
        raise ValueError("rarity is higher than the filled squares allow")
    if p.score != final_score(p.rarity, p.guesses):
        raise ValueError(f"score should be {final_score(p.rarity, p.guesses)} for rarity {p.rarity} after {p.guesses} guesses")
    return name


def _rank(c, day, score, guesses, created):
    return 1 + c.execute(
        """SELECT COUNT(*) FROM grid_scores WHERE day=? AND (score>? OR (score=? AND guesses<?)
           OR (score=? AND guesses=? AND created<?))""",
        (day, score, score, guesses, score, guesses, created)).fetchone()[0]


def submit(p: GridScore) -> dict:
    name = validate(p)
    created = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with conn() as c:
        cur = c.execute("INSERT OR IGNORE INTO grid_scores(day,name,correct,guesses,rarity,score,created) VALUES(?,?,?,?,?,?,?)",
                        (p.day, name, p.correct, p.guesses, p.rarity, p.score, created))
        stored = dict(c.execute("SELECT * FROM grid_scores WHERE day=? AND name=?", (p.day, name)).fetchone())
        stored["rank"] = _rank(c, p.day, stored["score"], stored["guesses"], stored["created"])
    return {"ok": True, "duplicate": cur.rowcount == 0, "entry": stored}


def board(day: str, limit: int = 50) -> dict:
    with conn() as c:
        today = [dict(r) for r in c.execute(
            """SELECT name,correct,guesses,rarity,score FROM grid_scores WHERE day=?
               ORDER BY score DESC, guesses ASC, created ASC LIMIT ?""", (day, limit)).fetchall()]
        for i, r in enumerate(today):
            r["rank"] = i + 1
        alltime = [dict(r) for r in c.execute(
            """SELECT MIN(name) AS name, COUNT(*) AS days, SUM(score) AS total, MAX(score) AS best,
                      SUM(correct=9) AS perfect, ROUND(AVG(score)) AS avg
               FROM grid_scores GROUP BY name COLLATE NOCASE
               ORDER BY total DESC, days ASC, name ASC LIMIT ?""", (limit,)).fetchall()]
        for i, r in enumerate(alltime):
            r["rank"] = i + 1
        players = c.execute("SELECT COUNT(DISTINCT name COLLATE NOCASE) FROM grid_scores").fetchone()[0]
    return {"day": day, "today": today, "alltime": alltime, "players": players,
            "rules": {"free_guesses": FREE_GUESSES, "max_guesses": MAX_GUESSES, "extra_penalty": EXTRA_PENALTY}}
