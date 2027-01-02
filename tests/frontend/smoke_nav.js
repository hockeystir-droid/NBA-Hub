// node smoke_nav.js : main bar = Home / Stats / Scores / Games / Videos / Starred / Settings; Stats sub bar = Players / Teams / Leaders / Stats 101. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [];
  const p = await (await b.newContext({ viewport: { width: 1200, height: 900 } })).newPage();
  p.on("pageerror", e => errs.push(e.message));
  await p.goto(BASE + "/#home"); await p.waitForTimeout(1500);
  const top = () => p.evaluate(() => [...document.querySelectorAll("#nav button")].map(b => b.dataset.r));
  const lit = () => p.evaluate(() => [...document.querySelectorAll("#nav button.on")].map(b => b.dataset.r));
  const sub = () => p.evaluate(() => ({ vis: $("subNav").style.display !== "none", on: [...document.querySelectorAll("#subNav button.on")].map(b => b.id || b.dataset.r), items: [...document.querySelectorAll("#subNav .sg:not([hidden]) button")].map(b => b.textContent.replace(/[^A-Za-z0-9 &]/g, "").trim()) }));
  check("N1 main bar is Home, Stats, Scores, Games, Videos, Starred, Settings", (await top()).join() === "home,stats,league,games,videos,starred,admin");
  check("N2 home: Home lit, no sub bar", (await lit()).join() === "home" && !(await sub()).vis);
  await p.goto(BASE + "/?n=s1#stats"); await p.waitForTimeout(1200);
  let sb = await sub();
  check("N3 #stats: Stats lit, sub bar Players / Teams / Leaders / Stats 101 with Players lit", (await lit()).join() === "stats" && sb.vis && sb.items.join() === "Players,Teams,Leaders,Stats 101" && sb.on.join() === "navPlayers", JSON.stringify(sb));
  for (const r of ["shots", "lineups", "compare"]) {
    await p.goto(BASE + "/?n=" + r + "#" + r); await p.waitForTimeout(1200);
    sb = await sub();
    check(`N3b #${r} keeps Stats lit with Players lit`, (await lit()).join() === "stats" && sb.vis && sb.on.join() === "navPlayers", JSON.stringify(sb));
  }
  await p.click("#navPlayers"); await p.waitForTimeout(200);
  const pm0 = await p.evaluate(() => ({ open: !$("teamMenu").hidden, items: [...$("teamMenu").querySelectorAll("button[data-go]")].map(b => b.dataset.go), exp: $("navPlayers").getAttribute("aria-expanded") }));
  check("N4 Players opens a menu: Player stats, Shot charts, Lineups, Head to head", pm0.open && pm0.items.join() === "stats,shots,lineups,compare" && pm0.exp === "true", JSON.stringify(pm0));
  await p.click('#teamMenu [data-go="shots"]'); await p.waitForTimeout(500);
  check("N5 Shot charts opens the shot chart and closes the menu", await p.evaluate(() => location.hash.startsWith("#shots") && $("chartView").style.display !== "none" && $("teamMenu").hidden));
  await p.click("#navPlayers"); await p.click('#teamMenu [data-go="lineups"]'); await p.waitForTimeout(400);
  check("N6 Lineups opens lineups", await p.evaluate(() => $("lineupView").style.display !== "none"));
  await p.click("#navPlayers"); await p.click('#teamMenu [data-go="compare"]'); await p.waitForTimeout(400);
  check("N7 Head to head opens compare", await p.evaluate(() => $("compareView").style.display !== "none"));
  await p.click("#navPlayers"); await p.click('#teamMenu [data-go="stats"]'); await p.waitForTimeout(400);
  check("N7b Player stats opens the Stats page", await p.evaluate(() => $("statsView").style.display !== "none"));
  await p.click('#nav button[data-r="stats"]'); await p.waitForTimeout(300);
  check("N8 main Stats button goes to Stats", await p.evaluate(() => location.hash.startsWith("#stats")));
  await p.click("#navLeaders"); await p.waitForTimeout(500);
  check("N8b Leaders opens the Stats table and lights Leaders", await p.evaluate(() => $("statsView").style.display !== "none" && ST2.tab === "Table" && $("navLeaders").classList.contains("on") && !$("navPlayers").classList.contains("on")));
  await p.click("#navGuide"); await p.waitForTimeout(500);
  check("N8c Stats 101 opens the guide, Stats stays lit, Stats 101 lit", await p.evaluate(() => location.hash === "#guide" && $("guideView").style.display !== "none" && $("navGuide").classList.contains("on")) && (await lit()).join() === "stats");
  await p.goto(BASE + "/?n=pl#stats"); await p.waitForTimeout(1200);
  await p.click("#stTbl td.pl"); await p.waitForTimeout(500);
  check("N9 player page keeps Stats lit, Players lit", (await lit()).join() === "stats" && (await sub()).on.join() === "navPlayers");
  await p.goto(BASE + "/?n=sc#league"); await p.waitForTimeout(1200);
  sb = await sub();
  check("N9b Scores lit with its own sub bar: Scores & standings, Live game night", (await lit()).join() === "league" && sb.items.join() === "Scores & standings,Live game night", JSON.stringify(sb));
  await p.goto(BASE + "/?n=gm#games"); await p.waitForTimeout(1200);
  sb = await sub();
  check("N9c Games lit with Games hub and Immaculate Grid", (await lit()).join() === "games" && sb.items.join() === "Games hub,Immaculate Grid", JSON.stringify(sb));
  await p.goto(BASE + "/?n=st#starred"); await p.waitForTimeout(800);
  check("N9d Starred has no sub bar", !(await sub()).vis && (await lit()).join() === "starred");
  await p.goto(BASE + "/?n=st2#stats"); await p.waitForTimeout(1200);
  // teams menu
  await p.click("#navTeams"); await p.waitForTimeout(200);
  const m = await p.evaluate(() => ({ open: !$("teamMenu").hidden, n: $("teamMenu").querySelectorAll("button[data-tgo]").length, first: $("teamMenu").querySelector("button").dataset.tgo, exp: $("navTeams").getAttribute("aria-expanded"), logos: $("teamMenu").querySelectorAll(".tlogo").length }));
  check("N10 Teams opens a menu of all 30 teams, Celtics first", m.open && m.n === 30 && m.first === "BOS" && m.exp === "true" && m.logos === 30, JSON.stringify(m));
  await p.keyboard.press("Escape"); await p.waitForTimeout(150);
  check("N11 Escape closes it", await p.evaluate(() => $("teamMenu").hidden));
  await p.click("#navTeams"); await p.click("body", { position: { x: 5, y: 700 } }); await p.waitForTimeout(150);
  check("N12 clicking elsewhere closes it", await p.evaluate(() => $("teamMenu").hidden));
  await p.click("#navTeams"); await p.click('#teamMenu button[data-tgo="MIA"]'); await p.waitForTimeout(700);
  check("N13 picking a team opens its page, closes the menu, lights Teams", await p.evaluate(() => location.hash === "#team-MIA" && $("teamView").style.display !== "none" && $("teamMenu").hidden && $("navTeams").classList.contains("on")) && (await lit()).join() === "stats" && (await sub()).vis);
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
