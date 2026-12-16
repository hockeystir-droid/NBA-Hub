"""Run from the project root:  python -m tests.test_stats   (uses a throwaway database)"""
import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
from fastapi.testclient import TestClient
from app import db, config, stats as statsmod, poller
import app.main as m
from app.rates import parse_seconds, possessions, team_totals
config.current_season = lambda today=None: "2026-27"; m.current_season = config.current_season

BASE = dict(sec=2880, pts=0, reb=0, ast=0, stl=0, blk=0, tov=0, fgm=0, fga=0, fg3m=0, fg3a=0, ftm=0, fta=0, oreb=0, dreb=0, pm=0)
def put(gid, team, pid, name, **k):
    b = {**BASE, **k}
    with db.conn() as c:
        c.execute("""INSERT INTO player_games(game_id,person_id,player,team,minutes,seconds,pts,reb,ast,stl,blk,tov,fgm,fga,fg3m,fg3a,ftm,fta,oreb,dreb,pm)
                     VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (gid, pid, name, team, f"PT{b['sec']//60}M00.00S", b["sec"], b["pts"], b["reb"], b["ast"], b["stl"], b["blk"], b["tov"],
                   b["fgm"], b["fga"], b["fg3m"], b["fg3a"], b["ftm"], b["fta"], b["oreb"], b["dreb"], b["pm"]))
def game(gid):
    with db.conn() as c:
        c.execute("INSERT OR REPLACE INTO games(game_id,start_utc,status,home,away,home_score,away_score) VALUES(?,?,3,'BOS','MIA',105,90)", (gid, "2026-11-01T00:00:00Z"))
def fresh():
    statsmod._cache.clear()
def lines(team="BOS", **kw):
    fresh(); return {x["id"]: x for x in statsmod.player_stats(team, "2026-27", "regular", kw.pop("min_gp", 1), kw.pop("min_mpg", 1), **kw)[0]}

db.init_db()
assert parse_seconds("PT34M12.00S") == 2052 and parse_seconds("34:12") == 2052 and parse_seconds("PT00M00.00S") == 0
assert parse_seconds("") is None and parse_seconds(None) is None

# 1. hand-checkable game: everyone plays 48:00, so each player's share of on-court possessions is exactly 1
A = dict(pts=21, reb=9, ast=5, stl=1, blk=1, tov=2, fgm=8, fga=18, fg3m=2, fg3a=6, ftm=3, fta=4, oreb=2, dreb=7, pm=15)
B = dict(pts=18, reb=8, ast=5, stl=1, blk=1, tov=3, fgm=7, fga=17, fg3m=2, fg3a=5, ftm=2, fta=3, oreb=2, dreb=6, pm=-15)
game("0022600001")
for i in range(5):
    put("0022600001", "BOS", 100 + i, f"Bos{i}", **A); put("0022600001", "MIA", 200 + i, f"Mia{i}", **B)
poss = possessions(team_totals([{**A, "seconds": 2880}] * 5), team_totals([{**B, "seconds": 2880}] * 5))
p = lines()[100]
e = lambda v, s: round(v / poss * s, 1)
assert p["per_100"]["pts"] == e(21, 100) and p["per_75"]["pts"] == e(21, 75) and p["per_100"]["tov"] == e(2, 100)
assert p["per_game"]["pts"] == 21.0 and p["min"] == 48.0 and p["rate_gp"] == 1
assert p["impact"]["usg_pct"] == 0.2 and p["impact"]["ast_pct"] == round(5 / 32, 3) and p["impact"]["reb_pct"] == round(9 / 85, 3)
assert p["impact"]["net_rtg"] == round(15 / poss * 100, 1) and p["impact"]["on_off"] is None
assert p["shooting"]["ts_pct"] == round(21 / (2 * (18 + .44 * 4)), 3) and p["shooting"]["efg_pct"] == round(9 / 18, 3)
assert p["shooting"]["three_rate"] == round(6 / 18, 3) and p["shooting"]["ftr"] == round(4 / 18, 3)
print(f"1 hand-checked rates ok (possessions {poss:.1f})")

# 2. a game missing offensive rebounds is excluded from rates but kept in per-game numbers
game("0022600002")
for i in range(5):
    put("0022600002", "BOS", 100 + i, f"Bos{i}", **{**A, "oreb": None}); put("0022600002", "MIA", 200 + i, f"Mia{i}", **B)
p = lines()[100]
assert p["gp"] == 2 and p["rate_gp"] == 1 and p["per_game"]["pts"] == 21.0 and p["per_100"]["pts"] == e(21, 100)
print("2 incomplete game excluded from rates only")

# 3. on/off: X plays half of each game and owns the whole +10 margin; with him off the team breaks even
for g in (3, 4, 5):
    gid = f"002260{g:04d}"; game(gid)
    shoot = dict(fga=18, fgm=8, fta=4, ftm=3, tov=2, oreb=1, dreb=5)
    put(gid, "BOS", 500, "X", sec=1440, pts=20, pm=10, **shoot); put(gid, "BOS", 501, "S", sec=1440, pts=20, pm=0, **shoot)
    for i in range(4): put(gid, "BOS", 510 + i, f"R{i}", pts=20, pm=5, **shoot)
    for i in range(5): put(gid, "MIA", 600 + i, f"M{i}", pts=22, pm=-5, **shoot)   # 120 vs 110
px = lines()[500]
sh = dict(fga=18, fgm=8, fta=4, ftm=3, tov=2, oreb=1, dreb=5)
P3 = possessions(team_totals([{**sh, "pts": 20, "seconds": 2880}] * 6 if False else
                             [{**sh, "pts": 20, "seconds": s} for s in (1440, 1440, 2880, 2880, 2880, 2880)]),
                 team_totals([{**sh, "pts": 22, "seconds": 2880}] * 5))
net = 30 / (3 * 0.5 * P3) * 100
# team-level off-court sample = game 1 (X did not play; margin +15) + the halves of games 3-5 with X on the bench (margin 0)
off = (15 + 0) / (poss + 3 * 0.5 * P3) * 100
assert px["impact"]["net_rtg"] == round(net, 1) and px["impact"]["on_off"] == round(net - off, 1), (px["impact"], net, off)
print("3 on/off ok: on", px["impact"]["net_rtg"], "off", round(off, 1), "on_off", px["impact"]["on_off"])

# 4. percentiles: scoring up with i, turnovers down with i (fewer turnovers must rank higher)
for g in range(6, 12):
    gid = f"002260{g:04d}"; game(gid)
    for i in range(8):
        put(gid, "BOS", 300 + i, f"Dep{i}", sec=1800 + i * 100, pts=5 + 4 * i, reb=3, ast=2, tov=1 + (7 - i) // 2, fgm=3 + i, fga=8 + i,
            fta=2, ftm=1, oreb=1, dreb=3, pm=0)
        put(gid, "MIA", 400 + i, f"Opp{i}", sec=1800 + i * 100, pts=10, reb=3, ast=2, tov=2, fgm=4, fga=9, fta=2, ftm=1, oreb=1, dreb=3)
c = TestClient(m.app); fresh()
r = c.get("/stats?team=BOS&min_gp=6"); it = {x["id"]: x for x in r.json()}
assert it[307]["pct"]["pts"] >= 90 > 10 >= it[300]["pct"]["pts"]
assert it[307]["per_game"]["tov"] < it[300]["per_game"]["tov"] and it[307]["pct"]["tov"] > it[300]["pct"]["tov"]
assert it[100]["qualified"] is False and it[100]["pct"] == {} and it[307]["qualified"]
assert set(it[307]["pct"]) >= {"pts", "reb", "ast", "ts_pct", "usg_pct", "net_rtg"}
print("4 percentiles ok;", r.headers["x-percentile-pool"])

# 5. endpoint behaviour
assert not any(x["id"] >= 400 and x["id"] < 500 or x["id"] >= 600 for x in r.json())            # opponents not in the pool
assert c.get("/stats?team=MIA").json() == [] and len(c.get("/stats?team=MIA&pool=all&min_gp=6").json()) > 0
assert len(c.get("/league/stats").json()) == len(c.get("/stats?team=ALL").json()) > 0
assert c.get("/stats?team=XXX").status_code == 400 and c.get("/stats?pool=bad").status_code == 422
assert c.get("/stats?season_type=playoffs").json() == [] and c.get("/stats?season=2025-26").json() == []
print("5 endpoint behaviour ok")

# 6. migration of old rows and re-fetch of boxes saved before oreb/dreb/seconds were stored
with db.conn() as cc:
    cc.execute("INSERT INTO player_games(game_id,person_id,player,team,minutes) VALUES('0022600001',999,'Old','BOS','PT12M30.00S')")
db.init_db()
with db.conn() as cc: assert cc.execute("SELECT seconds FROM player_games WHERE person_id=999").fetchone()[0] == 750
poller.nba.box_score = lambda gid: {"homeTeam": {"teamTricode": "BOS", "teamId": 1, "players": [{"personId": 100, "name": "Bos0", "jerseyNum": "1", "position": "G",
    "statistics": {"minutes": "PT48M00.00S", "points": 21, "reboundsTotal": 9, "reboundsOffensive": 2, "reboundsDefensive": 7, "assists": 5}}]},
    "awayTeam": {"teamTricode": "MIA", "teamId": 2, "players": []}}
poller._rebox(limit=5)
with db.conn() as cc: row = cc.execute("SELECT oreb,dreb,seconds FROM player_games WHERE game_id='0022600002' AND person_id=100").fetchone()
assert tuple(row) == (2, 7, 2880)
print("6 migration + rebox ok")
print("ALL PASSED")
