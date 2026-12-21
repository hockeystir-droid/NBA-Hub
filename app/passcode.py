"""One shared passcode for the endpoints that hold personal data and accept writes (starred players, notes, game streaks).

Set SYNC_PASSCODE in .env. With it unset the endpoints stay open (and /auth/status says so). Each device sends it in the X-Passcode header;
the page asks for it once and remembers it. Wrong guesses are counted per address: too many in a short while and that address is
refused for a bit, whatever it sends."""
import hmac, os, time
from fastapi import HTTPException, Request

MAX_FAILS, WINDOW = 8, 600          # this many wrong tries inside WINDOW seconds locks that address out
_fails: dict[str, list[float]] = {}


def configured() -> str:
    return os.getenv("SYNC_PASSCODE", "").strip()


def _now() -> float:
    return time.time()


def _who(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "?")) or "?"


def _recent(ip: str) -> list[float]:
    cut = _now() - WINDOW
    lst = [t for t in _fails.get(ip, []) if t > cut]
    if lst:
        _fails[ip] = lst
    else:
        _fails.pop(ip, None)
    if len(_fails) > 2000:           # never let a flood of addresses grow the table without bound
        _fails.clear()
    return lst


def require(request: Request):
    code = configured()
    if not code:
        return
    ip = _who(request)
    if len(_recent(ip)) >= MAX_FAILS:
        raise HTTPException(429, "Too many wrong passcodes. Try again in a few minutes.")
    given = request.headers.get("x-passcode", "")
    if not given or not hmac.compare_digest(given.encode(), code.encode()):
        _fails.setdefault(ip, []).append(_now())
        raise HTTPException(401, "Passcode needed")
