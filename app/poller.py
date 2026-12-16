import asyncio, json, time
from . import nba_client as nba
from .config import TRACKED_TEAMS, LEAGUE_SCOREBOARD, is_included_game, LIVE_POLL_SECONDS, IDLE_POLL_SECONDS, SCHEDULE_REFRESH_SECONDS
from .db import conn
from .lineups import FloorTracker
from .rates import parse_seconds
from . import stints as stintmod
from .schemas import ScoreEvent, PlayEvent

class Hub:
    """Fan-out of live events to SSE subscribers."""
    def __init__(self):
        self.subs: set[asyncio.Queue] = set()
    def subscribe(self):
        q = asyncio.Queue(maxsize=200); self.subs.add(q); return q
    def unsubscribe(self, q): self.subs.discard(q)
    def publish(self, event: dict):
        for q in list(self.subs):
            try: q.put_nowait(event)
            except asyncio.QueueFull: pass

hub = Hub()
_last_action: dict[str, int] = {}
_floor: dict[str, FloorTracker] = {}

def _save_game(g: dict, finalized=False):
    periods = json.dumps({"home": [x.get("score") for x in g["homeTeam"].get("periods", [])],
                          "away": [x.get("score") for x in g["awayTeam"].get("periods", [])]})
    with conn() as c:
        c.execute("""INSERT INTO games(game_id,start_utc,status,home,away,home_score,away_score,finalized,period,clock,periods)
          VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(game_id) DO UPDATE SET
          status=excluded.status, home_score=excluded.home_score, away_score=excluded.away_score,
          finalized=MAX(finalized, excluded.finalized), period=excluded.period,
          clock=excluded.clock, periods=excluded.periods""",
          (g["gameId"], g.get("gameTimeUTC"), g["gameStatus"], g["homeTeam"]["teamTricode"],
           g["awayTeam"]["teamTricode"], g["homeTeam"]["score"], g["awayTeam"]["score"],
           int(finalized), g.get("period"), g.get("gameClock"), periods))

def _process_actions(game_id: str, actions: list[dict]):
    floor = _floor.get(game_id)
    if floor is None:
        floor = _floor[game_id] = FloorTracker()
        floor.seed_starters(nba.box_score(game_id))
    seen = _last_action.get(game_id, 0)
    new = []
    with conn() as c:
        for a in sorted(actions, key=lambda a: a["actionNumber"]):
            floor.apply(a)  # replay every action so floor state stays correct
            if a["actionNumber"] <= seen:
                continue
            lineup = floor.key(a.get("teamId"))
            c.execute("""INSERT OR IGNORE INTO plays(game_id,action_number,period,clock,team,person_id,player,action_type,sub_type,
                         description,score_home,score_away,lineup) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
              (game_id, a["actionNumber"], a.get("period"), a.get("clock"), a.get("teamTricode"),
               a.get("personId"), a.get("playerNameI"), a.get("actionType"), a.get("subType"),
               a.get("description"), a.get("scoreHome"), a.get("scoreAway"), lineup))
            if a.get("isFieldGoal") and a.get("xLegacy") is not None:
                c.execute("""INSERT OR IGNORE INTO shots(game_id,action_number,period,clock,team,person_id,player,x,y,made,is_three,
                         lineup,assist_id,opp_lineup) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (game_id, a["actionNumber"], a.get("period"), a.get("clock"), a.get("teamTricode"),
                   a.get("personId"), a.get("playerNameI"), a["xLegacy"], a["yLegacy"],
                   int(a.get("shotResult") == "Made"), int(a.get("actionType") == "3pt"), lineup,
                   a.get("assistPersonId") or None,
                   floor.opp_key(a.get("teamId"))))
            new.append(a)
            _last_action[game_id] = a["actionNumber"]
    for a in new:
        hub.publish(PlayEvent(game_id=game_id, play={
            k: a.get(k) for k in ("actionNumber", "period", "clock", "teamTricode",
            "playerNameI", "description", "scoreHome", "scoreAway", "actionType")}).model_dump())

def _save_box(game_id: str):
    box = nba.box_score(game_id)
    with conn() as c:
        for side in ("homeTeam", "awayTeam"):
            t = box[side]
            for p in t["players"]:
                s = p["statistics"]
                if s.get("minutes") and not str(s["minutes"]).startswith("PT00M00"):  # skip DNPs
                    c.execute("""INSERT OR REPLACE INTO player_games
                      (game_id,person_id,player,team,minutes,pts,reb,ast,stl,blk,fgm,fga,fg3m,fg3a,tov,pm,ftm,fta,oreb,dreb,seconds,pf)
                      VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                      (game_id, p["personId"], p["name"], t["teamTricode"], s.get("minutes"),
                       s.get("points"), s.get("reboundsTotal"), s.get("assists"),
                       s.get("steals"), s.get("blocks"), s.get("fieldGoalsMade"), s.get("fieldGoalsAttempted"),
                       s.get("threePointersMade"), s.get("threePointersAttempted"),
                       s.get("turnovers"), s.get("plusMinusPoints"),
                       s.get("freeThrowsMade"), s.get("freeThrowsAttempted"),
                       s.get("reboundsOffensive"), s.get("reboundsDefensive"), parse_seconds(s.get("minutes")),
                       s.get("foulsPersonal")))
                c.execute("""INSERT INTO players(person_id,name,jersey,position,team) VALUES(?,?,?,?,?)
                  ON CONFLICT(person_id) DO UPDATE SET name=excluded.name, team=excluded.team,
                  jersey=COALESCE(excluded.jersey, jersey), position=COALESCE(excluded.position, position)""",
                  (p["personId"], p["name"], p.get("jerseyNum") or None, p.get("position") or None, t["teamTricode"]))
    return box

def _save_stints(game_id: str, actions: list[dict], box: dict):
    """Stint rows for on/off. Never blocks finalizing a game: _restint retries failures."""
    try:
        stintmod.compute_and_save(game_id, actions, box)
    except Exception as e:
        print("stints error (will retry):", game_id, repr(e))

def _stamp_coaches(game_id: str):
    """Remember who coached each side when the game was finalized, so later coaching changes
    do not rewrite history. Games finalized before the coach lookup finishes fall back to the coaches table."""
    with conn() as c:
        c.execute("""UPDATE games SET
            home_coach=COALESCE(home_coach,(SELECT name FROM coaches WHERE team=games.home)),
            away_coach=COALESCE(away_coach,(SELECT name FROM coaches WHERE team=games.away))
            WHERE game_id=?""", (game_id,))

def _tick() -> bool:
    """One poll cycle. Returns True if a Celtics game is live."""
    games = [g for g in nba.today_games()
             if (LEAGUE_SCOREBOARD or g["homeTeam"]["teamTricode"] in TRACKED_TEAMS or g["awayTeam"]["teamTricode"] in TRACKED_TEAMS)
             and is_included_game(g["gameId"])]
    live = False
    for g in games:
        status = g["gameStatus"]  # 1 scheduled, 2 live, 3 final
        if status == 1:
            _save_game(g); continue
        if not (g["homeTeam"]["teamTricode"] in TRACKED_TEAMS or g["awayTeam"]["teamTricode"] in TRACKED_TEAMS):
            # League scoreboard only: scores, quarters and live status, no play-by-play or box score.
            _save_game(g)
            hub.publish(ScoreEvent(game_id=g["gameId"], status=status, period=g.get("period"), clock=g.get("gameClock"),
                                   home=g["homeTeam"]["score"], away=g["awayTeam"]["score"]).model_dump())
            live = live or status != 3
            continue
        with conn() as c:
            done = c.execute("SELECT finalized FROM games WHERE game_id=?", (g["gameId"],)).fetchone()
        if done and done["finalized"]:
            continue
        actions = nba.play_by_play(g["gameId"])
        _process_actions(g["gameId"], actions)
        finalized = False
        if status == 3:
            # Box score first: only mark finalized once it is stored, otherwise a failed
            # fetch would leave the game finalized with no player lines and never retried.
            try:
                box = _save_box(g["gameId"])
                finalized = True
                _save_stints(g["gameId"], actions, box)
            except Exception as e:
                print("box score error (will retry next poll):", g["gameId"], repr(e))
        _save_game(g, finalized=finalized)
        if finalized:
            _stamp_coaches(g["gameId"])
        hub.publish(ScoreEvent(game_id=g["gameId"], status=status, period=g.get("period"), clock=g.get("gameClock"),
                               home=g["homeTeam"]["score"], away=g["awayTeam"]["score"]).model_dump())
        if status != 3:
            live = True
    return live

async def live_loop():
    while True:
        live = False
        try:
            live = await asyncio.to_thread(_tick)
        except Exception as e:  # never let the loop die
            print("poll error:", repr(e))
        await asyncio.sleep(LIVE_POLL_SECONDS if live else IDLE_POLL_SECONDS)

def _refresh_schedule():
    with conn() as c:
        for g in nba.season_schedule():
            h, a = g["homeTeam"], g["awayTeam"]
            if not LEAGUE_SCOREBOARD and h.get("teamTricode") not in TRACKED_TEAMS and a.get("teamTricode") not in TRACKED_TEAMS:
                continue
            if not is_included_game(g["gameId"]):
                continue
            c.execute("""INSERT INTO games(game_id,start_utc,status,home,away,home_score,away_score)
              VALUES(?,?,?,?,?,?,?) ON CONFLICT(game_id) DO UPDATE SET
              start_utc=excluded.start_utc, status=excluded.status,
              home_score=COALESCE(excluded.home_score, home_score), away_score=COALESCE(excluded.away_score, away_score)""",
              (g["gameId"], g.get("gameDateTimeUTC"), g.get("gameStatus"),
               h.get("teamTricode"), a.get("teamTricode"), h.get("score"), a.get("score")))

async def schedule_loop():
    while True:
        try:
            await asyncio.to_thread(_refresh_schedule)
        except Exception as e:
            print("schedule error:", repr(e))
        await asyncio.sleep(SCHEDULE_REFRESH_SECONDS)


def _refresh_roster():
    for team in TRACKED_TEAMS:
        tid = nba.team_id(team)
        if tid is None:
            continue
        try:
            rows = nba.team_roster(tid)
        except Exception as e:  # one team failing should not skip the rest
            print("roster error", team, repr(e)); continue
        with conn() as c:
            for r in rows:
                c.execute("""INSERT INTO players(person_id,name,jersey,position,team) VALUES(?,?,?,?,?)
                  ON CONFLICT(person_id) DO UPDATE SET name=excluded.name, team=excluded.team,
                  jersey=excluded.jersey, position=excluded.position""",
                  (r["PLAYER_ID"], r["PLAYER"], str(r.get("NUM") or "") or None, r.get("POSITION") or None, team))
        time.sleep(1)  # stats.nba.com throttles

async def roster_loop():
    while True:
        try:
            await asyncio.to_thread(_refresh_roster)
        except Exception as e:
            print("roster error:", repr(e))
        await asyncio.sleep(24 * 3600)


_bf_failed: dict[str, float] = {}   # game_id -> when it last failed
_BF_RETRY_SECONDS = 3600

def _backfill(limit: int = 3):
    """Load play-by-play, box scores and stints for completed tracked-team games we have not processed yet,
    newest first, so leaders, shot charts and on/off fill in without waiting for live games.
    A failing game is retried after an hour instead of being skipped until the next restart."""
    now = time.time()
    blocked = [g for g, t in _bf_failed.items() if now - t < _BF_RETRY_SECONDS]
    ph = ",".join("?" * len(TRACKED_TEAMS))
    skip = f" AND game_id NOT IN ({','.join('?' * len(blocked))})" if blocked else ""
    with conn() as c:
        ids = [r["game_id"] for r in c.execute(
            f"""SELECT game_id FROM games WHERE status=3 AND finalized=0 AND (home IN ({ph}) OR away IN ({ph})){skip}
                ORDER BY start_utc DESC LIMIT ?""", (*TRACKED_TEAMS, *TRACKED_TEAMS, *blocked, limit))]
    for gid in ids:
        try:
            actions = nba.play_by_play(gid)
            _process_actions(gid, actions)
            box = _save_box(gid)
            _save_stints(gid, actions, box)
            with conn() as c:
                c.execute("UPDATE games SET finalized=1 WHERE game_id=?", (gid,))
            _stamp_coaches(gid)
            _bf_failed.pop(gid, None)
        except Exception as e:
            _bf_failed[gid] = now
            print("backfill error", gid, repr(e))

_restint_tried: set[str] = set()

def _restint(limit: int = 3):
    """Build stints for finalized games that have a box score but no stints yet (games finalized before
    stints existed, or whose stint build failed). Each game is tried once per run."""
    with conn() as c:
        ids = [r["game_id"] for r in c.execute(
            """SELECT ga.game_id FROM games ga WHERE ga.status=3 AND ga.finalized=1
               AND EXISTS (SELECT 1 FROM player_games g WHERE g.game_id=ga.game_id)
               AND NOT EXISTS (SELECT 1 FROM stints s WHERE s.game_id=ga.game_id)
               ORDER BY ga.start_utc DESC LIMIT 60""") if r["game_id"] not in _restint_tried][:limit]
    for gid in ids:
        _restint_tried.add(gid)
        try:
            stintmod.compute_and_save(gid, nba.play_by_play(gid), nba.box_score(gid))
        except Exception as e:
            print("restint error", gid, repr(e))

_rebox_tried: set[str] = set()

def _rebox(limit: int = 3):
    """Re-fetch box scores saved before offensive/defensive rebounds, seconds and fouls were stored, so rate stats
    (per-75/100, usage, ...) cover old games. Each game is tried once per run."""
    with conn() as c:
        ids = [r["game_id"] for r in c.execute(
            """SELECT DISTINCT g.game_id FROM player_games g JOIN games ga ON ga.game_id=g.game_id
               WHERE ga.status=3 AND (g.oreb IS NULL OR g.pf IS NULL) ORDER BY ga.start_utc DESC LIMIT 60""")
            if r["game_id"] not in _rebox_tried][:limit]
    for gid in ids:
        _rebox_tried.add(gid)
        try:
            _save_box(gid)
        except Exception as e:
            print("rebox error", gid, repr(e))

async def backfill_loop():
    await asyncio.sleep(20)  # let the schedule load first
    while True:
        await asyncio.to_thread(_backfill)
        await asyncio.to_thread(_rebox)
        await asyncio.to_thread(_restint)
        await asyncio.sleep(120)


def _refresh_coaches(limit: int = 4) -> int:
    """Look up head coaches for opponents we do not have yet. Returns how many are still missing."""
    with conn() as c:
        opps = {r[0] for r in c.execute("SELECT home FROM games UNION SELECT away FROM games")}
        have = {r[0] for r in c.execute("SELECT team FROM coaches")}
    missing = sorted(opps - have)
    for t in missing[:limit]:
        try:
            name = nba.head_coach(t)
            if name:
                with conn() as c:
                    c.execute("INSERT OR REPLACE INTO coaches(team,name) VALUES(?,?)", (t, name))
        except Exception as e:
            print("coach error", t, repr(e))
    return max(0, len(missing) - limit)

async def coach_loop():
    await asyncio.sleep(60)
    while True:
        left = await asyncio.to_thread(_refresh_coaches)
        await asyncio.sleep(300 if left else 24 * 3600)


_box_failed: dict[str, float] = {}

def ensure_box(game_id: str) -> bool:
    """Fetch and store the box score of a finished game that was not ingested (an untracked team's game), the first time
    somebody opens it. Returns True when player lines are stored afterwards."""
    with conn() as c:
        g = c.execute("SELECT status FROM games WHERE game_id=?", (game_id,)).fetchone()
        if not g or g["status"] != 3:
            return False
        if c.execute("SELECT 1 FROM player_games WHERE game_id=?", (game_id,)).fetchone():
            return True
    if time.time() - _box_failed.get(game_id, 0) < 60:   # do not hammer the feed while it is failing
        return False
    try:
        box = _save_box(game_id)
        per = json.dumps({"home": [x.get("score") for x in box["homeTeam"].get("periods", [])],
                          "away": [x.get("score") for x in box["awayTeam"].get("periods", [])]})
        with conn() as c:
            c.execute("UPDATE games SET periods=COALESCE(periods, ?) WHERE game_id=?", (per, game_id))
        return True
    except Exception as e:
        _box_failed[game_id] = time.time()
        print("on-demand box score failed:", game_id, repr(e))
        return False
