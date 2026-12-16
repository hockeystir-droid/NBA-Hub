"""python -m tests.test_league : league scoreboard, leaders, Surprise Stat, r/nba feed, league-only ingestion, on-demand box scores."""
import os, tempfile, json, time
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
os.environ["TRACKED_TEAMS"] = "BOS"
from fastapi.testclient import TestClient
from app import db, config, poller, reddit, league
import app.main as m
config.current_season = lambda today=None: "2026-27"; m.current_season = config.current_season
db.init_db()
TODAY = "2026-12-10"

def sql(q, *a):
    with db.conn() as c:
        return [dict(r) for r in c.execute(q, a)]

def game(c, gid, utc, status, home, away, hs, as_, periods=None):
    c.execute("INSERT INTO games(game_id,start_utc,status,home,away,home_score,away_score,finalized,periods,period,clock) VALUES(?,?,?,?,?,?,?,1,?,?,?)",
              (gid, utc, status, home, away, hs, as_, json.dumps(periods) if periods else None, 3 if status == 2 else None, "PT04M10.00S" if status == 2 else None))
def line(c, gid, pid, name, team, pts, reb, ast, stl=0, blk=0, fgm=None, fga=None, minutes="PT30M00.00S"):
    c.execute("""INSERT INTO player_games(game_id,person_id,player,team,minutes,seconds,pts,reb,ast,stl,blk,tov,fgm,fga,fg3m,fg3a,ftm,fta,oreb,dreb,pf,pm)
                 VALUES(?,?,?,?,?,1800,?,?,?,?,?,1,?,?,2,5,2,2,1,?,2,0)""",
              (gid, pid, name, team, minutes, pts, reb, ast, stl, blk, fgm if fgm is not None else pts // 3, fga if fga is not None else pts // 2, reb - 1))
with db.conn() as c:
    q = {"home": [25, 30, 28, 27], "away": [20, 22, 30, 24]}
    # Today (ET): one live game LAL-DEN, one scheduled. Yesterday: two finals. Three days ago: one final. 20 days ago: out of the window.
    game(c, "0022600301", "2026-12-10T23:30:00Z", 2, "DEN", "LAL", 54, 50)
    game(c, "0022600302", "2026-12-11T00:30:00Z", 1, "MIA", "NYK", None, None)
    game(c, "0022600290", "2026-12-10T00:30:00Z", 3, "BOS", "MIA", 110, 100, q)          # 2026-12-09 ET = yesterday
    game(c, "0022600291", "2026-12-10T01:00:00Z", 3, "OKC", "GSW", 120, 118)              # untracked, no box yet
    game(c, "0022600270", "2026-12-07T00:00:00Z", 3, "BOS", "NYK", 99, 90)                # 2026-12-06 ET
    game(c, "0022600200", "2026-11-20T00:00:00Z", 3, "BOS", "CHI", 90, 80)
    game(c, "0012600005", "2026-12-09T00:00:00Z", 3, "BOS", "CHI", 90, 80)                # preseason id: still just rows; excluded by scope
    # Yesterday's BOS-MIA box: a triple-double, a 41-point night, and ordinary lines
    line(c, "0022600290", 1, "Tatum Test", "BOS", 31, 11, 10, 1, 0, 11, 20)
    line(c, "0022600290", 2, "Brown Test", "BOS", 18, 5, 3)
    line(c, "0022600290", 3, "Hero Test", "MIA", 41, 6, 4, 0, 0, 14, 24)
    line(c, "0022600290", 4, "Role Test", "MIA", 6, 3, 1)
    # Older BOS game for leaders (min 3 GP needs three games)
    for gid in ("0022600270", "0022600200"):
        line(c, gid, 1, "Tatum Test", "BOS", 28, 9, 7, 1, 1); line(c, gid, 3, "Hero Test", "MIA", 20, 4, 2)
        line(c, gid, 2, "Brown Test", "BOS", 22, 5, 3)
    for pid, nm in ((1, "Tatum Test"), (2, "Brown Test"), (3, "Hero Test"), (4, "Role Test")):
        c.execute("INSERT OR REPLACE INTO players(person_id,name,team) VALUES(?,?,?)", (pid, nm, "BOS"))
client = TestClient(m.app)

# ---- 1 scoreboard: grouping, labels, ordering, window, scope -----------------------------------------------------------
r = client.get("/league/home", params={"today": TODAY}); assert r.status_code == 200, r.text[:300]
d = r.json()
labels = [x["label"] for x in d["days"]]
assert labels == ["Today", "Yesterday", "Sun Dec 6"] or labels[:2] == ["Today", "Yesterday"], labels
assert [x["date"] for x in d["days"]][:2] == ["2026-12-10", "2026-12-09"], [x["date"] for x in d["days"]]
today = d["days"][0]["games"]
assert [g["game_id"] for g in today] == ["0022600301", "0022600302"], "live game first, then the scheduled one"
assert today[0]["status"] == 2 and today[0]["period"] == 3 and today[0]["periods"] is None
yest = {g["game_id"]: g for g in d["days"][1]["games"]}
assert set(yest) == {"0022600290", "0022600291"}
assert yest["0022600290"]["periods"] == {"home": [25, 30, 28, 27], "away": [20, 22, 30, 24]} and yest["0022600290"]["has_box"] is True
assert yest["0022600291"]["has_box"] is False and yest["0022600291"]["home_score"] == 120
all_ids = {g["game_id"] for day in d["days"] for g in day["games"]}
assert "0022600200" not in all_ids and "0012600005" not in all_ids, "outside the 7-day window / preseason excluded"
print("1 scoreboard: Today / Yesterday / recent, live first, quarters parsed, box flag, window and scope")

# ---- 2 leaders ----------------------------------------------------------------------------------------------------------
L = d["leaders"]; assert set(L) == {"PTS", "REB", "AST", "3PM", "STOCKS"}
assert L["PTS"][0]["player"] == "Tatum Test" and L["PTS"][0]["value"] == 29.0 and L["PTS"][0]["gp"] == 3 and L["PTS"][0]["team"] == "BOS", L["PTS"]
assert [x["player"] for x in L["PTS"]] == ["Tatum Test", "Brown Test", "Hero Test"][:len(L["PTS"])] or L["PTS"][1]["player"] in ("Hero Test", "Brown Test")
assert L["PTS"] == sorted(L["PTS"], key=lambda x: -x["value"])
assert all(x["gp"] >= 3 for k in L for x in L[k]), "min 3 games"
assert L["STOCKS"][0]["player"] == "Tatum Test" and L["STOCKS"][0]["value"] == 1.7, L["STOCKS"][0]
print("2 league leaders: per-game averages, min games, five categories")

# ---- 3 Surprise Stat: latest game day (ET), rarest candidate ----------------------------------------------------------
t = d["trivia"]; assert t and t["date"] == "2026-12-09" and t["kind"] == "triple-double" and t["name"] == "Tatum Test", t
assert "triple-double" in t["headline"] and "MIA" in t["detail"] and t["game_id"] == "0022600290"
with db.conn() as c:
    c.execute("UPDATE player_games SET pts=18, reb=4, ast=3 WHERE game_id='0022600290' AND person_id=1")   # no triple-double now
t2 = client.get("/league/home", params={"today": TODAY}).json()["trivia"]
assert t2["kind"] == "40-point game" and t2["name"] == "Hero Test" and t2["person_id"] == 3, t2
assert league.surprise_stat("2026-27", "regular", "2026-12-10") == league.surprise_stat("2026-27", "regular", "2026-12-10"), "deterministic"
with db.conn() as c:
    c.execute("DELETE FROM player_games WHERE game_id='0022600290' AND person_id=3")
t3 = client.get("/league/home", params={"today": TODAY}).json()["trivia"]
assert t3["kind"] == "best game" and t3["game_score"] is not None, t3
assert league.surprise_stat("2026-27", "regular", "2026-11-01") is None, "nothing played yet -> no card"
print("3 Surprise Stat picks the rarest candidate from the latest game day and is deterministic")

# ---- 4 r/nba feed -----------------------------------------------------------------------------------------------------
class FakeResp:
    status_code = 200
    def raise_for_status(self): pass
    def json(self):
        ch = lambda t, **k: {"data": {"title": t, "score": k.get("score", 5), "num_comments": 3, "permalink": "/r/nba/x", "created_utc": 1, **k}}
        return {"data": {"children": [ch("Pinned daily thread", stickied=True, score=999), ch("Big news", score=900, link_flair_text="News"),
                                       ch("lol meme", score=800, link_flair_text="Meme"), ch("Highlights", score=300, link_flair_text="Highlight"),
                                       ch("nsfw", score=700, over_18=True)]}}
class FakeClient:
    seen = []
    def __init__(self, **kw): FakeClient.ua = kw.get("headers", {}).get("User-Agent")
    async def __aenter__(self): return self
    async def __aexit__(self, *a): pass
    async def get(self, url, **kw): FakeClient.seen.append(url); return FakeResp()
import asyncio
reddit.httpx.AsyncClient = FakeClient
asyncio.run(reddit.refresh(reddit.LEAGUE_KEY))
assert "/r/nba/hot.json?limit=50" in FakeClient.seen[-1] and FakeClient.ua == config.REDDIT_UA
posts = reddit.get_league_posts(); assert [p["title"] for p in posts] == ["Big news", "Highlights"], posts
assert posts[0]["flair"] == "News" and posts[0]["score"] == 900 and posts[0]["comments"] == 3
assert reddit.get_posts("BOS") == [], "league feed is cached separately from team feeds"
rd = client.get("/league/home", params={"today": TODAY}).json()
assert [p["title"] for p in rd["reddit"]] == ["Big news", "Highlights"] and rd["tracked_teams"] == ["BOS"]
print("4 r/nba hot feed: stickied, meme and NSFW posts dropped, flair/score/comments kept, cached apart from team feeds")

# ---- 5 league scoreboard ingestion: untracked games get scores only -------------------------------------------------------
def feed(gid, status, h, a, hs, as_):
    return {"gameId": gid, "gameStatus": status, "gameTimeUTC": "2026-12-10T23:00:00Z", "period": 2, "gameClock": "PT05M00.00S",
            "homeTeam": {"teamTricode": h, "score": hs, "periods": [{"score": 20}, {"score": 15}]},
            "awayTeam": {"teamTricode": a, "score": as_, "periods": [{"score": 18}, {"score": 14}]}}
calls = []
poller.nba.today_games = lambda: [feed("0022600401", 2, "DEN", "LAL", 35, 32), feed("0022600402", 3, "PHX", "SAC", 110, 100)]
poller.nba.play_by_play = lambda gid: calls.append(("pbp", gid)) or []
poller.nba.box_score = lambda gid: calls.append(("box", gid)) or (_ for _ in ()).throw(RuntimeError("no box"))
events = []; q_ = poller.hub.subscribe()
live = poller._tick()
assert live is True and calls == [], f"untracked games must not fetch play-by-play or box scores: {calls}"
rows_ = {r["game_id"]: r for r in sql("SELECT * FROM games WHERE game_id IN ('0022600401','0022600402')")}
assert rows_["0022600401"]["home_score"] == 35 and rows_["0022600401"]["status"] == 2 and json.loads(rows_["0022600401"]["periods"])["home"] == [20, 15]
assert rows_["0022600402"]["status"] == 3 and rows_["0022600402"]["finalized"] == 0
ev = []
while not q_.empty(): ev.append(q_.get_nowait())
assert {e["game_id"] for e in ev} == {"0022600401", "0022600402"} and all(e["type"] == "score" for e in ev), "live badges still get SSE events"
config.LEAGUE_SCOREBOARD = False; poller.LEAGUE_SCOREBOARD = False
poller.nba.today_games = lambda: [feed("0022600403", 3, "DEN", "LAL", 1, 2)]
poller._tick()
assert not sql("SELECT 1 FROM games WHERE game_id='0022600403'"), "LEAGUE_SCOREBOARD=0 keeps the old tracked-only behavior"
poller.LEAGUE_SCOREBOARD = True
print("5 untracked games: scores, quarters and live SSE only (no play-by-play / box fetch); switch off with LEAGUE_SCOREBOARD=0")

# ---- 6 on-demand box score for a finished untracked game ------------------------------------------------------------------
def pl(pid, nm, pts): return {"personId": pid, "name": nm, "jerseyNum": "1", "position": "G", "statistics": {"minutes": "PT30M00.00S", "points": pts, "reboundsTotal": 5, "assists": 4,
        "steals": 1, "blocks": 0, "fieldGoalsMade": 8, "fieldGoalsAttempted": 15, "threePointersMade": 2, "threePointersAttempted": 5, "turnovers": 2, "plusMinusPoints": 3,
        "freeThrowsMade": 2, "freeThrowsAttempted": 2, "reboundsOffensive": 1, "reboundsDefensive": 4, "foulsPersonal": 2}}
BOX = {"homeTeam": {"teamTricode": "OKC", "players": [pl(501, "Okc One", 25), pl(502, "Okc Two", 12)], "periods": [{"score": 30}, {"score": 30}, {"score": 30}, {"score": 30}]},
       "awayTeam": {"teamTricode": "GSW", "players": [pl(601, "Gsw One", 30)], "periods": [{"score": 29}, {"score": 29}, {"score": 30}, {"score": 30}]}}
n_calls = []
poller.nba.box_score = lambda gid: n_calls.append(gid) or BOX
b = client.get("/games/0022600291/boxscore"); assert b.status_code == 200, b.text
bj = b.json(); assert bj["available"] and bj["team"] == "OKC" and bj["opp"] == "GSW" and [p["name"] for p in bj["players"]] == ["Okc One", "Okc Two"], bj
assert bj["quarters"] == [30, 30, 30, 30, 29, 29, 30, 30], bj["quarters"]
away = client.get("/games/0022600291/boxscore", params={"team": "GSW"}).json()
assert away["team"] == "GSW" and [p["name"] for p in away["players"]] == ["Gsw One"] and away["home"] is False
assert n_calls == ["0022600291"], "fetched once, then served from the database"
# a failing feed is not hammered
with db.conn() as c: game(c, "0022600292", "2026-12-10T02:00:00Z", 3, "DAL", "UTA", 100, 99)
def boom(gid): n_calls.append(gid); raise RuntimeError("feed down")
poller.nba.box_score = boom
for _ in range(3):
    x = client.get("/games/0022600292/boxscore").json(); assert x["available"] is False
assert n_calls.count("0022600292") == 1, "one attempt per minute while failing"
live_box = client.get("/games/0022600301/boxscore").json(); assert live_box["available"] is False and live_box["live"] is True
print("6 on-demand box scores: fetched once and stored, both sides readable, failures throttled, live untracked games just show the score")
print("ALL PASSED")
