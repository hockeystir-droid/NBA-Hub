"""Offline checks of the dataset and prompt builder (no network, no key). Run from the project root: python mascot_art/tests/test_mascot_art.py"""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from mascot_art.prompt_builder import build_prompt, load_style, load_teams

teams, style = load_teams(), load_style()
ABBR = "ATL BOS BKN CHA CHI CLE DAL DEN DET GSW HOU IND LAC LAL MEM MIA MIL MIN NOP NYK OKC ORL PHI PHX POR SAC SAS TOR UTA WAS".split()
assert sorted(teams) == sorted(ABBR) and len(teams) == 30
# names of real mascots must never be written into the data or prompts
OFFICIAL = ["lucky", "benny", "harry the hawk", "hooper", "bango", "rocky", "slamson", "clutch", "boomer", "bowser", "champ", "pierre", "stuff", "gorilla", "sir c", "crunch", "fred bear", "burnie", "thunder the", "the coyote", "mr. wuf", "t-rex", "jazz bear", "g-wiz", "squatch", "blaze the cat", "flight", "hugo", "moondog", "spartacat", "the raptor"]
seen = set()
for k, t in teams.items():
    for c in t["colors"].values():
        assert re.fullmatch(r"#[0-9A-Fa-f]{6}", c["hex"]) and c["name"], (k, c)
    for f in ("character", "look", "uniform", "props", "pose", "background", "team", "city"):
        assert len(t[f]) > (2 if f in ("character", "team", "city") else 8), (k, f)
    p = build_prompt(t, style); pt = build_prompt(t, style, True)
    assert t["colors"]["primary"]["hex"] in p and t["colors"]["secondary"]["hex"] in p and t["character"] in p, k
    assert "{" not in p and "}" not in p, k
    assert "transparent" in pt.lower() and t["background"] not in pt, k
    low = (json.dumps(t) + p).lower()
    hit = [o for o in OFFICIAL if re.search(r"\b" + re.escape(o) + r"\b", low)]
    assert not hit, (k, hit)
    assert "no logos" in p.lower() and "no text" in p.lower()
    seen.add(t["character"])
assert len(seen) == 30, "every team needs a distinct character"
assert len({t["look"] for t in teams.values()}) == 30
print("ALL PASSED")
