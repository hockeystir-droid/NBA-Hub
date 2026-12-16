# Phase 2 / 2B status (backend + Stats tab)

| Roadmap item | Status | Where |
|---|---|---|
| REST payload contracts + schema validation for /home, /shots, /roster, /lineups, stream | Done | `app/schemas.py`, `response_model` on each route, SSE events built from models |
| `?team=` (default BOS) and `season` on all endpoints | Done | `app/main.py` (`team`, `season`, `season_type`) |
| `/stats`: per game, per 75, per 100, shooting, impact, percentiles | Done | `app/stats.py`, `app/rates.py` |
| `/league/stats` for league-wide scatter | Done | same module, `team=ALL` |
| Per Game / Per 75 / Per 100 toggle, presets, percentile badges/bars, X vs Y scatter | Done | `Celtics_Hub.html` Stats tab |
| Possessions, on-court on/off | Done (estimated possessions, exact points) | `app/stints.py`, `app/onoff.py` |

## Where the code differs from the spec text
- **/onoff shape.** The spec sketches `{stints, shot_opp_sample}`. The front end actually reads `{players, pairs, lineups, teams}` (per game),
  so that is what is served, with `stints` added for the barcode. `shot_opp_sample` is not served: `/shots` already returns `opp_lineup` per shot.
- **/home periods** is JSON text, not an object (the front end's `fromApi` parses a string). The spec allows either.
- **Percentiles** rank against `TRACKED_TEAMS` players. They are league percentiles only once all 30 teams are tracked.
- **/stats** is not read by the current Stats tab (it computes from `/stats/games`, `/league` and `/onoff`); it is there for scatter/API consumers.

## Belongs to later phases (not Phase 2)
`/league/home`, r/nba feed, Immaculate Grid index (Phase 6) - `/player/:id/contract` (Phase 7) - logos, mascots, avatars and the `mvp` object in
`/home` (build-sequence Step 2 / Phase 4-5) - season pace/milestone tracker (Phase 5).

## To confirm on the first live game night
Feed field names are taken from nba_api's sample payloads: `reboundsOffensive`, `reboundsDefensive`, `plusMinusPoints`, play-by-play
`scoreHome`/`scoreAway`/`xLegacy`. Watch the console for `stints ...: points X-Y differ from final` and check `rate_gp` equals `gp` in `/stats`.
