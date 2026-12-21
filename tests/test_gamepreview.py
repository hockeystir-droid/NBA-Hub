"""python -m tests.test_gamepreview : pre-game matchup from stored results."""
from app import gamepreview as G

ok = 0
def check(name, cond, d=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f"  [{d}]" if d and not cond else ""))
    assert cond, name
    ok += 1

check("G1 game ids give season and type", G.season_of("0022600407") == ("2026-27", "regular") and G.season_of("0042500101") == ("2025-26", "playoffs") and G.season_of("0012600001") is None and G.season_of("abc") is None)

def F(i, date, h, a, hs, as_): return dict(game_id=f"002260{i:04d}", date=date, home=h, away=a, home_score=hs, away_score=as_, start_utc=date + "T23:00:00Z")
finals = [F(1, "2026-10-22", "BOS", "NYK", 110, 100), F(2, "2026-10-24", "MIA", "BOS", 99, 105), F(3, "2026-10-25", "NYK", "MIA", 90, 95), F(4, "2026-10-28", "BOS", "MIA", 120, 118),
          F(5, "2026-11-02", "NYK", "BOS", 101, 98), F(6, "2026-11-03", "MIA", "NYK", 88, 100), F(7, "2026-11-04", "BOS", "CHI", 111, 90), F(8, "2026-11-20", "BOS", "NYK", 100, 99)]
game = dict(game_id="0022600050", start_utc="2026-11-05T00:30:00Z", status=1, home="BOS", away="NYK", home_score=None, away_score=None)
# 00:30Z on Nov 5 is 7:30pm ET on Nov 4, so the Nov 4 game (id 7) is the same day and not counted
p = G.preview(game, finals)
check("G2 only games before this date count (a later game, e.g. Nov 20, is excluded)", p["home"]["record"]["w"] + p["home"]["record"]["l"] == 4 and len(p["home"]["last5"]) == 4 and all(x["date"] < "2026-11-04" for x in p["home"]["last5"]), p["home"]["record"])
check("G3 BOS is 3-1 going in (the same-day Nov 4 game is not counted)", (p["home"]["record"]["w"], p["home"]["record"]["l"]) == (3, 1))
check("G4 last five newest first, with opponent, venue and score", p["home"]["last5"][0]["opp"] == "NYK" and p["home"]["last5"][0]["win"] is False and p["home"]["last5"][-1]["opp"] == "NYK" and p["home"]["last5"][-1]["win"] is True)
check("G5 season head-to-head lists earlier meetings and tallies wins", [g["id"] for g in p["h2h"]] == ["0022600001", "0022600005"] and p["home_h2h_wins"] == 1 and p["away_h2h_wins"] == 1, p["h2h"])
check("G6 rest days: BOS last played Nov 2 (a loss) and tips Nov 4 ET -> 1 day of rest, not back-to-back", p["home"]["rest"] == 1 and p["home"]["b2b"] is False, p["home"])
g2 = dict(game, game_id="0022600051", start_utc="2026-11-04T00:30:00Z")   # 7:30pm ET Nov 3
p2 = G.preview(g2, finals)
check("G7 a team that played the day before is on a back-to-back with zero days of rest", p2["home"]["b2b"] is True and p2["home"]["rest"] == 0, p2["home"])
check("G8 streak and record fields come from the team-page code", p["home"]["record"]["streak"] in ("L1", "W1", "W2") and "l10" in p["home"]["record"])
p3 = G.preview(dict(game, start_utc="2026-10-20T23:00:00Z"), finals)
check("G9 opening night: no games yet, so empty last five and unknown rest", p3["home"]["last5"] == [] and p3["home"]["rest"] is None and p3["h2h"] == [])
print("ALL PASSED", ok)
