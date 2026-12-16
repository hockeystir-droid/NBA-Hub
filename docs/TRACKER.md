# Celtics Hub: status tracker (refreshed)

| Phase / step | Status | Notes |
|---|---|---|
| Phase 1: stability and bug fixes | **Complete** | The old tracker marked this done, but bugs 1-5 were still in the file and 6 was partial. All six are fixed now, each with a test that fails on the old code (`tests/frontend/smoke_cleanup.js`). |
| Phase 2: backend API, contracts, schema validation | Complete | `app/schemas.py`; `/home`, `/shots`, `/roster`, `/lineups`, `/stats`, `/league`, `/onoff`, SSE events validated |
| Phase 2B: per-75/100, presets, percentile bars, scatter | Complete | backend `/stats` + `/league` + `/onoff`; Stats tab modes, presets, bars, scatter |
| Phase 3: league-wide | Backend half done | `?team=`, `season`, `TRACKED_TEAMS`. Front end not started: team selector (`S.team`), IndexedDB cache, standings, team radar |
| Build step 1: split screen, Game-Flow worm, scouting blurbs | **Complete** | was already in the file; now verified: layout CSS, worm ends at the real final margin and shows OT, run pills are real runs, blurbs present |
| Build step 2: MVP banner, logos, avatars | Complete | mascot art and first real-data runs of the asset scripts still to do |
| Build step 3: Shot Diet, Delta Court, chart style, PNG export, deep links | Complete | plus numbers in every key, export dialog, personal palettes |
| Build step 4: league homepage + Immaculate Grid | Built, awaiting real-data checks | scoreboard ingestion for all teams, `/league/home`, r/nba feed, Away/Home/Both game view, Grid + `scripts/build_grid_index.py`. Needs at home: run the index script, confirm award names with `--debug-awards`, confirm r/nba and feed fields live |
| Build step 5: tactical deep dives, contracts, live alerts, PWA, lineup sandbox, Cmd+K | Not started | |

## Not in any build step (would be missed)
Phase 4 milestone 3 (Pass-to-Zone Flow, Clutch and Rest small multiples, League Archetype scatter, Lineup Stint Barcode; stint data exists), What-If shot simulator, Season Pace and Milestone tracker,
Phase 3 front end (above), Phase 7 extras (Crunch Time card, On This Date, TV/ambient mode, sound and haptics).

## Known limits
- Hex dots on the heat map are not interactive; radial wedges are tappable but can be under 44px on a small phone (buttons and controls now meet 44px on touch screens).
- Opponent shots are not tracked (shot data is Celtics-only), so shot diet and delta court are Celtics-only.
- Saved palettes and export choices are per browser; there are no accounts.

## Still needs real-world confirmation
1. First live game night: feed field names (`reboundsOffensive`, `foulsPersonal`, `scoreHome/Away`, `plusMinusPoints`); watch the console for "stints ... differ from final".
2. On a home connection: `python -m scripts.fetch_logos`, `python -m scripts.build_avatars`, `python -m scripts.verify_subreddits`.
3. One PNG export in Chrome and one in Safari (canvas step cannot run in the test environment).
4. Mascot art (`static/mascots/{ABBR}.png`).

## Tests
Backend: `python -m tests.test_stats | test_stints | test_contracts | test_assets | test_serve`.
Browser (needs `npm install jsdom` in tests/frontend, `python seed.py`, server running): `smoke.js` 17, `smoke_assets.js` 26, `smoke_viz.js` 88, `smoke_cleanup.js` 25.
