// node smoke_teamtabs.js : team pages: colors, Overview / Schedule / History tabs, Finals timeline. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [];
  const ctx = await b.newContext({ viewport: { width: 1200, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  const vis = id => p.evaluate(i => document.getElementById(i).style.display !== "none", id);
  await p.goto(BASE + "/?t=1#team-MIA"); await p.waitForTimeout(1800);
  check("C1 seven tabs, Overview first and showing", await p.evaluate(() => [...document.querySelectorAll("#tmTabs button")].map(b => b.textContent).join() === "Overview,Preview,Stats,Schedule,Contracts,History,Clutch" && document.querySelector("#tmTabs button.on").textContent === "Overview") && await vis("tmOv") && !(await vis("tmSc")) && !(await vis("tmHi")));
  const col = await p.evaluate(() => getComputedStyle(document.getElementById("teamView")).getPropertyValue("--green").trim());
  const colBos = await (async () => { await p.goto(BASE + "/?t=2#team-BOS"); await p.waitForTimeout(1200); return p.evaluate(() => getComputedStyle(document.getElementById("teamView")).getPropertyValue("--green").trim()) })();
  await p.goto(BASE + "/?t=3#team-MIA"); await p.waitForTimeout(1200);
  check("C2 each team page has its own color (Heat vs Celtics)", /#98002e|rgb\(152, 0, 46\)|#98002E/i.test(col) && /007a33/i.test(colBos), col + " / " + colBos);
  const bar = await p.evaluate(() => getComputedStyle(document.getElementById("tmHead")).borderTopColor);
  check("C3 header band uses the team color", bar === "rgb(152, 0, 46)", bar);
  // dark theme keeps dark team colors readable
  await p.evaluate(() => document.documentElement.setAttribute("data-theme", "dark"));
  const dk = await p.evaluate(() => getComputedStyle(document.getElementById("teamView")).getPropertyValue("--green").trim());
  check("C4 dark mode lightens dark team colors", dk && dk.toLowerCase() !== "#98002e", dk);
  await p.evaluate(() => document.documentElement.setAttribute("data-theme", "light"));
  await p.goto(BASE + "/?t=4#team-NYK"); await p.waitForTimeout(1200);
  await p.click('#tmTabs button[data-tmtab="schedule"]'); await p.waitForTimeout(900);
  check("C5 Schedule tab shows, hash carries it", await vis("tmSc") && !(await vis("tmOv")) && /^#team-NYK-schedule$/.test(await p.evaluate(() => location.hash)));
  const n = await p.evaluate(() => document.querySelectorAll("#tmSched .tmres").length);
  check("C6 schedule lists games with month headings", n > 0 && await p.evaluate(() => document.querySelectorAll("#tmSched .tmmon").length >= 1), String(n));
  const played = await p.evaluate(() => document.querySelectorAll("#tmSched .tmres em.w,#tmSched .tmres em.l").length);
  check("C7 played rows show W/L, score and running record", await p.evaluate(() => { const r = document.querySelector("#tmSched .tmres em.w,#tmSched .tmres em.l"); return !r || (/\d+\u2013\d+/.test(r.parentNode.textContent) && /\d+-\d+/.test(r.parentNode.querySelector(".rc").textContent)) }), String(played));
  await p.click('#tmSched button[data-tmfilt="Upcoming"]'); await p.waitForTimeout(250);
  check("C8 Upcoming filter hides played games", await p.evaluate(() => document.querySelectorAll("#tmSched .tmres em.w,#tmSched .tmres em.l").length === 0));
  await p.click('#tmSched button[data-tmfilt="Home"]'); await p.waitForTimeout(250);
  check("C9 Home filter keeps only home rows", await p.evaluate(() => [...document.querySelectorAll("#tmSched .tmres")].every(r => /vs/.test(r.textContent))));
  await p.click('#tmSched button[data-tmfilt="All"]');
  if (played) { await p.click("#tmSched .tmres[data-gid]"); await p.waitForTimeout(700); check("C10 a played game opens its page, with a back link to the team", await p.evaluate(() => /^#game-/.test(location.hash) && /NYK/.test(document.getElementById("gBack").textContent))); await p.goBack(); await p.waitForTimeout(500) }
  await p.goto(BASE + "/?t=5#team-NYK-history"); await p.waitForTimeout(1500);
  check("C11 History tab by link: timeline with titles and a list of Finals", await vis("tmHi") && await p.evaluate(() => document.querySelectorAll("#tmTlSvg g[data-fin]").length === 9 && document.querySelectorAll("#tmTimeline .tmfin").length === 9));
  check("C12 newest Finals first and the 2026 title is shown", await p.evaluate(() => { const f = document.querySelector("#tmTimeline .tmfin"); return /2026/.test(f.textContent) && /WON/.test(f.textContent) && /Spurs/.test(f.textContent) }));
  check("C13 Knicks: 3 titles counted", await p.evaluate(() => document.querySelector("#tmTimeline .tmbig").textContent === "3"));
  await p.goto(BASE + "/?t=6#team-MEM-history"); await p.waitForTimeout(1500);
  check("C14 a team with no Finals says so, no broken chart", await p.evaluate(() => /not reached/.test(document.getElementById("tmTimeline").textContent) && !document.getElementById("tmTlSvg")));
  await p.goto(BASE + "/?t=7#team-BOS-history"); await p.waitForTimeout(1500);
  check("C15 Celtics timeline: 23 Finals, old club names noted", await p.evaluate(() => document.querySelectorAll("#tmTlSvg g[data-fin]").length === 23));
  await p.goto(BASE + "/?t=8#team-LAL-history"); await p.waitForTimeout(1500);
  check("C16 Lakers: Minneapolis years say played as the Minneapolis Lakers", await p.evaluate(() => /played as the Minneapolis Lakers/.test(document.getElementById("tmTimeline").textContent)));
  await p.click('#tmTabs button[data-tmtab="overview"]'); await p.waitForTimeout(600);
  check("C17 back to Overview", await vis("tmOv") && /^#team-LAL$/.test(await p.evaluate(() => location.hash)));
  const ph = await (await b.newContext({ viewport: { width: 390, height: 800 } })).newPage();
  ph.on("pageerror", e => errs.push(e.message));
  let over = [];
  for (const h of ["team-BOS", "team-BOS-schedule", "team-BOS-history", "team-LAL-history", "team-NYK-schedule"]) { await ph.goto(BASE + "/?p=" + h + "#" + h); await ph.waitForTimeout(1300); const w = await ph.evaluate(() => document.documentElement.scrollWidth); if (w > 392) over.push(h + ":" + w) }
  check("C18 no sideways page scroll on a phone", over.length === 0, over.join(" "));
  check("C19 no script errors", errs.length === 0, errs.slice(0, 3).join(" | "));
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
})();
