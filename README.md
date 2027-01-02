# Celtics Hub backend

FastAPI service: polls live NBA feeds, stores plays/shots/box scores in SQLite,
streams live events (SSE), and serves Reddit posts.

## Run
    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    export REDDIT_UA="celtics-hub/0.1 (by u/yourname)"
    uvicorn app.main:app --host 0.0.0.0 --port 8000

## Endpoints
- GET /home                     leaders, recent 5, next 5, Reddit posts
- GET /games/{id}               game row + box score
- GET /games/{id}/plays?after=N play-by-play catch-up
- GET /games/{id}/stream        SSE: {"type":"play"|"score", ...}
- GET /shots?player_id=&lineup=&game_id=&team=&period=   shot-chart data

## Notes
- All NBA calls are in app/nba_client.py (swap providers there).
- Run from a home/residential connection; cloud IPs are often blocked.
- Lineup keys are person_ids sorted and joined with "-".
- Unverified against live feeds: field names in nba_client.season_schedule()
  and some pbp fields (xLegacy/yLegacy, isFieldGoal). Test on a game night.
- Check Reddit's API terms before going public; consider OAuth.

- Shots now store assist_id (assistPersonId from play-by-play) for the assist-network view. Existing DBs get the column automatically on startup; shots saved before this change will have no assist data, so delete celtics.db to re-collect.

## Roster endpoints
- GET /roster            Celtics players + season averages (roster refreshed daily; also learned from box scores)
- GET /players/{id}      one player: info, averages, shooting totals
- GET /lineups           most-used lineups for the shot chart picker
(The roster call uses stats.nba.com; check CommonTeamRoster column names on first run.)

## Homepage feed
GET /home returns: latest (live game if one is on, else the most recent final, with quarter scores),
leaders (top 3 each for PTS/REB/AST), recent 5, upcoming 5, and Reddit posts.
A backfill job processes completed games in the background (3 per 2 minutes) so leaders and shot charts
fill in without waiting for live games. Delete celtics.db if you ran an earlier version.

## Box score
GET /games/{id}/boxscore returns quarters, team comparison bars, and Celtics player lines (min, pts, reb, ast,
stl, blk, FG, 3PT, +/-). "available": false means the game has not been processed yet (backfill picks it up).
/roster now also returns `number` and `pos` (aliases of jersey/position). DNPs are no longer stored, so season
averages only count games a player played in. Delete celtics.db to re-collect box scores with the new columns.

## Game selection + stats endpoints
- GET /games         completed games: opponent, coach, result, margin, days of rest
- GET /opponents     opposing players (opponent-player filter)
- GET /stats/games   per-player per-game lines (Stats tab aggregates these over the selected games)
- /shots now includes opp_lineup (the five defenders on each shot). Head coaches are looked up in the
  background (coach_loop). Delete celtics.db to re-collect with the new columns.


## Team & season parameters
Every data endpoint accepts these (all optional, so older clients keep working):
- `?team=BOS`  three-letter code, case-insensitive, default BOS. Unknown codes return 400. `ALL` is accepted only by
  `/shots` and `/stats/games`.
- `?season=2026-27`  default is the current season (rolls over in October); `all` spans every stored season.
- `?season_type=regular|playoffs|playin|all`  default `regular`, so playoff games never leak into regular-season averages.

Endpoints: `/home`, `/roster`, `/lineups`, `/games`, `/opponents`, `/stats/games`, `/shots`, `/players/{id}` (season only).
- `/shots`: team defaults to BOS unless `player_id` or `game_id` is given (then all teams, as before). A `game_id` ignores
  season/season_type. `lineup` accepts the ids returned by `/lineups` (non-numeric ids no longer crash).
- `/games/{id}/boxscore?team=XXX` picks which side is "us" (default BOS if it played, else the home team), so the Away/Home toggle
  works and non-Boston games render. A team that did not play returns 400.
- `GET /seasons` lists stored seasons and which types each has, plus the current season and tracked teams.
- Season and type are read from the NBA game id (`002` regular, `004` playoffs, `005` play-in; digits 4-5 = season start year),
  so there are no new columns and no need to delete celtics.db.
- Past-season rosters list only players who played for that team that season; the current season also includes the current roster.

## Tracking more teams
Ingestion is controlled by `TRACKED_TEAMS` (comma-separated tricodes, default `BOS`):
    TRACKED_TEAMS=BOS,MIA uvicorn app.main:app
Schedule, live polling, backfill, rosters, coaches and Reddit all follow it. Queries for a team that is not tracked return
`[]` (except that opponents of tracked teams already have box-score data). Team subreddits live in `config.TEAM_SUBREDDITS`
(unverified for most teams). Playoffs (004) and play-in (005) are now ingested; preseason, all-star and the Cup final are not.

## Stats endpoint (Phase 2B)
`GET /stats?team=BOS&season=2026-27` (also `/league/stats` = `team=ALL`) returns one object per player, matching the spec:
`per_game`, `per_75`, `per_100` (pts/reb/ast/stl/blk/tov), `shooting` (fg/3p/ft/efg/ts %, rim and mid frequency + FG%, three_rate, ftr),
`impact` (usg/ast/reb/tov %, net_rtg, on_off) and `pct` (percentile ranks), plus `team`, `qualified` and `rate_gp`.
Extra query params: `min_gp` (default 5), `min_mpg` (default 10), `pool=tracked|all`. Percentages and rates are fractions (0.472).
- **Possessions are derived, not stored separately.** Each box score now stores offensive/defensive rebounds and seconds played;
  team possessions per game use the Basketball-Reference formula on both teams' totals. A player's on-court possessions are
  estimated as `team possessions x (his seconds / (team seconds / 5))`, so per-75/100 are `stat / on-court possessions x 75|100`.
  Exact on-court possessions would need stint tracking from play-by-play.
- `net_rtg` = his plus/minus per 100 estimated on-court possessions; `on_off` = that minus the team's net rating while he sits
  (including games he missed). `on_off` is null with fewer than 100 off-court possessions.
- Shot zones: `rim` = within 4 ft of the rim center, `mid` = every other 2-pointer. `rim_freq`/`mid_freq` are shares of the player's shots.
- **Percentiles** rank a player against *qualified* players (`min_gp`, `min_mpg`) in the pool, higher = better (turnover stats are inverted).
  `pool=tracked` (default) = players on `TRACKED_TEAMS`, so with only BOS tracked these are Celtics-only percentiles; they become league
  percentiles once all 30 teams are tracked. `pool=all` includes opponents, but they only have games against tracked teams.
  Pool size is in the `X-Percentile-Pool` header. Under 5 qualified players: no percentiles. Shooting percentiles also need volume
  (>=1 3PA or FTA per game, >=25 rim/mid attempts).
- Games whose box score lacks offensive/defensive rebounds or minutes are left out of rate stats only (see `rate_gp` vs `gp`).
  Boxes saved before this change are re-fetched automatically in the background (3 per 2 minutes), no need to delete celtics.db.
- Team totals are sums of player lines, so team rebounds and team turnovers are not counted (a small possession undercount).
- Tests: `python -m tests.test_stats`

## Phase 2 contracts, on/off and league data
- **Response schemas** (`app/schemas.py`): `/home`, `/shots`, `/roster`, `/lineups`, `/stats`, `/league`, `/onoff` are validated against
  Pydantic models on every response, and the SSE events (`score`, `play`) are built from models too. Extra columns are allowed, so adding
  database fields never breaks a client. `periods` in `/home` stays JSON *text* (the front end calls JSON.parse on it).
- `GET /league?season=&season_type=&min_gp=&pool=` per-game averages for every player in the pool (feeds the Stats tab's league percentiles).
  Includes `net` and `poss` (estimated on-court possessions per game) so the front end can do Per 75 / Per 100.
- `GET /onoff?team=&season=&season_type=[&game_id=][&stints=true]` per-game on-court rows: `players` {pid,game,secs,pf,pa,qf,qa}, `pairs`
  {a,b,...}, `lineups` {lineup,...}, `teams`, plus `stints` (segments for the lineup barcode) when `game_id` or `stints=true` is given.
  Points for/against are exact (from play-by-play running score); possessions are estimated from box-score totals x (seconds / game seconds).
  Games without a complete box score (e.g. still in progress) are left out of the rows.
- **Stints** are built when a game finalizes (`app/stints.py`: replays substitutions, splits at every substitution and period change) and stored
  in the `stints` table. Older finalized games are filled in by a background job (3 per 2 minutes), no need to delete celtics.db.
  If the points from stints differ from the final score, a warning is printed (a sign of missing play-by-play rows).
- Reddit uses `hot.json` like the spec; set `REDDIT_LISTING=top` for the day's top posts.
- Coaches are stamped on each game when it finalizes, so a mid-season firing no longer rewrites earlier games.
- Backfill no longer stops at the newest 30 games, and a game that fails is retried after an hour instead of being skipped until restart.
- Plays and shots are inserted by column name.
- Tests: `python -m tests.test_stats`, `python -m tests.test_stints`, `python -m tests.test_contracts`, browser test in `tests/frontend/`.

## Front end (Celtics_Hub.html)
Set `const API="http://<your-backend>:8000"` near the top of the script. The Stats tab now has Per game / Per 36 / Per 75 / Per 100 / Totals,
column presets (Scoring, Playmaking, Defense & boards, Impact), percentile bars (Cells show: Bars), and an X-vs-Y scatter with an NBA-players overlay.
Per 75 / Per 100 use estimated on-court possessions: `/onoff` for Celtics players, `/league` for everyone else.

## Team logos, mascots, avatars and the Last Game MVP banner
- **Static hosting:** `static/` is mounted at `/static` (set `STATIC_DIR` to move it). Logos `/static/logos/BOS.svg`, mascots `/static/mascots/BOS.png`,
  avatars `/static/avatars/{person_id}.png`. Missing files 404 cleanly and the front end falls back (initials, abbreviation, logo).
- `python -m scripts.fetch_logos [--teams BOS,MIA] [--force]` downloads the official SVG logos (only real SVG responses are saved).
- `python -m scripts.build_avatars [--team BOS] [--all] [--ids ...] [--skip-filter] [--force]` downloads the transparent NBA headshots (kept in
  `static/avatars/raw/`) and writes 256x256 cel-shaded, ink-outlined portraits. `--skip-filter` only crops and resizes (for portraits you illustrated
  yourself). Existing avatars are never overwritten without `--force`. The look is controlled by the constants at the top of the script
  (`SMOOTH`, `PALETTE`, `EDGE_T`, `DETAIL_T`, `SHADOW_T`); see `docs/avatar-style-sample.png`. Both scripts need a normal home connection.
- **Mascots** (`static/mascots/{ABBR}.png`) are art you supply; until then the banner shows the team logo in the medallion.
- `GET /home` now includes `mvp`: the team's highest Hollinger Game Score in its latest completed box score (even in a loss), or `null`:
  `{person_id, name, team, pts, reb, ast, stl, blk, pm, game_score, game_id, opp}`. Game Score needs personal fouls, so `player_games` gained a `pf`
  column; boxes saved earlier are re-fetched automatically (3 per 2 minutes). Until a game has been re-fetched, missing OREB/DREB fall back to 0.4 x REB and missing PF to 0.
- **Front end:** `teamLogoHtml(abbr,size=24)`, `teamMascotHtml(abbr,size=54)`, `avatarHtml(id,name,size)` are used in the top bar, Home (hero, leaders, recent, upcoming),
  the MVP banner under the recap, the game scoreboard, opponent filter pills, Player and Compare headers, and (desktop width) 24px thumbnails in the Stats table.
  The reigning MVP gets a "★ MVP" badge in the Stats table, Player and Compare views. Without a backend (demo mode) the banner is computed from the sample rows.
- Tests: `python -m tests.test_assets`; browser: `node tests/frontend/smoke_assets.js` (see tests/frontend/README.md).

## Chart style, Shot Diet, Delta Court, PNG export, deep links (front end)
- **Chart style drawer** (🎨 Style next to the chart title on Shot Chart, Compare and Player): palette presets (Potency = the original look, Celtics Classic, City Edition,
  Broadcast Colorblind-Safe, Viridis Heat, Monochrome OLED, or Custom primary/secondary pickers), court surface (Dark Slate, Hardwood Parquet, Pure Black), legend / data
  labels / league-average line toggles, court-line opacity, line-and-ribbon width (0.5-2x), marker size (0.6-1.6x), bin size for the heat map and terrain (Fine / Standard / Coarse),
  color scale (By metric, Relative, vs League, Fixed 30-65% eFG), chart axes (Auto-fit / Zero baseline) and a minimum-shots slider (1-25) that greys out thin areas. Settings are saved in
  localStorage and travel in the URL. The Stats table keeps its own fixed palette.
- **Shot Diet** (Player page, and for both players on Compare): Marimekko of the five core zones; bar width = share of shots, height = eFG%, dashed league-average line (54.5%).
- **Delta Court** (Compare): Side-by-side, Frequency Δ (A−B, percentage points of shot share) or Efficiency Δ (A−B, eFG% points). Green = A leads, gold = B leads, dark = even.
- **PNG export** (⤓ PNG): renders the chart with a title, filter summary subtitle, its legend and a Celtics Hub watermark to a 2-4x canvas and downloads it.
- **Deep links**: every filter, table, chart and style setting is written to the hash, e.g. `#shots?view=topo&last=10&margin=close&venue=home&smode=Per+75&vp=Viridis+Heat`.
  Only non-default values are written; unknown keys and invalid values are ignored; older links like `#shots-view-passes` still work. Keys: see `DL` in `Celtics_Hub.html`.
- Browser tests: `node tests/frontend/smoke_viz.js` (54 checks). Run the three suites in tests/frontend/README.md after `python seed.py` and starting the server.

### Reference keys, export dialog and personal palettes (follow-up)
- **Every chart's key now prints numbers.** Heat map: each dot size shows its share of all shots and shot count (e.g. 5.7% (56)). Potency bars show their range and midpoint and name the unit
  (heat map / radial / terrain: -0.60..+0.60 pts/shot vs avg; zones / distance / side-by-side maps: -0.30..+0.30; FG% 20-70; pts/shot 0-1.6; or 30-65% eFG, -15..+15 vs league,
  0th-100th rank when a color scale is chosen). Assist web: ribbon range (1 to N baskets), dot color range (40-70% eFG) and largest dot. Replay: live made / missed counts. Quarters: overall FG% and
  eFG% plus a value on every point. Shot diet: the eFG% span of its colors. Delta court: the gap that gives full color. The legend toggle hides them with the rest of the key.
- **The default court stays black.** Dark Slate (near-black) is the default surface; Pure Black and Hardwood Parquet are one tap away, and Reset defaults returns to black.
- **Export dialog** (the PNG buttons open it): preview of the exact image, plus palette (Match screen, any preset, your saved palettes, or Custom colors), background (Match chart, Black, White for print),
  and whether to include the legend and data labels. These choices only change the image, never the screen, and are remembered on this device.
- **Personal palettes:** in Chart style, pick Primary/Secondary colors, name them and Save. They live on this device (up to 12), appear in the export dialog, and survive Reset defaults.
  A saved palette is the Custom colors pair, so a shared link recreates it for anyone, even without the saved copy.

## League homepage and Daily Immaculate Grid (Step 4)

**League tab (`#league`)**: every NBA game for the last week, grouped Today / Yesterday / recent, with logos, scores, quarter pills and live badges (one SSE stream per live game). Tap a game to open `#game-<id>` with an **Away | Home | Both** toggle. Also league stat leaders (PTS, REB, AST, 3PM, STOCKS), a daily "Did you know?" card and the r/nba hot feed.

- `GET /league/home?season=&season_type=` returns `{today, days[{date,label,games[]}], leaders, trivia, reddit, tracked_teams}`.
- **Ingestion**: by default (`LEAGUE_SCOREBOARD=1`) the poller stores scores, status and quarters for every game, but play-by-play and box scores only for `TRACKED_TEAMS`. A finished game of another team has its box score fetched once, the first time someone opens it (failures retry at most once a minute). `LEAGUE_SCOREBOARD=0` restores tracked-only. Leaders and the Surprise Stat use the box scores stored so far, so they are league-wide only once every team is tracked or its games have been opened.
- **r/nba**: cached every 10 minutes (`LEAGUE_SUBREDDIT`, default `nba`); stickied threads, NSFW and meme flairs are dropped.
- **Surprise Stat**: from the latest completed game day, the rarest of: triple-double, 40-point game, 75%+ shooting on 10+ shots, or best Hollinger Game Score.

**Immaculate Grid (`#grid`)**: 3x3 board of team, season milestone, career milestone and award labels, 9 guesses, no repeats, rarity score, emoji share text. The board is seeded by the ET date and turns over at 6:00 AM ET; "New random grid" gives unlimited practice boards. Daily progress is saved in the browser. Guesses are checked offline against `static/data/grid_index.json`, built once at home:

    python -m scripts.build_grid_index --since 2000     # players active since 2000 (faster)
    python -m scripts.build_grid_index                  # everyone nba_api knows (1-2 hours, resumable)
    python -m scripts.build_grid_index --debug-awards   # prints each award name it saw, to check the mapping

Rarity: each player has `rarity_weight` (0 famous to 1 obscure, from career points and awards). A square's rarity is the share of fitting players who are more famous than your pick (0-100); the score is the sum. Rebuilding the index changes the board for that day.

## Reddit sign-in (fixes 403 Blocked)
Reddit blocks anonymous scripts for many people. Make a free app at reddit.com/prefs/apps ("create another app", type **script**, redirect URI `http://localhost:8080`), then start the server with its ID (the short code under the app name) and secret:

    export REDDIT_CLIENT_ID="..." REDDIT_CLIENT_SECRET="..."
    export REDDIT_UA="celtics-hub/0.1 (by u/yourname)"

The startup log then says `reddit: using the official API`. It is app-only and read-only. Without the two variables it uses the anonymous feed as before.

## Running the hub (deployment)
- **From the backend (simplest):** `uvicorn app.main:app --host 0.0.0.0 --port 8000`, then open `http://<server>:8000/`. The page is served with the server's own address filled in, so it is live with no setup.
  The older small page is at `/lite`.
- **From a plain file or another web host:** open `Celtics_Hub.html?api=http://<server>:8000` once. The address is remembered on that device; `?api=` with nothing after it clears it and returns to sample data.
- Phase 1 fixes in this release: assist web no longer shadows `base()`, startup lets the router (not a second `ui()`) draw, court lines take their projection as a parameter, `/home` parsing accepts
  object-or-array / string-or-object, replay waits for Play and keeps its place across restyling, and wedge/node/zone selections reset when scope, player, quarter or games change.
- Accessibility: `prefers-reduced-motion` turns off transitions and animations (and smooth scrolling); on touch screens buttons and controls are at least 44px tall.
- Tests: `node tests/frontend/smoke_cleanup.js` (25 checks) and `python -m tests.test_serve`.

### Team stats tab and the NBA Almanac
- Team pages have a **Stats** tab: every team's Base, Advanced, Four Factors or Opponent numbers, per game, totals or per 100, regular season or playoffs. Click a heading to sort, compare with another team, and choose which columns show (remembered per device). The season picker on the team page applies.
- **NBA Almanac** (free, by Niku Mistry, https://nbaalmanac.gumroad.com/l/NBAAlmanac2026): download the PDF yourself into `almanac/`, run `pip install pypdf` once, and restart. Team and player pages then open your copy at the team's preview. Details are in `almanac/README.txt`. The PDF is not part of this project and is git-ignored.


## Sync passcode

`/stars`, `/notes` and `/gamesync` (your starred players, notes and game streaks) can be locked behind one passcode. Add a line to `.env`:

    SYNC_PASSCODE=pick-something-long

The server reads that line from `.env` itself (it re-reads the file when it changes). The first time a device syncs, the page shows a small bar asking for the passcode; it remembers it after that. Too many wrong tries (8 in 10 minutes) lock that address out for a while. With `SYNC_PASSCODE` unset the endpoints stay open, as before. `/auth/status` tells the page whether a passcode is needed; it never reveals it.

## Install as an app

The page can be added to a phone's home screen (full screen, own icon) and opens instantly, even with no connection (the app page and the small images are kept on the device; scores and stats always come live from the server).

- **iPhone / iPad:** open the https address in Safari, tap Share, then Add to Home Screen.
- **Android:** open it in Chrome and choose Install app (the Games page also has an Install button).
- **Mac or PC (Chrome / Edge):** the install icon in the address bar, or menu, Install app. Safari on a Mac: File, Add to Dock.

Offline mode needs https (your ngrok address) or localhost; over plain `http://192.168...` the app still installs but opens only with the server reachable. The pieces are `static/pwa/` (icons and `sw.js`) and the `/manifest.webmanifest` and `/sw.js` routes in `app/main.py`. Game and score alerts are not part of this yet.

## Prediction pool and On this day
Both live in the Games tab. `/pool/slate?dates=` returns each ET date's games; `/onthisday?md=MM-DD` returns earlier finished games for that date from your own database. Picks are saved with the Games progress and sync through `/gamesync`.

## Server admin
Open `#admin` (also linked at the bottom of the Games tab). It shows uptime, database size and row counts, backup age, cache size, passcode status and feed status, with confirm-twice buttons for: integrity check, back up now (runs `scripts.backup_db`), and clear caches. With `SYNC_PASSCODE` set it needs the passcode; with none set it only works on the server machine itself, never through the tunnel. It never shows secret values.

### Reddit sign-in from the admin page
The admin page has a Reddit block: paste the client id and secret of a Reddit "script" app (reddit.com/prefs/apps). They are written to the git-ignored `.env`, switched on without a restart, and tested with a real sign-in. The server now reads those two lines from `.env` itself at start. Only the id and secret are used; a Reddit username and password are not needed for reading posts and are not stored.

## Contracts tab
Team pages have a Contracts tab (salary by season, options, guaranteed money, commitments chart) read from Basketball-Reference's team contracts page. The server fetches one page only when the tab is opened, no faster than one request every 4 seconds, keeps it 24 hours (memory and `contracts_XXX.json`), and pauses for hours after any 403 or 429. To confirm it can read the site from your computer: `python -m scripts.check_contracts BOS`. Clear caches on the admin page removes the saved copies.

## Customizing pages
Home, the team page Overview tab and the game page each have a Customize button (each page keeps its own layout on the device). Tap it: drag the handle (or use the up/down arrows) to reorder sections, pick each one's width (full, two-thirds, half, third) and height (auto, S, M, L), hide sections and bring them back from the tray, choose the page width (Standard, Wide, Full), and (on Home) add season chart sections (margin, points, win %, trend) from the Celtics schedule. The layout is saved on the device; Reset layout restores the default.

## New court views
Shot charts now has **Lasso** (draw a region on the court, or use a preset, for FGA, FG%, eFG%, points per shot vs league average and top shooters; two regions can be compared), **Clutch** (clutch shots vs the rest on two courts plus a zone-by-zone table; clutch = last 5:00 of the 4th or overtime with the score within 5) and, under Graphs, **Quality vs making** (each shooter placed by shot quality and shot making; tap a dot for the numbers). Clutch needs the server: `/shots?with_clutch=1` marks each shot.

## Pair synergy and Game flow
- **Pair synergy** (Lineups page): a grid of every two-player combination's net rating while both are on the floor. Modes: Net together, Synergy (together minus each player's own on-floor net), Minutes. Pairs under the minimum minutes stay gray. Tap a square for the numbers and a Compare link. Follows the games filter.
- **Game flow** (team page, Schedule tab): every finished game's lead line on one chart (`GET /team/{abbr}/flows`, 60 points per game). Filter wins/losses/home/away, hover or tap a line to highlight it, with chips for the biggest comebacks and blown leads. Tests: `python -m tests.test_flows`, `tests/frontend/smoke_psyn.js`, `smoke_flows.js`.

## Analytics batch 1
- **Rest and results**, **Quarter fingerprint**, **Run detector** (team page, Schedule tab): average margin by days off; average margin per quarter with a dot per game; the biggest unanswered run for and against in each game (`/team/{abbr}/runs`, `/quarters`).
- **Leverage-weighted scoring** (team page, Clutch tab, `/team/{abbr}/leverage`): each basket weighted by how close and late the game was; index 1.00 is a typical basket.
- **Player map** (League tab): every player with 15+ minutes a game as a dot, colored by role (rules on per-36 stats), with a volume-versus-efficiency view, team and role filters.
- Tests: `python -m tests.test_analytics`, `tests/frontend/smoke_analytics.js`.

## Analytics batch 2A
- **Hot hand** (Shot charts > Graphs): each top shooter's shots in time order as green/red strips, gold outline on runs of 3+ makes, and FG% after a make versus after a miss.
- **Defense** (Shot charts > Court): the opponents' shots against you (`GET /shots?against=BOS`), drawn beside your own, with a zone table showing where opponents shoot better than you.
- **Lineup difference** (Lineups page): pick two lineups and compare shot share and eFG% by zone, with a mini court for each.
- **Linked picks** (team Schedule tab): picking a game in Game flow, the Run detector or the Quarter fingerprint highlights it in all three.
- Tests: `python -m tests.test_against`, `tests/frontend/smoke_zipa.js`.

## Chart options and export fix
- **Chart options** (small gear on each chart): Size (Auto, S, M, L, Full, remembered per chart on this device) and, for scatter plots and line graphs, Zoom. Zoom by Ctrl or Command + scroll, pinch, double-click or the +/- buttons; drag to move when zoomed. Bar charts get Size only. Zoom resets on reload.
- **Export image** now works on every shot-chart view, including the graph views (Curve, Rolling, Clutch, Defense, Hot hand and the rest). Stat tiles and tables are not part of the PNG, only the charts. Tests: `tests/frontend/smoke_chartopts.js`, `smoke_export.js`.

## Shot-chart and Stats layout update
- **Court:** Heat map, Zones and Distance now use a flat top-down court that fills the card, with a one-line key instead of the big legend. The heat map draws hexagon tiles (color = potency, size and opacity = how often shots are taken there) instead of scattered dots. On screens under 1360 px the stat tiles sit above the court so it gets the full width.
- **Views are grouped by question:** Where (Heat map, Zones, Topographic, Radial, Lasso, Distance, Defense), How well (Efficiency, Curve, Quality vs making, Spread, Clutch), When (Quarters, Clock, Rolling, By game, Hot hand, Replay), Who (Shooters, Passes). Old links such as `#shots?view=clutch` still work.
- **Stats tabs are grouped:** Players (Table, Roster), Side by side (Compare, Scatter), Over time (Trends, Charts), Impact. The sub-navigation item formerly called Compare is now Head to head so there is only one Compare.

## Heat map blend, lineup builder, hot hand, dashboard, pies
- Heat map: Blend slider (0 = tiles, up to smooth), Frequency color mode, Zone % labels.
- Topographic court lines have a dark halo and brighter strokes.
- Lineup builder (team, then five players) on Shot charts > Lineup and in Lineup difference.
- Hot hand: S/M/L strips, 5/8/16/All players, scrollable, click a block or a name for details.
- Shot charts: Dashboard and Share (pie) views. Head to head: Shot mix pies. Player page: pies under Shot diet. Stats > Charts: Team share (pie).
- Click a comparison chart to open it large (zoom/pan with the gear).

## More chart types
- Shot charts: Ridgeline, Beeswarm, Assist flow (Sankey), Shot quality heat map metric.
- Stats > Charts: Treemap, Dumbbell, Slope chart, Percentile pizza.
- Lineups page: on/off bars, lineup bubbles, chord diagram of who plays together.
- Team page: Four factors (Stats tab), season calendar (Schedule tab). Game page: margin waterfall.

## Interactive charts and boxes
- Hover or tap any dot, bubble, bar or slice for an info card (player, stat values); click to pin it, with a link to the player page. Esc closes.
- Stats page: the player tick boxes now drive the scatter, graph, charts and views. Each has a "Show all players / Use my selection" button.
- Most boxes have a thin bar to collapse, move (drag or arrows), set width (100/75/50%) and resize height. Layout is remembered per browser (`celticsHub.cardUi`).

## Shared filters, Admin in the header, team-colored avatars
- A Filters bar under the Stats / Shot charts / Lineups / Head to head tabs holds Show as, Position, Show (starred), Min MPG and My selection / Show all. Head to head and player pages show Show as only; Shot charts and Lineups hide it for now.
- Admin is a gear button at the right end of the top bar.
- Player avatars use their own team's colors (looked up from the league, opponent and roster lists).

## About notes and team colors
- The explanation under every chart, table and data set now sits in a collapsible "About" box (closed by default; open one and they all open, remembered in your browser). Most carry "What it measures" and "In basketball terms" text.
- Player pages and the post-game page take the colors of the team involved.

## Game growth video, shared lineup pick, one layout reset
- Game pages have a Game growth card: a bar race of Points, Rebounds, Assists, Steals, Blocks or Turnovers as the game clock moves, with a slider, play and speed. Save video records it as a WebM clip.
- The lineup picked on Shot charts is the same as lineup A on the Lineups page.
- Home, Team Overview and Game layouts can collapse sections in Customize; the Admin page has Reset buttons for every layout in this browser.

## Team colors on Scores and Stats charts
- Scoreboard cards (League > Scores) put each team's color on its row.
- Stats charts show other teams' players in their own team colors (scatter dots, leaders chart); Celtics stay green.

## Game charts in Stats, stat charts on the game page, player names everywhere
- Stats has a Game log tab (Game flow, Quarters, Game growth, Game stat charts) with a game picker.
- Every game page has a Stat charts for this game card (leaders, pie, treemap, dumbbell, slope, bubble, pizza).
- Replays and charts look player names up from every source we have (rosters, opponents, league lists, box scores, play-by-play) so a bare id number no longer shows.

## Box score in Game log; non-Celtics games
- Stats > Game log now starts with the full box score (both teams).
- Stat charts on a game page name the real team (no more "Celtics" on a Heat vs Knicks game).

## Cleaner side-by-side team comparison
Game previews show a tale of the tape: each line has both teams' values and league ranks with mirrored bars in team colors; the better side is bold.

## Courtside (Shot charts > Where > Courtside)
Pick a game, press play (real time or faster) and watch every shot fly from where it was taken to the rim. Zoom with the buttons or scroll wheel, drag to move around, turn flight paths on or off, or let it follow the ball. Tap a dot for details. Ball paths are drawn between the shot spot and the hoop; there is no tracked flight data.

## Chart videos (Videos page)
Four animated charts drawn as MP4 files on the server: Comet trail (usage vs. efficiency by career year), Breathing shot chart (month by month), Age race (career lines by age) and Stat skyline (one building per game).
Needs `pip install -r requirements.txt` (adds matplotlib; this also installs a bundled ffmpeg; an ffmpeg already on your PATH is used first). Finished videos are cached in a `videos/` folder next to the database, so a repeat request is instant.
The two career charts fetch each player's season stats from the NBA site (same call as the player pages); the other two use the games and shots already stored. API: `GET /videos/{comet|breathing|agerace|skyline}` starts a render and reports progress, `GET /videos/file/{key}.mp4` serves the clip.
Usage is (FGA + 0.44 FTA + TOV) per 36 minutes. Player pages cached before this update lack shot attempts, so the Comet trail falls back to points per 36 until their cache refreshes (delete `player_*.json` next to the database to refresh now).

### More chart videos
Bar chart race (career points or threes; needs each player's saved career totals), Shot rain (a season's shots in order), Momentum wave and Lineup pulse (one game, from stored play-by-play; leave Game id blank for the latest), and Standings horse race (every team in the stored games). Shot migration and the ridgeline are not built yet; they need old shot locations and per-game logs.

## Stats sidebar
The Stats page now has a controls sidebar on the left and the graphs in the main pane. View and Chart type are dropdowns, Players & filters (Show as, Position, Starred, Min MPG, My selection / Show all) are below them, and Table columns & shading only appears on the Table view. "Hide controls" / "Show controls" closes and opens it, and the choice is remembered. On a phone the sidebar sits above the graphs. Per-chart controls (the X/Y pickers, chips on Charts, etc.) are still inside their own chart cards.

## Search everywhere and the Stats "Who" bar
A search box in the top bar (press Cmd/Ctrl+K from any page) finds any player or team and jumps to their page. On Stats, the Who bar at the top picks a team and up to four players. It starts on the Celtics with Tatum (or the team's top scorer if the name is not in the data) and remembers your choice. One player is highlighted in the graph and the table; two to four are compared; "Whole team" removes the highlighting. Players added from other teams show up alongside the chosen team. Other teams use season totals only for now.

## Player lab (Stats)
Under the players table, the Player lab shows the players picked in the Who bar six ways: snapshot cards (stats, league rank and percentile bars), a dumbbell chart, a butterfly chart for two players, a percentile strip showing every NBA player on each stat, a beeswarm for one stat, and similar players with a map. A second set adds a radar (the default), career stats by age, a role map (any stat against any stat), rolling form, and a hot/cold strip. Rolling form and hot/cold use game logs, so they work for Celtics players only for now. Percentiles and ranks compare against NBA players with 15+ minutes a game (changeable under "League pool").

The lab also has shot zones (FG% by court zone against the Celtics average), on/off bars for the whole roster, a lineup network of the top ten players, trading cards with a 0-99 overall rating, and small multiples (one mini radar per player on the list). Shot zones, on/off and the lineup network are Celtics-only for now.

## Other teams, ranks and blend
The lab's rolling form, hot/cold and shot zones now work for any player: game logs and shot charts for players outside the tracked teams load on demand from the NBA site (cached on the server). In the Who bar, "Add a player" has a team picker (Any team, or one team's roster) next to the search box. Stats "Cells show" has a "Values + rank" option, and your per game / per 36 / per 100, shading and cell style are remembered. Shot charts (Heat map, Zones, Radial, Distance) and the lab's shot zones have a Blend slider that starts at 80%; your last setting is remembered.

## "In basketball terms" on charts
Click any dot, bar, tile or slice on a chart to pin its info card. The card now ends with a plain-language line (for example what true shooting % or points vs average means, with the player's number put in context). "Hide these" turns the lines off and leaves a "What does this mean?" link; the choice is remembered. The Blend slider now applies only to the hexagon heat map (starts at 80%); zone, ring and band charts and the lab's shot zones stay crisp.

## Trend lines, replay, graph options, in-image keys
- **Trend line** toggle (off by default, remembered) on Minutes vs output, Game log, the Charts-tab bubble chart and the lab's Role map, Rolling form and Career by age. Each draws the straight best-fit line, writes the equation under the graph and shows x/y as you hover along it.
- **Game log** takes any number of players, each with its own colour.
- **Graph options**: every graph's own settings sit in a hideable menu above it (remembered); general settings stay in the sidebar.
- **Play season** bar on Stats: replays the currently selected games one by one (so "Last 10" plays those 10); tables, graphs and comparisons rebuild as games count. Scatter has Dots: players / games for a per-game scatter. Speed and scrubber included.
- Colour keys are drawn inside the SVG (`svgKey`) so exported images are readable.

## Teammate path game, quartiles and box plots
- **Teammate path** (Games hub): get from player A to player B through players who were teammates (same team, same season, played). Daily and practice modes, hints, undo, give up (shows a shortest route), score out of 10. Needs the teammate data: Admin page -> *Build teammate data* (reads each season's NBA game logs in the background; `TEAMMATES_FROM` in config sets the first season, default 1996). Saved as `teammates_graph.json` next to the database (git-ignored). See `app/teammates.py`, `tests/test_teammates.py`, `tests/frontend/smoke_tmpath.js`.
- **Quartiles / box-and-whisker**: Scatter *Quartiles* toggle (IQR bands plus a box plot on each axis), box plots under the Distribution views, and *Box plots* in the Game log (one per player).

## Customizable videos
Every card on the Videos page has its own pickers: player chips (type a name, press Enter), a team menu, season and Games (regular/playoffs/both) menus, a stat menu (points, rebounds, assists, steals, blocks, minutes, TS%), a game menu for Momentum wave and Lineup pulse (only games with stored play-by-play), and optional player filters on Breathing shot chart and Shot rain. The Stat skyline can show points scored, allowed or total; the Horse race can run only chosen teams. Choices are remembered in the browser. `GET /videos/games?team=&need=plays|stints` lists the games for the game menu. Tests: `python -m tests.test_videoopts`, `tests/frontend/smoke_vidopts.js`.

## Graph colours and comparison views
- **Colours:** every graph card on the Stats page has a "Colours" menu: five presets (Celtics, Ocean, Sunset, Colour-blind safe, Vivid) or a custom two-colour gradient. The choice is kept per graph, "Use these colours for every graph" shares it, and everything is remembered in the browser. The table keeps its fixed colours.
- **New Player lab views:** Head-to-head duel, Player twins, Career race (age scrubber and Play), Role fingerprint, Era-adjusted (league scoring per season is approximate), Slope chart (two players or two seasons), Percentile mountain, Chemistry grid, Game strip (shared colour scale and hot streaks) and Shot-zone duel. Tests: `tests/frontend/smoke_lab10.js`, `smoke_pal.js`.

## Ten more videos
Team vs team race, Shot chart growth, Win probability wave, Lineup net-rating race, Minutes share, Shot zone morph, Scoring ladder, Box-score tape, Shot migration and Scoring ridgeline (code in `app/vidcharts2.py`, options in `app/videojobs.py`). The zone morph and migration videos group shots by season when two or more seasons are stored, otherwise by month. Tests: `python -m tests.test_video2`, `tests/frontend/smoke_vidopts.js`.

## Whole-history videos
Shot zone morph, Shot migration and Shot chart growth have a season choice "Every season since 1996-97". It fetches shot locations from the NBA site (one team-season at a time; a player's career in one call), keeps each result next to the database (`videos/zh_*.json`, `zp_*.json`), and the first run for a team takes a few minutes. Past seasons are never fetched again; the current one refreshes daily. Choosing players uses their careers (any team).

## Starting everything
`./start.sh bg` starts the server and the ngrok tunnel together in the background (each restarts itself if it stops, and the Mac is kept awake); `./stop.sh` stops both; logs are in `logs/`. `./start.sh` runs it in the current window instead (Ctrl-C stops it).

The ridgeline takes any chosen players on any team (stored games), or "Every season" to fetch their whole careers' game logs from the NBA site (cached in `videos/zg_*.json`). Players with no games are listed on the video.

## Stats page layout
The player bar stays at the top of the page (no sliding over the controls). General settings that affect every graph sit in the "General settings" bar right under it; each graph card keeps only its own options. See `TODO.md` for the planned header and mobile rework.

## Navigation
Main bar: Home, Stats, Scores, Games, Videos, Starred, Settings (the old Admin page). Under Stats: Players (menu: Player stats, Shot charts, Lineups, Head to head), Teams (menu of all 30 teams), Leaders (the Stats table) and Stats 101 (`#guide`, a searchable glossary of every stat, view and chart). Scores holds the league hub and Live game night; Games holds the Games hub and the Immaculate Grid.

## Picking players
Videos and the Stats page share one idea: choose a team, then search for players and narrow by conference, division or team. Defaults are the Celtics and Jayson Tatum. Other teams, and players from any era, can still be typed into the player box on each video.

## My players
Every player you add on a video or on the Stats page goes into a shared "My players" list (saved in the browser). It shows under each player list; click a name to put him on that graph, or the x to drop him from the list everywhere.
