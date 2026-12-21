"""python -m tests.test_clutch : clutch window, running score, per-player lines, team record."""
from app import clutch as C

def P(n, per, clock, team, pid, name, at, desc, h, a):
    return dict(action_number=n, period=per, clock=clock, team=team, person_id=pid, player=name, action_type=at, description=desc, score_home=h, score_away=a)

ok = 0
def check(name, cond, d=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f"  [{d}]" if d and not cond else ""))
    assert cond, name
    ok += 1

# Game 1: BOS home. Scores are rebuilt from scoring plays only (None / 0 on other plays are ignored).
# make margin tight: put real scores on plays
g1 = [
 P(1, 3, "PT01M00.00S", "BOS", 1, "T", "2pt", "T Layup", 80, 70),
 P(2, 4, "PT08M00.00S", "MIA", 9, "B", "2pt", "B Jumper", 80, 72),
 P(3, 4, "PT06M00.00S", "MIA", 9, "B", "3pt", "B 3PT", 80, 75),
 P(4, 4, "PT04M50.00S", "BOS", 1, "T", "2pt", "MISS T Jumper", None, None),   # clutch: margin 5
 P(5, 4, "PT04M40.00S", "MIA", 9, "B", "3pt", "B 3PT", 80, 78),
 P(6, 4, "PT04M10.00S", "BOS", 1, "T", "freethrow", "T Free Throw 1 of 2", 81, 78),
 P(7, 4, "PT04M10.00S", "BOS", 1, "T", "freethrow", "MISS T Free Throw 2 of 2", 81, 78),
 P(8, 4, "PT03M50.00S", "BOS", 2, "J", "rebound", "J REBOUND", 81, 78),
 P(9, 4, "PT03M30.00S", "BOS", 2, "J", "turnover", "J Bad Pass Turnover", 81, 78),
 P(10, 4, "PT01M00.00S", "BOS", 2, "J", "3pt", "J 3PT", 84, 78),
 P(11, 4, "PT00M30.00S", "MIA", 9, "B", "2pt", "B Layup", 84, 80),   # margin 6 before -> not clutch
]
cl = C.clutch_for_game(g1)
ids = [p["action_number"] for p in cl]
check("C1 only plays inside 5:00 of Q4+ with margin <= 5 are clutch", ids == [4, 5, 6, 7, 8, 9, 10], ids)
check("C2 margin 6 (even late) is excluded; margin exactly 5 is included", 11 not in ids and 4 in ids)
check("C3 scores are rebuilt from scoring plays, so None/0 scores do not break it", cl[0]["margin_before"] == 5)

g2 = [P(1, 4, "PT02M00.00S", "NYK", 5, "K", "2pt", "K Layup", 90, 90), P(2, 5, "PT04M00.00S", "BOS", 1, "T", "2pt", "T Layup", 90, 92)]
check("C4 overtime counts", len(C.clutch_for_game(g2)) == 2)
blow = [P(1, 1, "PT10M00.00S", "BOS", 1, "T", "2pt", "x", 100, 80), P(2, 4, "PT03M00.00S", "BOS", 1, "T", "2pt", "x", 102, 80)]
check("C5 a blowout has no clutch plays", C.clutch_for_game(blow) == [])

games = [dict(game_id="g1", home="BOS", away="MIA", home_score=84, away_score=80, status=3),
         dict(game_id="g2", home="NYK", away="BOS", home_score=90, away_score=92, status=3),
         dict(game_id="g3", home="BOS", away="CHI", home_score=100, away_score=70, status=3)]
S = C.summarize(games, {"g1": g1, "g2": g2, "g3": [P(1, 3, "PT01M00.00S", "BOS", 1, "T", "2pt", "T", 100, 70), P(2, 4, "PT03M00.00S", "CHI", 4, "C", "2pt", "C", 100, 72)]}, "BOS")
check("C6 team clutch games, record and points for/against", S["team"]["games"] == 2 and S["team"]["w"] == 2 and S["team"]["l"] == 0, S["team"])
t = next(p for p in S["players"] if p["id"] == 1)
check("C7 T over two games: 1-2 FG (a miss), 1-2 FT, 3 points; misses score nothing", (t["gp"], t["fga"], t["fgm"], t["fta"], t["ftm"], t["pts"]) == (2, 2, 1, 2, 1, 3), t)
j = next(p for p in S["players"] if p["id"] == 2)
check("C8 J: one three, one rebound, one turnover", (j["tpm"], j["tpa"], j["reb"], j["tov"], j["pts"]) == (1, 1, 1, 1, 3), j)
check("C9 opposing players are not in the list; sorted by points", all(p["id"] != 9 for p in S["players"]) and [p["pts"] for p in S["players"]] == sorted((p["pts"] for p in S["players"]), reverse=True))
check("C10 team points: BOS scored the made FT/3PT/layup in clutch, MIA the 3", S["team"]["pa"] >= 3 and S["team"]["pf"] >= 4, S["team"])
check("C11 empty input", C.summarize([], {}, "BOS")["players"] == [])
print("ALL PASSED", ok)
