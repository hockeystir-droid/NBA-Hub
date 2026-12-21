"""python -m tests.test_teamstats : team stats feed: column maps, per-mode handling, caching, failure fallback."""
from app import teamstats as T

ok = 0
def check(name, cond, d=""):
    global ok
    print(("PASS " if cond else "FAIL ") + name + (f"  [{d}]" if d and not cond else ""))
    assert cond, name
    ok += 1

ABBR = {1610612738: "BOS", 1610612752: "NYK"}
rec = [{"TEAM_ID": 1610612738, "TEAM_NAME": "Boston Celtics", "GP": 20, "W": 15, "L": 5, "W_PCT": .75, "PTS": 118.4, "FG_PCT": .481, "PLUS_MINUS": 9.2, "OFF_RATING": 121.3},
       {"TEAM_ID": 1610612752, "TEAM_NAME": "New York Knicks", "GP": 20, "W": 12, "L": 8, "W_PCT": .6, "PTS": "112.0", "FG_PCT": None},
       {"TEAM_ID": 999, "TEAM_NAME": "Nowhere", "GP": 1}]
out = T.convert(rec, "base", ABBR)
check("T1 converts NBA columns to our keys and maps team ids to tricodes; unknown ids are dropped", [t["abbr"] for t in out] == ["BOS", "NYK"] and out[0]["v"]["pts"] == 118.4 and out[0]["v"]["fgp"] == .481 and out[0]["v"]["pm"] == 9.2)
check("T2 numbers given as text are parsed; None stays None; missing columns are None", out[1]["v"]["pts"] == 112.0 and out[1]["v"]["fgp"] is None and out[1]["v"]["ast"] is None)
adv = T.convert(rec, "adv", ABBR)
check("T3 advanced measure uses its own columns", adv[0]["v"]["ortg"] == 121.3 and "pts" not in adv[0]["v"])

calls = []
def fake(season, stype, measure, per):
    calls.append((season, stype, measure, per)); return out
g = T.get("2026-27", "regular", "base", "pg", current="2026-27", now=1000, fetch=fake)
check("T4 result carries column metadata and teams", g["measure"] == "base" and g["cols"][0]["k"] == "gp" and any(c["k"] == "pts" and c["hi"] for c in g["cols"]) and len(g["teams"]) == 2)
T.get("2026-27", "regular", "base", "pg", current="2026-27", now=1100, fetch=fake)
check("T5 a second call inside the cache window does not ask the NBA again", len(calls) == 1)
T.get("2026-27", "regular", "base", "pg", current="2026-27", now=1000 + 16 * 60, fetch=fake)
check("T6 the current season refreshes after 15 minutes", len(calls) == 2)
T.get("2024-25", "regular", "base", "pg", current="2026-27", now=1000, fetch=fake); T.get("2024-25", "regular", "base", "pg", current="2026-27", now=1000 + 86400 * 5, fetch=fake)
check("T7 a past season stays cached for weeks", len(calls) == 3)
a = T.get("2026-27", "regular", "adv", "p100", current="2026-27", now=1000, fetch=fake)
check("T8 per-mode is ignored for advanced (always per-game key) and flagged", a["per"] == "pg" and a["per_applies"] is False and calls[-1][3] == "pg")
b = T.get("2026-27", "regular", "opp", "tot", current="2026-27", now=1000, fetch=fake)
check("T9 per-mode applies to base and opponent", b["per"] == "tot" and b["per_applies"] and calls[-1][3] == "tot")
def boom(*a): raise RuntimeError("blocked")
f = T.get("2023-24", "playoffs", "base", "pg", current="2026-27", now=5000, fetch=boom)
check("T10 failure gives an empty list, never an error", f["teams"] == [] and f["cols"])
n = len(calls)
f2 = T.get("2023-24", "playoffs", "base", "pg", current="2026-27", now=5100, fetch=lambda *a: (_ for _ in ()).throw(AssertionError("must not call")))
check("T11 after a failure it waits before asking again", f2["teams"] == [])
for bad in (("x", "base", "pg"), ("regular", "zzz", "pg"), ("regular", "base", "zzz")):
    try:
        T.get("2026-27", bad[0], bad[1], bad[2], fetch=fake); check("T12 bad parameter rejected", False)
    except ValueError:
        pass
check("T12 bad parameters raise ValueError", True)
print("ALL PASSED", ok)
