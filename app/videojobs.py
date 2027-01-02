"""Renders the chart videos in the background, one at a time, and keeps the finished MP4s next to the database.

A video is identified by its kind and options (and, for charts made from stored games, how many games are stored), so asking
again returns the same file until something changes. `start()` begins a render and returns at once; `status()` reports progress."""
import hashlib, json, logging, re, threading
from pathlib import Path

from . import config, vidcharts, vidcharts2, playerbio
from .config import DB_PATH, current_season, game_scope
from .db import conn

log = logging.getLogger("celtics.videos")
DIR = Path(str(DB_PATH)).with_name("videos")
DEFAULT_PLAYERS = "Jayson Tatum,Jaylen Brown,Paul Pierce,Larry Bird"
RACE_PLAYERS = {"pts": "Larry Bird,Paul Pierce,John Havlicek,Kevin McHale,Robert Parish,Kevin Garnett,Ray Allen,Jayson Tatum,Jaylen Brown,Bill Russell",
                "fg3m": "Ray Allen,Paul Pierce,Jayson Tatum,Jaylen Brown,Larry Bird,Isaiah Thomas,Kemba Walker,Marcus Smart,Al Horford,Kyrie Irving"}
vidcharts.KINDS.update(vidcharts2.KINDS2)
LADDER_PLAYERS = "Larry Bird,Paul Pierce,John Havlicek,Kevin Garnett,Ray Allen,Jayson Tatum,Jaylen Brown,Bill Russell"
DB_KINDS = ("breathing", "skyline", "shotrain", "momentum", "lineuppulse", "horserace") + vidcharts2.DB_KINDS2
_jobs: dict = {}
_lock = threading.Lock()      # matplotlib is not thread safe: one render at a time
_state = threading.Lock()

def resolve_players(spec: str, limit: int = 6) -> list[tuple[str, str]]:
    """'Jayson Tatum,1627759' -> [(id, full name)]. Names are matched to the NBA's player list (bundled with nba_api, no network)."""
    from nba_api.stats.static import players as P
    out = []
    for part in [x.strip() for x in (spec or DEFAULT_PLAYERS).split(",") if x.strip()][:limit]:
        if part.isdigit():
            p = P.find_player_by_id(int(part))
        else:
            hits = P.find_players_by_full_name(part)
            p = next((h for h in hits if h["full_name"].lower() == part.lower()), hits[0] if hits else None)
        if not p:
            raise vidcharts.VideoError(f"no player named '{part}' (use the full name, or the player id)")
        out.append((str(p["id"]), p["full_name"]))
    if not out:
        raise vidcharts.VideoError("pick at least one player")
    return out

def _stamp(season_sql, season_args):
    with conn() as c:
        return str(tuple(c.execute(f"SELECT count(*), max(start_utc) FROM games g WHERE status=3 AND {season_sql}", season_args).fetchone()))


def _scope_opts(o, default_season="all"):
    season = o.get("season") or default_season
    if season not in ("all", "history") and not re.fullmatch(r"\d{4}-\d{2}", season):
        raise vidcharts.VideoError("bad season")
    st = o.get("season_type") or "regular"
    if st not in ("regular", "playoffs", "all"):
        raise vidcharts.VideoError("bad season type")
    return {"season": season, "season_type": st}

def _team_opt(o, key="team"):
    t = (o.get(key) or config.TEAM).upper()
    if not re.fullmatch(r"[A-Z]{2,3}", t):
        raise vidcharts.VideoError("bad team")
    return t

def _normalize2(kind, o):
    if kind == "ladder":
        return {"players": ",".join(p[0] for p in resolve_players(o.get("players") or LADDER_PLAYERS, 8))}
    if kind in ("shotgrowth", "boxtape"):
        res = resolve_players(o.get("players") or "Jayson Tatum", 1)
        return {"players": res[0][0], **_scope_opts(o)}
    if kind == "h2hrace":
        tl = [t.strip().upper() for t in (o.get("teams") or "").split(",") if t.strip()]
        if len(tl) < 2:
            raise vidcharts.VideoError("pick two teams to race")
        if any(not re.fullmatch(r"[A-Z]{2,3}", t) for t in tl[:2]):
            raise vidcharts.VideoError("bad team list")
        return {"a": tl[0], "b": tl[1], **_scope_opts(o, current_season())}
    if kind == "winprob":
        g = o.get("game_id") or ""
        if g and not re.fullmatch(r"\d{10}", g):
            raise vidcharts.VideoError("bad game id")
        return {"team": _team_opt(o), "game_id": g}
    n = {"team": _team_opt(o), **_scope_opts(o)}
    if kind in ("zonemorph", "migration", "ridgeline") and (o.get("players") or "").strip():
        n["players"] = ",".join(p[0] for p in resolve_players(o["players"], 6))
    return n

def _build_history(kind, n, pids):
    """Every season since 1996-97, fetched from the NBA site once and then kept next to the database."""
    st = n.get("season_type") or "regular"
    if kind == "shotgrowth":
        return vidcharts2.hist_growth(DIR, n["players"], st)
    if kind in ("zonemorph", "migration"):
        if pids:
            return vidcharts2.hist_player_zones(DIR, pids, st)
        from . import teampreview
        tid = teampreview._tid(n["team"])
        if not tid:
            raise vidcharts.VideoError("unknown team")
        return vidcharts2.hist_team_zones(DIR, n["team"], tid, st, int(current_season()[:4]))
    if kind == "ridgeline":
        if not pids:
            raise vidcharts.VideoError("Pick the players for the whole-history ridgeline (their games are fetched from the NBA site).")
        res = [(p, resolve_players(p)[0][1]) for p in pids]
        def seasons_of(pid):
            rows = (playerbio.profile(pid) or {}).get("regular") or []
            return sorted({r["season"] for r in rows if r.get("season")})
        return vidcharts2.hist_ridge(DIR, res, st, seasons_of)
    raise vidcharts.VideoError("Whole-history mode is only available for Shot chart growth, Shot zone morph, Shot migration and the ridgeline.")

def _build2(kind, n):
    if kind == "ladder":
        ids = n["players"].split(",")
        return vidcharts2.load_ladder([playerbio.profile(i) for i in ids], [resolve_players(i)[0][1] for i in ids])
    if kind == "winprob":
        with conn() as c:
            return vidcharts2.load_winprob(c, n["team"], n["game_id"] or None)
    pids = n["players"].split(",") if n.get("players") else None
    if n.get("season") == "history":
        return _build_history(kind, n, pids)
    sql, args = game_scope(n.get("season") or "all", n.get("season_type") or "all", "game_id")
    with conn() as c:
        if kind == "h2hrace":
            return vidcharts2.load_h2h(c, n["a"], n["b"], sql, args)
        if kind == "shotgrowth":
            return vidcharts2.load_growth(c, n["players"], sql, args)
        if kind == "boxtape":
            return vidcharts2.load_tape(c, n["players"], sql, args)
        if kind == "netbar":
            return vidcharts2.load_netbar(c, n["team"], sql, args)
        if kind == "minshare":
            return vidcharts2.load_minshare(c, n["team"], sql, args)
        if kind == "ridgeline":
            try:
                d = vidcharts2.load_ridge(c, n["team"], sql, args, pids, {p: resolve_players(p)[0][1] for p in (pids or [])})
            except vidcharts.VideoError:
                if not pids:
                    raise
                d = None
            if pids and (d is None or d["missing"]):
                # some chosen players have no stored games (other teams, past seasons): fetch everyone's career from the NBA site so they can be shown together
                try:
                    return _build_history(kind, n, pids)
                except Exception as e:
                    if d is None:
                        raise vidcharts.VideoError(f"Not all of the chosen players have stored games, and their games could not be fetched from the NBA site ({e}).")
            return d
        d = vidcharts2.load_zones(c, n["team"], sql, args, pids)
        return d

def normalize(kind: str, o: dict) -> dict:
    if kind not in vidcharts.KINDS:
        raise vidcharts.VideoError("unknown video: " + kind)
    if kind in vidcharts2.KINDS2:
        return _normalize2(kind, o)
    if kind == "barrace":
        m = o.get("metric") if o.get("metric") in ("pts", "fg3m") else "pts"
        res = resolve_players(o.get("players") or RACE_PLAYERS[m], 12)
        return {"players": ",".join(p[0] for p in res), "metric": m}
    if kind in ("comet", "agerace"):
        res = resolve_players(o.get("players") or "")
        n = {"players": ",".join(p[0] for p in res)}
        if kind == "agerace":
            m = o.get("metric") or "pts"
            n["metric"] = m if m in ("pts", "reb", "ast", "ts", "stl", "blk", "min") else "pts"
        return n
    team = (o.get("team") or config.TEAM).upper()
    if not re.fullmatch(r"[A-Z]{2,3}", team):
        raise vidcharts.VideoError("bad team")
    season = o.get("season") or current_season()
    if season != "all" and not re.fullmatch(r"\d{4}-\d{2}", season):
        raise vidcharts.VideoError("bad season")
    st = o.get("season_type") or "regular"
    if st not in ("regular", "playoffs", "all"):
        raise vidcharts.VideoError("bad season type")
    n = {"team": team, "season": season, "season_type": st}
    if kind in ("momentum", "lineuppulse"):
        g = o.get("game_id") or ""
        if g and not re.fullmatch(r"\d{10}", g):
            raise vidcharts.VideoError("bad game id")
        n = {"team": team, "game_id": g}
    if kind == "horserace":
        n = {"season": season, "season_type": st}
        tl = [t.strip().upper() for t in (o.get("teams") or "").split(",") if t.strip()][:12]
        if any(not re.fullmatch(r"[A-Z]{2,3}", t) for t in tl):
            raise vidcharts.VideoError("bad team list")
        if tl:
            n["teams"] = ",".join(sorted(set(tl)))
    if kind in ("breathing", "shotrain") and (o.get("players") or "").strip():
        n["players"] = ",".join(p[0] for p in resolve_players(o["players"], 6))
    if kind == "skyline":
        m = o.get("metric")
        n["metric"] = m if m in ("pts", "opp", "total") else "pts"
    return n

def key_for(kind, n):
    stamp = ""
    if kind in DB_KINDS and n.get("season") != "history":
        sql, args = game_scope(n.get("season") or "all", n.get("season_type") or "all", "game_id")
        stamp = _stamp(sql, args)
    return hashlib.sha1(json.dumps([kind, n, stamp, 3, "r2" if kind == "ridgeline" else ""], sort_keys=True).encode()).hexdigest()[:16]

def build_data(kind, n):
    if kind in vidcharts2.KINDS2:
        return _build2(kind, n)
    if kind == "barrace":
        ids = n["players"].split(",")
        names = [resolve_players(i)[0][1] for i in ids]
        return vidcharts.load_race([playerbio.profile(i) for i in ids], names, n["metric"])
    if kind in ("comet", "agerace"):
        ids = n["players"].split(",")
        names = [resolve_players(i)[0][1] for i in ids]
        profs = [playerbio.profile(i) for i in ids]
        data = vidcharts.load_careers(profs, names, kind, n.get("metric", "pts"))
        return data
    if kind in ("momentum", "lineuppulse"):
        with conn() as c:
            return (vidcharts.load_momentum if kind == "momentum" else vidcharts.load_lineups)(c, n["team"], n["game_id"] or None)
    sql, args = game_scope(n.get("season") or "all", n.get("season_type") or "all", "game_id")
    with conn() as c:
        pids = n["players"].split(",") if n.get("players") else None
        who = (" · " + ", ".join(resolve_players(i)[0][1].split()[-1] for i in pids)) if pids else ""
        if kind == "horserace":
            return vidcharts.load_horse(c, sql, args, n["teams"].split(",") if n.get("teams") else None)
        if kind == "shotrain":
            d = vidcharts.load_shotrain(c, n["team"], sql, args, pids)
            d["team"] = n["team"] + who + (" · " + n["season"] if n["season"] != "all" else "")
            return d
        if kind == "breathing":
            d = vidcharts.load_shots_by_month(c, n["team"], sql, args, pids)
            d["team"] = n["team"] + who + (" · " + n["season"] if n["season"] != "all" else "")
            return d
        d = vidcharts.load_skyline(c, n["team"], sql, args, n.get("metric", "pts"))
        d["team"] = n["team"] + (" · " + n["season"] if n["season"] != "all" else "")
        return d

def _run(key, kind, n, path):
    j = _jobs[key]
    try:
        j["state"] = "loading"
        data = build_data(kind, n)
        DIR.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part.mp4")
        with _lock:
            j["state"] = "rendering"
            vidcharts.render(kind, data, tmp, progress=lambda f: j.update(progress=round(f, 2)))
        tmp.replace(path)
        j.update(state="ready", progress=1.0)
    except vidcharts.VideoError as e:
        j.update(state="error", error=str(e))
    except Exception as e:   # a failed render must not take the server down
        log.exception("video %s failed", kind)
        j.update(state="error", error=f"could not render: {e}")

def start(kind: str, opts: dict, refresh=False) -> dict:
    """Begins (or finds) the video; returns {'key','state','progress','error'?}. state: queued | rendering | ready | error."""
    n = normalize(kind, opts)
    key = key_for(kind, n)
    path = DIR / f"{key}.mp4"
    with _state:
        j = _jobs.get(key)
        if refresh and j and j["state"] not in ("rendering", "queued", "loading"):
            j = None
            path.unlink(missing_ok=True)
        if path.exists() and not (j and j["state"] in ("queued", "loading", "rendering")):
            _jobs[key] = j = {"state": "ready", "progress": 1.0}
        elif not j or j["state"] == "error" and refresh:
            _jobs[key] = j = {"state": "queued", "progress": 0.0}
            threading.Thread(target=_run, args=(key, kind, n, path), daemon=True).start()
    return {"key": key, **{k: v for k, v in j.items()}}

def file_for(key: str):
    if not re.fullmatch(r"[0-9a-f]{16}", key):
        return None
    p = DIR / f"{key}.mp4"
    return p if p.exists() else None
