# Celtics Hub to-do list

## Next up
- [x] **Header bar and site organisation** (first pass done): main bar Home / Stats / Scores / Games / Videos / Starred / Settings; Stats sub bar Players / Teams / Leaders / Stats 101; Scores and Games have small sub bars. Still to do: move Shot charts / Lineups / Head to head into richer Players pages if they grow, and keep Stats 101 in step with every new graph.
- [ ] **Rework the player selector for mobile.** It takes up too much room when it stays on screen. (The sliding/sticky behaviour is switched off for now: set `STICKY=true` in the who-bar block of `Celtics_Hub.html` to bring it back.)

## Settings rule (decided)
- General settings that affect every graph (player selection, Show as, Position, Show, Min MPG) live together at the top, under the player selection.
- Anything specific to one graph or stat view lives on that graph's own card.

## Ideas / smaller items
- Keep the Stats 101 page (glossary in the last script block of `Celtics_Hub.html`) updated whenever a stat, view or video is added.
- Replay (Play) on the Games hub and game pages.
- Colour key inside the image for the Charts-tab panels, Team-page charts and lab shot zones.
- Hover readout on best-fit curves and funnels.
- Colours menu for the videos.
- Lineup network for other teams.
- Reddit feed: needs API keys in `.env` (optional).
- Confirm the exposed Cloudflare tunnel token was rotated, and delete the unused tunnel.
- Press "Build teammate data" on the Admin page and check the result.
