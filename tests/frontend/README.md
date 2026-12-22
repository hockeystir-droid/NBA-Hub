Browser tests (load the real page in jsdom against the real backend):

    cd tests/frontend && npm install jsdom
    python seed.py                       # writes /tmp/fe.db (12 games, ~1000 shots) and /tmp/fe_static
    (cd ../.. && DB_PATH=/tmp/fe.db STATIC_DIR=/tmp/fe_static TRACKED_TEAMS=BOS,MIA,NYK,CHI python -m uvicorn app.main:app --port 8765 &)
    node smoke.js           # Stats tab: modes, presets, bars, scatter, on/off vs /stats     (17 checks)
    node smoke_assets.js    # logos, avatars, MVP banner, fallbacks, demo mode               (26 checks)
    node smoke_viz.js       # chart style, shot diet, delta court, PNG export, deep links    (88 checks)

jsdom has no canvas, so smoke_viz.js mocks Image / canvas / download for the export tests; the exported SVG itself is checked as real XML.
    node smoke_cleanup.js   # Phase 1 bug fixes, deployment (served / ?api=), reduced motion, Step 1 checks   (25 checks)

    # Step 4 uses its own seeded database and server (the league slate and an invented grid index)
    SEED_LEAGUE=1 python seed.py
    (cd ../.. && DB_PATH=/tmp/fe_league.db STATIC_DIR=/tmp/fe_league_static TRACKED_TEAMS=BOS,MIA,NYK,CHI python -m uvicorn app.main:app --port 8767 &)
    node smoke_league.js    # league tab, Away|Home|Both, Immaculate Grid (11 guesses, bonus penalty), leaderboard   (65 checks)
Backend: `python -m tests.test_league`, `python -m tests.test_grid` and `python -m tests.test_gridboard`.

Layout (Stats tabs, inline options, filter chips, grouped chart types, left rail): `node smoke_layout.js` (24 checks, same server as smoke.js).
Replay narrowing, best-fit line, table sorting/highlight/links: `node smoke_tables.js` (41 checks, same server as smoke.js).
Replay player figure, Watch speed, step buttons, keyboard, click-a-shot detail card, Follow a player: `node smoke_replay.js` (34 checks, same server as smoke.js).
Box-score "Shots" button (opens one player's shots from that game): `node smoke_boxshots.js` (10 checks, same server as smoke.js).
Game-view replay (Watch this game, running scoreboard, Game Flow playhead and click-to-jump, five-player strip, jersey numbers from box scores): `node smoke_gamereplay.js` (24 checks, same server as smoke.js).

- `smoke_wowy.js` (13 checks): the On/off combinations card in the Lineups tab (face tray, OFF badges, deltas, NET pills, 4-player cap, Games filter sent to `/wowy`). Server on :8765. Backend: `python -m tests.test_wowy`.
- `smoke_withalone.js` (17 checks): the With / alone card on player pages (teammate tray, OUT badge, tabs, Per game / 36 / 100 / Totals, hand-checked PTS). Server on :8765.
- `smoke_passes.js` (20 checks): the Passes view modes Web / Matrix / Where / Zones, Created / Received for a player, focus chips, totals checked against the shot data. Server on :8765.
- `smoke_review.js` (review-list fixes: home link redirect, two-way assist lines, legend scale, selected-player panel, empty Reddit box, caption and legends, passing tiles, Recent games arrows, hero card, four leaders) and `smoke_phone.js` (360 and 390 px wide: no sideways page scroll on every page, 40 px tap targets, copy link). Server on :8765.
- `smoke_court.js` (14 checks): Clean vs Classic court lines, Court Navy and Single accent, zone shading under the heat map, Merge zones (10 to 5), assisted share per zone, the Minimal look preset, deep links and Reset. Server on :8765.
- `smoke_radar.js` (11 checks): player profile radar + percentile bars (8 axes, 11 bars, Per game / 36 / 100, compare with a teammate, reversed turnovers, fallback to the Celtics rotation, phone width). Server on :8765.
- `smoke_theme.js` (port 8765): Auto/Light/Dark button cycle, saved choice, contrast scan of every page in both themes.
- `smoke_sizes.js` (port 8765): shot chart S/M/L/XL size control, bigger default, saved choice, link key, phone layout.
- `smoke_nav.js` (port 8765): top banner (Home / League / Stats / Grid / Teams menu), Stats sub tabs (Stats, Shot charts, Lineups, Compare), keyboard and phone.
- `smoke_teamtabs.js` (port 8765): team pages: team colors (light and dark), Overview / Schedule / History tabs, schedule filters, Finals timeline, phone width.
- `smoke_teamseasons.js` (port 8765, NBA endpoints mocked): season picker on team pages, past-season view, season-by-season history.
- `smoke_stars.js` (port 8765): starred players (stats filter, Compare picker, player and team pages, storage safety).
- `smoke_standings.js` (port 8765): League Standings and NBA Cup tabs (endpoints mocked).
- `smoke_foreign.js` (port 8765): full player page for players outside the tracked teams (game log and shots endpoint mocked).
- `smoke_starred.js` (port 8765): the Starred tab and cross-device sync (server mocked).
- `smoke_leaderlink.js` (port 8765): team-page leaders and rosters open the player page.
- `smoke_profile.js` (port 8765): player profile tabs, bio, honors, career chart/table, college (profile endpoint mocked).
- `smoke_statsviz.js` (port 8765): the ten extra Stats views (Compare, Roster, Trends, Impact tabs): picks, filters, deep links, phone width.
- `smoke_stgraph.js` (port 8765): Stats graph beside the table: follows sort/filters/mode, checkboxes, league average line, pin, links.
- Backend: `PYTHONPATH=. python -m tests.test_leagueavg` (league-wide averages source).
- `smoke_pctl.js` (port 8765): percentile shading, radar and compare rank against all NBA players when /league/nba has data; clean fallback when empty.
- `smoke_news.js` (port 8765): News box on Home (team left, NBA right) and League page; escaping, safe links, hidden when empty. Backend: `PYTHONPATH=. python -m tests.test_news`.
- `smoke_team.js` (port 8765): team landing pages (#team-XXX), logo links from Home/League/team pages, standings, history, back button. Backend: `PYTHONPATH=. python -m tests.test_teams`.
- `smoke_picker.js` (port 8765): Compare picker lists the other player's roster first, then all NBA players A to Z, with search.
- `smoke_pseason.js` — season picker on player pages (past-season render, isolation, retry).
- `smoke_teamrun.js` — playoff run card on team History tab.
- `smoke_live.js` — Game night page: scoreboard, play feed, nav dot, big screen (endpoints mocked).
- `smoke_winprob.js` — Margin / Win probability toggle on the game flow card.
- `smoke_clutch.js` — Clutch tab on team pages (endpoint mocked).
- `smoke_runreplay.js` — click a run in the game flow to replay only that run's shots.
- `smoke_teamstats.js` — Stats tab on the team page (endpoint mocked).
- `smoke_almanac.js` — NBA Almanac links on team and player pages (endpoint mocked).
- `smoke_preview.js` — Preview tab on the team page (roster, ranks, shot map; endpoints mocked).
- `smoke_gamepreview.js` — matchup page for an unplayed game (real /preview endpoint, mocked team stats).
- `smoke_statz.js` - statistical profile (z-scores, Wilson ranges, consistency, similar players) and the Z-scores switch on the team Stats tab.
- `smoke_xseason.js` - Compare page "Across seasons" card (player A in one season vs player B in another; profile endpoint mocked).
- `smoke_draft.js` - League > Draft tab (draft endpoint mocked, league stats injected).
- `smoke_cmpviz.js` - Compare page chart picker: radar, dot plot, shooting columns, box plots, game dots, rolling line; layout, per-panel settings, memory.
- `smoke_tsviz.js` - team Stats tab chart picker: ranked bars, distribution + bell, scatter, strengths dot plot, box plots.
- `smoke_stcharts.js` - Stats page Charts tab: leaders dot plot, distribution + bell, team box plots, bubble scatter.
- `smoke_txn.js` - League > Transactions tab (endpoint mocked).
- `smoke_notes.js` - player notes: card, sync between two devices, Starred list (uses the real /notes endpoints).
- `smoke_funfacts.js` - Fun facts card on the Compare page (bios mocked).
node smoke_pcharts.js / smoke_tgcharts.js : player-page and team-schedule chart pickers. Server on :8765.
- `smoke_pcharts.js` - chart picker on player pages (Compare with chooser).
- `smoke_tgcharts.js` - game charts on the team Schedule tab (schedules mocked).
- `smoke_gcharts.js` - chart picker on the game page (box scores mocked for both teams).
- `smoke_gxviews.js` - shot charts page Graphs group (7 views).
- `smoke_games.js` - Games hub and five games (Cryptoquip, trivia, Who am I, Higher or lower, Stat guess).
- `smoke_games2.js` - Career path, Word search, Crossword, Team Pairs grid and streak sync (needs a fresh empty DB: it uses the real /gamesync endpoints).
- `smoke_passcode.js` - the passcode bar (start the server WITH `SYNC_PASSCODE=test-pass` on a fresh DB first).
- `smoke_pwa.js` - install as an app: manifest, service worker, offline shell (server must serve the real page).
- smoke_digest.js: Starred > Daily digest (D1–D9).
- smoke_pool.js: Games > Prediction pool and On this day (P1–P11, O1–O3).
- smoke_admin.js: Server admin page (A1–A15); tests/test_admin.py: admin endpoints.
- smoke_contracts.js: team Contracts tab (C1–C10); tests/test_contracts.py: parser and cache.
- smoke_homelayout.js: customizable Home, team Overview and game page (L1–L30).
- smoke_courtviews.js: Lasso, Clutch, Quality vs making (W1–W16); tests/test_clutch_shots.py: /shots?with_clutch=1.
