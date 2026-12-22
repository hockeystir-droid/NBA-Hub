// node smoke_courtviews.js : shot charts > Lasso, Clutch and Quality vs making. Server on :8765, seeded DB.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [], ctx = await b.newContext({ viewport: { width: 1200, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  await p.goto(BASE + "/?cv=1#shots"); await p.waitForTimeout(2500);
  const set = v => p.evaluate(v => { S.scope = "Team"; S.pick = null; S.view = v; ui() }, v);
  check("W1 Where group lists Lasso; How well lists Clutch and Quality vs making", await p.evaluate(() => VGROUPS[0][1].includes("Lasso") && VGROUPS[1][1].includes("Clutch") && VGROUPS[1][1].includes("Quality vs making")));
  // ---- Lasso
  await set("Lasso"); await p.waitForTimeout(400);
  check("W2 Lasso draws on the court (court visible, box hidden)", await p.evaluate(() => getComputedStyle(document.getElementById("court")).display !== "none" && getComputedStyle(document.getElementById("psBox")).display === "none" && document.querySelectorAll("#court path[stroke-linecap]").length > 0));
  check("W3 controls and hint with no region yet", await p.evaluate(() => !!document.querySelector('[data-las="pre:Paint"]') && /Not set/.test(document.getElementById("ext").textContent)));
  await p.click('[data-las="pre:Paint"]'); await p.waitForTimeout(300);
  const want = await p.evaluate(() => filtered().filter(s => Math.abs(s.x) <= 80 && s.y >= -52.5 && s.y <= 137.5 && s.y <= 320).length);
  const shown = await p.evaluate(() => { const m = /(\d+) shots/.exec(document.getElementById("ext").textContent); return m ? +m[1] : -1; });
  check("W4 Paint preset counts the shots inside it", want > 0 && Math.abs(shown - want) <= 2, shown + " vs " + want);
  await p.click('[data-las="act:B"]'); await p.click('[data-las="pre:Corner 3s"]'); await p.waitForTimeout(300);
  check("W5 region B set and a comparison row appears", await p.evaluate(() => /REGION B/.test(document.getElementById("ext").textContent) && /A MINUS B/.test(document.getElementById("ext").textContent)));
  await p.click('[data-las="clear:*"]'); await p.click('[data-las="act:A"]'); await p.waitForTimeout(200);
  // drag a rectangle around the rim area
  const box = await p.evaluate(() => { const svg = document.getElementById("court"), m = svg.getScreenCTM(), f = (x, y) => { const q = svg.createSVGPoint(); q.x = 250 + x * .96; q.y = 24 + (y + 52.5) * .96; const r = q.matrixTransform(m); return [r.x, r.y]; }; return [f(-100, -40), f(100, -40), f(100, 120), f(-100, 120)]; });
  await p.mouse.move(...box[0]); await p.mouse.down();
  for (const pt of [box[0], box[1], box[2], box[3], box[0]]) await p.mouse.move(pt[0], pt[1], { steps: 8 });
  await p.mouse.up(); await p.waitForTimeout(400);
  const drawn = await p.evaluate(() => ({ r: !!LAS.reg.A, n: (/(\d+) shots/.exec(document.getElementById("ext").textContent) || [0, -1])[1], exp: filtered().filter(s => s.x >= -100 && s.x <= 100 && s.y >= -40 && s.y <= 120).length }));
  check("W6 dragging on the court draws a region and counts inside shots", drawn.r && Math.abs(+drawn.n - drawn.exp) <= Math.max(3, drawn.exp * .08), JSON.stringify(drawn));
  await p.click('[data-las="clear:*"]'); await p.waitForTimeout(150);
  check("W7 Clear all resets", await p.evaluate(() => !LAS.reg.A && !LAS.reg.B));
  // ---- Clutch
  await p.evaluate(() => { SHOTS.forEach((s, i) => s.clutch = i % 6 === 0 ? 1 : 0); }); await set("Clutch"); await p.waitForTimeout(400);
  const cl = await p.evaluate(() => ({ box: getComputedStyle(document.getElementById("psBox")).display, svgs: document.querySelectorAll("#psBox .clG svg").length, rows: document.querySelectorAll("#psBox .clT tbody tr").length, txt: document.getElementById("psBox").textContent }));
  check("W8 Clutch shows two courts, tiles and a zone table", cl.box === "block" && cl.svgs === 2 && cl.rows >= 1 && /clutch FGA/.test(cl.txt), JSON.stringify([cl.box, cl.svgs, cl.rows]));
  await p.evaluate(() => { SHOTS.forEach(s => delete s.clutch); }); await set("Clutch"); await p.waitForTimeout(300);
  check("W9 without server clutch data it explains what is missing", await p.evaluate(() => /server update/.test(document.getElementById("psBox").textContent)));
  // ---- Quality vs making
  await set("Quality vs making"); await p.waitForTimeout(400);
  const q = await p.evaluate(() => ({ dots: document.querySelectorAll("#psBox circle[data-qv]").length, btns: document.querySelectorAll("#psBox [data-qvmin]").length, txt: document.getElementById("psBox").textContent }));
  check("W10 Quality vs making draws dots with minimum buttons", (q.dots >= 2 && q.btns === 4) || /Not enough/.test(q.txt), JSON.stringify([q.dots, q.btns]));
  if (q.dots >= 2) { await p.click("#psBox circle[data-qv]"); await p.waitForTimeout(250);
    check("W11 tapping a dot shows its numbers", await p.evaluate(() => /Expected/.test(document.getElementById("qvD").textContent) && /shots/.test(document.getElementById("qvD").textContent))); }
  await p.evaluate(() => { const id = PLAYERS[0].id; S.scope = "Player"; S.pick = id; S.view = "Quality vs making"; ui() }); await p.waitForTimeout(400);
  check("W12 single-player scope falls back to court zones", await p.evaluate(() => /court zone/.test(document.getElementById("psBox").textContent) && document.querySelectorAll("#psBox circle[data-qv]").length >= 2));
  await p.goto(BASE + "/?cv=2#shots?view=lasso"); await p.waitForTimeout(2200);
  check("W13 deep link opens Lasso", await p.evaluate(() => S.view === "Lasso"));
  await p.goto(BASE + "/?cv=3#shots?view=quality"); await p.waitForTimeout(2200);
  check("W14 deep link opens Quality vs making", await p.evaluate(() => S.view === "Quality vs making"));
  const ph = await (await b.newContext({ viewport: { width: 390, height: 800 } })).newPage(); ph.on("pageerror", e => errs.push(e.message));
  await ph.goto(BASE + "/?cv=4#shots"); await ph.waitForTimeout(2200);
  for (const v of ["Lasso", "Clutch", "Quality vs making"]) { await ph.evaluate(v => { S.scope = "Team"; S.pick = null; S.view = v; ui() }, v); await ph.waitForTimeout(300); }
  check("W15 phone: no sideways scroll", await ph.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  check("W16 no page errors", errs.length === 0, errs.join("|"));
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
})();
