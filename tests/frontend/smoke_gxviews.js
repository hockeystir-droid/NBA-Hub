// node smoke_gxviews.js : shot charts page "Graphs" group (7 views). Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [];
  const ctx = await b.newContext({ viewport: { width: 1200, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  await p.goto(BASE + "/?gx=1#shots"); await p.waitForTimeout(2500);
  check("K1 every graph view is reachable from the question groups", await p.evaluate(() => { const all = VGROUPS.flatMap(g => g[1]); return ["Efficiency","Curve","Rolling","By game","Shooters","Spread","Clock","Clutch","Quality vs making","Hot hand"].every(v => all.includes(v)) }));
  const V = ["Efficiency", "Curve", "Rolling", "By game", "Shooters", "Spread", "Clock"];
  for (const v of V) {
    await p.evaluate(v => { S.scope = "Team"; S.pick = null; S.view = v; ui() }, v); await p.waitForTimeout(300);
    const r = await p.evaluate(() => ({ box: getComputedStyle(document.getElementById("psBox")).display, court: getComputedStyle(document.getElementById("court")).display, svg: !!document.querySelector("#psBox svg"), txt: document.getElementById("psBox").textContent.slice(0, 90) }));
    check("K2 " + v + " draws into the chart box, court hidden", r.box === "block" && r.court === "none" && (r.svg || /needs|Not enough|Pick a longer|No shots/.test(r.txt)), JSON.stringify(r));
  }
  await p.evaluate(() => { S.scope = "Team"; S.pick = null; S.view = "Efficiency"; ui() }); await p.waitForTimeout(300);
  await p.click('#psBox [data-gx="metric"][data-v="pps"]'); await p.waitForTimeout(250);
  check("K3 metric switch applies", await p.evaluate(() => /Points per shot|Pts/.test(document.getElementById("psBox").textContent) && GXS.metric === "pps"));
  await p.evaluate(() => { S.view = "Rolling"; ui() }); await p.waitForTimeout(250);
  const had = await p.evaluate(() => !!document.querySelector('#psBox [data-gx="win"]'));
  check("K4 rolling window buttons", had);
  await p.evaluate(() => { S.view = "Heat map"; ui() }); await p.waitForTimeout(300);
  check("K5 back to a court view shows the court again", await p.evaluate(() => getComputedStyle(document.getElementById("court")).display !== "none" && getComputedStyle(document.getElementById("psBox")).display === "none"));
  await p.goto(BASE + "/?gx=2#shots?view=bygame"); await p.waitForTimeout(2000);
  check("K6 deep link opens a Graphs view", await p.evaluate(() => S.view === "By game"));
  await p.evaluate(() => { S.view = "Passes"; ui() }); await p.waitForTimeout(300);
  check("K7 Passes still works", await p.evaluate(() => /ASSIST WEB|Assist/i.test(document.getElementById("court").textContent + document.getElementById("psBox").textContent)));
  const ph = await (await b.newContext({ viewport: { width: 390, height: 800 } })).newPage();
  ph.on("pageerror", e => errs.push(e.message));
  await ph.goto(BASE + "/?gp=1#shots"); await ph.waitForTimeout(2500);
  let over = [];
  for (const v of V) { await ph.evaluate(v => { S.scope = "Team"; S.view = v; ui() }, v); await ph.waitForTimeout(250); const w = await ph.evaluate(() => document.documentElement.scrollWidth); if (w > 392) over.push(v + ":" + w) }
  check("K8 no sideways scroll on a phone", over.length === 0, over.join(" "));
  check("K9 no script errors", errs.length === 0, errs.slice(0, 3).join(" | "));
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
})();
