# Build-sequence Step 3: Shot Diet Marimekko, Compare Delta Court, Visualization Customizer

| Spec item | Status | Notes |
|---|---|---|
| 12. Compare 3-way toggle: Side-by-Side / Frequency Delta (A-B) / Efficiency Delta (A-B) | Done | one court, green = A leads, gold = B leads, dark = even; labels show the gap |
| 13. Shot Diet Marimekko (5 zones, width = FGA share, height = eFG%, league line ~54.5%, labels + tooltips) | Done | Player page and Compare (both players on one shared axis) |
| 24. 1-Click PNG export (watermark, filter subtitle, legend, high-DPI) | Done | shot chart, delta court / side-by-side, shot diets; 2-4x canvas |
| 25. URL-encoded filter state | Done | GF, ST2, chart state, compare mode and style settings; round-trips; spec example link works |
| 27. #vizCustomDrawer / VIZ_CFG: (a) palettes, custom pickers, surface | Done | 5 spec presets + Potency (the original look, default) + Custom |
| 27. (b) legend, data labels, league-average line, line opacity | Done | |
| 27. (c) stroke scale, marker scale, bin resolution | Done | bin size drives the heat-map hexes, the flat terrain and the 3D terrain |
| 27. (d) color scale mode, axes mode, min FGA, Reset | Done | |
| 27. persisted in localStorage and in the URL | Done | |

## Where a setting applies
| Setting | Heat map | Zones | Distance | Radial | Terrain (flat/3D) | Replay | Passes | Marimekko | Delta court | Stats scatter |
|---|---|---|---|---|---|---|---|---|---|---|
| Palette | yes | yes | yes | yes | yes | n/a | yes | yes | n/a (green/gold) | n/a |
| Surface | yes | yes | yes | yes | yes | yes | yes | n/a | yes | n/a |
| Legend / labels | yes | yes | yes | n/a | legend | n/a | yes | yes | yes | n/a |
| League-average line | n/a | n/a | n/a | n/a | n/a | n/a | n/a | yes | n/a | n/a |
| Line / marker scale | yes | yes | yes | yes | contours | markers | ribbons, dots | league line | n/a | n/a |
| Bin size | yes | n/a | n/a | n/a | yes | n/a | n/a | n/a | n/a | n/a |
| Color scale mode | yes | yes | yes | yes | yes | n/a | n/a | yes | n/a | n/a |
| Axes mode | n/a | n/a | n/a | n/a | n/a | n/a | n/a | yes | n/a | yes |
| Min shots | yes | yes | yes | yes | n/a | n/a | yes | yes | yes | n/a |

## Decisions worth knowing
- The default palette is **Potency**, the look the app already had, so nothing changes until someone opens Chart style. "Celtics Classic" is one of the presets.
- **Color scale modes:** "By metric" keeps each chart's own scale (the Color-by tabs). Relative / vs League / Fixed domain color every chart by eFG% instead
  (rank among shown areas / eFG% minus the league-average eFG% for those shots / fixed 30-65%), and the legend says so.
- The **Stats table keeps a fixed palette** so restyling a chart never changes table shading.
- The URL is updated with `history.replaceState` (no extra back-button entries, no hashchange loop) and rate-limited to stay under Safari's 100-calls-per-30-seconds limit.
- `#shots-view-passes`-style links still work; the address bar is rewritten to `#shots?view=passes`.

## Caveats
1. PNG export is verified up to the exported SVG (valid XML, no CSS variables, watermark/subtitle/legend/palette present, correct file name and canvas scale with a mocked canvas).
   The real canvas + download step needs a browser; please try one export in Safari and Chrome.
2. The hardwood surface shows plank stripes on screen and a solid wood color in the exported image.
3. Label halos on the older charts use `paint-order`; every browser draws them correctly, but some non-browser SVG viewers show heavier outlines.
4. Shot Diet and Delta Court use the Celtics' shot data only (opponent shots are not tracked), as the other shot views do.

## Follow-up: numbers in every key, export options, personal palettes
| Request | Done | Notes |
|---|---|---|
| Shot-frequency key shows numbers | Yes | dot sizes labelled with % of all shots and count; sizes use the chart's own formula (and follow the marker-size and bin-size settings) |
| Numbers in the reference key of every graph | Yes | heat map, zones, distance, radial, flat + 3D terrain, assist web, replay, quarters, side-by-side maps (new key), shot diet, delta court |
| Black court background stays the default | Yes | Dark Slate (#05070a) default; exports "Match chart" by default |
| Palettes adjustable per user, with an export option | Yes | export dialog (palette / background / legend / labels, image only) + saved personal palettes on the device |

Verification: the frequency key's counts and percentages are checked against hexes recomputed from the raw API shots; the zones key is checked by recomputing each zone's points-vs-average and
confirming its fill is the palette color at that value on the +-0.30 scale; assist-web maxima and quarter totals are recomputed from the API. 88 browser checks in `smoke_viz.js`.

Notes: "White (print)" re-inks dark-surface charts (light lines become dark, halos flip) and uses the light theme colors for card-style charts. Saved palettes are per browser; there are no accounts yet,
so "per user" means per device unless a link is shared.
