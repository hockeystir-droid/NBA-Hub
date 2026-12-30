"""Admin page: server health at a glance, plus a few safe maintenance actions.

Guard: with SYNC_PASSCODE set, every admin call needs the passcode. With none set, admin is only available from the machine the server runs on
(a request that came through the tunnel carries X-Forwarded-For and is refused). No call here ever returns a secret value."""
import importlib, os, sqlite3, subprocess, sys, time
from pathlib import Path
from fastapi import HTTPException, Request
from . import config, passcode, reddit, news, teammates
from .db import conn

ROOT = Path(__file__).resolve().parent.parent
STARTED = time.time()
DB = Path(str(config.DB_PATH))
TABLES = ("games", "plays", "shots", "player_games", "players", "stints", "stars", "notes", "gamesync", "grid_scores")
CACHE_PREFIXES = ("pseason_", "player_", "team_years_", "tm_po_", "teamstats_", "draft_", "contracts_")
CACHE_FILES = ("transactions.json",)
CACHE_MODULES = ("draft", "leagueavg", "onoff", "playerbio", "playerseason", "standings", "stats", "teamplayoffs", "teampreview", "teamstats", "teamyears", "transactions", "contracts", "news", "reddit")


def guard(request: Request):
    if passcode.configured():
        return passcode.require(request)
    local = request.client and request.client.host in ("127.0.0.1", "::1", "localhost") and not request.headers.get("x-forwarded-for")
    if not local:
        raise HTTPException(403, "Admin is only open from the server itself until SYNC_PASSCODE is set in .env")


def _cache_files():
    d = DB.parent
    out = [f for f in d.glob("*.json") if f.name.startswith(CACHE_PREFIXES) or f.name in CACHE_FILES]
    return out


def _backup_info():
    repo = Path("~/Desktop/celtics-hub-backups").expanduser()
    fs = sorted(repo.glob("celtics-*.db.gz")) if repo.is_dir() else []
    if not fs:
        return {"repo": repo.is_dir(), "count": 0, "latest": None, "age_hours": None, "size_mb": None}
    f = fs[-1]
    return {"repo": True, "count": len(fs), "latest": f.name, "age_hours": round((time.time() - f.stat().st_mtime) / 3600, 1), "size_mb": round(f.stat().st_size / 1e6, 1)}


def status() -> dict:
    tables, games = {}, {}
    with conn() as c:
        for t in TABLES:
            try:
                tables[t] = c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            except sqlite3.OperationalError:
                tables[t] = None
        games = {str(r["status"]): r["n"] for r in c.execute("SELECT status, COUNT(*) AS n FROM games GROUP BY status")}
        newest = c.execute("SELECT game_id,start_utc,home,away FROM games WHERE status=3 ORDER BY start_utc DESC LIMIT 1").fetchone()
        oldest = c.execute("SELECT MIN(start_utc) FROM games").fetchone()[0]
    files = _cache_files()
    wal = DB.with_name(DB.name + "-wal")
    return {
        "uptime_s": int(time.time() - STARTED), "season": config.current_season() if hasattr(config, "current_season") else None, "team": config.TEAM,
        "tracked_teams": list(config.TRACKED_TEAMS),
        "db": {"path": DB.name, "mb": round(DB.stat().st_size / 1e6, 1) if DB.exists() else 0, "wal_mb": round(wal.stat().st_size / 1e6, 1) if wal.exists() else 0,
               "tables": tables, "games_by_status": games, "newest_final": dict(newest) if newest else None, "oldest_game": oldest},
        "caches": {"files": len(files), "mb": round(sum(f.stat().st_size for f in files) / 1e6, 2)},
        "backup": _backup_info(),
        "security": {"passcode_set": bool(passcode.configured()), "reddit_oauth": reddit.using_oauth(), "allowed_origins": list(config.ALLOWED_ORIGINS)},
        "feeds": {"reddit": dict(reddit.status), "news": dict(news.status)},
        "teammates": teammates.status(),
        "almanac_pdf": any((ROOT / "almanac").glob("*.pdf")) if (ROOT / "almanac").is_dir() else False,
    }


def integrity() -> dict:
    with conn() as c:
        r = c.execute("PRAGMA integrity_check").fetchone()[0]
        fk = c.execute("PRAGMA page_count").fetchone()[0]
    return {"result": r, "pages": fk}


def clear_caches() -> dict:
    """Forget every cached NBA/news response (memory and the JSON files beside the database). Stored games and personal data are not touched."""
    mem = 0
    for name in CACHE_MODULES:
        try:
            m = importlib.import_module(f"app.{name}")
        except ImportError:
            continue
        c = getattr(m, "_cache", None)
        if isinstance(c, dict):
            mem += len(c)
            c.clear()
    n = 0
    for f in _cache_files():
        try:
            f.unlink(); n += 1
        except OSError:
            pass
    return {"memory_entries": mem, "files_removed": n}


def backup() -> dict:
    p = subprocess.run([sys.executable, "-m", "scripts.backup_db"], cwd=str(ROOT), capture_output=True, text=True, timeout=180)
    tail = "\n".join((p.stdout + p.stderr).strip().splitlines()[-6:])
    return {"ok": p.returncode == 0, "output": tail}


import re
_CRED = re.compile(r"^[A-Za-z0-9_-]{8,80}$")


def _write_env(updates: dict):
    """Set or remove KEY=value lines in .env (value None removes), keeping every other line, and keep the file private."""
    f = passcode.ENV_FILE
    lines = f.read_text(encoding="utf-8").splitlines() if f.exists() else []
    keep = [ln for ln in lines if not any(ln.strip().startswith(k + "=") for k in updates)]
    keep += [f"{k}={v}" for k, v in updates.items() if v is not None]
    tmp = f.with_name(f.name + ".tmp")
    tmp.write_text("\n".join(keep) + "\n", encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, f)


async def reddit_save(cid: str, secret: str) -> dict:
    """Store the Reddit app credentials in .env, switch to them, and test them with a real sign-in. The secret is never returned."""
    import httpx
    if not _CRED.match(cid or "") or not _CRED.match(secret or ""):
        raise HTTPException(400, "Those do not look like a Reddit client id and secret (letters, digits, - and _ only).")
    _write_env({"REDDIT_CLIENT_ID": cid, "REDDIT_CLIENT_SECRET": secret})
    reddit.set_credentials(cid, secret)
    try:
        async with httpx.AsyncClient(timeout=15, headers={"User-Agent": config.REDDIT_UA}) as c:
            await reddit._token(c)
        return {"ok": True, "message": "Saved. Reddit accepted the sign-in."}
    except Exception as e:
        return {"ok": False, "message": f"Saved, but Reddit did not accept the sign-in ({type(e).__name__}). Check the id and secret."}


def reddit_clear() -> dict:
    _write_env({"REDDIT_CLIENT_ID": None, "REDDIT_CLIENT_SECRET": None})
    reddit.set_credentials("", "")
    return {"ok": True, "message": "Reddit sign-in removed. The anonymous feed is used again."}
