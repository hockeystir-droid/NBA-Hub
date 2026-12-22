# Celtics Hub site map

Pages and how they connect. Arrows are the main links a user follows today. The red box is not reachable from the top bar.

```mermaid
flowchart LR
  NAV{{"Top bar: Home · League · Stats · Games · Live · Starred · Teams ▾"}}
  NAV --> HOME["Home<br/>(customizable cards,<br/>Celtics focus)"]
  NAV --> LEAGUE["League<br/>Scores · Standings · NBA Cup · Draft · Transactions · Play (Grid)"]
  NAV --> STATS
  NAV --> GAMES["Games hub<br/>(11 games)"]
  NAV --> LIVE["Live<br/>(night mode, win prob)"]
  NAV --> STAR["Starred<br/>(sorts, go to Stats)"]
  NAV --> TEAMS["Teams menu"] --> TEAM
  subgraph STATSFAM["Stats family (sub-nav)"]
    STATS["Stats<br/>Table · Roster · Compare · Scatter · Trends · Charts · Impact · Show all<br/>Mode · Group · Position · Starred · Minutes · Team/League · Values/Pct/Bars"]
    SHOTS["Shot charts<br/>Where · How well · When · Who (21 views)<br/>Scope: Team · Player · Lineup<br/>Size · Style · Link · PNG · Blend · Zone %"]
    LINEUPS["Lineups<br/>Net together · Synergy · Minutes<br/>builder A / B · WOWY · charts"]
    H2H["Head to head<br/>Compare A vs B<br/>pies · bars · maps · zones"]
  end
  TEAM["Team page<br/>Overview · Preview · Stats · Schedule · Contracts · History · Clutch"]
  PLAYER["Player page<br/>This season / Career · shot diet · compare with…"]
  GAME["Game page<br/>(box, flow, replay, layout)"]
  ADMIN["Admin<br/>(passcode, Reddit sign-in, diagnostics)<br/>NOT in nav today"]
  HOME --> SHOTS & STATS & GAME & PLAYER
  LEAGUE --> TEAM & GAME & PLAYER
  STATS --> PLAYER & SHOTS & LINEUPS & H2H
  SHOTS --> PLAYER & GAME
  LINEUPS --> SHOTS & PLAYER
  H2H --> PLAYER & TEAM
  TEAM --> PLAYER & GAME & SHOTS & STATS & LINEUPS
  PLAYER --> H2H & SHOTS & TEAM & GAME
  GAME --> PLAYER & TEAM
  STAR --> STATS & PLAYER
  LIVE --> GAME
  classDef orphan fill:#fde,stroke:#c33;
  class ADMIN orphan
```

## Where the controls live today (what to clean up)

| Page | Control groups | Notes |
|---|---|---|
| Stats | view tabs, Show all, mode (per game/36/75/100/totals), stat group, position, starred, minutes, team/league, values/percentiles/bars, player tick boxes, chart pickers | ~64 controls on one page; the same filters repeat per tab |
| Shot charts | group, view, scope (team/player/lineup), size, style, link, PNG, blend, zone %, gear menus | each chart also has its own gear menu |
| Lineups | sort, count, min minutes, builder A/B (team then 5 players), WOWY, gear | two builders duplicate the Shot charts lineup scope |
| Head to head / Player | Percentile, Shooting split, Box plots etc. toggles, stack/side by side, stat rows with per-row mode | same options block appears on both pages |
| Team | page tabs, Customize, star buttons | Overview has its own layout editor |
| Home / Game / Team Overview | Customize layout editors | separate from the new box bars (collapse/move/resize) |
| Admin | passcode, Reddit sign-in, diagnostics | only reachable by typing `#admin` |

## Cleanup ideas
1. One shared Filters bar (season, team, mode, position, minutes, player selection) used by Stats, Shot charts, Lineups and Head to head, so a choice carries across pages.
2. Put Admin under the Teams menu or a gear icon at the right of the top bar.
3. Merge the two lineup builders into one component used by Lineups and Shot charts.
4. One options block for Head to head and Player pages.
5. Fold the three layout systems (Customize editors and box bars) into one.
6. Add a breadcrumb or "Back to ..." chip, since many pages open each other.
