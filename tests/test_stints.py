"""python -m tests.test_stints : simulate a game second by second, then check build_stints against the ground truth."""
import os, tempfile, random
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
from app import db
from app.stints import build_stints, compute_and_save, period_start, period_len

from tests.simfeed import simulate

for seed in range(5):
    actions, box, truth = simulate(seed)
    segs = build_stints(actions, box)
    secs, pf, pa = {}, {}, {}
    for s in segs:
        for pids, f, a in ((s["home_lineup"], s["h"], s["a"]), (s["away_lineup"], s["a"], s["h"])):
            for p in map(int, pids.split("-")):
                secs[p] = secs.get(p, 0) + s["secs"]; pf[p] = pf.get(p, 0) + f; pa[p] = pa.get(p, 0) + a
    assert sum(s["secs"] for s in segs) == 2880 + 300, sum(s["secs"] for s in segs)
    assert sum(s["h"] for s in segs) == truth["h"] and sum(s["a"] for s in segs) == truth["a"] == box["awayTeam"]["score"]
    assert all(s["start_s"] >= period_start(s["period"]) and s["end_s"] <= period_start(s["period"]) + period_len(s["period"]) for s in segs)
    for p in truth["secs"]:
        assert secs.get(p, 0) == truth["secs"][p], (seed, p, secs.get(p), truth["secs"][p])
        assert pf.get(p, 0) == truth["pf"].get(p, 0) and pa.get(p, 0) == truth["pa"].get(p, 0), (seed, p)
    print(f"seed {seed}: {len(segs)} stints, {box['homeTeam']['score']}-{box['awayTeam']['score']}, every player's seconds / points for / against match the simulation")

db.init_db()
n = compute_and_save("0022600001", actions, box)
with db.conn() as c:
    rows = c.execute("SELECT COUNT(*), SUM(secs), SUM(pf), SUM(pa) FROM stints WHERE game_id='0022600001' AND team='BOS'").fetchone()
assert rows[0] == n and rows[1] == 3180 and rows[2] == box["homeTeam"]["score"]
compute_and_save("0022600001", actions, box)   # idempotent
with db.conn() as c: assert c.execute("SELECT COUNT(*) FROM stints WHERE game_id='0022600001'").fetchone()[0] == 2 * n
print("saved and re-saved without duplicates. ALL PASSED")
