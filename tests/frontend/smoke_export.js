// node smoke_export.js : Export image works on every shot-chart view. Server :8765, seeded DB (see smoke_zipa.js for the extra rows).
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [], ctx = await b.newContext({ viewport: { width: 1100, height: 1000 }, acceptDownloads: true }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  const views = [["heatmap", "Heat map"], ["zones", "Zones"], ["lasso", "Lasso"], ["clutch", "Clutch"], ["defense", "Defense"], ["distance", "Distance"], ["efficiency", "Efficiency"], ["curve", "Curve"], ["rolling", "Rolling"], ["bygame", "By game"], ["shooters", "Shooters"], ["spread", "Spread"], ["clock", "Clock"], ["quality", "Quality vs making"], ["hothand", "Hot hand"], ["replay", "Replay"], ["passes", "Passes"]];
  for (const [h, name] of views) {
    await p.goto(BASE + "/?ex=" + h + "#shots?view=" + h); await p.waitForTimeout(2800);
    const r = await p.evaluate(async () => { const v = S.view; openExport("shots"); await new Promise(r => setTimeout(r, 400)); const ok = !$("exGo").disabled, svg = !!document.querySelector("#exPreview svg"); closeExport(); return { v, ok, svg } });
    check("X " + name + " exports (view " + r.v + ")", r.ok && r.svg && r.v === name, JSON.stringify(r));
  }
  // real PNG download from a graph view, including a stacked one
  for (const h of ["curve", "hothand"]) {
    await p.goto(BASE + "/?exd=" + h + "#shots?view=" + h); await p.waitForTimeout(2800);
    await p.evaluate(() => openExport("shots")); await p.waitForTimeout(500);
    const [dl] = await Promise.all([p.waitForEvent("download", { timeout: 15000 }).catch(() => null), p.click("#exGo")]);
    check("X download PNG from " + h, !!dl && /\.png$/.test(dl.suggestedFilename()), dl && dl.suggestedFilename());
    await p.waitForTimeout(500);
  }
  await p.goto(BASE + "/?exz=1#shots?view=curve"); await p.waitForTimeout(2800);
  await p.click("#psBox .chGear"); await p.click('#psBox [data-chz="in"]'); await p.click('#psBox [data-chz="in"]'); await p.waitForTimeout(200);
  check("X zoomed chart still exports the full chart", await p.evaluate(async () => { const t = exportTarget("shots"); return !!t && t.parts[0].vb === document.querySelector("#psBox svg").dataset.vb0 }));
  check("X no page errors", errs.length === 0, errs.join("|"));
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
})();
