"""Build static/data/grid_index.json, the offline player lookup behind the Daily Immaculate Grid.

    python -m scripts.build_grid_index                    # every NBA/ABA player nba_api knows (about 1-2 hours, resumable)
    python -m scripts.build_grid_index --since 2000       # players whose career reaches 2000 or later (much faster)
    python -m scripts.build_grid_index --limit 20         # quick trial run
    python -m scripts.build_grid_index --debug-awards     # also print every distinct award name seen

It makes two stats.nba.com calls per player (career stats, awards), politely spaced, and caches every answer in
static/data/.grid_cache.json, so a stopped or failed run resumes where it left off. Run it at home: stats.nba.com
blocks most cloud hosts. The pure part (summarize) has no network and is covered by tests/test_grid.py.
"""
import argparse, json, math, re, sys, time, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "data" / "grid_index.json"

# Old franchise codes -> today's 30 franchises, so "played for the Nets" includes NJN, etc.
FRANCHISE = {"NJN": "BKN", "SEA": "OKC", "VAN": "MEM", "NOH": "NOP", "NOK": "NOP", "WSB": "WAS", "BAL": "WAS", "CHH": "NOP",
             "SDC": "LAC", "BUF": "LAC", "KCK": "SAC", "CIN": "SAC", "ROC": "SAC", "SFW": "GSW", "PHW": "GSW", "SYR": "PHI",
             "MNL": "LAL", "STL": "ATL", "TRI": "ATL", "MLH": "ATL", "FTW": "DET", "NOJ": "UTA", "CHP": "WAS", "CHZ": "WAS",
             "GOS": "GSW", "SAN": "SAS", "UTH": "UTA", "NYN": "BKN", "PHL": "PHI", "NOP": "NOP"}
NBA_TEAMS = {"ATL", "BOS", "BKN", "CHA", "CHI", "CLE", "DAL", "DEN", "DET", "GSW", "HOU", "IND", "LAC", "LAL", "MEM", "MIA", "MIL",
             "MIN", "NOP", "NYK", "OKC", "ORL", "PHI", "PHX", "POR", "SAC", "SAS", "TOR", "UTA", "WAS"}
MIN_GP = 40   # games a season needs before it counts toward the per-game milestones (20 PPG, 10 RPG, 10 APG)

def franchise(code):
    return FRANCHISE.get(code, code)

def award_name(desc: str):
    """Map an nba_api award description to one of the grid's four award categories, or None. Exact-ish matching on purpose:
    'NBA All-Star Most Valuable Player' and 'NBA Finals MVP' are different awards."""
    d = " ".join(str(desc or "").lower().split())
    if d in ("nba most valuable player", "most valuable player", "nba mvp"):
        return "MVP"
    if d in ("nba defensive player of the year", "defensive player of the year"):
        return "DPOY"
    if d == "all-nba":
        return "All-NBA"
    if d in ("nba all-star", "all-star"):
        return "All-Star"
    if d == "nba champion":
        return "Champion"
    return None

def summarize(pid, name, seasons, awards):
    """seasons: dicts with SEASON_ID, TEAM_ABBREVIATION, GP, PTS, REB, AST, FGM, FGA, FG3M, FTM, FTA (regular season;
    a traded player has one 'TOT' row plus one row per team). awards: dicts with a DESCRIPTION. Returns one index record."""
    by_season: dict[str, list[dict]] = {}
    for r in seasons:
        by_season.setdefault(r["SEASON_ID"], []).append(r)
    teams, tot = [], {"pts": 0, "reb": 0}
    n = {"s20": 0, "s10r": 0, "s10a": 0, "s200": 0}
    club = False
    for sid in sorted(by_season):
        rows = by_season[sid]
        whole = next((r for r in rows if r["TEAM_ABBREVIATION"] == "TOT"), rows[0])   # the season line, TOT for traded players
        for r in rows:
            t = franchise(r["TEAM_ABBREVIATION"])
            if r["TEAM_ABBREVIATION"] != "TOT" and t in NBA_TEAMS and t not in teams:
                teams.append(t)
        g = lambda k: whole.get(k) or 0
        tot["pts"] += g("PTS"); tot["reb"] += g("REB")
        if g("GP") >= MIN_GP:
            n["s20"] += g("PTS") / g("GP") >= 20
            n["s10r"] += g("REB") / g("GP") >= 10
            n["s10a"] += g("AST") / g("GP") >= 10
        n["s200"] += g("FG3M") >= 200
        # the usual 50/40/90 qualifiers: 300 FGM, 82 3PM, 125 FTM
        if g("FGM") >= 300 and g("FG3M") >= 82 and g("FTM") >= 125 and g("FGM") / g("FGA") >= .5 \
                and g("FG3M") / max(1, g("FG3A") or 0) >= .4 and g("FTM") / max(1, g("FTA")) >= .9:
            club = True
    won = {}
    for a in awards:
        k = award_name(a.get("DESCRIPTION"))
        if k:
            won[k] = won.get(k, 0) + 1
    aw = 3 * won.get("MVP", 0) + 2 * won.get("DPOY", 0) + .5 * won.get("All-NBA", 0) + .25 * won.get("All-Star", 0)
    fame = .6 * min(1, tot["pts"] / 20000) + .4 * min(1, aw / 6)
    return {"id": pid, "name": name, "teams": teams, "seasons_20ppg": int(n["s20"]), "seasons_10rpg": int(n["s10r"]),
            "seasons_10apg": int(n["s10a"]), "seasons_200_3pm": int(n["s200"]), "club_50_40_90": club,
            "career_20k_pts": tot["pts"] >= 20000, "career_10k_reb": tot["reb"] >= 10000, "awards": sorted(won),
            "rarity_weight": round(1 - fame, 2)}   # 0 = household name, 1 = obscure; the grid's Rarity Score uses it

# ---- network side -----------------------------------------------------------------------------------
def _call(make, tries=4, pause=2.0):
    for i in range(tries):
        try:
            return make()
        except Exception as e:
            if i == tries - 1:
                raise
            time.sleep(pause * (i + 1))

def _sets(endpoint):
    d = endpoint.get_dict()["resultSets"]
    return {s["name"]: [dict(zip(s["headers"], row)) for row in s["rowSet"]] for s in d}

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(OUT)); ap.add_argument("--cache", default=str(OUT.parent / ".grid_cache.json"))
    ap.add_argument("--since", type=int, default=0, help="only players whose last season is this year or later")
    ap.add_argument("--limit", type=int, default=0, help="stop after this many players (trial run)")
    ap.add_argument("--sleep", type=float, default=0.7, help="seconds between calls")
    ap.add_argument("--awards-min-pts", type=int, default=1500, help="skip the awards call for players with fewer career points")
    ap.add_argument("--debug-awards", action="store_true")
    a = ap.parse_args(argv)
    try:
        from nba_api.stats.endpoints import commonallplayers, playercareerstats, playerawards
    except ImportError:
        sys.exit("pip install nba_api first")
    cache_p = Path(a.cache); cache_p.parent.mkdir(parents=True, exist_ok=True)
    cache = json.loads(cache_p.read_text()) if cache_p.exists() else {}
    roster = _sets(_call(lambda: commonallplayers.CommonAllPlayers(is_only_current_season=0, timeout=60)))
    people = next(iter(roster.values()))
    people = [p for p in people if int(p.get("TO_YEAR") or 0) >= a.since]
    people.sort(key=lambda p: int(p["PERSON_ID"]))
    if a.limit: people = people[:a.limit]
    print(f"{len(people)} players; {sum(str(p['PERSON_ID']) in cache for p in people)} already cached")
    seen_awards, done, streak = set(), 0, 0
    for i, p in enumerate(people, 1):
        key = str(p["PERSON_ID"])
        if key not in cache:
            try:
                seasons = _sets(_call(lambda: playercareerstats.PlayerCareerStats(player_id=p["PERSON_ID"], timeout=30))).get("SeasonTotalsRegularSeason", [])
                time.sleep(a.sleep)
                awards = []
                if sum((r.get("PTS") or 0) for r in seasons if r["TEAM_ABBREVIATION"] != "TOT") >= a.awards_min_pts:
                    awards = next(iter(_sets(_call(lambda: playerawards.PlayerAwards(player_id=p["PERSON_ID"], timeout=30))).values()), [])
                    time.sleep(a.sleep)
                cache[key] = {"name": p["DISPLAY_FIRST_LAST"], "seasons": seasons, "awards": awards}
            except Exception as e:
                print(f"  skip {p['DISPLAY_FIRST_LAST']} ({key}): {e!r}")
                streak += 1
                if streak >= 8:
                    cache_p.write_text(json.dumps(cache))
                    sys.exit(f"\nStopping: {streak} calls in a row failed, so something is wrong (blocked address, or a bad request). Progress is saved; run the same command again to resume. Last error: {e!r}")
                continue
            streak = 0
            done += 1
            if done % 25 == 0:
                cache_p.write_text(json.dumps(cache)); print(f"  {i}/{len(people)}")
        for x in cache[key]["awards"]:
            seen_awards.add(str(x.get("DESCRIPTION")))
    cache_p.write_text(json.dumps(cache))
    out = [summarize(int(k), v["name"], v["seasons"], v["awards"]) for k, v in cache.items() if v["seasons"]]
    out = [r for r in out if r["teams"]]
    out.sort(key=lambda r: r["name"])
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False))
    print(f"wrote {a.out}: {len(out)} players, {Path(a.out).stat().st_size // 1024} KB")
    if a.debug_awards:
        print("award names seen:"); [print("  ", d, "->", award_name(d)) for d in sorted(seen_awards)]
    else:
        print("check: MVP/DPOY/All-NBA/All-Star counts are non-zero ->", {k: sum(k in r["awards"] for r in out) for k in ("MVP", "DPOY", "All-NBA", "All-Star", "Champion")})

if __name__ == "__main__":
    main()
