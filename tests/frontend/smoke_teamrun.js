// node smoke_teamrun.js : playoff run by series on the team History tab (endpoint mocked). Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
const G = (n, w, us, th, home) => ({ id: "00425001" + n, date: "2026-04-" + (18 + n), home, win: w, us, them: th });
const RUN = { season: "x", series: [
  { round: 1, name: "First Round", opp: "MIA", w: 4, l: 1, status: "won", games: [G(1, true, 110, 100, true), G(2, true, 105, 100, true), G(3, false, 98, 102, false), G(4, true, 112, 103, false), G(5, true, 120, 102, true)] },
  { round: 2, name: "Conference Semifinals", opp: "NYK", w: 1, l: 4, status: "lost", games: [G(1, true, 100, 97, true), G(2, false, 90, 96, true), G(3, false, 95, 97, false), G(4, false, 88, 97, false), G(5, false, 101, 104, true)] }] };
(async () => {
  const b = await chromium.launch(), errs = [], ctx = await b.newContext({ viewport: { width: 1200, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  let calls = [], mode = "ok";
  await ctx.route("**/stars/sync", r => r.abort());
  await ctx.route("**/team/*/playoffs*", r => { const u = r.request().url(); calls.push(u); const m = /season=([\d-]+)/.exec(u); mode === "fail" ? r.fulfill({ status: 500, body: "x" }) : mode === "empty" ? r.fulfill({ contentType: "application/json", body: JSON.stringify({ season: m[1], series: [] }) }) : r.fulfill({ contentType: "application/json", body: JSON.stringify({ ...RUN, season: m ? m[1] : "" }) }); });
  await p.goto(BASE + "/#team-BOS-history"); await p.waitForTimeout(2200);
  const cur = await p.evaluate(() => TM.seasons && TM.seasons.cur);
  check("R1 History tab asks for the current season's playoffs", calls.length === 1 && calls[0].includes("/team/BOS/playoffs?season=" + cur), calls.join());
  const t = await p.evaluate(() => document.getElementById("tmRun").textContent.replace(/\s+/g, " "));
  check("R2 one card per series with round name, opponent and result", await p.evaluate(() => document.querySelectorAll("#tmRun .runs").length === 2) && /First Round/.test(t) && /Won 4.1/.test(t) && /Conference Semifinals/.test(t) && /Lost 1.4/.test(t));
  check("R3 every game is listed with W/L, home/away and the score", await p.evaluate(() => { const r = document.querySelectorAll("#tmRun .runs")[0]; return r.querySelectorAll(".rg b").length === 5 && /W 110.100/.test(r.textContent) && /@ MIA/.test(r.textContent) && /L 98.102/.test(r.textContent); }));
  check("R4 opponent names link to team pages", await p.evaluate(() => !!document.querySelector('#tmRun a[href="#team-MIA"]')));
  calls = [];
  await p.goto(BASE + "/?s=1#team-BOS-history?ts=2018-19"); await p.waitForTimeout(2200);
  check("R5 a past season in the URL loads that season's run", calls.some(u => u.includes("season=2018-19")) && /2018-19/.test(await p.evaluate(() => document.querySelector("#tmRun .lbl").textContent)));
  mode = "empty"; await p.goto(BASE + "/?s=2#team-BOS-history?ts=2015-16"); await p.waitForTimeout(2000);
  check("R6 a season with no playoffs says so", /did not play in the playoffs in 2015-16/.test(await p.evaluate(() => document.getElementById("tmRun").textContent)));
  mode = "fail"; await p.goto(BASE + "/?s=3#team-BOS-history?ts=2014-15"); await p.waitForTimeout(2000);
  check("R7 server error: note with Try again", await p.evaluate(() => /could not be loaded/.test(document.getElementById("tmRun").textContent) && !!document.getElementById("tmRunRetry")));
  mode = "ok"; await p.click("#tmRunRetry"); await p.waitForTimeout(1000);
  check("R8 retry brings the series in", await p.evaluate(() => document.querySelectorAll("#tmRun .runs").length === 2));
  calls = [];
  await p.click('#tmTabs button[data-tt="overview"], #tmTabs button:first-child'); await p.waitForTimeout(500);
  check("R9 Overview tab does not fetch playoffs", calls.length === 0);
  const ph = await (await b.newContext({ viewport: { width: 390, height: 800 }, hasTouch: true })).newPage();
  ph.on("pageerror", e => errs.push(e.message)); await ph.route("**/stars/sync", r => r.abort());
  await ph.route("**/team/*/playoffs*", r => r.fulfill({ contentType: "application/json", body: JSON.stringify(RUN) }));
  await ph.goto(BASE + "/#team-BOS-history"); await ph.waitForTimeout(2200);
  check("R10 no sideways scroll on a phone", await ph.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  check("R11 no page errors", errs.length === 0, errs.join("|").slice(0, 200));
  await b.close(); process.exit(fails ? 1 : 0);
})();
