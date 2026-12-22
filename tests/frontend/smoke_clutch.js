// node smoke_clutch.js : Clutch tab on the team page (endpoint mocked). Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
const D = { team_code: "BOS", tracked: true, games_played: 20, team: { games: 6, w: 4, l: 2, pf: 41, pa: 33, net: 8 },
  players: [{ id: 1628369, name: "J. Tatum", gp: 6, pts: 18, fgm: 6, fga: 12, tpm: 2, tpa: 5, ftm: 4, fta: 4, reb: 3, tov: 1 }, { id: 1627759, name: "J. Brown", gp: 5, pts: 9, fgm: 3, fga: 8, tpm: 1, tpa: 3, ftm: 2, fta: 2, reb: 2, tov: 2 }] };
(async () => {
  const b = await chromium.launch(), errs = [], ctx = await b.newContext({ viewport: { width: 1200, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  let calls = [], mode = "ok";
  await ctx.route("**/stars/sync", r => r.abort());
  await ctx.route("**/clutch*", r => { calls.push(r.request().url()); mode === "fail" ? r.fulfill({ status: 500, body: "x" }) : mode === "untracked" ? r.fulfill({ contentType: "application/json", body: JSON.stringify({ tracked: false, games_played: 0, team: { games: 0, w: 0, l: 0, pf: 0, pa: 0, net: 0 }, players: [] }) }) : mode === "none" ? r.fulfill({ contentType: "application/json", body: JSON.stringify({ ...D, team: { games: 0, w: 0, l: 0, pf: 0, pa: 0, net: 0 }, players: [] }) }) : r.fulfill({ contentType: "application/json", body: JSON.stringify(D) }); });
  await p.goto(BASE + "/#team-BOS"); await p.waitForTimeout(1800);
  check("K1 the team page has a Clutch tab last", await p.evaluate(() => [...document.querySelectorAll("#tmTabs button")].map(b => b.textContent).join() === "Overview,Preview,Stats,Schedule,Contracts,History,Clutch"));
  check("K2 Overview does not fetch clutch stats", calls.length === 0);
  await p.click('#tmTabs button[data-tmtab="clutch"]'); await p.waitForTimeout(1200);
  check("K3 the tab opens at #team-BOS-clutch and asks the server once", (await p.evaluate(() => location.hash)).startsWith("#team-BOS-clutch") && calls.length === 1 && /team=BOS/.test(calls[0]), calls.join());
  const t = await p.evaluate(() => document.getElementById("tmClutch").textContent.replace(/\s+/g, " "));
  check("K4 tiles: games, record, points for/against, net", /Clutch games/.test(t) && /4.2/.test(t) && /41/.test(t) && /33/.test(t) && /\+8/.test(t), t.slice(0, 160));
  check("K5 player rows with shooting lines, linking to the player page", await p.evaluate(() => document.querySelectorAll("#tmClutch tbody tr").length === 2 && !!document.querySelector('#tmClutch a[href="#player-1628369"]')) && /6-12/.test(t) && /50%/.test(t));
  check("K6 the definition of clutch time is shown", /last 5 minutes/.test(t) && /within 5/.test(t));
  check("K7 other sections are hidden on this tab", await p.evaluate(() => getComputedStyle(document.getElementById("tmOv")).display === "none" && getComputedStyle(document.getElementById("tmCl")).display !== "none"));
  mode = "untracked"; await p.goto(BASE + "/?k=1#team-MIA-clutch"); await p.waitForTimeout(1500);
  check("K8 an untracked team says play-by-play is not stored", /not stored on this server/.test(await p.evaluate(() => document.getElementById("tmClutch").textContent)));
  mode = "none"; await p.goto(BASE + "/?k=2#team-CHI-clutch"); await p.waitForTimeout(1500);
  check("K9 tracked but no clutch situations yet", /have not had a clutch situation/.test(await p.evaluate(() => document.getElementById("tmClutch").textContent)));
  mode = "fail"; await p.goto(BASE + "/?k=3#team-NYK-clutch"); await p.waitForTimeout(1500);
  check("K10 error: note with Try again, and retry works", await p.evaluate(() => !!document.getElementById("tmClRetry")));
  mode = "ok"; await p.click("#tmClRetry"); await p.waitForTimeout(1000);
  check("K11 retry brings the table in", await p.evaluate(() => document.querySelectorAll("#tmClutch tbody tr").length === 2));
  calls = []; await p.goto(BASE + "/?k=4#team-BOS-clutch?ts=2018-19"); await p.waitForTimeout(1500);
  check("K12 a past season is requested by the season picker", calls.some(u => /season=2018-19/.test(u)), calls.join());
  const ph = await (await b.newContext({ viewport: { width: 390, height: 800 }, hasTouch: true })).newPage(); ph.on("pageerror", e => errs.push(e.message));
  await ph.route("**/stars/sync", r => r.abort()); await ph.route("**/clutch*", r => r.fulfill({ contentType: "application/json", body: JSON.stringify(D) }));
  await ph.goto(BASE + "/#team-BOS-clutch"); await ph.waitForTimeout(1800);
  check("K13 phone: no sideways scroll", await ph.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  check("K14 no page errors", errs.length === 0, errs.join("|").slice(0, 200));
  await b.close(); process.exit(fails ? 1 : 0);
})();
