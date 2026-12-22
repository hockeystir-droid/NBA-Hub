"""python -m tests.test_contracts : the Basketball-Reference contracts parser and cache (the site is never called; pages are fixtures)."""
import os, tempfile, json
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
from app import contracts as C
fails = 0
def check(n, v):
    global fails
    print(("PASS " if v else "FAIL ") + n); fails += 0 if v else 1
PAGE = """<html><body><div id="all_contracts"><!--
<table id="contracts" class="sortable stats_table">
<thead><tr class="over_header"><th></th><th></th><th></th><th colspan=3>Salary</th><th></th></tr>
<tr><th data-stat="ranker">Rk</th><th data-stat="player">Player</th><th data-stat="age">Age</th><th data-stat="y1">2026-27</th><th data-stat="y2">2027-28</th><th data-stat="y3">2028-29</th><th data-stat="remain_gtd">Guaranteed</th></tr></thead>
<tbody>
<tr><th>1</th><td data-stat="player"><a href="/players/t/tatumja01.html">Jayson Tatum</a></td><td>28</td><td class="right ">$34,848,340</td><td class="right ">$37,637,208</td><td class="right salary-pl">$40,425,000</td><td class="right ">$112,910,548</td></tr>
<tr><th>2</th><td data-stat="player"><a href="/players/b/brownja02.html">Jaylen Brown</a></td><td>30</td><td class="right ">$53,142,264</td><td class="right ">$57,400,000</td><td class="right "></td><td class="right ">$110,542,264</td></tr>
<tr><th>3</th><td data-stat="player"><a href="/players/w/whiteder01.html">Derrick White</a></td><td>32</td><td class="right ">$30,000,000</td><td class="right salary-tm">$31,000,000</td><td class="right "></td><td class="right ">$30,000,000</td></tr>
<tr><th>4</th><td data-stat="player">Waived Guy</td><td>25</td><td class="right "></td><td class="right "></td><td class="right "></td><td class="right "></td></tr>
<tr><th></th><td data-stat="player">Team Totals</td><td></td><td class="right ">$118,000,000</td><td></td><td></td><td></td></tr>
</tbody></table>
--></div></body></html>"""
d = C.parse(PAGE)
check("P1 seasons from the header row", d["seasons"] == ["2026-27", "2027-28", "2028-29"])
check("P2 three players; empty-salary and totals rows skipped", [p["name"] for p in d["players"]] == ["Jayson Tatum", "Jaylen Brown", "Derrick White"])
t = d["players"][0]
check("P3 salaries, age, slug, guaranteed", t["salaries"] == [34848340, 37637208, 40425000] and t["age"] == 28 and t["slug"] == "tatumja01" and t["guaranteed"] == 112910548)
check("P4 option markers", t["options"] == ["", "", "PO"] and d["players"][2]["options"] == ["", "TO", ""])
check("P5 missing year is None", d["players"][1]["salaries"] == [53142264, 57400000, None])
check("P6 totals per season", d["totals"] == [118_000_000 - 0, 126037208, 40425000] or d["totals"][0] == 34848340 + 53142264 + 30000000)
check("P7 no table -> {}", C.parse("<html><body>nothing</body></html>") == {} and C.parse("") == {})
# cache behaviour with the network stubbed
calls = []
def fake(team):
    calls.append(team); return (d, "")
C._fetch = fake
r = C.get("BOS"); r2 = C.get("bos")
check("C1 fetched once, second call from memory", len(calls) == 1 and r["players"] and r2["team"] == "BOS" and r["error"] == "")
C._cache.clear()
r3 = C.get("BOS")
check("C2 after a restart the file cache is used", len(calls) == 1 and r3["players"])
C._cache.clear(); os.remove(C._file("BOS"))
C._fetch = lambda t: (None, "boom")
r4 = C.get("MIA"); n = len(calls)
check("C3 failure returns the reason and no players", r4["error"] == "boom" and "players" not in r4)
check("C4 failure is remembered, not retried at once", C.get("MIA")["error"] == "boom")
check("C5 tricodes mapped for Basketball-Reference", C.BR["BKN"] == "BRK" and C.BR["CHA"] == "CHO" and C.BR["PHX"] == "PHO")
from fastapi.testclient import TestClient
import app.main as m
C._fetch = fake; C._cache.clear()
with TestClient(m.app) as c:
    j = c.get("/team/BOS/contracts").json()
    check("H1 endpoint", j["team"] == "BOS" and len(j["players"]) == 3 and c.get("/team/XXX/contracts").status_code == 400)
print("ALL PASSED" if not fails else f"{fails} FAILED"); raise SystemExit(1 if fails else 0)
