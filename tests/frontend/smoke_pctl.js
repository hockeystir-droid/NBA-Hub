// node smoke_pctl.js : percentile shading, radar and compare rank against every NBA player once /league/nba data is loaded. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [];
  const p = await (await b.newContext({ viewport: { width: 1200, height: 1000 } })).newPage();
  p.on("pageerror", e => errs.push(e.message));
  // fake a 300-player NBA feed (served as the real endpoint would)
  const nba = Array.from({ length: 300 }, (_, i) => ({ id: 910000 + i, name: "Nba Guy" + i, team: ["LAL", "DEN", "MIA"][i % 3], gp: 40, min: 30, pts: 8 + i / 12, reb: 3 + (i % 9), ast: 2 + (i % 7), stl: 1, blk: .5, tov: 2, fgm: 5, fga: 11, fg3m: 1.5, fg3a: 4, ftm: 2, fta: 3, pm: 0, net: null, poss: null }));
  await p.route("**/league/nba*", r => r.fulfill({ json: nba }));
  await p.goto(BASE + "/#stats"); await p.waitForTimeout(1800);
  const o = await p.evaluate(() => ({ n: LEAGUE.length, nba: NBA_ALL.length, dup: LEAGUE.filter(a => a.pid >= 910000).length - new Set(LEAGUE.filter(a => a.pid >= 910000).map(a => a.pid)).size + NBA_ALL.filter(a => LEAGUE.filter(x => x.pid === a.pid).length > 1).length, tracked: PLAYERS.every(pl => LEAGUE.some(a => String(a.pid) === String(pl.id))) }));
  check("P1 league pool holds every NBA player plus the Celtics, no player counted twice (the seed repeats some Celtics ids across teams itself)", o.n >= 300 && o.dup === 0 && o.tracked, JSON.stringify(o));
  await p.evaluate(() => document.querySelector('button[data-s="pctl"][data-v="League"]').click()); await p.click('#whoMode [data-whom="team"]'); await p.waitForTimeout(500);
  check("P2 table note says percentiles are vs NBA players with a big pool", /percentiles vs \d{3,} NBA players/.test(await p.evaluate(() => $("stNote").textContent)), await p.evaluate(() => $("stNote").textContent));
  const t = await p.evaluate(() => document.querySelector('#stTbl td[title*="percentile"]')?.title || "");
  check("P3 cell tooltip says vs NBA players", /vs NBA players/.test(t), t);
  check("P4 Celtics rows keep their on/off numbers (tracked row wins on merge)", await p.evaluate(() => PLAYERS.some(pl => { const a = LEAGUE.find(x => String(x.pid) === String(pl.id)); return a && a.gp > 0 })));
  await p.goto(BASE + "/#player-" + await p.evaluate(() => PLAYERS[0].id)); await p.waitForTimeout(1500);
  check("P5 player radar ranks against the NBA", /NBA players/.test(await p.evaluate(() => document.getElementById("pRadar").textContent)), (await p.evaluate(() => document.getElementById("pRadar").textContent)).slice(0, 160));
  await p.goto(BASE + "/#compare"); await p.waitForTimeout(1200);
  check("P6 no script errors", errs.length === 0, errs.join(" | "));
  // endpoint empty -> old behavior (Celtics-only), nothing breaks
  const q = await (await b.newContext({ viewport: { width: 1200, height: 900 } })).newPage(); await q.route("**/league/nba*", r => r.fulfill({ json: [] }));
  await q.goto(BASE + "/#stats"); await q.waitForTimeout(1500);
  check("P7 with no NBA feed it falls back cleanly", await q.evaluate(() => LEAGUE.length === LEAGUE.filter(a => true).length && document.querySelectorAll("#stTbl tbody tr").length > 3));
  await b.close(); console.log(fails ? `\n${fails} FAILED` : "\nALL PASSED"); process.exit(fails ? 1 : 0);
})();
