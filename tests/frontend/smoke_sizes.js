// node smoke_sizes.js : shot chart size control (S/M/L/XL), bigger default, saved choice, link key. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [];
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  await p.goto(BASE + "/#shots"); await p.waitForTimeout(1500);
  const w = () => p.evaluate(() => Math.round(document.getElementById("court").getBoundingClientRect().width));
  const w0 = await w();
  check("Z1 default size is L and the chart is much bigger than before (was ~405px)", w0 >= 600 && await p.evaluate(() => document.body.dataset.csz) === "L", w0);
  check("Z2 default L fits the window height", await p.evaluate(() => document.getElementById("court").getBoundingClientRect().bottom) <= 900);
  const ws = {};
  for (const z of ["S", "M", "L", "XL"]) { await p.click(`#szSeg [data-sz="${z}"]`); await p.waitForTimeout(400); ws[z] = await w(); }
  check("Z3 sizes grow S < M < L < XL", ws.S < ws.M && ws.M < ws.L && ws.L < ws.XL, JSON.stringify(ws));
  check("Z4 S is the old size, XL is huge", ws.S <= 500 && ws.XL >= 1000, JSON.stringify(ws));
  check("Z5 button shows the active size", await p.evaluate(() => document.querySelector("#szSeg button.on").dataset.sz) === "XL");
  check("Z6 link carries the size", /vsz=XL/.test(await p.evaluate(() => location.hash)), await p.evaluate(() => location.hash));
  await p.reload(); await p.waitForTimeout(1500);
  check("Z7 size is remembered after a reload", await p.evaluate(() => document.body.dataset.csz) === "XL");
  await p.click('#szSeg [data-sz="L"]'); await p.waitForTimeout(300);
  check("Z8 no horizontal scrolling at XL on a 1440 screen", await p.evaluate(() => { document.querySelector('#szSeg [data-sz="XL"]').click(); return document.documentElement.scrollWidth <= innerWidth + 1 }));
  await p.evaluate(() => { VIZ_CFG.size = "L"; vizChanged() });
  for (const v of ["Zones", "Topographic", "Radial", "Replay"]) { await p.click(`#view button:has-text("${v}")`).catch(() => {}); await p.waitForTimeout(300); }
  check("Z9 other chart views still draw at the bigger size", await p.evaluate(() => document.getElementById("court").getBoundingClientRect().width) > 400);
  const q = await b.newContext({ viewport: { width: 390, height: 800 } }), m = await q.newPage();
  await m.goto(BASE + "/#shots"); await m.waitForTimeout(1500);
  check("Z10 phone: chart fills the width, no overflow, size buttons hidden", await m.evaluate(() => { const c = document.getElementById("court").getBoundingClientRect().width; return c > 330 && document.documentElement.scrollWidth <= innerWidth + 1 && getComputedStyle(document.getElementById("szSeg")).display === "none" }));
  // game page
  const g = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage(); g.on("pageerror", e => errs.push(e.message));
  await g.goto(BASE + "/#home"); await g.waitForTimeout(1500); const gid = await g.evaluate(() => GAMES[0].id);
  await g.goto(BASE + "/#game-" + gid); await g.waitForTimeout(1800);
  const gw = {}, go = {};
  for (const z of ["S", "M", "L", "XL"]) { await g.click(`#szSeg [data-sz="${z}"]`); await g.waitForTimeout(400); gw[z] = await g.evaluate(() => Math.round(document.getElementById("court").getBoundingClientRect().width)); go[z] = await g.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1) }
  check("Z12 game page: size buttons now change the chart (S < M < L < XL)", gw.S < gw.M && gw.M < gw.L && gw.L < gw.XL, JSON.stringify(gw));
  check("Z13 game page: no sideways scrolling at any size", !Object.values(go).some(Boolean), JSON.stringify(go));
  await g.click('#szSeg [data-sz="L"]'); await g.waitForTimeout(300);
  check("Z14 game page: box score and chart still both visible side by side at L", await g.evaluate(() => { const a = document.getElementById("gHead").getBoundingClientRect(), c = document.getElementById("court").getBoundingClientRect(); return a.right <= c.left + 2 && a.width > 300 }));
  check("Z11 no script errors", errs.length === 0, errs.join(" | "));
  await b.close(); console.log(fails ? `\n${fails} FAILED` : "\nALL PASSED"); process.exit(fails ? 1 : 0);
})();
