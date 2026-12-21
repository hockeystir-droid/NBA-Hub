"""League transactions (signings, trades, waivers, assignments) from the NBA's player-movement feed.

The feed is a static JSON file on nba.com that has had a few shapes over the years, so the parser accepts the known ones:
  {"NBA_Player_Movement": {"columns": [...], "rows": [[...] or {...}]}}   and   {"resultSets": [{"headers": [...], "rowSet": [[...]]}]}
Keys are matched ignoring case and underscores. Every failure ends in an empty list (the page says so) rather than an error.
Cached 30 minutes in memory and in a small JSON file so a restart does not need the network."""
import json, logging, re, time
from datetime import datetime, timedelta
from pathlib import Path

from . import config

log = logging.getLogger("celtics.transactions")
DB_PATH = getattr(config, "DB_PATH", "celtics.db")
URL = "https://stats.nba.com/js/data/playermovement/NBA_Player_Movement.json"
TTL, RETRY, KEEP_DAYS = 30 * 60, 300, 400
_cache: dict = {}
KINDS = ["Trade", "Signing", "Waiver", "Release", "Assignment", "Other"]


def _file():
    return Path(str(DB_PATH)).with_name("transactions.json")


def _norm(k):
    return re.sub(r"[^a-z0-9]", "", str(k).lower())


def _s(v):
    return "" if v is None or str(v).lower() in ("nan", "none") else str(v).strip()


def _i(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def kind(ttype, text):
    """One of KINDS from the feed's own type and the description (the type alone is sometimes just 'Signing' for waivers)."""
    t = (_s(ttype) + " " + _s(text)).lower()
    if "trade" in t or "traded" in t:
        return "Trade"
    if "waive" in t or "claimed" in t:
        return "Waiver"
    if "assign" in t or "g league" in t or "gleague" in t or "recall" in t or "two-way" in t and "convert" in t:
        return "Assignment"
    if "release" in t or "cut" in t.split():
        return "Release"
    if "sign" in t or "extension" in t or "contract" in t or "exercis" in t:
        return "Signing"
    return "Other"


def rows_of(data):
    """-> list of dicts with normalised keys, from any of the known shapes; [] when unrecognised."""
    out = []
    try:
        if isinstance(data, dict) and "NBA_Player_Movement" in data:
            d = data["NBA_Player_Movement"]
            cols, rows = d.get("columns") or d.get("headers") or [], d.get("rows") or d.get("rowSet") or []
        elif isinstance(data, dict) and data.get("resultSets"):
            rs = data["resultSets"]
            rs = rs[0] if isinstance(rs, list) else rs
            cols, rows = rs.get("headers") or rs.get("columns") or [], rs.get("rowSet") or rs.get("rows") or []
        elif isinstance(data, list):
            cols, rows = [], data
        else:
            return []
        for r in rows:
            if isinstance(r, dict):
                out.append({_norm(k): v for k, v in r.items()})
            elif isinstance(r, (list, tuple)) and cols and len(r) == len(cols):
                out.append({_norm(c): v for c, v in zip(cols, r)})
    except (AttributeError, TypeError, KeyError):
        return []
    return out


def convert(data, abbr_by_id=None, abbr_by_slug=None, today=None):
    """Feed -> newest-first list of {id,date,type,text,team,pid,player}. Rows without a date or description are dropped,
    and so is anything older than KEEP_DAYS. Duplicate ids keep their first row."""
    today = today or datetime.utcnow().date()
    cutoff = today - timedelta(days=KEEP_DAYS)
    out, seen = [], set()
    for r in rows_of(data):
        text = _s(r.get("transactiondescription") or r.get("description") or r.get("note"))
        raw = _s(r.get("transactiondate") or r.get("date"))
        m = re.match(r"(\d{4})-(\d{2})-(\d{2})", raw)
        if not m or not text:
            continue
        day = m.group(0)
        try:
            if datetime.strptime(day, "%Y-%m-%d").date() < cutoff:
                continue
        except ValueError:
            continue
        tid = _s(r.get("transactionid")) or "%s|%s" % (day, text[:60])
        if tid in seen:
            continue
        seen.add(tid)
        team = (abbr_by_id or {}).get(_i(r.get("teamid")), "") or (abbr_by_slug or {}).get(_s(r.get("teamslug")).lower(), "")
        pid = _i(r.get("playerid"))
        slug = _s(r.get("playerslug"))
        player = " ".join(w.capitalize() for w in slug.split("-")) if slug else ""
        out.append({"id": tid, "date": day, "type": kind(r.get("transactiontype"), text), "text": text, "team": team,
                    "pid": pid if pid else None, "player": player})
    out.sort(key=lambda x: x["date"], reverse=True)
    return out


def _maps():
    from nba_api.stats.static import teams as st
    t = st.get_teams()
    return {x["id"]: x["abbreviation"] for x in t}, {x["nickname"].lower().replace(" ", ""): x["abbreviation"] for x in t}


def _fetch():
    import httpx
    from . import nba_client
    h = dict(nba_client.HEADERS)
    h.update({"Referer": "https://www.nba.com/", "Origin": "https://www.nba.com", "Accept": "application/json"})
    with httpx.Client(headers=h, timeout=20, follow_redirects=True) as c:
        r = c.get(URL)
        r.raise_for_status()
        data = r.json()
    ids, slugs = _maps()
    return convert(data, ids, slugs)


def get(now=None, fetch=None):
    """-> {"items": [...], "fetched": ts}; items == [] when unavailable."""
    now = now if now is not None else time.time()
    c = _cache
    if c.get("items") and now - c["at"] < TTL:
        return {"items": c["items"], "fetched": c["at"]}
    if c.get("fail") and now - c["fail"] < RETRY:
        return {"items": c.get("items", []), "fetched": c.get("at")}
    try:
        data = (fetch or _fetch)()
        if not data:
            raise ValueError("empty")
        c.update(at=now, items=data, fail=0)
        try:
            _file().write_text(json.dumps({"at": now, "items": data}))
        except OSError:
            pass
    except Exception as e:
        log.warning("transactions unavailable: %s", e)
        c["fail"] = now
        if not c.get("items"):
            try:
                saved = json.loads(_file().read_text())
                c.update(at=saved["at"], items=saved["items"])
            except (OSError, ValueError, KeyError):
                pass
    return {"items": c.get("items", []), "fetched": c.get("at")}
