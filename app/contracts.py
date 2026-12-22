"""Team contracts for the team page's Contracts tab, read from Basketball-Reference's public team contracts page.

Polite by design: one page per team, fetched only when somebody opens that tab, kept 24 hours in memory and in a small JSON file, never more than
one request every few seconds for the whole server, and a long pause after any refusal (HTTP 403/429). Returns {} (the page says so) when the site
cannot be reached or its layout is not recognised; it never raises."""
import html, json, logging, re, threading, time
from html.parser import HTMLParser
from pathlib import Path

import httpx
from . import config

DB_PATH = getattr(config, "DB_PATH", "celtics.db")
log = logging.getLogger("celtics.contracts")
TTL, FAIL_WAIT, BLOCK_WAIT, GAP = 24 * 3600, 900, 6 * 3600, 4.0
BR = {"BKN": "BRK", "CHA": "CHO", "PHX": "PHO"}          # tricodes that differ from the NBA's
UA = "celtics-hub personal project (single user, pages cached 24h)"
_cache: dict = {}
_lock = threading.Lock()
_last = {"t": 0.0, "blocked_until": 0.0}


def _file(team):
    return Path(str(DB_PATH)).with_name(f"contracts_{team}.json")


class _Tables(HTMLParser):
    """Collects every <table> as {id, head:[...], rows:[[cell,...]]} where a cell is {t: text, c: class, h: first link href}."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self._t, self._row, self._cell, self._in_head = [], None, None, None, False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "table":
            self._t = {"id": a.get("id", ""), "head": [], "rows": [], "foot": []}
        elif self._t is None:
            return
        elif tag == "thead":
            self._in_head = True
        elif tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = {"t": "", "c": a.get("class", "") or "", "h": "", "s": a.get("data-stat", "")}
        elif tag == "a" and self._cell is not None and not self._cell["h"]:
            self._cell["h"] = a.get("href", "") or ""

    def handle_endtag(self, tag):
        if self._t is None:
            return
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._cell["t"] = " ".join(self._cell["t"].split())
            self._row.append(self._cell); self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._in_head:
                self._t["head"].append(self._row)
            elif self._row:
                self._t["rows"].append(self._row)
            self._row = None
        elif tag == "thead":
            self._in_head = False
        elif tag == "table":
            self.tables.append(self._t); self._t = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell["t"] += data


def _money(t):
    t = (t or "").replace(",", "").replace("$", "").strip()
    return int(t) if re.fullmatch(r"\d{4,}", t) else None


def _option(cls):
    for key, name in (("salary-pl", "PO"), ("salary-tm", "TO"), ("salary-et", "ETO")):
        if key in cls:
            return name
    return ""


def parse(page: str) -> dict:
    """Basketball-Reference team contracts page -> {seasons, players}; {} when the table is not found."""
    page = re.sub(r"<!--(.*?)-->", r"\1", page, flags=re.S)         # their tables are sometimes wrapped in comments
    p = _Tables(); p.feed(page)
    t = next((x for x in p.tables if x["id"] == "contracts"), None)
    if not t or not t["head"]:
        return {}
    head = [c["t"] for c in t["head"][-1]]
    cols = {}                                                          # index -> season label
    for i, h in enumerate(head):
        if re.fullmatch(r"\d{4}-\d{2}", h):
            cols[i] = h
    if not cols:
        return {}
    gi = next((i for i, h in enumerate(head) if h.lower().startswith("guaranteed")), None)
    players = []
    for r in t["rows"]:
        if len(r) < 3 or not r[1]["t"] or r[1]["t"].lower() in ("player", "team totals", "total"):
            continue
        sal = [_money(r[i]["t"]) if i < len(r) else None for i in cols]
        if not any(sal) and (gi is None or _money(r[gi]["t"] if gi < len(r) else "") is None):
            continue
        m = re.search(r"/players/\w/(\w+)\.html", r[1]["h"])
        age = r[2]["t"] if len(r) > 2 and re.fullmatch(r"\d{2}", r[2]["t"]) else ""
        players.append({"name": r[1]["t"], "slug": m.group(1) if m else "", "age": int(age) if age else None, "salaries": sal,
                        "options": [_option(r[i]["c"]) if i < len(r) else "" for i in cols],
                        "guaranteed": _money(r[gi]["t"]) if gi is not None and gi < len(r) else None})
    if not players:
        return {}
    seasons = list(cols.values())
    totals = [sum(p["salaries"][j] or 0 for p in players) for j in range(len(seasons))]
    return {"seasons": seasons, "players": players, "totals": totals}


def _fetch(team):
    with _lock:
        now = time.time()
        if now < _last["blocked_until"]:
            return None, "paused after Basketball-Reference refused a request; trying again later"
        wait = _last["t"] + GAP - now
        if wait > 0:
            time.sleep(wait)
        _last["t"] = time.time()
        try:
            r = httpx.get(f"https://www.basketball-reference.com/contracts/{BR.get(team, team)}.html", headers={"User-Agent": UA}, timeout=20, follow_redirects=True)
        except httpx.HTTPError as e:
            return None, f"could not reach Basketball-Reference ({type(e).__name__})"
        if r.status_code in (403, 429):
            _last["blocked_until"] = time.time() + BLOCK_WAIT
            return None, f"Basketball-Reference refused the request (HTTP {r.status_code}); pausing for a few hours"
        if r.status_code != 200:
            return None, f"Basketball-Reference answered HTTP {r.status_code}"
        d = parse(r.text)
        return (d, "") if d else (None, "the page loaded but its layout was not recognised")


def get(team: str) -> dict:
    team = team.upper()
    c = _cache.get(team)
    now = time.time()
    if c and now - c["at"] < (TTL if c["data"] else FAIL_WAIT):
        return {**(c["data"] or {}), "team": team, "error": c["err"]} if c["data"] else {"team": team, "error": c["err"]}
    f = _file(team)
    if not c and f.exists():
        try:
            j = json.loads(f.read_text())
            if now - j["at"] < TTL:
                _cache[team] = {"at": j["at"], "data": j["data"], "err": ""}
                return {**j["data"], "team": team, "error": ""}
        except (OSError, ValueError, KeyError):
            pass
    data, err = _fetch(team)
    if data:
        _cache[team] = {"at": now, "data": {**data, "fetched": int(now)}, "err": ""}
        try:
            f.write_text(json.dumps({"at": now, "data": _cache[team]["data"]}))
        except OSError:
            pass
        return {**_cache[team]["data"], "team": team, "error": ""}
    old = c["data"] if c and c["data"] else None
    _cache[team] = {"at": now, "data": old, "err": err}
    log.warning("contracts %s: %s", team, err)
    return {**(old or {}), "team": team, "error": err}
