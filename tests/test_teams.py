"""Team pages: record, streak, standings, results, schedule, history. Run: PYTHONPATH=. python -m tests.test_teams"""
import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
from app.db import init_db, conn
init_db()
from app import teams as T, teamhistory as TH
from app.config import NBA_TEAMS

ok = 0
def check(n, c):
    global ok
    print(("PASS " if c else "FAIL ") + n); ok += bool(c); assert c, n

def g(i, d, home, away, hs, as_, status=3, typ="002"):
    return (f"{typ}26{i:05d}", f"2026-{d}T00:00:00Z", status, home, away, hs, as_)
rows = [g(1, "11-01", "BOS", "NYK", 110, 100), g(2, "11-03", "MIA", "BOS", 99, 105), g(3, "11-05", "BOS", "CHI", 90, 95),
        g(4, "11-07", "BOS", "MIA", 101, 99), g(5, "11-09", "LAL", "BOS", 100, 90),
        g(6, "11-10", "LAL", "DEN", 120, 110), g(7, "11-11", "BOS", "ORL", None, None, 1),
        g(8, "11-12", "BOS", "ATL", None, None, 1),
        ("00226000999", "2026-11-01T00:00:00Z", 3, "BOS", "NYK", 109, 100),   # same game under a second id (same ET date, pair)
        g(9, "10-05", "BOS", "NYK", 120, 80, 3, "001")]                      # preseason, must not count
with conn() as c:
    c.executemany("INSERT INTO games(game_id,start_utc,status,home,away,home_score,away_score) VALUES(?,?,?,?,?,?,?)", rows)

p = T.team_page("BOS", "2026-27")
r = p["record"]
check("T1 record: 3 wins, 2 losses (duplicate id and preseason ignored)", (r["w"], r["l"]) == (3, 2))
check("T2 home and away splits", r["home"] == "2-1" and r["away"] == "1-1")
check("T3 points for/against per game", r["ppg"] == round((110 + 105 + 90 + 101 + 90) / 5, 1) and r["opp_ppg"] == round((100 + 99 + 95 + 99 + 100) / 5, 1))
check("T4 net is the difference", r["net"] == round(r["ppg"] - r["opp_ppg"], 1))
check("T5 streak is the current run (lost the latest game)", r["streak"] == "L1")
check("T6 last ten counts the games played", r["l10"] == "3-2")
check("T7 results newest first, with opponent and score", p["results"][0]["opp"] == "LAL" and p["results"][0]["us"] == 90 and p["results"][-1]["date"] <= p["results"][0]["date"])
check("T8 upcoming games in order, only unplayed", [u["opp"] for u in p["upcoming"]] == ["ORL", "ATL"] and p["upcoming"][0]["home"])
check("T9 conference standings only list East teams, with rank and games back", all(s["team"] in TH.CONF["East"] for s in p["standings"]) and len(p["standings"]) == 15 and p["standings"][0]["rank"] == 1 and p["standings"][0]["gb"] == 0)
check("T10 team rank matches its place in the table", p["standings"][p["conf_rank"] - 1]["team"] == "BOS")
w = T.team_page("LAL", "2026-27")
check("T11 a West team lists West standings", w["conf_rank"] is not None and all(s["team"] in TH.CONF["West"] for s in w["standings"]) and w["record"]["w"] == 2)
e = T.team_page("TOR", "2026-27")
check("T12 a team with no games has an empty record, not an error", e["record"]["w"] == 0 and e["record"]["pct"] is None and e["results"] == [] and e["record"]["streak"] == "")
check("T13 every team has history, conference, division", all(TH.history(t)["name"] and TH.history(t)["conference"] and TH.history(t)["division"] for t in NBA_TEAMS))
check("T14 championship counts", len(TH.H["BOS"][2]) == 18 and len(TH.H["LAL"][2]) == 17 and len(TH.H["NYK"][2]) == 3 and TH.H["IND"][2] == [])
check("T15 every title year is a real season (1947 to 2026), once per team and no year twice", all(1947 <= y <= 2026 for v in TH.H.values() for y in v[2]) and len([y for v in TH.H.values() for y in v[2]]) == len({y for v in TH.H.values() for y in v[2]}))

from fastapi.testclient import TestClient
from app.main import app
cl = TestClient(app)
j = cl.get("/team/bos?season=2026-27").json()
check("T16 /team/bos works (any case)", j["team"] == "BOS" and j["record"]["w"] == 3 and j["history"]["name"] == "Boston Celtics")
check("T17 unknown team is a 400", cl.get("/team/XXX").status_code == 400)
check("T18 season=all falls back to the current season", cl.get("/team/BOS?season=all").status_code == 200)
# ---- schedule and Finals history
sch = T.schedule("BOS", "2026-27")
check("S1 schedule lists played then upcoming games in date order", [x["status"] for x in sch["games"]] == ["final"] * 5 + ["upcoming"] * 2 and sch["played"] == 5 and sch["remaining"] == 2)
check("S2 running record after each played game", [x["rec"] for x in sch["games"][:5]] == ["1-0", "2-0", "2-1", "3-1", "3-2"])
check("S3 home/away and opponent come from the right side", sch["games"][1]["opp"] == "MIA" and not sch["games"][1]["home"] and sch["games"][0]["home"])
check("S4 duplicate ids and preseason are not listed", len(sch["games"]) == 7)
check("S5 a team with no games has an empty list", T.schedule("TOR", "2026-27")["games"] == [])
nf = {t: TH.finals(t) for t in NBA_TEAMS}
check("S6 Finals history titles match the title lists for every team", all([f["year"] for f in nf[t] if f["result"] == "W"] == TH.H[t][2] for t in NBA_TEAMS))
check("S7 Celtics: 18 titles and 5 Finals losses", sum(f["result"] == "W" for f in nf["BOS"]) == 18 and sum(f["result"] == "L" for f in nf["BOS"]) == 5)
check("S8 a loss shows the series from the team's side", [f for f in nf["BOS"] if f["year"] == 2022][0]["score"] == "2-4" and [f for f in nf["BOS"] if f["year"] == 2022][0]["opp_abbr"] == "GSW")
check("S9 each Finals has exactly two sides (defunct clubs have no franchise)", sum(len(v) for v in nf.values()) == 2 * len(TH.FINALS) - 3)
check("S10 history carries the Finals list", TH.history("NYK")["finals"][-1]["year"] == 2026 and TH.history("NYK")["finals"][-1]["result"] == "W")
check("S11 Wizards: the 1971 Bullets count, the 1948 Bullets do not", [f["year"] for f in nf["WAS"]] == [1971, 1975, 1978, 1979])
print("ALL PASSED", ok)
