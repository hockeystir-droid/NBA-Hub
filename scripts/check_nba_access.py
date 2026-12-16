"""Can THIS machine read the NBA feeds the hub needs?  Run it on any computer or cloud host you are thinking of using.

    python -m scripts.check_nba_access

It calls the same functions the poller uses (app/nba_client.py), one per feed, and prints PASS or FAIL with timings.
Exit code 0 = everything the hub needs works here, 1 = something is blocked.
"""
import sys, time, traceback

def step(name, fn, need=True):
    t = time.time()
    for attempt in (1, 2):                       # one retry: a single timeout is not a block
        try:
            detail = fn()
            print(f"PASS  {name:<34} {time.time() - t:5.1f}s  {detail}")
            return True, detail
        except Exception as e:
            err = f"{type(e).__name__}: {str(e)[:140]}"
            if attempt == 2:
                print(f"FAIL  {name:<34} {time.time() - t:5.1f}s  {err}" + ("" if need else "  (optional)"))
                return False, err
            time.sleep(2)

def main():
    try:
        from app import nba_client as nba
    except Exception as e:
        sys.exit(f"Run this from the celtics-backend folder with the packages installed ({e!r})")
    ok = {}
    ok["scoreboard"], _ = step("live scoreboard (cdn.nba.com)", lambda: f"{len(nba.today_games())} games today")
    sched_ok, sched = step("season schedule (cdn.nba.com)", lambda: nba.season_schedule())
    ok["schedule"] = sched_ok
    gid = None
    if sched_ok:
        done = [g for g in sched if g.get("gameStatus") == 3 and str(g.get("gameId", "")).startswith(("002", "00226", "00225"))] or [g for g in sched if g.get("gameStatus") == 3]
        gid = done[-1]["gameId"] if done else None
        print(f"      (schedule has {len(sched)} games; testing with finished game {gid})")
    if gid:
        ok["play-by-play"], _ = step("play-by-play (cdn.nba.com)", lambda: f"{len(nba.play_by_play(gid))} plays")
        ok["box score"], _ = step("box score (cdn.nba.com)", lambda: f"{len(nba.box_score(gid)['homeTeam']['players'])} home players")
    else:
        print("SKIP  play-by-play / box score          no finished game found in the schedule")
    ok["roster"], _ = step("team roster (stats.nba.com)", lambda: f"{len(nba.team_roster(nba.team_id('BOS')))} players", need=False)
    print()
    core = [k for k in ("scoreboard", "schedule", "play-by-play", "box score") if k in ok]
    if all(ok[k] for k in core) and len(core) == 4:
        print("VERDICT: the live feeds the hub depends on all work from here." + ("" if ok["roster"] else
              "\n         The roster feed (stats.nba.com) is blocked. The hub still runs, because rosters are also learned from box scores,"
              "\n         but the Grid index and logos/avatars should be built on a home connection."))
        return 0
    print("VERDICT: blocked here. These feeds failed:", ", ".join(k for k in core if not ok[k]) or "(could not reach the schedule, so box scores were not tested)")
    print("         A machine on a home internet connection will work; many cloud hosts do not.")
    return 1

if __name__ == "__main__":
    sys.exit(main())
