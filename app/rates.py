"""Pure rate-stat math (no database access), so it can be tested on its own."""
import re
from bisect import bisect_left, bisect_right

_ISO = re.compile(r"^PT(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?$")
_CLOCK = re.compile(r"^(\d+):(\d{2})$")

def parse_seconds(m):
    """'PT34M12.00S' or '34:12' -> 2052. None if unparseable."""
    if m is None:
        return None
    s = str(m).strip()
    mm = _ISO.match(s)
    if mm and (mm.group(1) or mm.group(2)):
        return int(mm.group(1) or 0) * 60 + int(float(mm.group(2) or 0))
    mm = _CLOCK.match(s)
    return int(mm.group(1)) * 60 + int(mm.group(2)) if mm else None

FIELDS = ("pts", "reb", "ast", "stl", "blk", "tov", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb")

def team_totals(rows) -> dict:
    """Sum the box-score rows of one team in one game."""
    t = {k: sum((r.get(k) or 0) for r in rows) for k in FIELDS}
    t["sec"] = sum((r.get("seconds") or 0) for r in rows)
    return t

def _raw_poss(t, o):
    d = t["oreb"] + o["dreb"]
    orb_pct = t["oreb"] / d if d else 0.0
    return t["fga"] + 0.4 * t["fta"] - 1.07 * orb_pct * (t["fga"] - t["fgm"]) + t["tov"]

def possessions(t: dict, o: dict) -> float:
    """Basketball-Reference team possession estimate, averaged over both teams so the two agree."""
    return 0.5 * (_raw_poss(t, o) + _raw_poss(o, t))

def pct_rank(value, sorted_vals) -> int:
    """Percentile (0-100) of value among sorted_vals; ties count half."""
    n = len(sorted_vals)
    lo, hi = bisect_left(sorted_vals, value), bisect_right(sorted_vals, value)
    return round(100 * (lo + 0.5 * (hi - lo)) / n)

def div(n, d, nd=3):
    return None if not d else round(n / d, nd)
