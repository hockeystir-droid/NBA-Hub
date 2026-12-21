// node smoke_runreplay.js : click a run in the game flow -> shot replay of only that run. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [], p = await b.newPage({ viewport: { width: 1300, height: 1000 } });
  p.on("pageerror", e => errs.push(e.message));
  await p.goto(BASE + "/#shots"); await p.waitForTimeout(1800);
  const gid = await p.evaluate(() => GAMES[0].id);
  await p.goto(BASE + "/?r=1#game-" + gid); await p.waitForTimeout(2800);
  // build two runs from real shot times: one covering some shots, one in a stretch with none
  const setup = await p.evaluate(() => {
    const sh = SHOTS.filter(x => x.game === GAME_LOCK).map(x => ({ t: elapsedT(x.period || 1, clk(x)), x })).sort((a, b) => a.t - b.t);
    const mid = sh.slice(Math.floor(sh.length / 3), Math.floor(sh.length / 3) + 6), t0 = mid[0].t, t1 = mid[mid.length - 1].t;
    const inW = sh.filter(s => s.t >= t0 - 1 && s.t <= t1 + 1).length;
    const f = FLOW[GAME_LOCK]; f.runs = [{ t0, t1, side: -1, f: 12, a: 0 }, { t0: 5000, t1: 5100, side: 1, f: 10, a: 2 }];
    renderFlowCard($("gFlow")._b);
    return { n: sh.length, t0, t1, inW };
  });
  await p.waitForTimeout(500);
  check("R1 run pills are buttons with a play arrow, and the chart bands are clickable", await p.evaluate(() => document.querySelectorAll("#gFlow button.runpill[data-run]").length === 2 && /\u25b6/.test(document.querySelector("#gFlow button.runpill").textContent) && document.querySelectorAll("#gFlow svg rect[data-run]").length === 2 && /Tap a run/.test(document.getElementById("runNote").textContent)), JSON.stringify(setup));
  await p.click('#gFlow button.runpill[data-run="0"]'); await p.waitForTimeout(900);
  const r = await p.evaluate(() => ({ view: S.view, n: RP.length, win: !!RPF.win, chip: (document.querySelector("#rpScope [data-rpwin]") || {}).textContent || "", sum: RPSUM, inside: RP.every(s => { const t = elapsedT(s.period || 1, clk(s)); return t >= RPF.win.t0 - 1 && t <= RPF.win.t1 + 1 }), game: [...new Set(RP.map(s => s.game))].join() }));
  check("R2 clicking a run opens the Replay on this game with only the shots inside that run", r.view === "Replay" && r.win && r.n === setup.inW && r.n > 0 && r.n < setup.n && r.inside && r.game === gid, JSON.stringify(r));
  check("R3 a chip names the run and the summary says so", /12.0 run/.test(r.chip) && /12.0 run/.test(r.sum), r.chip + " | " + r.sum);
  await p.evaluate(() => { rplay = false; rn = 0; rpFrame(true) });
  await p.evaluate(() => { rn = RP.length; rpFrame(true) }); await p.waitForTimeout(300);
  check("R4 the replay can be stepped to its last shot", await p.evaluate(() => Math.floor(rn) === RP.length && /\/\d+/.test(document.getElementById("rpTxt").textContent) && document.getElementById("rpTxt").textContent.startsWith(RP.length + "/")));
  await p.click("#rpScope [data-rpwin]"); await p.waitForTimeout(500);
  const r2 = await p.evaluate(() => ({ win: RPF.win, n: RP.length, chip: !!document.querySelector("#rpScope [data-rpwin]") }));
  check("R5 the chip clears the run and the whole game comes back", r2.win === null && r2.n === setup.n && !r2.chip, JSON.stringify(r2));
  await p.goto(BASE + "/?r=2#game-" + gid); await p.waitForTimeout(2600);
  await p.evaluate(() => { FLOW[GAME_LOCK].runs = [{ t0: 5000, t1: 5100, side: 1, f: 10, a: 2 }]; renderFlowCard($("gFlow")._b) }); await p.waitForTimeout(400);
  await p.click('#gFlow button.runpill[data-run="0"]'); await p.waitForTimeout(500);
  check("R6 a run with no recorded shots stays on the game page and says so", await p.evaluate(() => S.view !== "Replay" && /No shots were recorded/.test(document.getElementById("runNote").textContent) && !RPF.win));
  await p.evaluate(() => { FLOW[GAME_LOCK].runs = [{ t0: 920, t1: 1089, side: -1, f: 11, a: 0 }]; renderFlowCard($("gFlow")._b) }); await p.waitForTimeout(400);
  await p.click('#gFlow svg rect[data-run="0"]', { force: true }); await p.waitForTimeout(700);
  check("R7 clicking the shaded band on the chart works the same", await p.evaluate(() => S.view === "Replay" && !!RPF.win && RP.length > 0));
  await p.evaluate(() => { document.getElementById("gHead").scrollIntoView(); }); await p.click("#gWatch"); await p.waitForTimeout(600);
  check("R8 'Watch this game' always shows the whole game", await p.evaluate(() => RPF.win === null && RP.length === SHOTS.filter(x => x.game === GAME_LOCK).length));
  await p.goto(BASE + "/?r=3#game-" + gid); await p.waitForTimeout(2200);
  check("R9 opening another game page never inherits a run", await p.evaluate(() => RPF.win === null));
  const ph = await b.newPage({ viewport: { width: 390, height: 800 }, hasTouch: true }); ph.on("pageerror", x => errs.push(x.message));
  await ph.goto(BASE + "/?r=4#game-" + gid); await ph.waitForTimeout(2600);
  check("R10 phone: no sideways scroll", await ph.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  check("R11 no page errors", errs.length === 0, errs.join("|").slice(0, 200));
  await b.close(); process.exit(fails ? 1 : 0);
})();
