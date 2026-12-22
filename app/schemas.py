"""Response and event contracts (Phase 2). FastAPI validates every response against these models, so a
payload that drifts from the contract fails loudly in tests instead of silently in the browser.
Models allow extra fields: adding a column to the database never breaks a client."""
from typing import Literal
from pydantic import BaseModel, ConfigDict

class _Open(BaseModel):
    model_config = ConfigDict(extra="allow")

class GameRow(_Open):
    game_id: str
    home: str
    away: str
    start_utc: str | None = None
    status: int | None = None            # 1 scheduled, 2 live, 3 final
    home_score: int | None = None
    away_score: int | None = None
    period: int | None = None
    clock: str | None = None             # ISO-8601 duration, e.g. PT04M18.00S
    periods: str | dict | None = None    # JSON text '{"home":[..],"away":[..]}' (clients must JSON.parse it)

class Leader(_Open):
    id: int
    player: str
    value: float
    gp: int | None = None

class RedditPost(_Open):
    title: str
    flair: str
    score: int
    comments: int
    url: str
    created: float | None = None

class Mvp(_Open):
    person_id: int
    name: str
    team: str
    pts: int
    reb: int
    ast: int
    pm: int
    game_id: str
    opp: str
    stl: int = 0
    blk: int = 0
    game_score: float | None = None

class HomeResponse(_Open):
    latest: list[GameRow]
    leaders: dict[str, list[Leader]]
    recent: list[GameRow]
    upcoming: list[GameRow]
    reddit: list[RedditPost]
    mvp: Mvp | None = None

class Shot(_Open):
    game_id: str
    x: float
    y: float
    made: int
    is_three: int
    person_id: int | None = None
    player: str | None = None
    assist_id: int | None = None
    lineup: str | None = None
    opp_lineup: str | None = None
    period: int | None = None
    clock: str | None = None
    clutch: int | None = None          # 1 = taken in clutch time (last 5:00 of the 4th or overtime, score within 5); only with with_clutch=1

class RosterPlayer(_Open):
    id: int
    name: str
    jersey: str | None = None
    position: str | None = None
    number: str | None = None
    pos: str | None = None
    gp: int = 0
    pts: float | None = None
    reb: float | None = None
    ast: float | None = None

class LineupRow(_Open):
    id: str
    ids: list[int]
    name: str
    fga: int

class StatsRow(_Open):
    id: int
    name: str
    team: str
    gp: int
    rate_gp: int
    min: float
    per_game: dict[str, float | None]
    per_75: dict[str, float | None]
    per_100: dict[str, float | None]
    shooting: dict[str, float | None]
    impact: dict[str, float | None]
    pct: dict[str, int]
    qualified: bool

class LeagueRow(_Open):
    id: int
    name: str
    team: str
    gp: int
    min: float
    pts: float; reb: float; ast: float; stl: float; blk: float; tov: float
    fgm: float; fga: float; fg3m: float; fg3a: float; ftm: float; fta: float
    pm: float
    net: float | None = None
    poss: float | None = None            # estimated on-court possessions per game (for per-75/100)

class OnOffRow(_Open):
    game: str
    secs: int
    pf: int
    pa: int
    qf: float
    qa: float

class OnOffPlayer(OnOffRow):
    pid: int

class OnOffPair(OnOffRow):
    a: int
    b: int

class OnOffLineup(OnOffRow):
    lineup: str

class Stint(_Open):
    game_id: str
    period: int
    start_clock: str
    end_clock: str
    ids: list[int]
    opp_ids: list[int]
    pf: int
    pa: int
    net_rtg: float | None = None

class OnOffResponse(_Open):
    players: list[OnOffPlayer]
    pairs: list[OnOffPair]
    lineups: list[OnOffLineup]
    teams: list[OnOffRow]
    stints: list[Stint]

# ---- server-sent events: GET /games/{id}/stream -------------------------------------------------
class ScoreEvent(BaseModel):
    type: Literal["score"] = "score"
    game_id: str
    status: int | None = None
    period: int | None = None
    clock: str | None = None
    home: int | None = None
    away: int | None = None

class PlayEvent(BaseModel):
    type: Literal["play"] = "play"
    game_id: str
    play: dict


class LeagueGame(_Open):
    game_id: str
    home: str
    away: str
    start_utc: str | None = None
    status: int | None = None
    home_score: int | None = None
    away_score: int | None = None
    period: int | None = None
    clock: str | None = None
    periods: dict | None = None          # {"home":[q1..], "away":[q1..]} (already parsed here, unlike GameRow)
    has_box: bool = False                # False: the box score is fetched the first time someone opens the game

class LeagueDay(_Open):
    date: str
    label: str                           # Today, Yesterday, Tomorrow or e.g. "Sat Dec 12"
    games: list[LeagueGame]

class LeagueLeader(_Open):
    id: int
    player: str
    team: str
    value: float
    gp: int

class Surprise(_Open):
    kind: str
    headline: str
    detail: str
    person_id: int
    name: str
    team: str
    opp: str
    game_id: str
    date: str
    rarity: float
    game_score: float | None = None

class LeagueHomeResponse(_Open):
    today: str
    days: list[LeagueDay]
    leaders: dict[str, list[LeagueLeader]]
    trivia: Surprise | None = None
    reddit: list[RedditPost]
    tracked_teams: list[str]
