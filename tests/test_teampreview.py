"""python -m tests.test_teampreview : roster and shot-map feeds for the team Preview tab."""
from app import teampreview as T

ok = 0
def check(name, cond, d=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f"  [{d}]" if d and not cond else ""))
    assert cond, name
    ok += 1

pl = [{"PLAYER_ID": 1628369, "PLAYER": "Jayson Tatum", "NUM": "0", "POSITION": "F", "HEIGHT": "6-8", "WEIGHT": "210", "AGE": 28.9, "EXP": "9", "SCHOOL": "Duke"},
      {"PLAYER_ID": 5, "PLAYER": "Rook Ie", "NUM": "7", "POSITION": "G", "HEIGHT": "6-3", "WEIGHT": None, "AGE": float("nan"), "EXP": "R", "SCHOOL": ""},
      {"PLAYER": "No Id"}]
co = [{"COACH_NAME": "Joe Mazzulla", "COACH_TYPE": "Head Coach"}, {"COACH_NAME": "Assistant A", "COACH_TYPE": "Assistant Coach"}]
r = T.convert_roster(pl, co)
check("P1 roster rows keep bio fields; rows without an id are dropped", len(r["players"]) == 2 and r["players"][0]["name"] == "Jayson Tatum" and r["players"][0]["ht"] == "6-8" and r["players"][0]["wt"] == 210 and r["players"][0]["age"] == 28 and r["players"][0]["exp"] == 9)
check("P2 a rookie ('R') has 0 years; missing weight and a NaN age are None", r["players"][1]["exp"] == 0 and r["players"][1]["wt"] is None and r["players"][1]["age"] is None)
check("P3 the head coach is picked out", r["coach"] == "Joe Mazzulla")

sh = [{"LOC_X": 0, "LOC_Y": 10, "SHOT_MADE_FLAG": 1, "SHOT_TYPE": "2PT Field Goal", "SHOT_ZONE_BASIC": "Restricted Area"},
      {"LOC_X": 3, "LOC_Y": 12, "SHOT_MADE_FLAG": 0, "SHOT_TYPE": "2PT Field Goal", "SHOT_ZONE_BASIC": "Restricted Area"},
      {"LOC_X": -230, "LOC_Y": 5, "SHOT_MADE_FLAG": 1, "SHOT_TYPE": "3PT Field Goal", "SHOT_ZONE_BASIC": "Left Corner 3"},
      {"LOC_X": 500, "LOC_Y": 5, "SHOT_MADE_FLAG": 0, "SHOT_TYPE": "3PT Field Goal", "SHOT_ZONE_BASIC": "Right Corner 3"},
      {"LOC_X": None, "LOC_Y": 5}]
lg = [{"SHOT_ZONE_BASIC": "Restricted Area", "SHOT_ZONE_AREA": "Center(C)", "FGA": 6000, "FGM": 3900}, {"SHOT_ZONE_BASIC": "Left Corner 3", "FGA": 900, "FGM": 360}, {"SHOT_ZONE_BASIC": "Mid-Range", "FGA": 100, "FGM": 40}]
s = T.convert_shots(sh, lg)
check("P4 totals count every valid shot and the threes", s["total"] == {"fga": 4, "fgm": 2, "tpa": 2, "tpm": 1}, s["total"])
check("P5 nearby shots share a 2.5 ft bin; shots off the grid are counted in totals but not binned", sum(b[2] for b in s["bins"]) == 3 and any(b[2] == 2 and b[3] == 1 for b in s["bins"]), s["bins"])
z = {x["z"]: x for x in s["zones"]}
check("P6 zones carry the team's attempts and the league's for the same zone", z["Restricted Area"]["fga"] == 2 and z["Restricted Area"]["lg_fga"] == 6000 and z["Left Corner 3"]["lg_fgm"] == 360 and "Mid-Range" not in z)
check("P7 zones are sorted by attempts", [x["fga"] for x in s["zones"]] == sorted((x["fga"] for x in s["zones"]), reverse=True))

calls = []
def fr(a, se): calls.append(("r", a, se)); return r
a = T.roster("BOS", "2026-27", current="2026-27", now=1000, fetch=fr); T.roster("BOS", "2026-27", current="2026-27", now=1100, fetch=fr)
check("P8 roster is cached", len(calls) == 1 and a["coach"] == "Joe Mazzulla")
T.roster("BOS", "2026-27", current="2026-27", now=1000 + 7 * 3600, fetch=fr)
check("P9 roster refreshes after six hours", len(calls) == 2)
def boom(*a): raise RuntimeError("blocked")
e = T.roster("NYK", "2026-27", current="2026-27", now=5000, fetch=boom)
check("P10 failure gives an empty roster, not an error", e["players"] == [] and e["coach"] is None)
f = T.shots("BOS", "2025-26", "regular", current="2026-27", now=1000, fetch=lambda *a: s); T.shots("BOS", "2025-26", "regular", current="2026-27", now=1000 + 86400 * 3, fetch=lambda *a: (_ for _ in ()).throw(AssertionError("no")))
check("P11 a past season's shots stay cached for weeks", f["total"]["fga"] == 4)
e2 = T.shots("MIA", "2026-27", "regular", current="2026-27", now=1, fetch=boom)
check("P12 failed shots give empty bins and zones", e2["bins"] == [] and e2["zones"] == [] and e2["total"]["fga"] == 0)
try:
    T.shots("BOS", "2026-27", "zzz", fetch=boom); check("P13 bad type rejected", False)
except ValueError:
    check("P13 bad season type raises", True)
print("ALL PASSED", ok)
