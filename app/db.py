import sqlite3
from contextlib import contextmanager
from .config import DB_PATH, INCLUDED_GAME_TYPES
from .rates import parse_seconds

SCHEMA = """
CREATE TABLE IF NOT EXISTS games(
  game_id TEXT PRIMARY KEY, start_utc TEXT, status INTEGER,
  home TEXT, away TEXT, home_score INTEGER, away_score INTEGER, finalized INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS plays(
  game_id TEXT, action_number INTEGER, period INTEGER, clock TEXT, team TEXT,
  person_id INTEGER, player TEXT, action_type TEXT, sub_type TEXT, description TEXT,
  score_home INTEGER, score_away INTEGER, lineup TEXT,
  PRIMARY KEY(game_id, action_number));
CREATE TABLE IF NOT EXISTS shots(
  game_id TEXT, action_number INTEGER, period INTEGER, clock TEXT, team TEXT,
  person_id INTEGER, player TEXT, x REAL, y REAL, made INTEGER, is_three INTEGER,
  lineup TEXT, PRIMARY KEY(game_id, action_number));
CREATE TABLE IF NOT EXISTS player_games(
  game_id TEXT, person_id INTEGER, player TEXT, team TEXT,
  minutes TEXT, pts INTEGER, reb INTEGER, ast INTEGER,
  PRIMARY KEY(game_id, person_id));
CREATE TABLE IF NOT EXISTS players(
  person_id INTEGER PRIMARY KEY, name TEXT, jersey TEXT, position TEXT, team TEXT);
CREATE TABLE IF NOT EXISTS coaches(team TEXT PRIMARY KEY, name TEXT);
CREATE TABLE IF NOT EXISTS stints(
  game_id TEXT, team TEXT, seq INTEGER, period INTEGER, start_s INTEGER, end_s INTEGER, secs INTEGER,
  pf INTEGER, pa INTEGER, lineup TEXT, opp_lineup TEXT, PRIMARY KEY(game_id, team, seq));
CREATE INDEX IF NOT EXISTS idx_stints_team ON stints(team, game_id);
CREATE TABLE IF NOT EXISTS grid_scores(
  day TEXT, name TEXT COLLATE NOCASE, correct INTEGER, guesses INTEGER, rarity INTEGER, score INTEGER, created TEXT,
  PRIMARY KEY(day, name));
CREATE INDEX IF NOT EXISTS idx_grid_day ON grid_scores(day, score DESC);
CREATE INDEX IF NOT EXISTS idx_shots_player ON shots(person_id);
CREATE INDEX IF NOT EXISTS idx_shots_lineup ON shots(lineup);
"""

@contextmanager
def conn():
    c = sqlite3.connect(DB_PATH, timeout=30)  # wait for locks instead of failing
    c.execute("PRAGMA synchronous=NORMAL")
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()

def init_db():
    with conn() as c:
        c.execute("PRAGMA journal_mode=WAL")  # persistent; readers no longer block the pollers
        c.executescript(SCHEMA)
        for ddl in ("ALTER TABLE shots ADD COLUMN assist_id INTEGER",
                    "ALTER TABLE games ADD COLUMN period INTEGER",
                    "ALTER TABLE games ADD COLUMN clock TEXT",
                    "ALTER TABLE games ADD COLUMN periods TEXT",
                    "ALTER TABLE player_games ADD COLUMN stl INTEGER",
                    "ALTER TABLE player_games ADD COLUMN blk INTEGER",
                    "ALTER TABLE player_games ADD COLUMN fgm INTEGER",
                    "ALTER TABLE player_games ADD COLUMN fga INTEGER",
                    "ALTER TABLE player_games ADD COLUMN fg3m INTEGER",
                    "ALTER TABLE player_games ADD COLUMN fg3a INTEGER",
                    "ALTER TABLE player_games ADD COLUMN tov INTEGER",
                    "ALTER TABLE player_games ADD COLUMN pm INTEGER",
                    "ALTER TABLE player_games ADD COLUMN ftm INTEGER",
                    "ALTER TABLE player_games ADD COLUMN fta INTEGER",
                    "ALTER TABLE player_games ADD COLUMN oreb INTEGER",
                    "ALTER TABLE player_games ADD COLUMN dreb INTEGER",
                    "ALTER TABLE player_games ADD COLUMN seconds INTEGER",
                    "ALTER TABLE player_games ADD COLUMN pf INTEGER",
                    "ALTER TABLE games ADD COLUMN home_coach TEXT",
                    "ALTER TABLE games ADD COLUMN away_coach TEXT",
                    "ALTER TABLE shots ADD COLUMN opp_lineup TEXT"):
            try:
                c.execute(ddl)
            except sqlite3.OperationalError:
                pass  # column already exists

    backfill_seconds()
    purge_excluded_games()

def backfill_seconds():
    """Fill player_games.seconds from the stored minutes string for rows saved before the column existed."""
    with conn() as c:
        todo = [(parse_seconds(r["minutes"]), r["game_id"], r["person_id"]) for r in c.execute(
            "SELECT game_id, person_id, minutes FROM player_games WHERE seconds IS NULL AND minutes IS NOT NULL")]
        c.executemany("UPDATE player_games SET seconds=? WHERE game_id=? AND person_id=?",
                      [t for t in todo if t[0] is not None])

def purge_excluded_games():
    """Remove preseason/all-star/etc. rows left over from earlier runs."""
    keep = " OR ".join("game_id LIKE ?" for _ in INCLUDED_GAME_TYPES)
    args = tuple(t + "%" for t in sorted(INCLUDED_GAME_TYPES))
    with conn() as c:
        for table in ("plays", "shots", "player_games", "stints", "games"):
            c.execute(f"DELETE FROM {table} WHERE NOT ({keep})", args)
