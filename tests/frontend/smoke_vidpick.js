// node smoke_vidpick.js : Videos page team + player picker (team select, Tatum by default, tick players from the roster, Whole team). Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [];
  const ctx = await b.newContext({ viewport: { width: 1200, height: 900 } });
  const p = await ctx.newPage(); p.on("pageerror", e => errs.push(e.message));
  await p.goto(BASE + "/?vp=1#videos"); await p.waitForTimeout(2000);
  const card = "#videosView .vdCard[data-vk=\"ridgeline\"]";
  const chips = () => p.evaluate(c => [...document.querySelectorAll(c + " .vdPk .vdChip")].map(x => x.firstChild.textContent.trim()), card);
  const team = () => p.evaluate(c => document.querySelector(c + ' select[data-vd="team"]').value, card);
  check("K1 defaults: Celtics and Jayson Tatum", (await team()) === "BOS" && (await chips()).join() === "Jayson Tatum", (await chips()).join());
  const list = await p.evaluate(c => [...document.querySelectorAll(c + " .vdCk span")].map(x => x.textContent), card);
  check("K2 the roster shows as a checklist with Celtics players", list.length >= 3, list.slice(0, 5).join());
  const who = list.find(n => n !== "Jayson Tatum") || list[0];
  await p.check(`${card} .vdCk input[data-vdck="${who}"]`); await p.waitForTimeout(150);
  check("K3 ticking a player adds a chip", (await chips()).includes(who), (await chips()).join());
  await p.uncheck(`${card} .vdCk input[data-vdck="${who}"]`); await p.waitForTimeout(150);
  check("K4 unticking removes it", !(await chips()).includes(who));
  await p.click(`${card} .vdWhole`); await p.waitForTimeout(200);
  check("K5 Whole team clears the players and lights up", (await chips()).length === 0 && await p.evaluate(c => document.querySelector(c + " .vdWhole").classList.contains("on"), card));
  await p.selectOption(`${card} select[data-vd="team"]`, "MIA"); await p.waitForTimeout(400);
  const l2 = await p.evaluate(c => [...document.querySelectorAll(c + " .vdCk span")].map(x => x.textContent), card);
  check("K6 changing team swaps the checklist to that roster", l2.length >= 1 && l2.join() !== list.join() && (await team()) === "MIA", l2.slice(0, 3).join());
  if (l2[0]) { await p.check(`${card} .vdCk input[data-vdck="${l2[0]}"]`); await p.waitForTimeout(150); }
  check("K7 ticking on the new team works", (await chips()).length === 1);
  await p.selectOption(`${card} select[data-vd="team"]`, "BOS"); await p.waitForTimeout(300);
  check("K8 switching team goes back to whole team", (await chips()).length === 0);
  // max guard: comet takes up to 6
  const cm = "#videosView .vdCard[data-vk=\"comet\"]";
  const nb = await p.evaluate(c => { const bs = [...document.querySelectorAll(c + " .vdCk input")]; bs.forEach(x => { if (!x.checked) x.click(); }); return bs.length; }, cm);
  const boxes = { length: nb };
  const n6 = await p.evaluate(c => document.querySelectorAll(c + " .vdPk .vdChip").length, cm);
  check("K9 the limit is respected and a message shown", n6 <= 6 && (boxes.length <= 6 || /most this video can show/.test(await p.evaluate(c => document.querySelector(c + " .vdRosNote").textContent, cm))), String(n6));
  await p.reload(); await p.waitForTimeout(1800);
  check("K10 choices are remembered after a reload", (await p.evaluate(c => document.querySelectorAll(c + " .vdPk .vdChip").length, cm)) === n6);
  const ph = await (await b.newContext({ viewport: { width: 390, height: 800 } })).newPage();
  ph.on("pageerror", e => errs.push(e.message));
  await ph.goto(BASE + "/?vp=2#videos"); await ph.waitForTimeout(1800);
  check("K11 phone: no sideways scroll", await ph.evaluate(() => document.documentElement.scrollWidth <= 392));
  check("K12 no script errors", errs.length === 0, errs.slice(0, 3).join(" | "));
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
})();
