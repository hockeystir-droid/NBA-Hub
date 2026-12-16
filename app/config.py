import os
from datetime import date
from pathlib import Path

TEAM = "BOS"                 # default team when a request gives no ?team=
TEAM_ID = 1610612738

NBA_TEAMS = {"ATL","BOS","BKN","CHA","CHI","CLE","DAL","DEN","DET","GSW","HOU","IND","LAC","LAL",
             "MEM","MIA","MIL","MIN","NOP","NYK","OKC","ORL","PHI","PHX","POR","SAC","SAS","TOR","UTA","WAS"}

# Teams whose games are ingested (comma-separated tricodes). Default: just the default team.
# Phase 3 league expansion = TRACKED_TEAMS=ATL,BOS,... (or all 30).
TRACKED_TEAMS = [t.strip().upper() for t in os.getenv("TRACKED_TEAMS", TEAM).split(",") if t.strip()]
bad = [t for t in TRACKED_TEAMS if t not in NBA_TEAMS]
if bad:
    raise SystemExit(f"TRACKED_TEAMS has unknown tricodes: {bad}")

DB_PATH = os.getenv("DB_PATH", "celtics.db")
# Team logos, mascots and player avatars are served from here at /static/... (see scripts/).
STATIC_DIR = Path(os.getenv("STATIC_DIR", Path(__file__).resolve().parent.parent / "static"))

# Reddit asks for a descriptive User-Agent. Put your own username in.
REDDIT_UA = os.getenv("REDDIT_UA", "celtics-hub/0.1 (by u/YOUR_USERNAME)")
# Team subreddits. Check them against Reddit with:  python -m scripts.verify_subreddits
# (the backend also warns at startup about any tracked team whose subreddit is unusable).
# Teams not listed get no Reddit posts.
TEAM_SUBREDDITS = {
    "ATL": "AtlantaHawks", "BOS": "bostonceltics", "BKN": "GoNets", "CHA": "CharlotteHornets",
    "CHI": "chicagobulls", "CLE": "clevelandcavs", "DAL": "Mavericks", "DEN": "denvernuggets",
    "DET": "DetroitPistons", "GSW": "warriors", "HOU": "rockets", "IND": "pacers",
    "LAC": "LAClippers", "LAL": "lakers", "MEM": "memphisgrizzlies", "MIA": "heat",
    "MIL": "mkebucks", "MIN": "timberwolves", "NOP": "NOLAPelicans", "NYK": "nyknicks",
    "OKC": "Thunder", "ORL": "orlandomagic", "PHI": "sixers", "PHX": "suns",
    "POR": "ripcity", "SAC": "kings", "SAS": "NBASpurs", "TOR": "torontoraptors",
    "UTA": "UtahJazz", "WAS": "washingtonwizards",
}
# "hot" matches the architecture spec; "top" returns the day's top posts instead.
REDDIT_LISTING = os.getenv("REDDIT_LISTING", "hot")
HIDDEN_FLAIRS = {"meme", "shitpost", "memes"}
LIVE_POLL_SECONDS = 4      # while a tracked game is live
IDLE_POLL_SECONDS = 60     # otherwise
REDDIT_REFRESH_SECONDS = 600
LEAGUE_SUBREDDIT = os.getenv("LEAGUE_SUBREDDIT", "nba")
# Store the scoreboard (scores, status, quarters) for every NBA game, not only tracked teams'. Cheap: it reads the
# same schedule and live-scoreboard feeds. Play-by-play and box scores are still saved only for TRACKED_TEAMS;
# any other game's box score is fetched once, when somebody opens it. Set LEAGUE_SCOREBOARD=0 to turn this off.
LEAGUE_SCOREBOARD = os.getenv("LEAGUE_SCOREBOARD", "1") not in ("0", "false", "False", "")
SCHEDULE_REFRESH_SECONDS = 6 * 3600

# NBA game IDs are 00 + type + season + number, e.g. 0022600214 = regular season, 2026-27.
# Types: 001 preseason, 002 regular season, 003 all-star, 004 playoffs, 005 play-in, 006 NBA Cup final.
# Only the types below are ingested; queries pick one with ?season_type= (default "regular").
SEASON_TYPES = {"regular": ("002",), "playoffs": ("004",), "playin": ("005",)}
INCLUDED_GAME_TYPES = {c for codes in SEASON_TYPES.values() for c in codes}

def is_included_game(game_id) -> bool:
    return str(game_id)[:3] in INCLUDED_GAME_TYPES

def current_season(today=None) -> str:
    """'2026-27'. The season rolls over in October."""
    d = today or date.today()
    y = d.year if d.month >= 10 else d.year - 1
    return f"{y}-{(y + 1) % 100:02d}"

def game_scope(season, season_type, col="game_id"):
    """SQL fragment + args restricting game ids to a season ('2026-27' or 'all') and type
    ('regular'|'playoffs'|'playin'|'all'). Season and type are read from the game_id itself,
    so no extra columns or migrations are needed."""
    parts, args = [], []
    if season != "all":
        parts.append(f"substr({col},4,2)=?"); args.append(season[2:4])
    if season_type != "all":
        codes = SEASON_TYPES[season_type]
        parts.append(f"substr({col},1,3) IN ({','.join('?' * len(codes))})"); args += list(codes)
    return (" AND ".join(parts) or "1=1"), args

def season_label(game_id) -> str:
    yy = int(str(game_id)[3:5])
    return f"20{yy:02d}-{(yy + 1) % 100:02d}"

ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*").split(",")
