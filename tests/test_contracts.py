"""python -m tests.test_contracts : end-to-end checks of the Phase 2 contracts (schemas, /onoff, /league, backfill, coaches)."""
import os, tempfile, time, json
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
from fastapi.testclient import TestClient
from app import db, config, poller, stats as statsmod, onoff as onoffmod
from app.schemas import ScoreEvent, PlayEvent
import app.main as m
from app.stints import compute_and_save
from tests.simfeed import simulate
config.current_season = lambda today=None: "2026-27"; m.current_season = config.current_season
db.init_db()
GID = "0022600001"

# ---- a full simulated game: stints from play-by-play, box lines consistent with it ---------------------------------------
actions, box, truth = simulate(7)
compute_and_save(GID, actions, box)
with db.conn() as c:
    c.execute("INSERT INTO games(game_id,start_utc,status,home,away,home_score,away_score,finalized,periods) VALUES(?,?,3,'BOS','MIA',?,?,1,?)",
              (GID, "2026-11-02T00:30:00Z", box["homeTeam"]["score"], box["awayTeam"]["score"], json.dumps({"home": [30, 30, 30, 30], "away": [20, 20, 20, 20]})))
    for side, team in (("homeTeam", "BOS"), ("awayTeam", "MIA")):
        for p in box[side]["players"]:
            pid = p["personId"]
            if not truth["secs"].get(pid):
                continue
            sec = truth["secs"][pid]
            c.execute("""INSERT INTO player_games(game_id,person_id,player,team,minutes,seconds,pts,reb,ast,stl,blk,tov,fgm,fga,fg3m,fg3a,ftm,fta,oreb,dreb,pm)
                         VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                      (GID, pid, f"P{pid}", team, f"PT{sec // 60}M{sec % 60}.00S", sec, 8, 4, 2, 1, 0, 2, 4, 9, 1, 3, 2, 3, 1, 3,
                       truth["pf"].get(pid, 0) - truth["pa"].get(pid, 0)))
            c.execute("INSERT OR REPLACE INTO players(person_id,name,team) VALUES(?,?,?)", (pid, f"P{pid}", team))
    c.execute("INSERT INTO shots(game_id,action_number,period,clock,team,person_id,player,x,y,made,is_three,lineup) VALUES(?,1,1,'PT10M00.00S','BOS',1,'P1',10,20,1,0,'1-2-3-4-5')", (GID,))
    c.execute("INSERT INTO games(game_id,start_utc,status,home,away) VALUES('0022600099','2026-12-01T00:00:00Z',1,'BOS','NYK')")  # scheduled: null scores
client = TestClient(m.app)
for ep in ("/home", "/shots", "/roster", "/lineups", "/stats", "/league", "/league/stats", "/onoff", "/games", "/opponents", "/stats/games"):
    r = client.get(ep); assert r.status_code == 200, (ep, r.status_code, r.text[:300])
print("1 every endpoint validates against its response model (incl. a scheduled game with null scores)")

# ---- /home keeps the shapes the front end reads --------------------------------------------------------------------------
h = client.get("/home").json()
assert isinstance(h["latest"][0]["periods"], str) and json.loads(h["latest"][0]["periods"])["home"] == [30, 30, 30, 30]
assert set(h) >= {"latest", "leaders", "recent", "upcoming", "reddit"} and h["upcoming"][0]["game_id"] == "0022600099"
print("2 /home contract ok (periods stays JSON text, as fromApi expects)")

# ---- /onoff: internal consistency and agreement with independent numbers -------------------------------------------------
oo = client.get("/onoff").json()
assert len(oo["teams"]) == 1 and oo["teams"][0]["secs"] == 3180 and oo["teams"][0]["pf"] == box["homeTeam"]["score"]
assert abs(sum(p["secs"] for p in oo["players"]) - 5 * 3180) == 0
assert all(p["qf"] == p["qa"] for p in oo["players"]) and abs(oo["teams"][0]["qf"] - 3180 * (oo["players"][0]["qf"] / oo["players"][0]["secs"])) < 0.05
by_pid = {p["pid"]: p for p in oo["players"]}
for pid, p in by_pid.items():
    assert p["secs"] == truth["secs"][pid] and p["pf"] == truth["pf"].get(pid, 0) and p["pa"] == truth["pa"].get(pid, 0)
n_pairs_expected = sum(1 for a in by_pid for b in by_pid if a < b)
assert 0 < len(oo["pairs"]) <= n_pairs_expected and all(r["a"] < r["b"] for r in oo["pairs"])
pair = oo["pairs"][0]; assert pair["secs"] <= min(by_pid[pair["a"]]["secs"], by_pid[pair["b"]]["secs"])
assert sum(l["secs"] for l in oo["lineups"]) == 3180 and oo["stints"] == []
print("3 /onoff rows match the simulation exactly; pairs/lineups consistent")

# net rating two ways: box plus/minus per 100 (via /stats) vs stint points per 100 (via /onoff)
statsmod._cache.clear()
pid = max(by_pid, key=lambda i: by_pid[i]["secs"] if i < 100 else 0)
s = {x["id"]: x for x in client.get("/stats?team=BOS&min_gp=1&min_mpg=1").json()}[pid]
p = by_pid[pid]; net_stints = round(100 * p["pf"] / p["qf"] - 100 * p["pa"] / p["qa"], 1)
assert abs(s["impact"]["net_rtg"] - net_stints) <= 0.2, (s["impact"]["net_rtg"], net_stints)
print(f"4 net rating agrees between box plus/minus and stint points: {s['impact']['net_rtg']} vs {net_stints}")

# stints for the barcode
g = client.get(f"/onoff?game_id={GID}").json()
assert g["stints"] and g["stints"][0]["start_clock"] == "PT12M00.00S" and len(g["stints"][0]["ids"]) == 5
assert sum(1 for x in g["stints"]) == len(oo["lineups"]) or len(g["stints"]) >= len(oo["lineups"])
print("5 stint segments for the lineup barcode ok:", len(g["stints"]), "segments")

# ---- /league ------------------------------------------------------------------------------------------------------------
lg = client.get("/league?min_gp=1").json()
assert lg and all(r["team"] == "BOS" for r in lg), "tracked pool only"
r0 = next(r for r in lg if r["id"] == pid); assert r0["pts"] == 8 and r0["gp"] == 1 and r0["min"] == round(truth["secs"][pid] / 60, 3) and r0["poss"] > 0
assert any(r["team"] == "MIA" for r in client.get("/league?pool=all").json())
print("6 /league ok: per-game averages, tracked pool by default")

# ---- events match the spec's SSE shape -----------------------------------------------------------------------------------
ev = ScoreEvent(game_id=GID, status=2, period=3, clock="PT04M18.00S", home=88, away=81).model_dump()
assert ev == {"type": "score", "game_id": GID, "status": 2, "period": 3, "clock": "PT04M18.00S", "home": 88, "away": 81}
assert PlayEvent(game_id=GID, play={"actionNumber": 1}).model_dump()["type"] == "play"
print("7 SSE event contracts ok")

# ---- named inserts: plays and shots written by _process_actions ----------------------------------------------------------
poller.nba.box_score = lambda gid: box
fake = [{"actionNumber": 1, "period": 1, "clock": "PT11M00.00S", "teamId": 1, "teamTricode": "BOS", "personId": 1, "playerNameI": "P. One",
         "actionType": "2pt", "isFieldGoal": 1, "xLegacy": 12, "yLegacy": 30, "shotResult": "Made", "assistPersonId": 2,
         "description": "x", "scoreHome": "2", "scoreAway": "0"}]
poller._process_actions("0022600050", fake)
with db.conn() as c:
    row = c.execute("SELECT x,y,made,assist_id,opp_lineup,lineup FROM shots WHERE game_id='0022600050'").fetchone()
assert (row["x"], row["y"], row["made"], row["assist_id"]) == (12, 30, 1, 2) and row["lineup"] and row["opp_lineup"]
print("8 plays/shots inserted by column name")

# ---- backfill: no 30-game window, failures retried later ------------------------------------------------------------------
empty_box = {"homeTeam": {"teamId": 1, "teamTricode": "BOS", "score": 0, "players": []},
             "awayTeam": {"teamId": 2, "teamTricode": "CHI", "score": 0, "players": []}}
with db.conn() as c:
    for i in range(40):
        c.execute("INSERT INTO games(game_id,start_utc,status,home,away,finalized) VALUES(?,?,3,'BOS','CHI',0)",
                  (f"002260{100 + i:04d}", f"2026-10-{(i % 28) + 1:02d}T00:00:00Z"))
    order = [r[0] for r in c.execute("SELECT game_id FROM games WHERE status=3 AND finalized=0 ORDER BY start_utc DESC")]
bad = set(order[:3])                                     # the three newest games keep failing
poller.nba.play_by_play = lambda gid: []
def box_or_fail(gid):
    if gid in bad:
        raise RuntimeError("feed down")
    return empty_box
poller.nba.box_score = box_or_fail
def finalized(ids):
    with db.conn() as c:
        return sum(c.execute("SELECT finalized FROM games WHERE game_id=?", (g,)).fetchone()[0] for g in ids)
for _ in range(15):
    poller._backfill(limit=3)
assert finalized(order) == 37, finalized(order)         # everything but the 3 failing games, including games beyond the old 30-game window
assert finalized(order[:3]) == 0 and set(order[:3]) <= set(poller._bf_failed)
bad.clear(); poller._backfill(limit=3)
assert finalized(order[:3]) == 0                         # fixed feed, but still inside the one-hour retry delay
for k in list(poller._bf_failed): poller._bf_failed[k] -= 7200   # pretend two hours passed
poller._backfill(limit=3)
assert finalized(order[:3]) == 3
print("9 backfill reaches every game (not just the newest 30) and retries failures after the delay")

# ---- coach history ------------------------------------------------------------------------------------------------------------
with db.conn() as c: c.execute("INSERT OR REPLACE INTO coaches VALUES('MIA','Coach A')")
poller._stamp_coaches(GID)
with db.conn() as c: c.execute("INSERT OR REPLACE INTO coaches VALUES('MIA','Coach B')")   # team fires its coach later
g = [x for x in client.get("/games").json() if x["id"] == GID][0]
assert g["coach"] == "Coach A"
print("10 game keeps the coach who was there when it finalized (Coach A), not the current one")
print("ALL PASSED")
