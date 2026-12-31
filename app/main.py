import asyncio, json, re
from contextlib import asynccontextmanager
from pathlib import Path
from pydantic import BaseModel, Field
from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from . import analytics as analyticsmod
from . import stars as starsmod, leagueavg, news as newsmod, teams as teamsmod, teamyears as teamyearsmod, playerbio as playerbiomod, playerseason as playerseasonmod, standings as standingsmod, gamepreview as gamepreviewmod, teampreview as teampreviewmod, almanac as almanacmod, teamstats as teamstatsmod, teamplayoffs as teamplayoffsmod, draft as draftmod, transactions as transactionsmod, notes as notesmod, gamesync as gamesyncmod, passcode as passcodemod, otd as otdmod, admin as adminmod, contracts as contractsmod, videojobs as videomod, vidcharts as vidchartsmod, teammates as teammatesmod
from .config import (STATIC_DIR, ALLOWED_ORIGINS, TEAM, TRACKED_TEAMS, NBA_TEAMS, current_season, game_scope,
                     season_label, SEASON_TYPES)
from .db import init_db, conn
from . import clutch as clutchmod
from . import poller, reddit
from .boxscore import build_boxscore
from .meta import games_meta
from . import stats as statsmod, onoff as onoffmod, mvp as mvpmod, league as leaguemod, gridboard
from .schemas import (LeagueHomeResponse, HomeResponse, Shot, RosterPlayer, LineupRow, StatsRow, LeagueRow, OnOffResponse)

@asynccontextmanager
async def lifespan(app):
    init_db()
    tasks = [asyncio.create_task(f()) for f in
             (poller.live_loop, poller.schedule_loop, poller.roster_loop, poller.backfill_loop, poller.coach_loop, reddit.reddit_loop)]
    yield
    for t in tasks: t.cancel()

app = FastAPI(title="Celtics Hub API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["GET", "POST"], allow_headers=["X-Passcode", "Content-Type"])

# Team logos, mascots and avatars: /static/logos/{ABBR}.svg, /static/mascots/{ABBR}.png, /static/avatars/{person_id}.png.
# A missing file is a plain 404; the front end falls back to initials / the team abbreviation.
for _sub in ("logos", "mascots", "avatars/raw"):
    (STATIC_DIR / _sub).mkdir(parents=True, exist_ok=True)
@app.get("/static/avatars/{name}")
def avatar_file(name: str):
    """Existing portrait files are served as-is; for an NBA person id with no file yet, the portrait is made on first request."""
    import re as _re
    from . import avatars
    if not _re.fullmatch(r"[\w-]{1,40}\.png", name):
        raise HTTPException(status_code=404, detail="not found")
    p = STATIC_DIR / "avatars" / name
    if not p.is_file():
        p = avatars.ensure(name[:-4])
    if not p:
        raise HTTPException(status_code=404, detail="no portrait")
    return FileResponse(p, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

def rows(sql, args=()):
    with conn() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]

# ---- shared query parameters --------------------------------------------------------------
# ?team=BOS          three-letter code (case-insensitive); default BOS. "ALL" where noted.
# ?season=2026-27    default: the current season; "all" = every stored season.
# ?season_type=regular|playoffs|playin|all   default: regular.
SeasonQ = Query(None, pattern=r"^(\d{4}-\d{2}|all)$", description="e.g. 2026-27, or 'all'")
TypeQ = Query("regular", pattern=r"^(regular|playoffs|playin|all)$")

def _team(team, default=TEAM, allow_all=False):
    t = (team or default).upper()
    if t == "ALL" and allow_all:
        return t
    if t not in NBA_TEAMS:
        raise HTTPException(status_code=400, detail=f"unknown team '{team}'" + (" (ALL not supported here)" if t == "ALL" else ""))
    return t

def _scope(season, season_type, col="game_id"):
    return game_scope(season or current_season(), season_type, col)

def _team_games(team, prefix=""):
    """(sql, args) matching games the team played in; ALL matches every game."""
    if team == "ALL":
        return "1=1", []
    return f"({prefix}home=? OR {prefix}away=?)", [team, team]

# ---- endpoints ----------------------------------------------------------------------------
@app.get("/home", response_model=HomeResponse)
def home(team: str | None = None, season: str | None = SeasonQ, season_type: str = TypeQ):
    team = _team(team)
    sc, sa = _scope(season, season_type)
    tg, ta = _team_games(team)
    leaders = {}
    for key, col in (("PTS", "pts"), ("REB", "reb"), ("AST", "ast"), ("3PM", "fg3m")):
        leaders[key] = rows(f"""SELECT person_id AS id, player, ROUND(AVG({col}),1) AS value, COUNT(*) AS gp
            FROM player_games WHERE team=? AND {sc} GROUP BY person_id
            HAVING gp>=3 ORDER BY value DESC LIMIT 3""", (team, *sa))
    recent = rows(f"SELECT * FROM games WHERE status=3 AND {tg} AND {sc} ORDER BY start_utc DESC LIMIT 5", (*ta, *sa))
    upcoming = rows(f"SELECT * FROM games WHERE status=1 AND {tg} AND {sc} ORDER BY start_utc ASC LIMIT 5", (*ta, *sa))
    latest = rows(f"""SELECT * FROM games WHERE {tg} AND status IN (2,3) AND {sc}
        ORDER BY CASE status WHEN 2 THEN 0 ELSE 1 END, start_utc DESC LIMIT 1""", (*ta, *sa))
    return {"latest": latest, "leaders": leaders, "recent": recent, "upcoming": upcoming,
            "reddit": reddit.get_posts(team), "mvp": mvpmod.team_mvp(team, season or current_season(), season_type)}

@app.get("/clutch")
def clutch(team: str | None = None, season: str | None = SeasonQ, season_type: str = TypeQ):
    """Clutch stats (4th quarter / overtime, 5:00 or less, score within 5) from stored play-by-play. Tracked teams only."""
    team = _team(team)
    sc, sa = _scope(season, season_type)
    tg, ta = _team_games(team)
    games = rows(f"SELECT game_id,home,away,home_score,away_score,status FROM games WHERE status=3 AND {tg} AND {sc}", (*ta, *sa))
    ids = [g["game_id"] for g in games]
    plays = {}
    if ids:
        with conn() as c:
            for i in range(0, len(ids), 500):
                chunk = ids[i:i + 500]
                q = "SELECT * FROM plays WHERE game_id IN (%s) AND action_type!='substitution' ORDER BY game_id, action_number" % ",".join("?" * len(chunk))
                for r in c.execute(q, chunk):
                    plays.setdefault(r["game_id"], []).append(dict(r))
    out = clutchmod.summarize(games, plays, team)
    out["tracked"] = bool(plays)
    out["games_played"] = len(games)
    out["team_code"] = team
    return out

@app.get("/league/draft")
def league_draft(year: int | None = Query(None, ge=1947, le=2100)):
    """Every pick of one draft (NBA site, cached; past drafts 30 days); picks == [] when unreachable or not held yet. Default: the draft that opened the current season."""
    cur = int(current_season()[:4])
    return draftmod.get(year or cur, current_year=cur)

@app.get("/league/transactions")
def league_transactions(team: str | None = Query(None, pattern=r"^[A-Za-z]{3}$"), type: str | None = Query(None, pattern=r"^(Trade|Signing|Waiver|Release|Assignment|Other)$"),
                        limit: int = Query(300, ge=1, le=1000)):
    """Recent league transactions from the NBA player-movement feed (cached 30 minutes), newest first; items == [] when unreachable."""
    d = transactionsmod.get()
    items = d["items"]
    if team:
        items = [x for x in items if x["team"] == team.upper()]
    if type:
        items = [x for x in items if x["type"] == type]
    return {"items": items[:limit], "fetched": d["fetched"], "total": len(d["items"])}

@app.get("/league/team-stats")
def league_team_stats(season: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"), season_type: str = Query("regular", pattern=r"^(regular|playoffs)$"),
                      measure: str = Query("base", pattern=r"^(base|adv|ff|opp)$"), per: str = Query("pg", pattern=r"^(pg|tot|p100)$")):
    """Every team's stats for the Stats tab on team pages (NBA site, cached); teams == [] when unreachable."""
    cur = current_season()
    return teamstatsmod.get(season or cur, season_type, measure, per, current=cur)

@app.get("/almanac/status")
def almanac_status():
    """Whether the reader has put their own copy of the free NBA Almanac PDF in the almanac/ folder, and which page each team starts on."""
    return almanacmod.status()

@app.get("/almanac/file")
def almanac_file():
    """The reader's own Almanac PDF (never bundled with the project)."""
    pdf = almanacmod.find_pdf()
    if not pdf:
        raise HTTPException(status_code=404, detail="no almanac PDF in the almanac folder")
    return FileResponse(pdf, media_type="application/pdf", headers={"Content-Disposition": 'inline; filename="NBA-Almanac.pdf"'})

@app.get("/league/standings")
def league_standings(season: str | None = Query(None, pattern=r"^\d{4}-\d{2}$")):
    """East and West standings with seeds, clinch marks, home/road, last 10 and streak (NBA site, cached 5 minutes); empty when unreachable."""
    return standingsmod.standings(season or current_season()) or {"East": [], "West": []}

@app.get("/league/cup/history")
def league_cup_history():
    """Every NBA Cup final so far, newest first."""
    return standingsmod.history()

@app.get("/league/cup")
def league_cup(season: str | None = Query(None, pattern=r"^\d{4}-\d{2}$")):
    """NBA Cup group tables and knockout rounds for a season."""
    return standingsmod.cup(season or current_season()) or {"season": season or current_season(), "groups": [], "knockout": []}

@app.get("/league/home", response_model=LeagueHomeResponse)
def league_home(season: str | None = SeasonQ, season_type: str = TypeQ, today: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$")):
    """NBA League Homepage: the scoreboard for every game (grouped Today / Yesterday / recent), league stat leaders,
    the Surprise Stat of the Day and the r/nba hot feed. `today` (ET date) is for testing."""
    season = season or current_season()
    sb = leaguemod.scoreboard(season, season_type, today)
    return {**sb, "leaders": leaguemod.leaders(season, season_type),
            "trivia": leaguemod.surprise_stat(season, season_type, sb["today"]),
            "reddit": reddit.get_league_posts(), "tracked_teams": TRACKED_TEAMS}

@app.get("/seasons")
def seasons():
    """Seasons and season types that have stored games, for the season picker."""
    by_season: dict[str, set] = {}
    for r in rows("SELECT game_id FROM games"):
        gid = r["game_id"]
        typ = next((k for k, codes in SEASON_TYPES.items() if gid[:3] in codes), None)
        if typ:
            by_season.setdefault(season_label(gid), set()).add(typ)
    return {"current": current_season(), "tracked_teams": TRACKED_TEAMS,
            "seasons": [{"season": s, "types": sorted(t)} for s, t in sorted(by_season.items(), reverse=True)]}

@app.get("/games/{game_id}")
def game(game_id: str):
    g = rows("SELECT * FROM games WHERE game_id=?", (game_id,))
    box = rows("SELECT * FROM player_games WHERE game_id=? ORDER BY pts DESC", (game_id,))
    return {"game": g[0] if g else None, "box": box}

@app.get("/games/{game_id}/preview")
def game_preview(game_id: str):
    """Pre-game matchup (records, last five, rest, season head-to-head) for any game in the stored schedule."""
    out = gamepreviewmod.for_game(game_id)
    if out is None:
        raise HTTPException(status_code=404, detail="game not found")
    return out

@app.get("/games/{game_id}/plays")
def plays(game_id: str, after: int = 0):
    return rows("""SELECT * FROM plays WHERE game_id=? AND action_number>? ORDER BY action_number""",
                (game_id, after))

@app.get("/games/{game_id}/stream")
async def stream(game_id: str):
    q = poller.hub.subscribe()
    async def gen():
        try:
            while True:
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"; continue
                if ev["game_id"] == game_id:
                    yield f"data: {json.dumps(ev)}\n\n"
        finally:
            poller.hub.unsubscribe(q)
    return StreamingResponse(gen(), media_type="text/event-stream")

@app.get("/shots", response_model=list[Shot])
def shots(player_id: int | None = None, lineup: str | None = None,
          game_id: str | None = None, team: str | None = None,
          period: int | None = None, season: str | None = SeasonQ, season_type: str = TypeQ, with_clutch: int = Query(0, ge=0, le=1),
          against: str | None = None):
    """lineup = five person_ids joined by '-' (any order), or a lineup id as returned by /lineups.
    team defaults to BOS, except when player_id or game_id is given (then all teams, as before).
    team=ALL = no team filter. against=XXX = shots by opponents in that team's games. A game_id ignores season/season_type (a game belongs to one season)."""
    where, args = [], []
    if against:   # shots taken against this team: other teams' shots in the team's games (the defense map)
        a = _team(against)
        where.append("team!=?"); args.append(a)
        where.append("game_id IN (SELECT game_id FROM games WHERE home=? OR away=?)"); args += [a, a]
    elif team or not (player_id or game_id):
        t = _team(team, allow_all=True)
        if t != "ALL": where.append("team=?"); args.append(t)
    if player_id: where.append("person_id=?"); args.append(player_id)
    if lineup:
        parts = lineup.split("-")
        key = "-".join(sorted(parts, key=int)) if all(p.isdigit() for p in parts) else lineup
        where.append("lineup=?"); args.append(key)
    if game_id:
        where.append("game_id=?"); args.append(game_id)
    else:
        sc, sa = _scope(season, season_type); where.append(sc); args += sa
    if period: where.append("period=?"); args.append(period)
    sql = "SELECT x,y,made,is_three,player,person_id,assist_id,opp_lineup,period,clock,game_id,lineup,action_number FROM shots"
    if where: sql += " WHERE " + " AND ".join(where)
    out = rows(sql, args)
    if with_clutch and out:
        with conn() as c:
            keys = clutchmod.clutch_shot_keys(c, sorted({r["game_id"] for r in out}))
        for r in out:
            r["clutch"] = 1 if r.get("action_number") in keys.get(r["game_id"], ()) else 0
    return out

@app.get("/roster", response_model=list[RosterPlayer])
def roster(team: str | None = None, season: str | None = SeasonQ, season_type: str = TypeQ):
    """Players with season averages. Current season: current roster plus anyone who played for the
    team in scope. Past seasons: only players who played for the team that season."""
    team = _team(team)
    season = season or current_season()
    jsc, jsa = game_scope(season, season_type, "g.game_id")
    ssc, ssa = game_scope(season, season_type, "game_id")
    cond = f"p.person_id IN (SELECT person_id FROM player_games WHERE team=? AND {ssc})"
    cargs = [team, *ssa]
    if season == current_season():
        cond += " OR p.team=?"; cargs.append(team)
    return rows(f"""SELECT p.person_id AS id, p.name, p.jersey, p.position, p.jersey AS number, p.position AS pos,
        COUNT(g.game_id) AS gp, ROUND(AVG(g.pts),1) AS pts,
        ROUND(AVG(g.reb),1) AS reb, ROUND(AVG(g.ast),1) AS ast
        FROM players p LEFT JOIN player_games g ON g.person_id=p.person_id AND g.team=? AND {jsc}
        WHERE {cond} GROUP BY p.person_id ORDER BY pts DESC""", (team, *jsa, *cargs))

@app.get("/players/{person_id}")
def player(person_id: int, season: str | None = SeasonQ, season_type: str = TypeQ):
    sc, sa = _scope(season, season_type)
    info = rows("SELECT person_id AS id, name, jersey, position, team FROM players WHERE person_id=?", (person_id,))
    avg = rows(f"""SELECT COUNT(*) AS gp, ROUND(AVG(pts),1) AS pts, ROUND(AVG(reb),1) AS reb,
        ROUND(AVG(ast),1) AS ast FROM player_games WHERE person_id=? AND {sc}""", (person_id, *sa))
    sh = rows(f"""SELECT COUNT(*) AS fga, COALESCE(SUM(made),0) AS fgm, COALESCE(SUM(is_three),0) AS fg3a,
        COALESCE(SUM(CASE WHEN is_three=1 THEN made ELSE 0 END),0) AS fg3m
        FROM shots WHERE person_id=? AND {sc}""", (person_id, *sa))
    return {"player": info[0] if info else None, "averages": avg[0], "shots": sh[0]}

@app.get("/lineups", response_model=list[LineupRow])
def lineups(team: str | None = None, limit: int = 20, min_fga: int = 10,
            season: str | None = SeasonQ, season_type: str = TypeQ):
    """Most-used lineups for the team (by shots taken), with player names for the shot chart picker."""
    team = _team(team)
    sc, sa = _scope(season, season_type)
    names = {r["id"]: r["name"] for r in rows("SELECT person_id AS id, name FROM players")}
    out = []
    for r in rows(f"""SELECT lineup, COUNT(*) AS fga FROM shots WHERE team=? AND lineup!='' AND {sc}
        GROUP BY lineup HAVING COUNT(*)>=? ORDER BY fga DESC LIMIT ?""", (team, *sa, min_fga, limit)):
        ids = [int(i) for i in r["lineup"].split("-") if i]
        label = " / ".join(names.get(i, str(i)).split(" ")[-1] for i in ids)
        out.append({"id": r["lineup"], "ids": ids, "name": label, "fga": r["fga"]})
    return out

@app.get("/games/{game_id}/boxscore")
def boxscore(game_id: str, team: str | None = None):
    """Quarter scores, team comparison and player lines. team = which side is 'us' (default BOS if it
    played, else the home team); pass the away/home team to get the other side's lines."""
    poller.ensure_box(game_id)   # no-op for stored games; fetches a finished untracked game once, on demand
    try:
        box = build_boxscore(game_id, _team(team) if team else None)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if box is None:
        raise HTTPException(status_code=404, detail="game not found")
    return box

@app.get("/games")
def games(team: str | None = None, season: str | None = SeasonQ, season_type: str = TypeQ):
    """Completed games for the team with opponent, coach, result, margin and days of rest."""
    return games_meta(_team(team), season or current_season(), season_type)

@app.get("/opponents")
def opponents(team: str | None = None, season: str | None = SeasonQ, season_type: str = TypeQ):
    """Players who played against the team in stored box scores (for the opponent-player filter)."""
    team = _team(team)
    sc, sa = _scope(season, season_type)
    return rows(f"""SELECT DISTINCT person_id AS id, player AS name, team FROM player_games
        WHERE team!=? AND game_id IN (SELECT game_id FROM games WHERE (home=? OR away=?) AND {sc})
        ORDER BY team, name""", (team, team, team, *sa))

@app.get("/stats/games")
def stats_games(team: str | None = None, season: str | None = SeasonQ, season_type: str = TypeQ):
    """One row per player per completed game; the Stats tab aggregates these over the selected games.
    team=ALL returns every tracked team's players."""
    team = _team(team, allow_all=True)
    sc, sa = _scope(season, season_type, "g.game_id")
    tw, ta = ("1=1", []) if team == "ALL" else ("g.team=?", [team])
    return rows(f"""SELECT g.game_id, g.person_id, g.player, g.team, g.minutes, g.pts, g.reb, g.ast, g.stl, g.blk, g.tov,
        g.fgm, g.fga, g.fg3m, g.fg3a, g.ftm, g.fta, g.pm
        FROM player_games g JOIN games ga ON ga.game_id=g.game_id
        WHERE {tw} AND ga.status=3 AND {sc} ORDER BY ga.start_utc""", (*ta, *sa))

PoolQ = Query("tracked", pattern="^(tracked|all)$",
              description="percentile pool: players on tracked teams, or every player in stored box scores")

def _stats(response, team, season, season_type, min_gp, min_mpg, pool):
    items, info = statsmod.player_stats(team, season or current_season(), season_type, min_gp, min_mpg, pool)
    response.headers["X-Percentile-Pool"] = info
    return items

@app.get("/stats", response_model=list[StatsRow])
def stats(response: Response, team: str | None = None, season: str | None = SeasonQ, season_type: str = TypeQ,
          min_gp: int = Query(5, ge=1), min_mpg: float = Query(10.0, ge=0), pool: str = PoolQ):
    """Per-player per-game, per-75 and per-100 stats, shooting, impact metrics and percentile ranks.
    team=ALL returns every player in the pool. Pool details are in the X-Percentile-Pool response header."""
    return _stats(response, _team(team, allow_all=True), season, season_type, min_gp, min_mpg, pool)

@app.get("/league/stats", response_model=list[StatsRow])
def league_stats(response: Response, season: str | None = SeasonQ, season_type: str = TypeQ,
                 min_gp: int = Query(5, ge=1), min_mpg: float = Query(10.0, ge=0), pool: str = PoolQ):
    """Same as /stats?team=ALL, for league-wide scatter charts."""
    return _stats(response, "ALL", season, season_type, min_gp, min_mpg, pool)

@app.get("/team/{abbr}")
def team_page(abbr: str, season: str | None = SeasonQ, season_type: str = TypeQ):
    """Everything a team's landing page needs except player stats and news: record, conference standings, last ten results,
    next games and franchise history. Works for all 30 teams (it reads the stored league schedule and scores)."""
    t = _team(abbr)
    return teamsmod.team_page(t, season if season and season != "all" else current_season(), season_type if season_type != "all" else "regular")

@app.get("/team/{abbr}/years")
def team_years(abbr: str):
    """Season-by-season history for one franchise (record, seed, playoff record, how far it got); [] when the NBA site is unreachable."""
    return teamyearsmod.rows(_team(abbr))

@app.get("/team/{abbr}/roster")
def team_roster_bio(abbr: str, season: str | None = Query(None, pattern=r"^\d{4}-\d{2}$")):
    """Roster with height, weight, age, experience and school, plus the head coach (NBA site, cached); players == [] when unreachable."""
    t = _team(abbr)
    cur = current_season()
    return teampreviewmod.roster(t, season or cur, current=cur)

@app.get("/team/{abbr}/shotmap")
def team_shotmap(abbr: str, season: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"), season_type: str = Query("regular", pattern=r"^(regular|playoffs)$")):
    """A team's shots for the season on a 2.5 ft grid, with zone totals against the league (NBA site, cached); empty when unreachable."""
    t = _team(abbr)
    cur = current_season()
    return teampreviewmod.shots(t, season or cur, season_type, current=cur)

@app.get("/team/{abbr}/playoffs")
def team_playoffs(abbr: str, season: str | None = Query(None, pattern=r"^\d{4}-\d{2}$")):
    """A team's playoff run for one season, series by series with every game's score; {series: []} when the NBA site is unreachable."""
    return teamplayoffsmod.playoffs(_team(abbr), season or current_season(), current_season())

@app.get("/player/{pid}/profile")
def player_profile(pid: str):
    """Bio, college, NBA season-by-season stats (regular season and playoffs), honors and college averages for any player; {} when the NBA site is unreachable."""
    if not re.fullmatch(r"\d{1,10}", pid):
        raise HTTPException(400, "bad player id")
    return playerbiomod.profile(pid)

@app.get("/player/{pid}/season")
def player_season(pid: str, season: str | None = None, season_type: str = "regular"):
    """Game-by-game box rows, games and every shot for any player (from the NBA site, cached an hour): {games, rows, shots}, or {} when unreachable."""
    if not re.fullmatch(r"\d{1,10}", pid):
        raise HTTPException(400, "bad player id")
    if season and not re.fullmatch(r"\d{4}-\d{2}", season):
        raise HTTPException(400, "bad season")
    return playerseasonmod.season_data(pid, season or current_season(), "Playoffs" if season_type == "playoffs" else "Regular Season")

# ---- chart videos (MP4) ------------------------------------------------------------------------
@app.get("/videos/kinds")
def video_kinds():
    return [{"kind": k, "name": v} for k, v in vidchartsmod.KINDS.items()]

@app.get("/videos/games")
def video_games(team: str, need: str = "plays", limit: int = 40):
    """Finished games of a team that have stored play-by-play (need=plays) or lineup stints (need=stints): the choices for the game-based videos."""
    tbl = "stints" if need == "stints" else "plays"
    with conn() as c:
        rows = c.execute(f"SELECT game_id,start_utc,home,away,home_score,away_score FROM games g WHERE (home=? OR away=?) AND status=3 "
                         f"AND EXISTS (SELECT 1 FROM {tbl} t WHERE t.game_id=g.game_id) ORDER BY start_utc DESC LIMIT ?", (_team(team), _team(team), max(1, min(limit, 200)))).fetchall()
    return [{"id": r["game_id"], "date": str(r["start_utc"])[:10], "home": r["home"], "away": r["away"], "score": f'{r["home_score"]}-{r["away_score"]}'} for r in rows]

@app.get("/videos/{kind}")
def video_start(kind: str, players: str | None = None, metric: str | None = None, team: str | None = None, season: str | None = None,
                season_type: str | None = None, game_id: str | None = None, teams: str | None = None, refresh: int = 0):
    """Starts rendering the video (or finds the finished one) and reports {key, state, progress}; poll until state is 'ready', then play /videos/file/{key}.mp4."""
    try:
        r = videomod.start(kind, {"players": players, "metric": metric, "team": team, "season": season, "season_type": season_type, "game_id": game_id, "teams": teams}, bool(refresh))
    except vidchartsmod.VideoError as e:
        raise HTTPException(400, str(e))
    if r["state"] == "ready":
        r["url"] = f"/videos/file/{r['key']}.mp4"
    return r

@app.get("/videos/file/{key}.mp4")
def video_file(key: str):
    p = videomod.file_for(key)
    if not p:
        raise HTTPException(404, "no such video (it may not be finished yet)")
    return FileResponse(p, media_type="video/mp4", headers={"Content-Disposition": f'inline; filename="celtics-hub-{key}.mp4"'})

@app.get("/team/{abbr}/contracts")
def team_contracts(abbr: str):
    """Contracts by season from Basketball-Reference (cached 24 hours); {team, error} when it cannot be had."""
    return contractsmod.get(_team(abbr))

@app.get("/team/{abbr}/schedule")
def team_schedule(abbr: str, season: str | None = SeasonQ, season_type: str = TypeQ):
    """The team's whole season: played games (score, running record) and the games still to come."""
    t = _team(abbr)
    return teamsmod.schedule(t, season if season and season != "all" else current_season(), season_type if season_type != "all" else "regular")

@app.get("/team/{abbr}/runs")
def team_runs(abbr: str, season: str | None = SeasonQ, season_type: str = TypeQ):
    """Runs analytics from stored play-by-play for the team's finished games."""
    t = _team(abbr)
    return analyticsmod.runs(t, season if season and season != "all" else current_season(), season_type if season_type != "all" else "regular")

@app.get("/team/{abbr}/quarters")
def team_quarters(abbr: str, season: str | None = SeasonQ, season_type: str = TypeQ):
    """Quarters analytics from stored play-by-play for the team's finished games."""
    t = _team(abbr)
    return analyticsmod.quarters(t, season if season and season != "all" else current_season(), season_type if season_type != "all" else "regular")

@app.get("/team/{abbr}/leverage")
def team_leverage(abbr: str, season: str | None = SeasonQ, season_type: str = TypeQ):
    """Leverage analytics from stored play-by-play for the team's finished games."""
    t = _team(abbr)
    return analyticsmod.leverage(t, season if season and season != "all" else current_season(), season_type if season_type != "all" else "regular")

@app.get("/team/{abbr}/flows")
def team_flows(abbr: str, season: str | None = SeasonQ, season_type: str = TypeQ):
    """Every finished game's lead line (team score minus opponent), downsampled to 60 points, for the Game-flow spaghetti chart."""
    t = _team(abbr)
    return teamsmod.flows(t, season if season and season != "all" else current_season(), season_type if season_type != "all" else "regular")

@app.get("/pool/slate")
def pool_slate(dates: str = Query("", max_length=300)):
    """Games on each ET date (comma separated, up to 20) for the prediction pool: {date: [games]}."""
    return otdmod.slate([x.strip() for x in dates.split(",") if x.strip()])

@app.get("/onthisday")
def on_this_day(md: str | None = Query(None, pattern=r"^\d{2}-\d{2}$"), today: str | None = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$")):
    """Finished games stored for this month-day (default: today, ET) in earlier years, with each game's top scorer when its box score is stored."""
    from .league import et_today
    t = today or et_today()
    return otdmod.on_this_day(md or t[5:], t)

@app.get("/news")
async def news(team: str | None = None):
    """Headlines: the team's own stories (left column on the home page) and general NBA stories (right column).
    Feeds are public RSS; both lists are empty when the network is blocked and the page then hides the box."""
    return await newsmod.get_news(_team(team))

@app.get("/league/nba")
def league_nba(season: str | None = SeasonQ, season_type: str = TypeQ):
    """Every NBA player's per-game season averages (all 30 teams, from stats.nba.com, cached six hours). Feeds the Stats tab's
    league-average line. Empty list when the NBA site cannot be reached; the page then uses the Celtics average instead."""
    return leagueavg.rows(season or current_season(), season_type)

@app.get("/league", response_model=list[LeagueRow])
def league(season: str | None = SeasonQ, season_type: str = TypeQ, min_gp: int = Query(1, ge=1), pool: str = PoolQ):
    """Per-game averages for every player in the pool (feeds the Stats tab's league percentiles).
    With only some teams tracked, the pool is those teams' players, so the front end falls back to team shading."""
    return statsmod.league_rows(season or current_season(), season_type, min_gp, pool)

@app.get("/onoff", response_model=OnOffResponse)
def onoff(team: str | None = None, season: str | None = SeasonQ, season_type: str = TypeQ,
          game_id: str | None = None, stints: bool = False):
    """Per-game on-court rows (players, pairs, lineups, teams) for on/off and net rating. Add stints=true (or
    pass game_id) for the stint segments behind the lineup barcode. Games without a complete box score are
    left out of the rows, not guessed."""
    return onoffmod.build(_team(team), season or current_season(), season_type, game_id, stints or bool(game_id))

@app.get("/wowy")
def wowy(players: str, team: str | None = None, season: str | None = SeasonQ, season_type: str = TypeQ, games: str | None = None):
    """On/off combinations of 1-4 players (comma-separated person_ids): minutes, points per 100 and the change from the
    team's whole sample for every combination that happened. games = optional comma-separated game ids to limit to."""
    try:
        pids = [int(x) for x in players.split(",") if x.strip()]
    except ValueError:
        raise HTTPException(status_code=400, detail="players must be person_ids separated by commas")
    if not 1 <= len(pids) <= 4 or len(set(pids)) != len(pids):
        raise HTTPException(status_code=400, detail="choose 1 to 4 different players")
    gids = [g for g in (games or "").split(",") if g.strip()][:400]
    return onoffmod.wowy(_team(team), season or current_season(), season_type, pids, gids or None)

# ---- Immaculate Grid leaderboard (one score per name per daily board; see app/gridboard.py) --------
@app.post("/grid/score")
def grid_score(p: gridboard.GridScore):
    try:
        return gridboard.submit(p)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/grid/leaderboard")
def grid_leaderboard(day: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$"), limit: int = Query(50, ge=1, le=100)):
    return gridboard.board(day, limit)

# ---- shared passcode for the endpoints below that hold personal data (see app/passcode.py) --------
@app.get("/auth/status")
def auth_status():
    return {"required": bool(passcodemod.configured())}

@app.get("/auth/check", dependencies=[Depends(passcodemod.require)])
def auth_check():
    return {"ok": True}

# ---- private player notes, shared by every device (see app/notes.py) --------
@app.get("/notes", dependencies=[Depends(passcodemod.require)])
def notes_get():
    return notesmod.state()

@app.post("/notes/sync", dependencies=[Depends(passcodemod.require)])
def notes_sync(p: notesmod.NoteSync):
    return notesmod.sync(p)

# ---- Games tab streaks and daily results, shared by every device (see app/gamesync.py) --------
@app.get("/gamesync", dependencies=[Depends(passcodemod.require)])
def gamesync_get():
    return gamesyncmod.state()

@app.post("/gamesync/sync", dependencies=[Depends(passcodemod.require)])
def gamesync_sync(p: gamesyncmod.GameSync):
    return gamesyncmod.sync(p)

# ---- starred players, shared by every device (see app/stars.py) --------
@app.get("/stars", dependencies=[Depends(passcodemod.require)])
def stars_get():
    return starsmod.state()

@app.post("/stars/sync", dependencies=[Depends(passcodemod.require)])
def stars_sync(p: starsmod.StarSync):
    return starsmod.sync(p)

# ---- admin page (see app/admin.py) -------------------------------------
@app.get("/admin/status", dependencies=[Depends(adminmod.guard)])
def admin_status():
    return adminmod.status()

@app.post("/admin/integrity", dependencies=[Depends(adminmod.guard)])
def admin_integrity():
    return adminmod.integrity()

@app.post("/admin/clear-caches", dependencies=[Depends(adminmod.guard)])
def admin_clear_caches():
    return adminmod.clear_caches()

class RedditCreds(BaseModel):
    client_id: str = Field(max_length=100)
    client_secret: str = Field(max_length=100)

@app.post("/admin/reddit", dependencies=[Depends(adminmod.guard)])
async def admin_reddit(p: RedditCreds):
    return await adminmod.reddit_save(p.client_id.strip(), p.client_secret.strip())

@app.post("/admin/reddit/clear", dependencies=[Depends(adminmod.guard)])
def admin_reddit_clear():
    return adminmod.reddit_clear()

@app.post("/admin/backup", dependencies=[Depends(adminmod.guard)])
def admin_backup():
    return adminmod.backup()

@app.get("/health")
def health():
    return {"status": "ok", "team": TEAM, "tracked_teams": TRACKED_TEAMS, "season": current_season(), "reddit": dict(reddit.status), "news": dict(newsmod.status), "reddit_oauth": reddit.using_oauth()}

ROOT = Path(__file__).resolve().parent.parent

def _page(name: str, inject: bool = False):
    f = ROOT / name
    if not f.exists():
        return None
    html = f.read_text(encoding="utf-8")
    if inject:   # the page then talks to the server it came from, with no configuration
        html = html.replace("<!--celtics-api-->", "<script>window.CELTICS_API=location.origin</script>", 1)
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})

@app.get("/", response_class=HTMLResponse)
def index():
    return (_page("Celtics_Hub.html", inject=True) or _page("index.html")
            or HTMLResponse("<h1>Celtics Hub API Running</h1><p>Visit <a href='/docs'>/docs</a> for endpoints.</p>"))

# ---- install as an app on a phone or computer (see static/pwa and README) --------
PWA_MANIFEST = {
    "name": "Celtics Hub", "short_name": "Celtics Hub", "description": "Celtics and NBA stats, shot charts, games and more.",
    "start_url": "/", "scope": "/", "display": "standalone", "orientation": "any",
    "background_color": "#0e1511", "theme_color": "#0e1511",
    "icons": [
        {"src": "/static/pwa/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": "/static/pwa/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
        {"src": "/static/pwa/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ],
    "shortcuts": [
        {"name": "Games", "url": "/#games", "icons": [{"src": "/static/pwa/icon-192.png", "sizes": "192x192"}]},
        {"name": "Starred", "url": "/#starred", "icons": [{"src": "/static/pwa/icon-192.png", "sizes": "192x192"}]},
        {"name": "Live", "url": "/#live", "icons": [{"src": "/static/pwa/icon-192.png", "sizes": "192x192"}]},
    ],
}

@app.get("/manifest.webmanifest")
def pwa_manifest():
    return Response(json.dumps(PWA_MANIFEST), media_type="application/manifest+json", headers={"Cache-Control": "no-cache"})

@app.get("/sw.js")
def pwa_sw():
    f = ROOT / "static" / "pwa" / "sw.js"
    if not f.exists():
        raise HTTPException(404, "No service worker installed")
    return Response(f.read_text(encoding="utf-8"), media_type="application/javascript", headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})

@app.get("/lite", response_class=HTMLResponse)
def lite():
    return _page("index.html") or HTMLResponse("<h1>No lite page installed</h1>", status_code=404)


# ---- teammate-path game: who played with whom (see app/teammates.py) ---------------------------------
@app.get("/teammates/status")
def teammates_status():
    return teammatesmod.status()

@app.get("/teammates/graph")
def teammates_graph():
    g = teammatesmod.load()
    if not g:
        raise HTTPException(404, "The teammate data has not been built yet (Admin page -> Build teammate data)")
    return JSONResponse(g, headers={"Cache-Control": "public, max-age=3600"})

@app.post("/admin/teammates/build", dependencies=[Depends(adminmod.guard)])
def admin_teammates_build(start: int | None = None):
    if start:
        teammatesmod.FIRST_YEAR = max(1946, min(int(start), 2100))
    return {"started": teammatesmod.start_background()}
