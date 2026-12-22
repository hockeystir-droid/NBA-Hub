"""Two small read-only views over the stored games table.

slate(dates): every game played (or scheduled) on each ET date, for the prediction pool.
on_this_day(md): finished games played on this month-day in earlier years (whatever seasons the database holds), with each game's top scorer
when its box score is stored."""
import re
from datetime import datetime, timedelta
from .db import conn
from .timeutil import et_date, ET

_D = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MD = re.compile(r"^\d{2}-\d{2}$")


def _game(r):
    return {"game_id": r["game_id"], "start_utc": r["start_utc"], "status": r["status"], "home": r["home"], "away": r["away"],
            "home_score": r["home_score"], "away_score": r["away_score"]}


def slate(dates: list[str]) -> dict:
    """{date: [games]} for up to 20 valid ET dates. One game per date and pair of teams (the same game can be stored under two ids)."""
    out = {}
    with conn() as c:
        for d in [x for x in dates if _D.match(x)][:20]:
            try:
                day = datetime.fromisoformat(d)
            except ValueError:
                continue
            lo, hi = (day - timedelta(days=1)).strftime("%Y-%m-%d"), (day + timedelta(days=2)).strftime("%Y-%m-%d")
            seen, games = set(), []
            for r in c.execute("SELECT * FROM games WHERE substr(start_utc,1,10)>=? AND substr(start_utc,1,10)<=? ORDER BY start_utc", (lo, hi)):
                if et_date(r["start_utc"]) != d:
                    continue
                k = frozenset((r["home"], r["away"]))
                if k in seen:
                    continue
                seen.add(k)
                games.append(_game(r))
            out[d] = games
    return out


def on_this_day(md: str, today: str, limit: int = 60) -> dict:
    """Finished games on this month-day before `today`'s year, newest first."""
    if not _MD.match(md):
        return {"md": md, "games": []}
    out, seen = [], set()
    with conn() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT * FROM games WHERE status=3 AND home_score IS NOT NULL AND away_score IS NOT NULL AND substr(start_utc,6,5) IN (?,?,?) ORDER BY start_utc DESC",
            (md, _shift(md, -1), _shift(md, 1)))]
        for r in rows:
            d = et_date(r["start_utc"])
            if not d or d[5:] != md or d >= today:
                continue
            k = (d, frozenset((r["home"], r["away"])))
            if k in seen:
                continue
            seen.add(k)
            g = _game(r)
            g["date"] = d
            top = c.execute("SELECT person_id,player,team,pts,reb,ast FROM player_games WHERE game_id=? AND minutes IS NOT NULL ORDER BY pts DESC LIMIT 1", (r["game_id"],)).fetchone()
            if top and top["pts"] is not None:
                g["top"] = dict(top)
            out.append(g)
            if len(out) >= limit:
                break
    return {"md": md, "games": out}


def _shift(md, days):
    d = datetime.strptime("2024-" + md, "%Y-%m-%d") + timedelta(days=days)
    return d.strftime("%m-%d")
