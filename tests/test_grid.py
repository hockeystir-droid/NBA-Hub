"""python -m tests.test_grid : the Immaculate Grid index builder's pure logic (no network)."""
from scripts.build_grid_index import summarize, award_name, franchise

def S(sid, team, gp, pts, reb=0, ast=0, fgm=0, fga=1, fg3m=0, fg3a=0, ftm=0, fta=1):
    return dict(SEASON_ID=sid, TEAM_ABBREVIATION=team, GP=gp, PTS=pts, REB=reb, AST=ast, FGM=fgm, FGA=fga, FG3M=fg3m, FG3A=fg3a, FTM=ftm, FTA=fta)

# a traded player: one TOT line and one line per team. Milestones use the TOT line; teams come from the team lines.
r = summarize(7, "Trade Guy", [
    S("2010-11", "NJN", 30, 700, 300, 100), S("2010-11", "DEN", 40, 800, 200, 50), S("2010-11", "TOT", 70, 1500, 500, 150),   # 21.4 ppg over 70 games
    S("2011-12", "SEA", 66, 1100, 700, 700),                                                                                   # 16.7 ppg, 10.6 rpg, 10.6 apg
], [{"DESCRIPTION": "NBA All-Star"}, {"DESCRIPTION": "NBA All-Star"}, {"DESCRIPTION": "All-NBA"}, {"DESCRIPTION": "NBA All-Star Most Valuable Player"}, {"DESCRIPTION": "NBA Finals Most Valuable Player"}])
assert r["teams"] == ["BKN", "DEN", "OKC"], r["teams"]
assert r["seasons_20ppg"] == 1, "the 30-game half-season on one team must not count; the TOT line (70 GP, 21.4) does"
assert r["seasons_10rpg"] == 1 and r["seasons_10apg"] == 1, r
assert r["awards"] == ["All-NBA", "All-Star"], "All-Star game MVP and Finals MVP are different awards"
assert r["career_20k_pts"] is False and r["career_10k_reb"] is False and r["club_50_40_90"] is False
print("1 traded player: TOT line for milestones, old franchise codes mapped, look-alike awards not confused")

# a season short of the games minimum never counts for per-game milestones, but the counting stat (200 3PM) has no minimum
r = summarize(8, "Short", [S("2015-16", "GSW", 39, 900, fg3m=210, fg3a=500)], [])
assert r["seasons_20ppg"] == 0 and r["seasons_200_3pm"] == 1
# 50/40/90 needs the qualifying volume (300 FGM, 82 3PM, 125 FTM) as well as the percentages
good = S("2015-16", "GSW", 79, 2000, fgm=805, fga=1598, fg3m=402, fg3a=886, ftm=363, fta=400)
assert summarize(9, "Club", [good], [])["club_50_40_90"] is True            # 50.4 / 45.4 / 90.8
low_volume = S("2015-16", "GSW", 40, 800, fgm=250, fga=450, fg3m=60, fg3a=120, ftm=100, fta=105)
assert summarize(9, "NoVol", [low_volume], [])["club_50_40_90"] is False
assert summarize(9, "Pct", [S("2015-16", "GSW", 79, 2000, fgm=700, fga=1500, fg3m=100, fg3a=300, ftm=300, fta=360)], [])["club_50_40_90"] is False
print("2 50/40/90 needs both the percentages and the volume; 200 3PM and the games minimum behave")

# career thresholds sum the season lines (TOT, not TOT plus team lines)
yrs = [S(f"{y}-{str(y + 1)[2:]}", "LAL", 75, 2000, reb=1000) for y in range(2000, 2010)]
yrs += [S("2010-11", "LAL", 40, 500, reb=300), S("2010-11", "MIA", 30, 600, reb=300), S("2010-11", "TOT", 70, 1100, reb=600)]
r = summarize(10, "Vet", yrs, [{"DESCRIPTION": "NBA Most Valuable Player"}, {"DESCRIPTION": "NBA Champion"}])
assert r["career_20k_pts"] is True and r["career_10k_reb"] is True, "10 x 2000 + 1100 = 21,100 pts; 10 x 1000 + 600 = 10,600 reb (TOT counted once)"
only = summarize(10, "Vet2", yrs[:9] + yrs[10:], [])
assert only["career_20k_pts"] is False, "double counting would have crossed 20k here: 9 x 2000 + 1100 = 19,100"
assert r["awards"] == ["Champion", "MVP"] and 0 <= r["rarity_weight"] <= 1 and r["rarity_weight"] < summarize(11, "Nobody", [S("2000-01", "BOS", 10, 20)], [])["rarity_weight"]
print("3 career totals count each season once; famous players get a lower rarity weight than obscure ones")

assert award_name("NBA Most Valuable Player") == "MVP" and award_name("NBA Defensive Player of the Year") == "DPOY"
assert award_name("NBA All-Star Most Valuable Player") is None and award_name("NBA Rookie of the Year") is None
assert franchise("NJN") == "BKN" and franchise("BOS") == "BOS"
print("ALL PASSED")
