"""Link the app to the reader's OWN copy of the free "NBA Almanac" (Niku Mistry, https://nbaalmanac.gumroad.com/l/NBAAlmanac2026).

The Almanac is someone else's work with no reuse licence, so nothing from it is copied into this project. The reader downloads
the PDF themselves and drops it in the `almanac/` folder (next to the database, or ALMANAC_DIR). The server then serves that
file back to its owner and, when pypdf is installed, works out which page each team's preview starts on so team and player
pages can open it at the right place. A hand-written almanac/pages.json ({"BOS": 41, ...}) always wins over the guess.
"""
import json, logging, os, re
from pathlib import Path

from . import config

log = logging.getLogger("celtics.almanac")
SOURCE = "https://nbaalmanac.gumroad.com/l/NBAAlmanac2026"
DB_PATH = getattr(config, "DB_PATH", "celtics.db")


def folder() -> Path:
    return Path(os.getenv("ALMANAC_DIR") or getattr(config, "ALMANAC_DIR", None) or Path(str(DB_PATH)).with_name("almanac"))


def find_pdf():
    d = folder()
    try:
        pdfs = sorted(d.glob("*.pdf"), key=lambda p: (0 if "almanac" in p.name.lower() else 1, p.name))
    except OSError:
        return None
    return pdfs[0] if pdfs else None


def _teams():
    from nba_api.stats.static import teams as st
    return [(t["abbreviation"], t["full_name"], t["nickname"]) for t in st.get_teams()]


_HDR = r"(?:{n}[\s|]*\d{{1,2}}-\d{{1,2}}[\s|]*\d{{1,2}}(?:st|nd|rd|th)\s+(?:east|west)|\d{{1,2}}-\d{{1,2}}[\s|]*\d{{1,2}}(?:st|nd|rd|th)\s+(?:east|west)\s+{n})"


def header_pages(texts, teams) -> dict:
    """The 2026-27 edition opens each team section with a banner such as 'DETROIT PISTONS | 60-22 | 1ST EAST'. A page that
    carries that banner is the first page of that team's section; this is far more reliable than counting mentions."""
    import re as _re
    out = {}
    for a, full, _nick in teams:
        rx = _re.compile(_HDR.format(n=_re.escape(full)), _re.I)
        for i, t in enumerate(texts):
            if rx.search(t):
                out[a] = i + 1
                break
    return out


def index_pages(texts, teams) -> dict:
    """texts: list of page texts (page 1 first). -> {abbr: 1-based page of that team's preview}. Pages that name many teams
    (contents, standings, league-wide lists) are skipped; the best page is the one naming the team most, with a bonus when the
    name is near the top of the page."""
    low = [t.lower() for t in texts]
    names = [(a, f.lower(), n.lower()) for a, f, n in teams]
    out = {}
    skip = set()
    for i, t in enumerate(low):
        distinct = sum(1 for _a, f, n in names if f in t or re.search(r"\b" + re.escape(n) + r"\b", t))
        if distinct >= 8:
            skip.add(i)
    for a, full, nick in names:
        best, bi = 0, None
        for i, t in enumerate(low):
            if i in skip:
                continue
            c = t.count(full) * 2 + len(re.findall(r"\b" + re.escape(nick) + r"\b", t))
            if c < 2:
                continue                      # a passing mention (a standings line, a trade note) is not a preview page
            if t[:300].find(nick) >= 0 or t[:300].find(full) >= 0:
                c += 5
            if c > best:
                best, bi = c, i
        if bi is not None and best >= 4:
            out[a] = bi + 1
    out.update(header_pages(texts, teams))     # an exact section banner beats a guess
    return out


def _guess(pdf: Path) -> dict:
    cache = pdf.with_name("pages_cache.json")
    sig = [pdf.stat().st_size, int(pdf.stat().st_mtime)]
    try:
        c = json.loads(cache.read_text())
        if c.get("sig") == sig:
            return c.get("pages", {})
    except (OSError, ValueError):
        pass
    try:
        from pypdf import PdfReader
    except ImportError:
        return {}
    try:
        rd = PdfReader(str(pdf))
        texts = []
        for pg in rd.pages:
            try:
                texts.append(pg.extract_text() or "")
            except Exception:
                texts.append("")
        pages = index_pages(texts, _teams())
    except Exception as e:
        log.warning("could not index the almanac: %s", e)
        return {}
    try:
        cache.write_text(json.dumps({"sig": sig, "pages": pages}))
    except OSError:
        pass
    return pages


def status() -> dict:
    pdf = find_pdf()
    out = {"available": False, "source": SOURCE, "folder": str(folder()), "pages": {}, "indexed": False}
    if not pdf:
        return out
    pages = {}
    try:
        manual = json.loads(pdf.with_name("pages.json").read_text())
        pages = {str(k).upper(): int(v) for k, v in manual.items() if int(v) > 0}
    except (OSError, ValueError, TypeError):
        pass
    if len(pages) < 30:
        for k, v in _guess(pdf).items():
            pages.setdefault(k, v)
    out.update(available=True, name=pdf.name, size_mb=round(pdf.stat().st_size / 1e6, 1), pages=pages, indexed=bool(pages))
    return out
