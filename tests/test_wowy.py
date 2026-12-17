"""python -m tests.test_wowy : /wowy on a simulated game. The on/off patterns must partition the team's minutes and points."""
import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
from app import db, onoff
from app.stints import compute_and_save
from tests.simfeed import simulate

db.init_db()
actions, box, truth = simulate(1)
compute_and_save("0022600001", actions, box)
with db.conn() as c:
    st = c.execute("SELECT lineup FROM stints WHERE team='BOS' LIMIT 1").fetchone()
ids = [int(x) for x in st[0].split("-")][:3]
# scope helper needs games rows; compute directly on stints so the test does not depend on schedule tables
import app.onoff as o
o.game_scope = lambda season, season_type: ("1=1", [])
o._game_poss = lambda team, where, args: {"0022600001": 200.0}
d = o.wowy("BOS", "2026-27", "Regular Season", ids)
assert d["rows"], d
assert sum(r["secs"] for r in d["rows"]) == d["team"]["secs"] > 0
assert sum(r["pf"] for r in d["rows"]) == box["homeTeam"]["score"]
assert all(set(r["on"]) | set(r["off"]) == set(ids) and not set(r["on"]) & set(r["off"]) for r in d["rows"])
for p in ids:   # minutes with p on = sum of rows where p is on = the simulation's truth
    assert sum(r["secs"] for r in d["rows"] if p in r["on"]) == truth["secs"][p], p
    assert sum(r["pf"] for r in d["rows"] if p in r["on"]) == truth["pf"][p], p
print("wowy: patterns partition minutes; per-player on-minutes and points match the simulation. ALL PASSED")
