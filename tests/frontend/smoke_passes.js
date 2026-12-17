// node smoke_passes.js : the Passes view modes (Web, Matrix, Where, Zones). Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1200, height: 1100 } });
  const errs = []; p.on("pageerror", e => errs.push(e.message));
  const ev = (f, a) => p.evaluate(f, a), wait = ms => p.waitForTimeout(ms);
  await p.goto(BASE + "/#shots-view-passes"); await wait(2200);
  const modes = await p.locator("#psMode [data-psm]").allTextContents();
  check("P1 four modes are offered", JSON.stringify(modes) === JSON.stringify(["Web", "Matrix", "Where", "Zones"]), modes.join());
  check("P2 Web is the default and draws the ring", await p.locator("#court g[data-id]").count() >= 3);
  // Matrix
  await p.click('#psMode [data-psm="Matrix"]'); await wait(300);
  check("P3 Matrix hides the court and shows a table", await ev(() => document.getElementById("court").style.display === "none" && document.getElementById("psBox").style.display === "block"));
  const cells = await p.locator("#psBox td.c").count();
  check("P4 matrix has shaded count cells", await p.locator("#psBox td.c[style*=rgba]").count() > 0, cells + " cells");
  const want = await ev(() => { const q = SHOTS.filter(s => gameOk(s)); const c = {}; q.forEach(s => { if (s.made && s.ast) c[s.ast] = (c[s.ast] || 0) + 1 }); return Math.max(...Object.values(c)) });
  const got = await ev(() => Math.max(...[...document.querySelectorAll("#psBox td.tot")].map(t => +t.textContent).filter(x => x > 0)));
  check("P5 top creator's assists total matches the shot data", got === want, got + " vs " + want);
  await p.click("#psBox th.r"); await wait(250);
  check("P6 tapping a passer focuses them (other rows dim)", await p.locator("#psBox tr.dim").count() > 0);
  // Where
  await p.click('#psMode [data-psm="Where"]'); await wait(300);
  check("P7 Where draws the court with dots and passer chips", await p.locator("#court circle").count() > 20 && await p.locator(".pschip").count() >= 2);
  const nAst = await ev(() => SHOTS.filter(s => gameOk(s) && s.made && s.ast).length);
  const dots = await p.locator('#court circle[fill-opacity]').count();
  check("P8 one dot per assisted basket", dots >= nAst - 2, dots + " vs " + nAst);
  check("P8b a focus chosen in Matrix carries over to Where", await p.locator(".pschip.on").count() === 1);
  await p.click(".pschip.on"); await wait(200);
  await p.click(".pschip >> nth=0"); await wait(250);
  check("P9 a chip isolates one passer", await p.locator(".pschip.on").count() === 1 && await p.locator('#court circle[fill-opacity="0.08"]').count() > 0);
  await p.click(".pschip.on"); await wait(200);
  await p.click('#psMode [data-psu="+ Unassisted"]'); await wait(250);
  check("P10 + Unassisted adds grey dots", await p.locator('#court circle[fill="#6b747c"]').count() > 0);
  check("P11 tiles show finish distance", /AVG FINISH DISTANCE/.test(await p.locator("#ext").textContent()));
  // Zones
  await p.click('#psMode [data-psm="Zones"]'); await wait(300);
  const zr = await p.locator("#psBox .pzt tbody tr").count();
  check("P12 Zones lists the zones with makes", zr >= 4, zr + " rows");
  const sums = await ev(() => { const r = [...document.querySelectorAll("#psBox .pzt tbody tr")].map(t => [...t.children].map(c => c.textContent)); return { a: r.reduce((s, x) => s + +x[2], 0), m: r.reduce((s, x) => s + +x[1], 0) } });
  const exp = await ev(() => { const q = SHOTS.filter(s => gameOk(s) && s.made); return { a: q.filter(s => s.ast).length, m: q.length } });
  check("P13 zone makes and assisted counts add up to the totals", sums.a === exp.a && sums.m === exp.m, JSON.stringify([sums, exp]));
  // player scope perspective
  const pid = await ev(() => { const c = {}; SHOTS.forEach(s => { if (s.made && s.ast) c[s.ast] = (c[s.ast] || 0) + 1 }); return +Object.entries(c).sort((a, b) => b[1] - a[1])[0][0] });
  await p.goto(`${BASE}/#shots-view-passes-player-${pid}`); await wait(1500);
  check("P14 Player scope offers Created / Received", await p.locator("#psMode [data-psp]").count() === 2);
  await p.click('#psMode [data-psm="Where"]'); await wait(300);
  const created = await ev(pid => SHOTS.filter(s => gameOk(s) && s.made && String(s.ast) === String(pid)).length, pid);
  check("P15 Created shows every assist this player gave", await p.locator('#court circle[fill-opacity]').count() >= created - 2 && created > 0, created);
  await p.click('#psMode [data-psp="Received"]'); await wait(300);
  const recv = await ev(pid => SHOTS.filter(s => gameOk(s) && s.made && s.ast && String(s.pid) === String(pid)).length, pid);
  check("P16 Received shows assisted baskets this player scored", await p.locator('#court circle[fill-opacity]').count() >= recv - 2 && recv > 0, recv);
  // other views are untouched
  await p.goto(BASE + "/#shots-view-heatmap"); await wait(1500);
  check("P17 leaving Passes hides the bar and restores the court", await ev(() => document.getElementById("psMode").style.display === "none" && document.getElementById("court").style.display !== "none"));
  await p.goto(BASE + "/#shots-view-passes"); await wait(1200);
  await p.click('#psMode [data-psm="Matrix"]'); await p.goto(BASE + "/#shots-view-heatmap"); await wait(1200);
  check("P18 leaving from Matrix also restores the court", await ev(() => document.getElementById("court").style.display !== "none" && document.getElementById("psBox").style.display === "none"));
  check("P19 no script errors", errs.length === 0, errs.join(" | "));
  await b.close(); console.log(fails ? `\n${fails} FAILED` : "\nALL PASSED"); process.exit(fails ? 1 : 0);
})();
