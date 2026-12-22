// node smoke_court.js : cleaner court (thin line art, Court Navy, Single accent, zone shading, merged zones, assisted share). Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1100, height: 1000 } });
  const errs = []; p.on("pageerror", e => errs.push(e.message));
  const ev = (f, a) => p.evaluate(f, a), wait = ms => p.waitForTimeout(ms);
  await p.goto(BASE + "/#shots"); await wait(2000);
  const lines = () => ev(() => { const ps = [...document.querySelectorAll("#court path[pointer-events=none][stroke-linecap=round]")]; return { n: ps.length, w: ps[0] && +ps[0].getAttribute("stroke-width"), dashed: ps.filter(x => x.hasAttribute("stroke-dasharray")).length, col: ps[0] && ps[0].getAttribute("stroke") } });
  let l = await lines();
  check("C1 Clean court lines are thin and light by default", l.n > 5 && l.w <= 1 && l.col === "#b9c6d2", JSON.stringify(l));
  await ev(() => { vizSet("court", "Classic"); vizChanged() }); await wait(300);
  const lc = await ev(() => { const ps = [...document.querySelectorAll("#court path[pointer-events=none]")].filter(x => x.getAttribute("stroke") === "#e8ecef"); return { n: ps.length, w: +ps[0].getAttribute("stroke-width") } });
  check("C2 Classic keeps the heavier white lines", lc.n > 5 && lc.w >= 1.3, JSON.stringify(lc));
  await ev(() => { vizSet("court", "Clean"); vizChanged() }); await wait(200);
  const dashN = () => ev(() => document.querySelectorAll("#court path[stroke-dasharray][pointer-events=none][stroke-linecap=round]").length);
  const dClean = await dashN();
  await ev(() => { vizSet("court", "Classic"); vizChanged() }); await wait(300); const dClassic = await dashN();
  await ev(() => { vizSet("court", "Clean"); vizChanged() }); await wait(300);
  check("C3 the Clean court drops the dashed half-court line", dClassic - dClean === 1, dClassic + " vs " + dClean);
  // zone shading
  const base = await ev(() => document.querySelectorAll('#court path[opacity=".2"]').length);
  await ev(() => { vizSet("zoneShade", true); vizChanged() }); await wait(400);
  const sh = await ev(() => document.querySelectorAll('#court path[opacity=".2"]').length);
  check("C4 zone shading adds one tinted region per zone under the dots", base === 0 && sh >= 6 && sh <= 10, base + " -> " + sh);
  check("C5 the shading sits beneath the dots", await ev(() => { const k = [...document.querySelectorAll("#court > *")]; let iS = -1, iC = -1; k.forEach((x, i) => { if (x.getAttribute("opacity") === ".2") iS = i; if (x.tagName === "polygon") iC = i }); return iS >= 0 && iC > iS }));
  // zones view, merged
  await ev(() => { S.view = "Zones"; draw() }); await wait(300);
  const full = await ev(() => document.querySelectorAll("#court path[data-z]").length);
  await ev(() => { vizSet("mergeZones", true); vizChanged() }); await wait(400);
  const mer = await ev(() => [...document.querySelectorAll("#court path[data-z]")].map(x => x.dataset.z));
  check("C6 Merge zones folds ten zones into five", full === 10 && mer.length === 5 && mer.includes("Mid-range") && mer.includes("Corner 3") && mer.includes("Above-break 3"), full + " -> " + mer.join());
  const sums = await ev(() => { const d = filtered(), z = {}; d.forEach(s => { const n = zName(s); z[n] = (z[n] || 0) + 1 }); return { total: d.length, parts: Object.values(z).reduce((a, c) => a + c, 0), names: Object.keys(z).length } });
  check("C7 merged zones still account for every shot", sums.total === sums.parts && sums.names <= 5, JSON.stringify(sums));
  // assisted share
  await ev(() => { vizSet("showAst", true); vizChanged() }); await wait(400);
  const ast = await ev(() => { const d = filtered().filter(s => zName(s) === "Above-break 3"), mk = d.filter(s => s.made); const want = mk.length ? Math.round(100 * mk.filter(s => s.ast).length / mk.length) : null; const labs = [...document.querySelectorAll("#court text")].map(t => t.textContent).filter(t => /ast'd/.test(t)); return { want, labs } });
  check("C8 the assisted share appears in the zones and matches the shots", ast.labs.length >= 2 && ast.labs.includes(ast.want + "% ast'd"), JSON.stringify(ast));
  // preset and palettes
  await ev(() => { Object.assign(VIZ_CFG, VIZ_DEF); vizChanged(); document.querySelector("[data-vz-open]").click() }); await wait(300);
  await p.click("#vzMinimal"); await wait(400);
  const mn = await ev(() => ({ c: VIZ_CFG.court, s: VIZ_CFG.surface, pal: VIZ_CFG.palette, z: VIZ_CFG.zoneShade, bg: document.getElementById("court").style.background }));
  check("C9 the Minimal look preset sets navy, one accent, thin lines and zone shading", mn.c === "Clean" && mn.s === "Court Navy" && mn.pal === "Single accent" && mn.z === true && /12, 21, 32|#0c1520/i.test(mn.bg), JSON.stringify(mn));
  check("C10 Single accent is one of the palettes and Court Navy a surface", await ev(() => VIZ_OPTS.palette.includes("Single accent") && VIZ_OPTS.surface.includes("Court Navy")));
  check("C11 the style is in the address so a link keeps it", await ev(() => /vcrt|vsf=Court|vzs=1/.test(location.hash) && /vsf=Court/.test(location.hash)), await ev(() => location.hash));
  await ev(() => document.getElementById("vzDone").click());
  await p.goto(BASE + "/#shots?view=zones&vmz=1&vast=1"); await wait(1800);
  check("C12 a link with merge and assisted share applies them", await ev(() => VIZ_CFG.mergeZones && VIZ_CFG.showAst && S.view === "Zones" && document.querySelectorAll("#court path[data-z]").length === 5));
  await ev(() => { document.querySelector("[data-vz-open]").click(); document.getElementById("vzReset").click() }); await wait(300);
  check("C13 Reset restores the defaults (Clean lines, nothing merged)", await ev(() => VIZ_CFG.court === "Clean" && !VIZ_CFG.mergeZones && !VIZ_CFG.zoneShade && VIZ_CFG.surface === "Dark Slate"));
  check("C14 no script errors", errs.length === 0, errs.join(" | "));
  await b.close(); console.log(fails ? `\n${fails} FAILED` : "\nALL PASSED"); process.exit(fails ? 1 : 0);
})();
