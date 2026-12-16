# Build-sequence Step 2: Last Game MVP banner, team logos, illustrated avatars

| Spec item | Status | Where |
|---|---|---|
| 18. Mount `/static`, `static/avatars` exists | Done | `app/main.py`, `static/` |
| 19. `scripts/build_avatars.py` (Pillow, raw download, 256x256 stylized, `--skip-filter`) | Done; see caveat 1 | `scripts/build_avatars.py` |
| 31. Cache team logos at `static/logos/{ABBR}.svg` | Done | `scripts/fetch_logos.py` |
| 31. Mascots at `static/mascots/{ABBR}.png` | Folder, hosting and fallback done; **the art is yours to supply** | `static/mascots/` |
| 31. `mvp` object in `GET /home?team=` (Hollinger Game Score) | Done | `app/mvp.py`, `app/schemas.py` |
| 32. `teamLogoHtml`, `teamMascotHtml`, `avatarHtml` with fallbacks | Done | `Celtics_Hub.html` |
| 32. Used in top bar, Home recent/upcoming, game scoreboard, filter pills | Done | same |
| 32. Avatars on Home leaders, Player and Compare headers, 24px desktop table thumbnails | Done | same |
| 33. `#mvpBanner` under `#recap`, mascot + kicker/name/stats + portrait, links to the player | Done | same |
| 33. "★ MVP" badge in Stats and Player views | Done (also Compare) | same |

## Caveats
1. The avatar stylizer was tuned on a synthetic transparent cutout, because the sandbox cannot reach the NBA's CDN. Run it on a few real headshots and adjust the
   constants at the top of the script if the look is too flat or too busy (`docs/avatar-style-sample.png` shows the current output).
2. Mascots are not generated; the AI-illustration prompt template in the spec still applies. Until the PNGs exist the logo is shown.
3. The banner uses the Boston mascot; team switching (`S.team`) belongs to Phase 3 and is not in this file yet.
4. Game Score needs personal fouls (`pf`), a new column. Old boxes are re-fetched in the background; until then MVP uses the 0.4 x REB / 0 fouls fallback.
5. Field name `foulsPersonal` comes from nba_api's sample payload; confirm on the first game night.
