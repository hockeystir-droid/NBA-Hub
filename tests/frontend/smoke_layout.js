// node smoke_layout.js : Stats tabs + inline options, filter chips, grouped chart types, left rail. Server on :8765 (see README).
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1300, height: 900 } });
  const errs = []; p.on("pageerror", e => errs.push(e.message));
  const vis = sel => p.evaluate(s => { const e = document.querySelector(s); return !!e && e.offsetParent !== null }, sel);
  const txt = sel => p.evaluate(s => [...document.querySelectorAll(s)].map(e => e.textContent.trim()), sel);
  await p.goto(BASE + "/#stats"); await p.waitForTimeout(2000);

  // ---- Stats: tabs and inline options
  check("L1 Stats opens on the Table tab", await vis("#stTblCard") && !(await vis("#stScatter")), (await txt("#stTabs button")).join("|"));
  check("L2 Show as and Columns sit on the page (not in the Filters sheet)", await vis('#statsView button[data-s="mode"]') && await vis('#statsView button[data-s="preset"]') && !(await p.$("#fsheet #stCtl")));
  check("L3 Filters sheet for Stats has no Table tab", await p.evaluate(() => { CUR = "stats"; fShow("games"); const n = document.querySelectorAll("#fTabs button").length; return n === 0 }));
  await p.click('#statsView button[data-s="mode"][data-v="Per 75"]'); await p.waitForTimeout(200);
  check("L4 Show as changes the table", (await txt("#stNote"))[0].length > 0 && await p.evaluate(() => ST2.mode === "Per 75"));
  await p.click("summary:has-text('More options')"); await p.waitForTimeout(150);
  await p.click('#statsView button[data-s="pos"][data-v="G"]'); await p.waitForTimeout(200);
  check("L5 More options stays open after choosing something", await p.evaluate(() => document.querySelector("details.stmore").open));
  check("L6 position filter applies (guards only)", await p.evaluate(() => [...document.querySelectorAll("#stTbl tbody tr small")].every(s => s.textContent.trim() === "G")));
  await p.click('#statsView button[data-s="pos"][data-v="All"]');
  await p.click('#stTabs button[data-st="Scatter"]'); await p.waitForTimeout(300);
  check("L7 Scatter tab shows the chart and hides the table", await vis("#stScatter") && !(await vis("#stTblCard")) && await p.evaluate(() => document.querySelectorAll("#stScatter circle").length > 10));
  check("L8 Columns and shading options are hidden on Scatter", !(await vis('#statsView button[data-s="preset"]')));
  check("L9 tab is kept in the link", await p.evaluate(() => DL.stab.get() === "scatter"));
  check("L10 link restores the tab", await p.evaluate(() => { ST2.tab = "Table"; return DL.stab.set("scatter") && ST2.tab === "Scatter" && !DL.stab.set("bogus") }));
  await p.click('#stTabs button[data-st="Table"]');

  // ---- filter chips
  await p.goto(BASE + "/#shots"); await p.waitForTimeout(2000);
  check("L11 no filters: no Clear all", !(await p.$("#fChips .fclear")));
  await p.evaluate(() => { GF.venue = "Home"; GF.last = 10; gChanged() }); await p.waitForTimeout(300);
  const chips = await txt("#fChips .fchip");
  check("L12 filters show as highlighted chips with Clear all", chips.some(c => /Last 10/.test(c)) && chips.some(c => /Home/.test(c)) && chips.some(c => /Clear all/.test(c)) && await p.evaluate(() => document.querySelectorAll("#fChips .fchip.act").length >= 3), chips.join("|"));
  await p.click('#fChips [data-clear="venue"]'); await p.waitForTimeout(200);
  check("L13 a chip's X removes just that filter", await p.evaluate(() => GF.venue === "All" && GF.last === 10));
  await p.evaluate(() => { GF.venue = "Away"; gChanged() }); await p.click("#fChips .fclear"); await p.waitForTimeout(200);
  check("L14 Clear all resets every filter", await p.evaluate(() => GF.venue === "All" && GF.last === 0 && !document.querySelector("#fChips .fclear")));
  check("L15 filter bar is sticky", await p.evaluate(() => getComputedStyle(document.getElementById("fbar")).position === "sticky"));

  // ---- grouped chart types
  check("L16 four chart groups", (await txt("#vgroup button")).join("|") === "Where|How well|When|Who");
  check("L17 Where group shows nine views", (await txt("#view button")).join("|") === "Heat map|Zones|Topographic|Radial|Lasso|Distance|Dashboard|Share|Defense");
  await p.click('#view button:has-text("Topographic")'); await p.waitForTimeout(500);
  await p.click('#vgroup button:has-text("When")'); await p.waitForTimeout(400);
  check("L18 When shows its seven views and selects the first", (await txt("#view button")).join("|") === "Quarters|Clock|Rolling|By game|Hot hand|Heat check|Replay" && await p.evaluate(() => S.view === "Quarters"));
  await p.click('#vgroup button:has-text("Where")'); await p.waitForTimeout(500);
  check("L19 going back to Where remembers Topographic", await p.evaluate(() => S.view === "Topographic"));
  const seen = [];
  for (const g of ["Where", "When", "Who"]) { await p.click(`#vgroup button:has-text("${g}")`); for (const v of await txt("#view button")) { await p.click(`#view button:has-text("${v}")`); await p.waitForTimeout(250); seen.push(await p.evaluate(() => S.view)); } }
  check("L20 every view in the three groups is reachable", new Set(seen).size === 21, seen.join(","));
  check("L21 the group follows a deep link to a hidden view", await p.evaluate(() => { S.view = "Passes"; ui(); return [...document.querySelectorAll("#vgroup button.on")].map(b => b.textContent).join() === "Who" }));
  await p.evaluate(() => { S.view = "Heat map"; ui() });

  // ---- left rail on wide screens, normal flow on phones
  const rail = await p.evaluate(() => { const o = document.getElementById("opts"), c = document.getElementById("courtCard"); const a = o.getBoundingClientRect(), d = c.getBoundingClientRect(); return { left: a.right <= d.left + 1, sticky: getComputedStyle(o).position === "sticky", w: Math.round(a.width) } });
  check("L22 wide screens: controls sit in a left rail beside the court", rail.left && rail.sticky && rail.w < 320, JSON.stringify(rail));
  await p.setViewportSize({ width: 390, height: 860 }); await p.waitForTimeout(300);
  const mob = await p.evaluate(() => { const o = document.getElementById("opts").getBoundingClientRect(), c = document.getElementById("courtCard").getBoundingClientRect(); return { above: o.bottom <= c.top + 1, noScroll: document.documentElement.scrollWidth <= innerWidth + 1 } });
  check("L23 phones: controls stack above the chart, no sideways scroll", mob.above && mob.noScroll, JSON.stringify(mob));
  check("L24 no script errors", errs.length === 0, errs.join("; "));
  await b.close(); console.log(fails ? `\n${fails} FAILED` : "\nALL PASSED"); process.exit(fails ? 1 : 0);
})();
