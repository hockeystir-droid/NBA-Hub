"""python -m tests.test_video2 : the ten newer chart videos (loaders and a short render of each) on a small synthetic database."""
import os, tempfile, random
d = tempfile.mkdtemp()
os.environ["DB_PATH"] = os.path.join(d, "t.db")
from app import vidcharts2 as v2, videojobs as vj
from app.db import conn, init_db
from app.config import game_scope
init_db()
random.seed(3)
fails = 0
def check(n, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + n)
    fails += 0 if ok else 1
teams = ["BOS", "MIA", "NYK"]
gid = 0
with conn() as c:
    for season in (25, 26):
        for k in range(14):
            gid += 1
            h, a = random.sample(teams, 2)
            g = f"00226{season:02d}{k:03d}"[:10] if False else f"002{season:02d}{k+1:05d}"
            c.execute("INSERT INTO games(game_id,start_utc,home,away,home_score,away_score,status) VALUES(?,?,?,?,?,?,3)", (g, f"20{season}-1{1 if k<7 else 2}-{(k%27)+1:02d}T00:00:00Z", h, a, random.randint(90, 125), random.randint(90, 125)))
            for t in (h, a):
                for p in range(1, 9):
                    pid = (teams.index(t) + 1) * 100 + p
                    c.execute("INSERT INTO player_games(game_id,person_id,player,team,minutes,pts,reb,ast) VALUES(?,?,?,?,?,?,?,?)", (g, pid, f"Fn{pid} Ln{pid}", t, f"PT{random.randint(8,38)}M10.00S", random.randint(0, 35), random.randint(0, 12), random.randint(0, 9)))
                for q in range(18):
                    c.execute("INSERT INTO shots(game_id,action_number,team,person_id,player,x,y,made,is_three) VALUES(?,?,?,?,?,?,?,?,?)", (g, q + 1 + (0 if t == h else 100), t, (teams.index(t) + 1) * 100 + 1 + q % 3, "Fn Ln", random.uniform(-240, 240), random.uniform(0, 400), random.randint(0, 1), random.randint(0, 1)))
                for s in range(4):
                    lu = "-".join(str((teams.index(t) + 1) * 100 + 1 + (s + j) % 6) for j in range(5))
                    c.execute("INSERT INTO stints(game_id,team,seq,period,start_s,end_s,secs,pf,pa,lineup,opp_lineup) VALUES(?,?,?,?,?,?,?,?,?,?,?)", (g, t, s + 1 + (0 if t == h else 10), 1, s * 600, s * 600 + 600, 600, random.randint(8, 30), random.randint(8, 30), lu, ""))
            for q in range(1, 40):
                c.execute("INSERT INTO plays(game_id,action_number,period,clock,score_home,score_away) VALUES(?,?,?,?,?,?)", (g, q, 1 + q // 10, "PT%02dM00.00S" % (12 - (q % 10)), q * 2, q * 2 - random.randint(-4, 6)))
sql, args = game_scope("all", "all", "game_id")
def rend(kind, data, **kw):
    out = os.path.join(d, kind + ".mp4")
    v2.RENDER2[kind](data, out, **kw)
    return os.path.exists(out) and os.path.getsize(out) > 3000
with conn() as c:
    check("W1 team race renders", rend("h2hrace", v2.load_h2h(c, "BOS", "MIA", sql, args), secs=1))
    check("W2 shot growth renders (two seasons)", rend("shotgrowth", v2.load_growth(c, 101, sql, args), secs=1.5))
    check("W3 win probability renders", rend("winprob", v2.load_winprob(c, "BOS", None), secs=1))
    check("W4 lineup net race renders", rend("netbar", v2.load_netbar(c, "BOS", sql, args), secs=1))
    check("W5 minutes share renders", rend("minshare", v2.load_minshare(c, "BOS", sql, args), secs=1))
    z = v2.load_zones(c, "BOS", sql, args)
    check("W6 zone periods are seasons when two are stored", [p["label"] for p in z["periods"]] == ["2025-26", "2026-27"])
    check("W6b zone morph renders", rend("zonemorph", z, secs=1))
    check("W9 shot migration renders", rend("migration", z, secs=1))
    check("W8 box tape renders", rend("boxtape", v2.load_tape(c, 101, sql, args), secs=1))
    check("W10 ridgeline renders", rend("ridgeline", v2.load_ridge(c, "BOS", sql, args), secs=1))
    one = v2.load_zones(c, "BOS", *game_scope("2026-27", "all", "game_id"))
    check("W11 one season splits by month", len(one["periods"]) >= 2 and " " in one["periods"][0]["label"])
    try:
        v2.load_h2h(c, "BOS", "BOS", sql, args); check("W12 same team refused", False)
    except Exception:
        check("W12 same team refused", True)
    try:
        v2.load_ridge(c, "BOS", sql, args, [999]); check("W13 unknown player gives a clear error", False)
    except Exception as e:
        check("W13 unknown player gives a clear error", "five" in str(e))
lad = {"title": "Career scoring ladder", "players": [{"name": "A", "color": "#2ee27a", "totals": [1000, 2500, 4200, 6000, 8000]}, {"name": "B", "color": "#f5c542", "totals": [800, 2000, 3500, 5200]}]}
check("W7 ladder renders", rend("ladder", lad, secs=1))
check("W14 options are cleaned", vj.normalize("h2hrace", {"teams": "bos,mia"})["a"] == "BOS" and vj.normalize("winprob", {})["game_id"] == "")
check("W15 kinds are listed", {"ridgeline", "ladder", "winprob"} <= set(vj.vidcharts.KINDS))

# ---- history mode with a fake NBA feed ----
import pathlib, random as _r
def fake_rows(team_id, player_id, season, ptype):
    _r.seed(hash((team_id, player_id, season, ptype)) % 1000)
    y = int(season[:4]) if season else 2015
    n = 120 if season != "2003-04" else 5
    return [{"LOC_X": _r.uniform(-240, 240), "LOC_Y": _r.uniform(0, 400), "SHOT_TYPE": "3PT Field Goal" if _r.random() < min(.6, (y - 1990) / 60) else "2PT Field Goal", "SHOT_MADE_FLAG": _r.randint(0, 1), "GAME_DATE": f"{y if season else 2000 + _r.randint(5, 20)}1115", "PLAYER_NAME": "Test Player"} for _ in range(n)]
hd = pathlib.Path(d) / "hist"
z = v2.hist_team_zones(hd, "BOS", 1610612738, "regular", 2026, rows_fn=fake_rows, pause=0)
check("H1 history gives one period per season, skipping seasons with too few shots", len(z["periods"]) == 30 and z["periods"][0]["label"] == "1996-97" and "2003-04" not in [p["label"] for p in z["periods"]])
check("H2 history results are cached on disk", len(list(hd.glob("zh_BOS_*.json"))) >= 30)
calls = []
v2.hist_team_zones(hd, "BOS", 1610612738, "regular", 2026, rows_fn=lambda *a: calls.append(a) or [], pause=0)
check("H3 a second run only refetches the current season", len(calls) <= 2)
check("H4 history zone morph renders", rend("zonemorph", z, secs=1))
g = v2.hist_growth(hd, 5, "regular", rows_fn=fake_rows)
check("H5 player career growth has several seasons", len(set(g["seasons"])) > 5 and g["name"] == "Test Player")
pz = v2.hist_player_zones(hd, [5, 6], "regular", rows_fn=fake_rows)
check("H6 player zones group by season", len(pz["periods"]) > 5)
def boom(*a): raise RuntimeError("blocked")
try:
    v2.hist_team_zones(hd, "MIA", 1610612748, "regular", 2026, rows_fn=boom, pause=0); check("H7 an unreachable NBA site gives a clear error", False)
except Exception as e:
    check("H7 an unreachable NBA site gives a clear error", "NBA site" in str(e))
check("H8 history season accepted", vj.normalize("zonemorph", {"season": "history", "team": "BOS"})["season"] == "history")

# ---- ridgeline with chosen players ----
with conn() as c:
    r = v2.load_ridge(c, "BOS", sql, args, [201, 999], {"201": "Mia Player", "999": "Kobe Bryant"})
    check("R1 chosen players are found on any team and missing ones are named", [p["name"] for p in r["players"]] == ["Fn201 Ln201"] and r["missing"] == ["Kobe Bryant"] and r["team"] == "Selected players")
    try:
        v2.load_ridge(c, "BOS", sql, args, [999], {"999": "Kobe Bryant"}); check("R2 nobody found gives a helpful message", False)
    except Exception as e:
        check("R2 nobody found gives a helpful message", "Kobe Bryant" in str(e) and "NBA site" in str(e))
    check("R3 ridge renders with a missing-player note", rend("ridgeline", r, secs=1))
def fake_log(pid, season, ptype):
    return [{"GAME_DATE": f"{season[:4]}-12-{k+1:02d}", "PTS": 10 + (k * 3) % 20} for k in range(20)]
hr = v2.hist_ridge(hd, [(8, "Kobe Bryant"), (9, "Dwyane Wade")], "regular", lambda pid: ["2005-06", "2006-07", "2007-08"], rows_fn=fake_log, pause=0)
check("R4 history ridgeline joins every season of a career", len(hr["players"]) == 2 and len(hr["players"][0]["pts"]) == 60)

# ---- ridgeline falls back to the NBA site when chosen players have no stored games ----
_called = []
_orig = vj._build_history
vj._build_history = lambda kind, n, pids: (_called.append(pids) or {"team": "Career game logs", "players": [{"name": "A", "pts": [10] * 6}, {"name": "B", "pts": [20] * 6}], "missing": []})
try:
    dd = vj._build2("ridgeline", {"team": "BOS", "season": "all", "season_type": "all", "players": "201,999"})
    check("R5 missing players trigger a career fetch for everyone", _called == [["201", "999"]] and len(dd["players"]) == 2)
    _called.clear()
    dd = vj._build2("ridgeline", {"team": "BOS", "season": "all", "season_type": "all", "players": "201,202"})
    check("R6 all players stored: no fetch", _called == [] and len(dd["players"]) == 2)
    def _fail(kind, n, pids): raise vj.vidcharts.VideoError("offline")
    vj._build_history = _fail
    dd = vj._build2("ridgeline", {"team": "BOS", "season": "all", "season_type": "all", "players": "201,999"})
    check("R7 fetch fails: stored players are still shown with the missing one named", len(dd["players"]) == 1 and len(dd["missing"]) == 1)
finally:
    vj._build_history = _orig
print("ALL PASSED" if not fails else f"{fails} FAILED")
raise SystemExit(1 if fails else 0)
