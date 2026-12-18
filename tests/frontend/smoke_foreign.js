// node smoke_foreign.js : a player from a team the server does not track gets the full player page (blurb, radar, log, splits, shot diet, shot charts). /player/ID/season is mocked. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
const mkData = () => {
  const games = [], rows = [], shots = [];
  for (let i = 0; i < 12; i++) {
    const id = "00225009" + String(i).padStart(2, "0"), date = "2026-11-" + String(1 + i * 2).padStart(2, "0");
    games.push({ id, date, team: "MIA", opp: ["BOS", "NYK", "CHI"][i % 3], home: i % 2 === 0, win: i % 3 !== 0, us: i % 4 === 0 ? 100 + i : null, them: i % 4 === 0 ? 95 : null });
    rows.push({ game: id, min: 30 + (i % 5), pts: 15 + i, reb: 5, ast: 4, stl: 1, blk: 0, tov: 2, fgm: 6 + (i % 3), fga: 14, fg3m: 2, fg3a: 6, ftm: 3, fta: 4, pm: i - 5 });
    for (let k = 0; k < 10; k++) shots.push({ x: (k * 37) % 400 - 200, y: (k * 53) % 300, made: (k + i) % 2, is_three: k % 3 === 0 ? 1 : 0, period: 1 + (k % 4), clock: "6:" + String(10 + k), game_id: id, seq: k });
  }
  return { games, rows, shots };
};
(async () => {
  const b = await chromium.launch(), errs = [];
  const ctx = await b.newContext({ viewport: { width: 1200, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  let calls = [], mode = "ok";
  await ctx.route("**/stars/sync", r => r.abort());
  await ctx.route("**/player/*/profile", r => r.fulfill({ contentType: "application/json", body: "{}" }));
  await ctx.route("**/player/*/season*", async r => { calls.push(r.request().url()); if (mode === "slow") await new Promise(x => setTimeout(x, 1200)); mode === "fail" ? r.fulfill({ status: 500, body: "x" }) : r.fulfill({ contentType: "application/json", body: JSON.stringify(mkData()) }); });
  await p.goto(BASE + "/#stats"); await p.waitForTimeout(1800);
  const lg = await p.evaluate(() => String(LEAGUE.find(a => !PLAYERS.some(x => String(x.id) === String(a.pid)) && a.gp >= 1).pid));
  const before = await p.evaluate(() => ({ rows: STAT_ROWS.length, shots: SHOTS.length, games: GAMES.length, aid: AID.size, bos: JSON.stringify(PLAYERS.slice(0, 3).map(x => aggFor(x.id).pts)) }));
  await p.evaluate(x => { location.hash = "player-" + x }, lg); await p.waitForTimeout(1800);
  const vis = id => p.evaluate(i => { const e = document.getElementById(i); return !!e && getComputedStyle(e).display !== "none" && e.textContent.trim().length > 0; }, id);
  check("X1 the season endpoint was called for that player", calls.length === 1 && calls[0].includes("/player/" + lg + "/season"), calls.join());
  check("X2 blurb, radar and shot diet are shown", await vis("pBlurb") && await vis("pRadar") && await vis("pDiet"));
  check("X3 head shows season line and the 'Shot charts' buttons without Replay/Passes", await p.evaluate(() => { const h = document.getElementById("pHead").textContent; const t = [...document.querySelectorAll("#pHead button[data-go^='shots-view']")].map(x => x.textContent); return /PTS/.test(h) && /12 games/.test(h) && t.join() === "Heat map,Zones,Topographic"; }));
  check("X4 game log lists the games, newest first, W/L with score when known", await p.evaluate(() => { const r = [...document.querySelectorAll("#pLog tbody tr")]; return r.length === 10 && /11\/23/.test(r[0].textContent) && /W/.test(r[0].textContent); }));
  check("X5 game log rows for games we do not store are not links", await p.evaluate(() => [...document.querySelectorAll("#pLog tbody tr")].every(r => !r.dataset.gid)));
  check("X6 splits table has Venue / Result / Month / Recent", await p.evaluate(() => { const t = document.getElementById("pSplits").textContent; return /Venue/.test(t) && /Result/.test(t) && /Month/.test(t) && /Recent/.test(t); }));
  check("X7 with/without card is hidden (needs lineup data)", await p.evaluate(() => getComputedStyle(document.getElementById("pWA")).display === "none"));
  check("X8 Celtics numbers are untouched by the extra rows", JSON.stringify(await p.evaluate(() => ({ games: GAMES.length, aid: AID.size, bos: JSON.stringify(PLAYERS.slice(0, 3).map(x => aggFor(x.id).pts)) }))) === JSON.stringify({ games: before.games, aid: before.aid, bos: before.bos }));
  await p.click('#pHead button[data-go^="shots-view-heatmap"]'); await p.waitForTimeout(1200);
  check("X9 the shot chart page opens on that player with their shots", await p.evaluate(x => /^#shots/.test(location.hash) && S.scope === "Player" && String(S.pick) === x && document.getElementById("court").innerHTML.length > 3000 && String(document.getElementById("pick").value) === x, lg));
  check("X10 team scope charts do not include their shots", await p.evaluate(() => { S.scope = "Team"; S.pick = null; return SHOTS.filter(gameOk).every(s => !s.ext); }));
  await p.evaluate(x => { location.hash = "stats" }, 0); await p.waitForTimeout(500);
  check("X11 leaving the page, nothing foreign leaks into the Celtics shot totals", await p.evaluate(() => SHOTS.filter(gameOk).every(s => !s.ext)));
  // direct URL to the shot chart of a non-tracked player
  calls = [];
  await p.goto(BASE + "/?d=1#shots-view-zones-player-" + lg); await p.waitForTimeout(2500);
  check("X12 direct link to a non-tracked player's chart loads their shots and keeps the player selected", calls.length === 1 && await p.evaluate(x => String(S.pick) === x && String(document.getElementById("pick").value) === x && SHOTS.some(s => s.ext && String(s.pid) === x), lg), String(calls.length));
  // failure and retry
  mode = "fail"; calls = [];
  await p.goto(BASE + "/?f=1#player-" + lg); await p.waitForTimeout(1800);
  check("X13 server error: still shows season averages, with a retry note", await p.evaluate(() => /could not be loaded/.test(document.getElementById("pHead").textContent) && !!document.getElementById("pxRetry")));
  mode = "ok"; await p.click("#pxRetry"); await p.waitForTimeout(1500);
  check("X14 retry brings in the full page", await vis("pBlurb") && await p.evaluate(() => document.querySelectorAll("#pLog tbody tr").length > 0));
  check("X15 no page errors", errs.length === 0, errs.join("|").slice(0, 200));
  await b.close(); process.exit(fails ? 1 : 0);
})();
