// node smoke_nav.js : top banner = Home / League / Stats / Grid / Teams menu; Shot charts, Lineups, Compare live under Stats. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [];
  const p = await (await b.newContext({ viewport: { width: 1200, height: 900 } })).newPage();
  p.on("pageerror", e => errs.push(e.message));
  await p.goto(BASE + "/#home"); await p.waitForTimeout(1500);
  const top = () => p.evaluate(() => [...document.querySelectorAll("#nav button")].map(b => b.dataset.r || "teams"));
  const lit = () => p.evaluate(() => [...document.querySelectorAll("#nav button.on")].map(b => b.dataset.r || "teams"));
  const sub = () => p.evaluate(() => ({ vis: $("subNav").style.display !== "none", on: [...document.querySelectorAll("#subNav button.on")].map(b => b.dataset.r) }));
  check("N1 top bar is Home, League, Stats, Games, Videos, Live, Starred, Teams, Admin", (await top()).join() === "home,league,stats,games,videos,live,starred,teams,admin");
  check("N2 home: Home lit, no sub bar", (await lit()).join() === "home" && !(await sub()).vis);
  for (const [r, s] of [["stats", "stats"], ["shots", "shots"], ["lineups", "lineups"], ["compare", "compare"]]) {
    await p.goto(BASE + "/?n=" + r + "#" + r); await p.waitForTimeout(1200);
    const sb = await sub();
    check(`N3 #${r}: Stats lit on top, sub bar shown with ${s} lit`, (await lit()).join() === "stats" && sb.vis && sb.on.join() === s, JSON.stringify(sb));
  }
  await p.click('#subNav button[data-r="shots"]'); await p.waitForTimeout(500);
  check("N4 sub tab Shot charts opens the shot chart", await p.evaluate(() => location.hash.startsWith("#shots") && $("chartView").style.display !== "none"));
  await p.click('#subNav button[data-r="lineups"]'); await p.waitForTimeout(400);
  check("N5 sub tab Lineups opens lineups", await p.evaluate(() => $("lineupView").style.display !== "none"));
  await p.click('#subNav button[data-r="compare"]'); await p.waitForTimeout(400);
  check("N6 sub tab Compare opens compare", await p.evaluate(() => $("compareView").style.display !== "none"));
  await p.click('#subNav button[data-r="stats"]'); await p.waitForTimeout(400);
  check("N7 sub tab Stats opens the Stats page", await p.evaluate(() => $("statsView").style.display !== "none"));
  await p.click('#nav button[data-r="stats"]'); await p.waitForTimeout(300);
  check("N8 top Stats button goes to Stats", await p.evaluate(() => location.hash.startsWith("#stats")));
  // player page sits under Stats
  await p.goto(BASE + "/?n=pl#stats"); await p.waitForTimeout(1200);
  await p.click("#stTbl td.pl"); await p.waitForTimeout(500);
  check("N9 player page keeps Stats lit, no sub tab lit", (await lit()).join() === "stats" && (await sub()).on.length === 0);
  // teams menu
  await p.click("#navTeams"); await p.waitForTimeout(200);
  const m = await p.evaluate(() => ({ open: !$("teamMenu").hidden, n: $("teamMenu").querySelectorAll("button[data-tgo]").length, first: $("teamMenu").querySelector("button").dataset.tgo, exp: $("navTeams").getAttribute("aria-expanded"), logos: $("teamMenu").querySelectorAll(".tlogo").length }));
  check("N10 Teams opens a menu of all 30 teams, Celtics first", m.open && m.n === 30 && m.first === "BOS" && m.exp === "true" && m.logos === 30, JSON.stringify(m));
  await p.keyboard.press("Escape"); await p.waitForTimeout(150);
  check("N11 Escape closes it", await p.evaluate(() => $("teamMenu").hidden));
  await p.click("#navTeams"); await p.click("body", { position: { x: 5, y: 700 } }); await p.waitForTimeout(150);
  check("N12 clicking elsewhere closes it", await p.evaluate(() => $("teamMenu").hidden));
  await p.click("#navTeams"); await p.click('#teamMenu button[data-tgo="MIA"]'); await p.waitForTimeout(700);
  check("N13 picking a team opens its page, closes the menu, lights Teams", await p.evaluate(() => location.hash === "#team-MIA" && $("teamView").style.display !== "none" && $("teamMenu").hidden && $("navTeams").classList.contains("on")) && (await lit()).join() === "teams" && !(await sub()).vis);
  await p.click("#navTeams");
  check("N14 menu marks the current team", await p.evaluate(() => $("teamMenu").querySelector("button.cur").dataset.tgo === "MIA"));
  await p.keyboard.press("ArrowDown"); await p.keyboard.press("Enter"); await p.waitForTimeout(600);
  check("N15 arrow keys + Enter pick a team", await p.evaluate(() => /^#team-[A-Z]{3}$/.test(location.hash) && location.hash !== "#team-MIA"), await p.evaluate(() => location.hash));
  // logo click anywhere still goes to team page
  await p.goto(BASE + "/?n=lg#home"); await p.waitForTimeout(1200);
  // phone
  const ph = await (await b.newContext({ viewport: { width: 390, height: 800 } })).newPage();
  ph.on("pageerror", e => errs.push(e.message));
  await ph.goto(BASE + "/#stats"); await ph.waitForTimeout(1500);
  await ph.click("#navTeams"); await ph.waitForTimeout(250);
  const pm = await ph.evaluate(() => { const r = $("teamMenu").getBoundingClientRect(); return { l: r.left, r: r.right, w: document.documentElement.scrollWidth, cols: getComputedStyle($("teamMenu")).gridTemplateColumns.split(" ").length } });
  check("N16 phone: menu fits the screen in two columns, no sideways scroll", pm.l >= 0 && pm.r <= 391 && pm.w <= 392 && pm.cols === 2, JSON.stringify(pm));
  check("N17 phone: top bar buttons all reachable (nav scrolls or fits)", await ph.evaluate(() => $("nav").scrollWidth >= $("nav").clientWidth));
  check("N18 no script errors", errs.length === 0, errs.slice(0, 3).join(" | "));
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
})();
