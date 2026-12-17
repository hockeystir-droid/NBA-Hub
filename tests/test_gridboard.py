"""python -m tests.test_gridboard : Immaculate Grid leaderboard (scoring, validation, one score per name per day, ranking)."""
import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
from datetime import datetime, timedelta
from fastapi.testclient import TestClient
import app.main as m
from app.gridboard import final_score, EXTRA_PENALTY, FREE_GUESSES, MAX_GUESSES
from app.timeutil import ET

assert (FREE_GUESSES, MAX_GUESSES, EXTRA_PENALTY) == (9, 11, 50)
assert final_score(500, 9) == 500 and final_score(500, 10) == 450 and final_score(500, 11) == 400, "each guess past the 9th costs 50"
assert final_score(30, 11) == 0, "never below zero"
print("1 score = rarity minus 50 per guess beyond the 9th, floored at 0")

with TestClient(m.app) as c:
    day = datetime.now(ET).date().isoformat()
    def post(**kw):
        b = dict(day=day, name="Holly", correct=9, guesses=9, rarity=450, score=450); b.update(kw)
        return c.post("/grid/score", json=b)

    r = post(); j = r.json()
    assert r.status_code == 200 and j["ok"] and not j["duplicate"] and j["entry"]["rank"] == 1 and j["entry"]["score"] == 450, j
    print("2 a finished game is stored and ranked")

    j = post(rarity=900, score=900).json()
    assert j["duplicate"] is True and j["entry"]["score"] == 450, "the first score for a name and day counts; a repeat cannot replace it"
    j = post(name="holly").json()
    assert j["duplicate"] is True, "names are case-insensitive"
    print("3 one score per name per day (case-insensitive); a second post cannot overwrite")

    # a game that used the bonus guesses: 6 squares, 11 guesses, rarity 300 -> 300 - 100 = 200
    j = post(name="Sam", correct=6, guesses=11, rarity=300, score=200).json()
    assert j["entry"]["score"] == 200 and j["entry"]["rank"] == 2, j
    # 9/9 in ten guesses: 500 - 50
    j = post(name="Lee", correct=9, guesses=10, rarity=500, score=450).json()
    assert j["entry"]["rank"] == 2, "tie on 450 with Holly: fewer guesses (Holly, 9) ranks above Lee (10)"
    print("4 bonus guesses are docked, and ties break on fewer guesses then earlier post")

    bad = [
        (dict(score=500), "score does not follow the rule"),
        (dict(name="Cheat", correct=6, guesses=9, rarity=300, score=300), "game not finished (6 squares, only 9 of 11 guesses)"),
        (dict(name="Cheat", correct=3, guesses=9, rarity=400, score=400), "rarity above 100 x squares"),
        (dict(name="Cheat", correct=9, guesses=8, rarity=400, score=400), "fewer guesses than squares"),
        (dict(name="Cheat", guesses=12, score=450), "over the guess limit"),
        (dict(name="  ", score=450), "empty name"),
        (dict(name="x" * 21), "name too long"),
        (dict(name="<b>hi</b>"), "markup in a name"),
        (dict(name="Fut", day=(datetime.now(ET).date() + timedelta(days=5)).isoformat()), "future day"),
        (dict(day="2026-13-45"), "not a date"),
    ]
    for kw, why in bad:
        r = post(**kw)
        assert r.status_code in (400, 422), (why, r.status_code, r.text)
    j = c.get("/grid/leaderboard", params={"day": day}).json()
    assert [x["name"] for x in j["today"]] == ["Holly", "Lee", "Sam"], j["today"]
    print("5 bad or inconsistent posts are refused and never reach the board")

    # another day, same names -> all-time totals
    yday = (datetime.now(ET).date() - timedelta(days=1)).isoformat()
    post(day=yday, name="Sam", correct=9, guesses=9, rarity=700, score=700)
    post(day=yday, name="Holly", correct=5, guesses=11, rarity=200, score=100)
    j = c.get("/grid/leaderboard", params={"day": day}).json()
    at = {x["name"]: x for x in j["alltime"]}
    assert [x["name"] for x in j["alltime"]] == ["Sam", "Holly", "Lee"], j["alltime"]
    assert at["Sam"]["total"] == 900 and at["Sam"]["days"] == 2 and at["Sam"]["best"] == 700 and at["Sam"]["perfect"] == 1, at["Sam"]
    assert at["Holly"]["total"] == 550 and at["Holly"]["avg"] == 275
    assert [x["rank"] for x in j["alltime"]] == [1, 2, 3] and j["players"] == 3
    assert [x["name"] for x in c.get("/grid/leaderboard", params={"day": yday}).json()["today"]] == ["Sam", "Holly"]
    assert j["rules"] == {"free_guesses": 9, "max_guesses": 11, "extra_penalty": 50}
    assert c.get("/grid/leaderboard", params={"day": "2020-01-01"}).json()["today"] == []
    assert c.get("/grid/leaderboard", params={"day": "nope"}).status_code == 422
    print("6 daily board per day, all-time board by total points with days / best / perfect / average")
print("ALL PASSED")
