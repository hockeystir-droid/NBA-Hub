// node smoke_profile.js : player page profile: bio, honors, career chart/table, teams, college. /player/ID/profile is mocked. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
const L = (season, team, gp, pts, extra = {}) => ({ season, team, age: 22, gp, gs: gp, min: 30, pts, reb: 5, ast: 3, stl: 1, blk: .5, tov: 2, fg: 45.5, fg3: 33.3, ft: 75, ts: 57, ...extra });
const PROFILE = {
  bio: { name: "Mock Player", born: "1998-03-03", age: 28, school: "Duke", country: "USA", height: "6-8", weight: "210", jersey: "0", position: "Forward", team: "BOS", team_name: "Boston Celtics", from: 2017, to: 2026, exp: 9, draft: { year: 2017, round: 1, pick: 3 }, active: true },
  honors: [{ name: "NBA Champion", n: 1, seasons: ["2023-24"] }, { name: "All-Star", n: 5, seasons: [] }],
  regular: [L("2017-18", "BOS", 80, 14), L("2018-19", "TOT", 60, 17), L("2018-19", "LAL", 20, 10), L("2018-19", "BOS", 40, 20), L("2019-20", "BOS", 70, 25)],
  playoffs: [L("2018-19", "BOS", 9, 18)],
  career: { regular: L("", "", 270, 19), playoffs: L("", "", 9, 18) },
  college: { school: "Duke", seasons: [{ ...L("2016-17", null, 35, 16.8), school: "Duke", age: 19 }], career: L("", null, 35, 16.8) },
};
(async () => {
  const b = await chromium.launch(), errs = [];
  const ctx = await b.newContext({ viewport: { width: 1200, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  let calls = [], mode = "ok";
  await ctx.route("**/stars/sync", r => r.abort());
  await ctx.route("**/player/*/profile", r => { calls.push(r.request().url()); mode === "ok" ? r.fulfill({ contentType: "application/json", body: JSON.stringify(PROFILE) }) : r.fulfill({ contentType: "application/json", body: "{}" }); });
  await p.goto(BASE + "/#stats"); await p.waitForTimeout(1800);
  const cel = await p.evaluate(() => String(PLAYERS[0].id)), lg = await p.evaluate(() => String((LEAGUE.find(a => !PLAYERS.some(x => String(x.id) === String(a.pid))) || {}).pid));
  await p.evaluate(x => { location.hash = "player-" + x }, cel); await p.waitForTimeout(1200);
  const txt = id => p.evaluate(i => document.getElementById(i).textContent.replace(/\s+/g, " "), id);
  check("F1 profile requested once for the player", calls.length === 1 && calls[0].includes("/player/" + cel + "/profile"), calls.join());
  const bio = await txt("pBio");
  check("F2 bio shows draft, height, country, college, experience", /2017 · Round 1, Pick 3/.test(bio) && /6-8/.test(bio) && /USA/.test(bio) && /Duke/.test(bio) && /9 seasons/.test(bio) && /28 \(1998-03-03\)/.test(bio), bio.slice(0, 200));
  check("F3 honors chips", /5×/.test(bio) && /All-Star/.test(bio) && /NBA Champion/.test(bio));
  check("F4 tabs: This season, Career, College; season tab is first and shows the game-day content", await p.evaluate(() => [...document.querySelectorAll("#pTabs button")].map(x => x.textContent).join() === "This season,Career,College" && document.getElementById("pSeasonWrap").style.display !== "none" && document.getElementById("pCareerWrap").style.display === "none"));
  await p.click('#pTabs button[data-pt="career"]'); await p.waitForTimeout(300);
  const car = await txt("pCareer");
  check("F5 career tab: career averages, regular season rows and traded-season TOT row", /Career averages/.test(car) && await p.evaluate(() => document.querySelectorAll("#pCareer tbody tr").length === 6 && document.querySelectorAll("#pCareer tbody tr.sub").length === 2 && document.querySelectorAll("#pCareer tbody tr.tot").length === 1));
  check("F6 team stints in order (BOS, LAL, BOS)", await p.evaluate(() => [...document.querySelectorAll("#pCareer .pstint > span:last-child > b")].map(x => x.textContent).join() === "BOS,LAL,BOS"));
  check("F7 chart has one bar per season (TOT only for the traded year) and highlights the best", await p.evaluate(() => document.querySelectorAll("#pCareer .pchart rect").length === 3 && /gold/.test([...document.querySelectorAll("#pCareer .pchart rect")].pop().getAttribute("style"))));
  await p.click('#pfMetric button[data-m="reb"]'); await p.waitForTimeout(200);
  check("F8 metric chips redraw the chart", await p.evaluate(() => document.querySelector("#pfMetric button.on").dataset.m === "reb" && /reb by season/.test(document.querySelector("#pCareer svg").getAttribute("aria-label"))));
  await p.click('#pfPo button[data-po="1"]'); await p.waitForTimeout(200);
  check("F9 playoffs toggle shows the playoff rows", await p.evaluate(() => document.querySelectorAll("#pCareer tbody tr").length === 2 && /playoffs/.test(document.getElementById("pCareer").textContent)));
  await p.click('#pTabs button[data-pt="college"]'); await p.waitForTimeout(300);
  const col = await txt("pCollege");
  check("F10 college tab: school, season row and career averages", /Duke/.test(col) && /16\.8/.test(col) && /College career averages/.test(col) && await p.evaluate(() => document.querySelectorAll("#pCollege tbody tr").length === 2));
  await p.click('#pTabs button[data-pt="season"]'); await p.waitForTimeout(200);
  check("F11 back on This season the old content shows, with no duplicate name row", await p.evaluate(() => getComputedStyle(document.getElementById("pLog").parentNode).display !== "none" && getComputedStyle(document.querySelector("#pHead>div:first-child")).display === "none"));
  // league player
  calls = [];
  await p.evaluate(x => { location.hash = "player-" + x }, lg); await p.waitForTimeout(1200);
  check("F12 a non-Celtic loads their own profile and starts on This season", calls.length === 1 && calls[0].includes("/player/" + lg + "/") && await p.evaluate(() => document.querySelector("#pTabs button.on").dataset.pt === "season" && /all NBA games/.test(document.getElementById("pHead").textContent)));
  // no data from the server
  mode = "empty"; calls = [];
  await p.evaluate(x => { location.hash = "player-" + x }, lg === cel ? "1" : cel); await p.waitForTimeout(100);
  await p.goto(BASE + "/?x=1#player-" + cel); await p.waitForTimeout(1800);
  check("F13 direct load of a player URL fetches the profile", calls.length === 1);
  check("F14 server has nothing -> friendly note and retry, page still works", /could not be loaded/.test(await txt("pBio")) && await p.evaluate(() => !!document.getElementById("pfRetry") && document.getElementById("pSeasonWrap").style.display !== "none"));
  mode = "ok"; await p.click("#pfRetry"); await p.waitForTimeout(800);
  check("F15 retry brings the profile in", /Duke/.test(await txt("pBio")));
  // phone
  const ph = await (await b.newContext({ viewport: { width: 390, height: 800 }, hasTouch: true })).newPage();
  ph.on("pageerror", e => errs.push(e.message));
  await ph.route("**/player/*/profile", r => r.fulfill({ contentType: "application/json", body: JSON.stringify(PROFILE) })); await ph.route("**/stars/sync", r => r.abort());
  await ph.goto(BASE + "/#player-" + cel); await ph.waitForTimeout(1800);
  await ph.click('#pTabs button[data-pt="career"]'); await ph.waitForTimeout(300);
  check("F16 no sideways page scroll on a phone (tables and chart scroll inside their card)", await ph.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  check("F17 no page errors", errs.length === 0, errs.join("|").slice(0, 200));
  await b.close(); process.exit(fails ? 1 : 0);
})();
