# To do (added Dec 22)

## Next up
- [x] (first pass done) Clean up and organize filters and selection tools using docs/SITEMAP.md (shared Filters bar, one lineup builder, one options block).
- [x] Add the Admin hub to a header or page (for example under Teams or a gear icon).
- [x] Player backgrounds (avatars, cards, headers) use the colors of the player's current team, not Celtics green.
- [x] (first version: Game growth card on the game page) Growth videos: animate a stat or chart building up as a game progresses, with a slider like Shot replay, and export as a video or GIF.

## Later
- [x] (first version) Courtside interactive map: zoom and pan around the floor, see shots in real time, and the flight of the ball (arc) for each shot.

- [ ] Move the per-chart controls (scatter X/Y, Charts chips, Game log picker) into the Stats sidebar too

- [ ] Game logs and shot charts for players on other teams (Stats Who bar shows season totals only for them)
- [ ] Player snapshot cards under the Who bar (photo, key stats with league ranks, percentile bars), up to four side by side
- [x] Ranks beside table values (Cells show: Values + rank); per game / per 36 / per 100, shading and cell style are remembered

## Chart videos (MP4)
- [x] 1 Comet trail, 2 Breathing shot chart, 3 Age race, 4 Stat skyline (Videos page)
- [x] 5 Bar chart race (career points or threes)
- [x] 6 Shot rain (every shot of a season, in order)
- [ ] 7 Shot migration (average shot distance over 20 years; needs old shot locations)
- [x] 8 Momentum wave (one game's margin as a tide)
- [x] 9 Lineup pulse (five circles sized by plus-minus, swapping at substitutions)
- [x] 10 Standings horse race (82 games in about 20 seconds)
- [ ] 11 Ridgeline by season (needs game logs)

## Carried over
- [ ] "Only selected" option on the Stats table; check every chart's hover card.
- [ ] Sync Home layout across devices; lock the Almanac PDF behind the passcode; extra news sources; customize more pages.
- [ ] Waiting on you: `python -m scripts.check_contracts BOS` output, Reddit API approval.

## Player lab - still to build
- [x] Radar, career by age, role map, rolling form, hot/cold (batch 2)
- [x] Shot zones, on/off bars, lineup network, trading cards, small multiples (batch 3)
- [x] Game logs and shot zones for other teams' players (loaded from the NBA site on demand)
- [ ] On/off, lineup network and lineups for other teams' players (needs play-by-play for every team)
