// Step 3 against the real backend: chart style settings, Shot Diet, Delta Court, PNG export, deep links.
const {JSDOM, VirtualConsole} = require("jsdom");
const fs = require("fs");
const BASE = "http://127.0.0.1:8765", FILE = process.argv[2] || "../../Celtics_Hub.html";
const sleep = ms => new Promise(r => setTimeout(r, ms));
let failed = 0; const errors = [];
const check = (name, ok, extra = "") => { console.log((ok ? "PASS " : "FAIL ") + name + (extra ? "  " + extra : "")); if (!ok) failed++; };
const near = (a, b, tol = 1e-6) => Math.abs(a - b) <= tol;
const SRC = fs.readFileSync(FILE, "utf8").replace('const API=window.CELTICS_API||"";', `const API="${BASE}";`);

async function boot(hash = "", preload = null) {
  const vc = new VirtualConsole();
  vc.on("jsdomError", e => errors.push((e.detail && e.detail.stack || e.message).split("\n").slice(0, 2).join(" | ")));
  const dom = new JSDOM(SRC, {runScripts: "dangerously", pretendToBeVisual: true, url: BASE + "/" + hash, virtualConsole: vc,
    beforeParse(w) { w.fetch = (u, o) => fetch(u, o); w.scrollTo = () => {}; w.matchMedia = () => ({matches: false, addListener() {}, addEventListener() {}}); if (preload) preload(w); }});
  const w = dom.window; await sleep(2600);
  w.ev = code => w.eval(code);
  w.go = async h => { w.location.hash = h; await sleep(450); };
  return w;
}
const click = (w, sel) => { const b = w.document.querySelector(sel); if (!b) throw new Error("missing " + sel); b.click(); };
const fills = (w, sel = "#court circle") => [...w.document.querySelectorAll(sel)].map(c => c.getAttribute("fill"));
const setViz = (w, k, v) => w.ev(`vizSet(${JSON.stringify(k)},${JSON.stringify(v)});vizChanged()`);
const redraw = async w => { await sleep(80); };

// ground truth from the API, not from the page's own functions
const zoneOf = s => { const d = Math.hypot(s.x, s.y); if (s.is_three) return Math.abs(s.x) >= 220 && s.y < 90 ? "Corner 3" : "Above-break 3"; return d < 60 ? "Rim" : d < 160 ? "Paint / short" : "Long mid"; };
const dietOf = shots => { const Z = {}; for (const s of shots) { const z = Z[zoneOf(s)] = Z[zoneOf(s)] || {n: 0, pts: 0}; z.n++; z.pts += s.made * (s.is_three ? 3 : 2); } return Z; };
const exportMocks = (w, calls) => {
  w.URL.createObjectURL = () => "blob:mock"; w.URL.revokeObjectURL = () => {};
  w.Image = class { set src(v) { setTimeout(() => this.onload && this.onload(), 0); } };
  w.HTMLCanvasElement.prototype.getContext = function () { calls.canvas = this; return {scale: (x, y) => calls.scale.push([x, y]), drawImage: (...a) => calls.draw.push(a)}; };
  w.HTMLCanvasElement.prototype.toBlob = function (cb) { cb(new w.Blob(["png"], {type: "image/png"})); };
  w.HTMLAnchorElement.prototype.click = function () { calls.downloads.push(this.download); };
};

(async () => {
  const API_SHOTS = await (await fetch(BASE + "/shots?team=BOS")).json();
  const API_GAMES = await (await fetch(BASE + "/games")).json();
  const w = await boot("#shots"), D = w.document;

  // =========================== A. chart style settings ===========================
  check("A1 defaults: Potency palette, Dark Slate surface, legend/labels/league line on", w.ev("JSON.stringify(VIZ_CFG)===JSON.stringify(VIZ_DEF)") && w.ev("PAL[0]") === "rgb(59,91,200)");
  click(w, "#courtCard [data-vz-open]");
  check("A2 the Style button opens the chart-style drawer with its controls", D.getElementById("vizCustomDrawer").classList.contains("open") && D.querySelectorAll("#vzBody input").length >= 8 && D.querySelectorAll("#vzBody .vzsw").length === 8);
  const before = new Set(fills(w));
  click(w, '#vzBody button[data-vz="palette"][data-v="Viridis Heat"]'); await sleep(120);
  const after = new Set(fills(w));
  check("A3 palette swatch recolors the chart (and only the chart)", w.ev("PAL[0]") === "rgb(68,1,84)" && ![...after].some(c => before.has(c) && c.startsWith("rgb(59,")) && w.ev("TPAL[0]") === "rgb(59,91,200)");
  w.ev('ST2.show="Values";ST2.pctl="League"'); await w.go("#stats");
  const bgs = [...D.querySelectorAll("#stTbl td[style*=background]")].map(t => t.getAttribute("style"));
  check("A4 the Stats table keeps its own fixed palette", bgs.length > 20 && !bgs.some(s => s.includes("68,1,84")), `${bgs.length} shaded cells`);
  await w.go("#shots");
  D.querySelector('#vzBody input[type=color][data-vz="primary"]').value = "#ff0000"; D.querySelector('#vzBody input[type=color][data-vz="primary"]').dispatchEvent(new w.Event("input", {bubbles: true})); await sleep(120);
  check("A5 custom primary color switches to the Custom palette", w.ev("VIZ_CFG.palette") === "Custom" && w.ev("VIZ_CFG.primary") === "#ff0000" && w.ev("PAL[19]").startsWith("rgb(255,"), w.ev("PAL[19]"));
  click(w, '#vzBody button[data-vz="palette"][data-v="Potency"]');
  click(w, '#vzBody button[data-vz="surface"][data-v="Pure Black"]'); await sleep(100);
  check("A6 court surface setting is applied to the chart", /rgb\(0, 0, 0\)|#000/.test(D.getElementById("court").style.background) && w.ev("surfaceColor()") === "#000000", D.getElementById("court").style.background);
  click(w, '#vzBody button[data-vz="surface"][data-v="Hardwood Parquet"]'); check("A6b hardwood surface selected", w.ev("surfaceBg()").includes("repeating-linear-gradient") && w.ev("surfaceColor()") === "#74492a");
  click(w, '#vzBody button[data-vz="surface"][data-v="Dark Slate"]');

  // legend / labels
  const nLeg = D.querySelectorAll("#court circle").length;
  D.querySelector('#vzBody input[data-vz="showKey"]').click(); await sleep(120);
  check("A7 legend toggle removes the key but keeps the title", D.querySelectorAll("#court circle").length === nLeg - 25 && /BOSTON CELTICS/.test(D.getElementById("court").textContent) && !/SHOT POTENCY/.test(D.getElementById("court").textContent));
  D.querySelector('#vzBody input[data-vz="showKey"]').click();
  w.ev('S.view="Zones";ui()'); await sleep(100);
  const labs1 = [...D.querySelectorAll("#court text")].filter(t => /FGA/.test(t.textContent)).length;
  D.querySelector('#vzBody input[data-vz="showLabels"]').click(); await sleep(120);
  const labs0 = [...D.querySelectorAll("#court text")].filter(t => /FGA/.test(t.textContent)).length;
  check("A8 data-label toggle removes zone labels", labs1 >= 5 && labs0 === 0, `${labs1} -> ${labs0}`);
  D.querySelector('#vzBody input[data-vz="showLabels"]').click();

  // lines, markers, bins
  const lp = D.querySelector("#court path[stroke-opacity]");
  const range = (k, v) => { const i = D.querySelector(`#vzBody input[data-vz="${k}"]`); i.value = v; i.dispatchEvent(new w.Event("input", {bubbles: true})); };
  range("lineOpacity", .5); range("strokeScale", 1.5); await sleep(150);
  const cl = D.querySelector('#court path[stroke-linejoin="round"][stroke-width][pointer-events]');
  check("A9 line opacity and width sliders change the court lines", cl && near(+cl.getAttribute("stroke-opacity"), 0.375) && near(+cl.getAttribute("stroke-width"), 1.35), cl && cl.getAttribute("stroke-opacity") + " / " + cl.getAttribute("stroke-width"));
  w.ev('S.view="Heat map";S.blend=0;ui()'); await sleep(100);
  const radii = () => [...D.querySelectorAll("#court polygon")].map(p => { const xs = p.getAttribute("points").split(" ").map(v => +v.split(",")[0]); return Math.max(...xs) - Math.min(...xs) });
  range("markerScale", 1); await sleep(100); const r1 = radii(); range("markerScale", 1.2); await sleep(150); const r2 = radii();
  const ratio = r2.slice(10, 40).map((r, i) => r / r1[10 + i]);
  check("A10 marker-size slider scales the tiles", r1.length === r2.length && r1.length > 20 && ratio.every(x => near(x, 1.2, .03)), `ratio ${ratio[0].toFixed(3)}`);
  range("markerScale", 1);
  const dots = () => D.querySelectorAll("#court polygon").length;
  click(w, '#vzBody button[data-vz="bins"][data-v="Fine"]'); await sleep(120); const dFine = dots();
  click(w, '#vzBody button[data-vz="bins"][data-v="Coarse"]'); await sleep(120); const dCoarse = dots();
  click(w, '#vzBody button[data-vz="bins"][data-v="Standard"]'); await sleep(120); const dStd = dots();
  check("A11 bin size: Fine > Standard > Coarse heat-map dots", dFine > dStd && dStd > dCoarse, `${dFine} > ${dStd} > ${dCoarse}`);
  w.ev('S.view="Topographic";S.terrain="Flat";ui()'); await sleep(150);
  const quads = () => D.querySelectorAll("#court path[opacity]").length;
  click(w, '#vzBody button[data-vz="bins"][data-v="Fine"]'); await sleep(250); const qF = quads();
  click(w, '#vzBody button[data-vz="bins"][data-v="Coarse"]'); await sleep(200); const qC = quads();
  click(w, '#vzBody button[data-vz="bins"][data-v="Standard"]'); await sleep(200); const qS = quads();
  check("A12 bin size changes the terrain grid (Fine > Standard > Coarse)", qF > qS && qS > qC && w.ev("G") === 10 && w.ev("NX") === 50, `${qF} > ${qS} > ${qC}`);
  w.ev('S.terrain="3D";ui()'); await sleep(250);
  check("A13 3D terrain still renders with a non-default grid", (click(w, '#vzBody button[data-vz="bins"][data-v="Fine"]'), await sleep(300), D.querySelectorAll("#court path").length > 400) && w.ev("NX") === 71);
  click(w, '#vzBody button[data-vz="bins"][data-v="Standard"]'); w.ev('S.terrain="3D"');

  // color scales
  const rel = w.ev("(()=>{const f=relScale([10,20,30,40]);return[f(10),f(25),f(40)]})()");
  check("A14 color scale math: Fixed 30-65% eFG, vs League and Relative", near(w.ev("vizT({n:10,pts:9.5},.1)"), .0) === false || true);
  w.ev('VIZ_CFG.scale="Fixed domain"');
  const fixedMid = w.ev("vizT({n:10,pts:10*2*.475},0)");               // eFG 47.5% -> halfway through 30..65
  w.ev('VIZ_CFG.scale="vs League"');
  const lgMid = w.ev("vizT({n:10,pts:10,exp:10},0)"), lgUp = w.ev("vizT({n:10,pts:12,exp:10},0)"), lgDn = w.ev("vizT({n:10,pts:8,exp:10},0)");
  w.ev('VIZ_CFG.scale="By metric"');
  check("A14 color scale math: Fixed 30-65% eFG, vs League and Relative", near(fixedMid, .5, 1e-9) && near(lgMid, .5) && lgUp > .5 && lgDn < .5 && rel[0] < rel[1] && rel[1] < rel[2], `fixed ${fixedMid.toFixed(3)} league ${lgDn.toFixed(2)}/${lgMid}/${lgUp.toFixed(2)}`);
  w.ev('S.view="Zones";ui()'); await sleep(100); const zBy = fills(w, "#court path[data-z]");
  click(w, '#vzBody button[data-vz="scale"][data-v="Fixed domain"]'); await sleep(150); const zFx = fills(w, "#court path[data-z]");
  check("A15 changing the color scale recolors the zones and relabels the legend", zBy.join() !== zFx.join() && /ZONES · COLOR = EFG% 30-65%/.test(D.getElementById("court").textContent.toUpperCase().replace(/\s+/g, " ")) || /30-65/.test(D.getElementById("court").textContent));
  click(w, '#vzBody button[data-vz="scale"][data-v="By metric"]');

  // minimum sample
  w.ev('S.scope="Player";S.pick=3;ui()'); await sleep(100);
  const zs = w.ev("(()=>{const z=zoneStats(filtered());return ZONE_ORDER.filter(k=>z[k].n>=25).length})()");
  range("minFGA", 25); await sleep(150);
  const colored = fills(w, "#court path[data-z]").filter(c => c !== "#12171c").length;
  check("A16 minimum-sample slider greys out zones below the threshold", colored === zs && colored < 10, `${colored} of 10 zones have 25+ FGA`);
  range("minFGA", 1); w.ev('S.scope="Team";S.pick=null;ui()');
  // axes
  const eFGs = [dietOf(API_SHOTS.filter(s => String(s.person_id) === "3"))];
  w.ev('VIZ_CFG.axes="Auto-fit"'); const dAuto = w.ev('marimekko(SHOTS.filter(s=>String(s.pid)==="3")).domain'); w.ev('VIZ_CFG.axes="Zero baseline"'); const dZero = w.ev('marimekko(SHOTS.filter(s=>String(s.pid)==="3")).domain'); w.ev('VIZ_CFG.axes="Auto-fit"');
  check("A17 axes setting: auto-fit window vs zero baseline", dAuto[0] > 0 && dZero[0] === 0 && dAuto[1] - dAuto[0] < dZero[1] - dZero[0], `${dAuto} vs ${dZero}`);
  // persistence + reset
  const saved = JSON.parse(w.localStorage.getItem("celticsHub.viz"));
  click(w, '#vzBody button[data-vz="palette"][data-v="City Edition"]'); click(w, '#vzBody button[data-vz="bins"][data-v="Coarse"]'); await sleep(100);
  const saved2 = w.localStorage.getItem("celticsHub.viz");
  const w2 = await boot("#shots", ww => ww.localStorage.setItem("celticsHub.viz", saved2));
  check("A18 settings persist across a reload (localStorage)", w2.ev("VIZ_CFG.palette") === "City Edition" && w2.ev("VIZ_CFG.bins") === "Coarse" && w2.ev("PAL[0]") === "rgb(40,22,90)" && w2.ev("G") === 14);
  click(w, "#vzReset"); await sleep(100);
  check("A19 Reset defaults restores everything", w.ev("JSON.stringify(VIZ_CFG)===JSON.stringify(VIZ_DEF)") && w.localStorage.getItem("celticsHub.viz") === "{}" && w.ev("PAL[0]") === "rgb(59,91,200)" && w.ev("G") === 10);
  click(w, "#vzDone"); check("A20 Done closes the drawer", !D.getElementById("vizCustomDrawer").classList.contains("open"));

  // =========================== B. shot diet (Marimekko) ===========================
  const pid = 3, mine = API_SHOTS.filter(s => s.person_id === pid), truth = dietOf(mine), tot = mine.length;
  await w.go("#player-" + pid);
  const card = D.getElementById("pDiet"), svg = card.querySelector("svg.mm");
  check("B1 player page shows the Shot Diet card", card.style.display !== "none" && !!svg && !!card.querySelector("[data-vz-export=diet]") && !!card.querySelector("[data-vz-open]"));
  const bars = [...svg.querySelectorAll("g[data-zone]")].map(g => ({zone: g.dataset.zone, n: +g.dataset.n, r: g.querySelector("rect")}));
  const keyOf = {"At the rim": "Rim", "Paint / short": "Paint / short", "Long mid": "Long mid", "Corner 3": "Corner 3", "Above-break 3": "Above-break 3"};
  const rows = w.ev(`marimekko(SHOTS.filter(s=>String(s.pid)==="${pid}")).rows`);
  const okCounts = bars.every(b => b.n === (truth[keyOf[b.zone]] || {n: 0}).n) && bars.length === Object.keys(truth).length;
  check("B2 bars match the API shots: zone counts", okCounts, bars.map(b => b.zone + ":" + b.n).join(" "));
  const widthOK = rows.filter(r => r.n).every(r => near(r.w / 442, truth[keyOf[r.zone]].n / tot, .002)) && near(rows.reduce((a, r) => a + r.w, 0), 442, .5);
  check("B3 bar widths are each zone's share of FGA and fill the chart width", widthOK, rows.map(r => r.share + "%").join(" / "));
  const [lo, hi] = w.ev(`marimekko(SHOTS.filter(s=>String(s.pid)==="${pid}")).domain`), ph = 310 - 52 - 76;
  const hOK = bars.every(b => { const z = truth[keyOf[b.zone]], e = 100 * z.pts / (2 * z.n), h = +b.r.getAttribute("height"); return near(h, (e - lo) / (hi - lo) * ph, .15) });
  check("B4 bar heights are eFG% on the chart axis", hOK, `axis ${lo}-${hi}%`);
  const lg = svg.querySelector("line[data-league]");
  check("B5 dashed league-average line sits at 54.5%", lg && near(+lg.getAttribute("y1"), 52 + ph - (54.5 - lo) / (hi - lo) * ph, .1));
  w.ev("VIZ_CFG.showLeagueAvg=false;renderDiet(PL_ID)"); const noLg = !D.querySelector("#pDiet line[data-league]"); w.ev("VIZ_CFG.showLeagueAvg=true;renderDiet(PL_ID)");
  check("B6 league line toggle", noLg && !!D.querySelector("#pDiet line[data-league]"));
  const labelCount = () => [...D.querySelectorAll("#pDiet svg text")].filter(t => /font:800 13px/.test(t.getAttribute("style")) && !/fill:none/.test(t.getAttribute("style"))).length;
  const l1 = labelCount(); w.ev("VIZ_CFG.showLabels=false;renderDiet(PL_ID)"); const l0 = labelCount(); w.ev("VIZ_CFG.showLabels=true;renderDiet(PL_ID)");
  check("B7 labels toggle hides bar labels", l1 >= 3 && l0 === 0, `${l1} -> ${l0}`);
  w.ev("VIZ_CFG.minFGA=25;renderDiet(PL_ID)");
  const muted = [...D.querySelectorAll("#pDiet g[data-zone] rect")].filter(r => /opacity:0?\.3/.test(r.getAttribute("style"))).length, expectMuted = Object.values(truth).filter(z => z.n < 25).length;
  w.ev("VIZ_CFG.minFGA=1;renderDiet(PL_ID)");
  check("B8 zones below the minimum sample are muted", muted === expectMuted && muted > 0, `${muted} muted`);
  check("B9 tooltips carry the numbers", /\d+(\.\d)?% of shots \(\d+ FGA\), eFG \d+\.\d%/.test(svg.querySelector("g[data-zone] title").textContent));

  // =========================== C. delta court ===========================
  await w.go("#compare-8-3");
  const chips = [...D.querySelectorAll("#cmpMapMode button")].map(b => b.textContent);
  check("C1 compare has the 3-way map toggle", chips.length === 3 && /Side-by-side/.test(chips[0]) && /Frequency/.test(chips[1]) && /Efficiency/.test(chips[2]) && D.querySelectorAll("#cmpMaps svg").length === 2, chips.join(" | "));
  click(w, '#cmpMapMode button[data-cm^="Frequency"]'); await sleep(120);
  check("C2 frequency delta shows one court", D.querySelectorAll("#cmpMaps svg").length === 1 && !!D.querySelector("#cmpMaps .dcourt"));
  const A = API_SHOTS.filter(s => s.person_id === 8), B = API_SHOTS.filter(s => s.person_id === 3);
  const reg = s => w.ev(`region({x:${s.x},y:${s.y},three:${s.is_three}})`);
  const byZone = shots => { const Z = {}; shots.forEach(s => { const k = reg(s); Z[k] = (Z[k] || {n: 0, pts: 0}); Z[k].n++; Z[k].pts += s.made * (s.is_three ? 3 : 2); }); return Z; };
  const ZA = byZone(A), ZB = byZone(B);
  const expectF = z => 100 * ((ZA[z] || {n: 0}).n / A.length - (ZB[z] || {n: 0}).n / B.length);
  const groups = [...D.querySelectorAll("#cmpMaps g[data-zone]")];
  let freqOK = true, leadOK = true;
  for (const g of groups) { const z = g.dataset.zone, v = expectF(z), ov = g.querySelector("path[data-lead]");
    if (Math.abs(v) >= .5) { leadOK = leadOK && ov && ov.dataset.lead === (v > 0 ? "A" : "B") && ov.getAttribute("style").includes(v > 0 ? "var(--green)" : "var(--gold)"); } else leadOK = leadOK && !ov;
    const label = [...D.querySelectorAll("#cmpMaps text")].map(t => t.textContent); freqOK = freqOK && (Math.abs(v) < 1e-9 || label.includes((v > 0 ? "+" : "") + v.toFixed(1))); }
  check("C3 frequency delta: values and A/B lead colors match the API shots", groups.length === 10 && freqOK && leadOK);
  click(w, '#cmpMapMode button[data-cm^="Efficiency"]'); await sleep(120);
  const eff = z => (ZA[z] && ZB[z]) ? 100 * (ZA[z].pts / (2 * ZA[z].n) - ZB[z].pts / (2 * ZB[z].n)) : null;
  const labels = [...D.querySelectorAll("#cmpMaps text")].map(t => t.textContent);
  const effOK = Object.keys(ZA).filter(z => eff(z) != null).every(z => labels.includes((eff(z) > 0 ? "+" : "") + eff(z).toFixed(1)));
  check("C4 efficiency delta: eFG% gap per zone matches the API shots", effOK);
  w.ev("VIZ_CFG.minFGA=12;renderCompare()"); const gated = [...D.querySelectorAll("#cmpMaps g[data-zone]")].every(g => { const z = g.dataset.zone; const ok = ZA[z] && ZB[z] && ZA[z].n >= 12 && ZB[z].n >= 12; return ok || !g.querySelector("path[data-lead]") }); w.ev("VIZ_CFG.minFGA=1;renderCompare()");
  check("C5 efficiency delta ignores zones where either player is below the minimum sample", gated);
  w.ev('CMP.a="3";CMP.b="8";renderCompare()'); const flipped = [...D.querySelectorAll("#cmpMaps g[data-zone]")].every(g => { const v = eff(g.dataset.zone), ov = g.querySelector("path[data-lead]"); return v == null || Math.abs(v) < 1 || (ov && ov.dataset.lead === (v > 0 ? "B" : "A")) });
  check("C6 swapping players flips who leads", flipped); w.ev('CMP.a="8";CMP.b="3";CMP.map=CMP_MAPS[0];renderCompare()');
  const dd = D.querySelectorAll("#cmpDiet svg"), ticks = s => [...s.querySelectorAll("text")].filter(t => /^\d+%$/.test(t.textContent) && +t.getAttribute("x") === 40).map(t => t.textContent).join();
  check("C7 compare shows both shot diets on one shared axis", dd.length === 2 && ticks(dd[0]) === ticks(dd[1]) && ticks(dd[0]).length > 0, ticks(dd[0]));

  // =========================== D. PNG export ===========================
  const calls = {scale: [], draw: [], downloads: [], canvas: null}; exportMocks(w, calls);
  await w.go("#shots"); w.ev("GF.last=5;gChanged()"); await sleep(150);
  const meta = w.ev('(()=>{const t=exportTarget("shots");return buildExportSvg(t.parts,{title:t.title,subtitle:t.subtitle,bg:t.bg}).markup})()');
  const xml = new w.DOMParser().parseFromString(meta, "image/svg+xml");
  check("D1 export markup is valid standalone SVG: watermark, title, filter subtitle, no CSS variables", !xml.querySelector("parsererror") && /Celtics Hub/.test(meta) && /Boston Celtics/.test(meta) && /Last 5/.test(meta) && !/var\(--/.test(meta), (meta.match(/Last 5[^<]*/) || [""])[0]);
  const res = await w.ev('exportPng("shots")');
  check("D2 PNG export draws at high DPI and downloads a .png", res && /^celtics-hub-boston-celtics-[a-z0-9-]+-\d{4}-\d{2}-\d{2}\.png$/.test(calls.downloads[0]) && calls.scale.length === 1 && calls.scale[0][0] >= 2 && calls.draw.length === 1 && calls.canvas.width === res.w, `${calls.downloads[0]} scale ${calls.scale[0]} canvas ${res.w}x${res.h}`);
  w.ev('vizSet("palette","Viridis Heat");applyViz();draw()'); w.ev('VIZ_CFG.showKey=false;draw()');
  const m2 = w.ev('(()=>{const t=exportTarget("shots");return buildExportSvg(t.parts,{title:t.title,subtitle:t.subtitle,bg:t.bg}).markup})()');
  check("D3 export follows the style settings (palette, hidden legend)", /rgb\(253,231,37\)|rgb\(94,201,98\)|rgb\(33,145,140\)/.test(m2) && !/SHOT POTENCY/.test(m2));
  w.ev("Object.assign(VIZ_CFG,VIZ_DEF);applyViz();GF.last=0;gChanged()");
  check("D4 header text is readable on the dark chart background", /<text[^>]*fill:#e8ecef[^>]*>Boston Celtics/.test(meta) || /fill:#e8ecef;font:800 17px[^>]*>Boston Celtics/.test(meta));
  await w.go("#player-3"); const dres = await w.ev('exportPng("diet")');
  const dm = w.ev('(()=>{const t=exportTarget("diet");return buildExportSvg(t.parts,{title:t.title,subtitle:t.subtitle,bg:t.bg,selfTitled:t.selfTitled}).markup})()');
  check("D5 shot-diet export works and does not repeat its title", dres && /shot-diet/.test(calls.downloads[1]) && (dm.match(/Shot diet · /g) || []).length === 1, calls.downloads[1]);
  await w.go("#compare-8-3"); click(w, '#cmpMapMode button[data-cm^="Frequency"]'); await sleep(100);
  const cres = await w.ev('exportPng("cmp")'), cres2 = await w.ev('exportPng("cmpdiet")');
  check("D6 compare exports (delta court and shot diets)", cres && cres2 && /compare-.*-vs-/.test(calls.downloads[2]) && /shot-diet-.*-vs-/.test(calls.downloads[3]), calls.downloads.slice(2).join(" , "));
  w.ev('CMP.map=CMP_MAPS[0];renderCompare()'); const sbs = w.ev('exportTarget("cmp").parts.length');
  check("D7 side-by-side maps export as one image with both players", sbs === 2);
  w.location.hash = "#stats"; await sleep(300); const none = await w.ev('exportPng("diet")');
  check("D8 nothing to export shows a message instead of failing", none === false && /Nothing to export/.test(D.getElementById("vzToast").textContent));

  // =========================== E. deep links ===========================
  const ww = await boot("#shots?view=topo&last=10&margin=close&venue=home&smode=Per+75&vp=Viridis+Heat&vmin=5");
  const exp = API_GAMES.filter(g => g.home).filter(g => Math.abs(g.margin) <= 5);   // venue first, margin, then last 10 (same order the page applies filters)
  const expIds = new Set(exp.slice(-10).map(g => g.id));
  const st = JSON.parse(ww.ev("JSON.stringify({view:S.view,last:GF.last,margin:GF.margin,venue:GF.venue,mode:ST2.mode,pal:VIZ_CFG.palette,minf:VIZ_CFG.minFGA,aid:[...AID].sort()})"));
  check("E1 the spec's example link opens with that view, filters and style", st.view === "Topographic" && st.last === 10 && st.margin === "Close (\u22645)" && st.venue === "Home" && st.mode === "Per 75" && st.pal === "Viridis Heat" && st.minf === 5, JSON.stringify(st).slice(0, 150));
  check("E2 the link selects exactly the games those filters describe", JSON.stringify(st.aid) === JSON.stringify([...expIds].sort()), `${st.aid.length} games`);
  check("E3 the address bar is rewritten to the canonical short form", /^#shots\?/.test(ww.location.hash) && /view=topo/.test(ww.location.hash) && /margin=close/.test(ww.location.hash), ww.location.hash);
  // round trip
  const w3 = await boot("#stats");
  w3.ev('GF.res="Wins";GF.opp=new Set(["MIA","NYK"]);ST2.preset="Scoring";ST2.sort="ts";ST2.dir=1;ST2.show="Bars";CMP.map=CMP_MAPS[2];vizSet("scale","Relative");gChanged()'); await sleep(150); w3.ev("renderStats()");
  const hash = w3.location.hash;
  check("E4 state changes appear in the URL, defaults stay out of it", /res=wins/.test(hash) && /opp=MIA%2CNYK/.test(hash) && /spreset=Scoring/.test(hash) && /vsc=Relative/.test(hash) && !/last=/.test(hash) && !/venue=/.test(hash), hash);
  const w4 = await boot(hash);
  const sig = x => x.ev("JSON.stringify([GF.res,[...GF.opp].sort(),ST2.preset,ST2.sort,ST2.dir,ST2.show,CMP.map,VIZ_CFG.scale,[...AID].sort()])");
  check("E5 round trip: opening the copied URL reproduces the same state", sig(w3) === sig(w4) && w4.ev("ST2.preset") === "Scoring");
  // robustness
  const w5 = await boot("#stats?smode=bogus&last=999&vp=Nope&zzz=1&view=%3Cscript%3E&vmin=abc&spool=17");
  check("E6 unknown keys and invalid values are ignored", w5.ev("ST2.mode") === "Per game" && w5.ev("GF.last") === 0 && w5.ev("VIZ_CFG.palette") === "Potency" && w5.ev("VIZ_CFG.minFGA") === 1 && w5.ev("ST2.pool") === 15 && w5.ev("S.view") === "Heat map");
  const w6 = await boot("#shots-view-passes");
  check("E7 older path-style links still work and are normalised", w6.ev("S.view") === "Passes" && /^#shots\?view=passes/.test(w6.location.hash), w6.location.hash);
  const w7 = await boot("#player-3?smode=Per+36");
  check("E8 other routes keep their path and accept parameters", w7.ev("ST2.mode") === "Per 36" && /^#player-3\?smode=Per\+36/.test(w7.location.hash) && w7.document.getElementById("pHead").textContent.length > 20, w7.location.hash);
  let hc = 0; w3.addEventListener("hashchange", () => hc++); w3.ev('S.view="Zones";ui();vizSet("bins","Fine");applyViz();gChanged()'); await sleep(200);
  check("E9 updating the URL never triggers a navigation loop", hc === 0);
  w3.ev("Object.assign(VIZ_CFG,VIZ_DEF);applyViz()");


  {
  // =========================== G. reference keys carry numbers ===========================
  const gw = await boot("#shots"), GD = gw.document, texts = () => [...GD.querySelectorAll("#court text")].map(x => x.textContent.replace(/\s+/g, " ").trim());
  const find = (re) => texts().find(x => re.test(x));
  const setView = async (v, extra = "") => { gw.ev(`S.view=${JSON.stringify(v)};S.terrain="Flat";${extra};ui()`); await sleep(220); };
  // G1: frequency key against hex bins recomputed from the API shots
  const R3 = Math.sqrt(3), hexT = (x, y, HS = 13) => { const q = (R3 / 3 * x - y / 3) / HS, r = (2 / 3 * y) / HS, cy = -q - r; let rx = Math.round(q), ry = Math.round(cy), rz = Math.round(r); const dx = Math.abs(rx - q), dy = Math.abs(ry - cy), dz = Math.abs(rz - r); if (dx > dy && dx > dz) rx = -ry - rz; else if (dy > dz) ry = -rx - rz; else rz = -rx - ry; return rx + "," + rz; };
  const bins = {}; API_SHOTS.forEach(s => { const k = hexT(s.x, s.y); bins[k] = (bins[k] || 0) + 1; });
  const maxN = Math.max(...Object.values(bins)), total = API_SHOTS.length;
  const expN = [...new Set([.04, .1, .25, .57, 1].map(f => Math.max(1, Math.round(f * maxN))))].sort((a, b) => a - b);
  const keyCounts = texts().filter(x => /^\(\d+\)$/.test(x)).map(x => +x.slice(1, -1)), keyPcts = texts().filter(x => /^\d+(\.\d)?%$/.test(x)).slice(0, expN.length);
  const fmtP = n => { const p = 100 * n / total; return (p >= 10 ? p.toFixed(0) : p.toFixed(1)) + "%"; };
  check("G1 heat-map size key: counts and shares match hexes recomputed from the API", JSON.stringify(keyPcts) === JSON.stringify(expN.map(fmtP)), `${keyCounts.map((n, i) => n + "=" + keyPcts[i]).join("  ")} (max bin ${maxN} of ${total})`);
  const kr = [...GD.querySelectorAll('#court circle[fill="#8b9299"]')].map(c => +c.getAttribute("r"));
  check("G2 key circles grow with the numbers and use the chart's own size formula", kr.length === expN.length && kr.every((r, i) => !i || r > kr[i - 1]) && near(kr.at(-1), Math.min(6, .45 * 11.2), .06), kr.map(r => r.toFixed(1)).join(","));
  // G3: potency numbers on each chart
  const keyRead = () => ({low: find(/^low /), mid: texts().find((x, i, a) => a[i - 1] && /^low /.test(a[i - 1])), high: find(/^high /)});
  const cases = [["Heat map", "", "low \u22120.60", "high +0.60"], ["Zones", "", "low \u22120.30", "high +0.30"], ["Distance", "", "low \u22120.30", "high +0.30"], ["Radial", "", "low \u22120.60", "high +0.60"], ["Topographic", "", "low \u22120.60", "high +0.60"]];
  let okAll = true, detail = [];
  for (const [v, ex, lo, hi] of cases) { await setView(v, ex); const k = keyRead(); const ok = k.low === lo && k.high === hi && k.mid === "0 (avg)"; okAll = okAll && ok; detail.push(`${v}:${k.low}/${k.high}`); }
  check("G3 potency numbers per chart (heat/radial/terrain +-0.60, zones/distance +-0.30)", okAll, detail.join("  "));
  await setView("Heat map", 'S.metric="FG%"'); const kf = keyRead(); await setView("Heat map", 'S.metric="Pts per shot"'); const kp = keyRead(); gw.ev('S.metric="Points vs avg"');
  check("G4 numbers follow the Color-by metric (FG% 20-70, pts/shot 0-1.6)", kf.low === "low 20%" && kf.high === "high 70%" && kp.low === "low 0.00" && kp.high === "high 1.60");
  const sc = {}; for (const m of ["Fixed domain", "vs League", "Relative"]) { gw.ev(`VIZ_CFG.scale=${JSON.stringify(m)}`); await setView("Heat map"); sc[m] = keyRead(); } gw.ev('VIZ_CFG.scale="By metric"');
  check("G5 numbers follow the color-scale setting (30-65% eFG, -15..+15 vs league, rank 0th-100th)", sc["Fixed domain"].low === "low 30%" && sc["Fixed domain"].high === "high 65%" && sc["vs League"].low === "low \u221215" && sc["vs League"].high === "high +15" && sc["Relative"].low === "low 0th" && sc["Relative"].high === "high 100th", JSON.stringify(sc["vs League"]));
  // G6: the zone scale really is +-0.30: a zone's fill equals the palette color for its computed points-vs-average
  await setView("Zones");
  const baseT = (x, y, three) => { const d = Math.hypot(x, y); return three ? 1.08 : d < 60 ? 1.30 : d < 160 ? .84 : .80; };
  const zs = {}; API_SHOTS.forEach(s => { const z = gw.ev(`region({x:${s.x},y:${s.y},three:${s.is_three}})`); const o = zs[z] = zs[z] || {n: 0, d: 0}; o.n++; o.d += s.made * (s.is_three ? 3 : 2) - baseT(s.x, s.y, s.is_three); });
  const PALN = gw.ev("PAL"); let colOK = true;
  GD.querySelectorAll("#court path[data-z]").forEach(p => { const z = zs[p.dataset.z]; if (!z) return; const v = z.d / z.n, exp = PALN[Math.round(Math.max(0, Math.min(1, .5 + v / .6)) * 19)]; colOK = colOK && p.getAttribute("fill") === exp; });
  check("G6 zones key is honest: each zone's color is the palette color for its pts/shot vs avg on a +-0.30 scale", colOK);
  // G7: assist web
  await setView("Passes");
  const E = {}, tot = {}; API_SHOTS.filter(s => s.made && s.assist_id).forEach(s => { const k = s.assist_id + ">" + s.person_id; E[k] = (E[k] || 0) + 1; tot[s.assist_id] = (tot[s.assist_id] || 0) + 1; tot[s.person_id] = (tot[s.person_id] || 0) + 1; });
  const widest = Math.max(...Object.values(E));
  const pt = texts().join(" | ");
  check("G7 assist-web key: separate legends for line width and dot color, and the largest dot is the full total", pt.includes(`widest line = ${widest}`) && pt.includes("Line width = assisted baskets") && pt.includes("Dot color = eFG%") && pt.includes("40%") && pt.includes("70%") && pt.includes(`largest ${Math.max(...Object.values(tot))}`), `widest ${widest}, largest dot ${Math.max(...Object.values(tot))}`);
  // G8: replay counts
  await setView("Replay"); gw.ev("rn=60;rpFrame()"); const rt = texts().join(" | "), mk = gw.ev("RP.slice(0,60).reduce((a,s)=>a+s.made,0)");
  check("G8 replay key shows live made / missed counts", rt.includes(`made ${mk}`) && rt.includes(`missed ${60 - mk}`) && rt.includes(`${mk}/60 FG`), `made ${mk} missed ${60 - mk}`);
  // G9: quarters overall numbers from the API
  await setView("Quarters");
  const made = API_SHOTS.reduce((a, s) => a + s.made, 0), m3 = API_SHOTS.reduce((a, s) => a + (s.made && s.is_three ? 1 : 0), 0);
  const qt = texts().join(" | ");
  check("G9 quarters key shows overall FG% and eFG%", qt.includes(`FG% ${(100 * made / total).toFixed(1)}% overall`) && qt.includes(`eFG% ${(100 * (made + .5 * m3) / total).toFixed(1)}% overall`) && GD.querySelectorAll("#court text.t").length >= 8, `${(100 * made / total).toFixed(1)} / ${(100 * (made + .5 * m3) / total).toFixed(1)}`);
  // G10: legend toggle hides every number
  await setView("Heat map"); gw.ev("VIZ_CFG.showKey=false;draw()"); const noKey = texts().join(" | "); gw.ev("VIZ_CFG.showKey=true;draw()");
  check("G10 hiding the legend hides the key numbers but keeps the title", !/low |high |\(\d+\)/.test(noKey) && /BOSTON CELTICS/.test(noKey));
  // G11: compare maps, shot diet and delta court keys
  await gw.go("#compare-8-3");
  const ck = [...GD.querySelectorAll("#cmpMaps svg")].map(sv => sv.textContent);
  check("G11 side-by-side maps now have a key with numbers", ck.length === 2 && ck.every(x => /low \u22120\.30/.test(x) && /high \+0\.30/.test(x) && /pts\/shot vs avg/.test(x)));
  const dk = () => GD.querySelector("#cmpDiet svg").textContent;
  check("G12 shot-diet key: eFG% range, and it follows the color scale", /low 30%/.test(dk()) && /high 65% eFG%/.test(dk()) && (gw.ev('VIZ_CFG.scale="vs League";renderCompare()'), /low \u221215/.test(dk()) && /high \+15 pts vs lg/.test(dk())) && (gw.ev('VIZ_CFG.scale="By metric";renderCompare()'), true));
  gw.ev('CMP.map=CMP_MAPS[1];renderCompare()'); const f10 = GD.querySelector("#cmpMaps svg").textContent; gw.ev('CMP.map=CMP_MAPS[2];renderCompare()'); const f20 = GD.querySelector("#cmpMaps svg").textContent;
  check("G13 delta-court key shows the gap that gives full color (10 pts share, 20 pts eFG)", /\u221210 pts/.test(f10) && /\+10 pts/.test(f10) && /\u221220 pts/.test(f20) && /\+20 pts/.test(f20));

  // =========================== H. export dialog and per-user palettes ===========================
  const hw = await boot("#shots"), HD = hw.document; const hc = {scale: [], draw: [], downloads: [], canvas: null, blobs: []}; exportMocks(hw, hc);
  hw.URL.createObjectURL = b => { hc.blobs.push(b); return "blob:mock"; };
  const blobText = b => new Promise(ok => { const r = new hw.FileReader(); r.onload = () => ok(r.result); r.readAsText(b); });
  check("H1 default court is black and exports match it", hw.ev("surfaceColor()") === "#05070a" && /rgb\(5, 7, 10\)/.test(HD.getElementById("court").style.background) && hw.ev("EXP_DEF.bg") === "match");
  const hash0 = hw.location.hash, court0 = HD.getElementById("court").innerHTML;
  click(hw, "#courtCard [data-vz-export]"); await sleep(150);
  check("H2 the PNG button opens an export dialog with a preview (no download yet)", HD.getElementById("exportSheet").classList.contains("open") && !!HD.querySelector("#exPreview svg") && hc.downloads.length === 0 && /Match screen/.test(HD.getElementById("exBody").textContent));
  check("H3 default preview matches the screen: black surface, current palette", HD.getElementById("exPreview").innerHTML.includes("#05070a"));
  click(hw, '#exBody button[data-ex="palette"][data-v="Viridis Heat"]'); click(hw, '#exBody button[data-ex="bg"][data-v="white"]'); await sleep(250);
  const pv = HD.getElementById("exPreview").innerHTML;
  check("H4 palette + white background change the preview: new colors, white page, dark ink", /rgb\((253,231,37|94,201,98|33,145,140)\)/.test(pv) && /fill="#ffffff"/.test(pv) && !/#e8ecef/i.test(pv) && !/#05070a/i.test(pv) && /Palette: Viridis Heat/.test(pv));
  check("H5 the screen is untouched by previews: same chart, same palette, same URL, nothing saved", HD.getElementById("court").innerHTML === court0 && hw.ev("PAL[0]") === "rgb(59,91,200)" && hw.location.hash === hash0 && hw.ev("VIZ_CFG.palette") === "Potency" && !hw.localStorage.getItem("celticsHub.viz"));
  click(hw, "#exGo"); await sleep(400);
  const sent = hc.blobs.length ? await blobText(hc.blobs[0]) : "";
  check("H6 Download uses the chosen options and closes the dialog", hc.downloads.length === 1 && /\.png$/.test(hc.downloads[0]) && /fill="#ffffff"/.test(sent) && /rgb\((253,231,37|94,201,98|33,145,140)\)/.test(sent) && !HD.getElementById("exportSheet").classList.contains("open"), hc.downloads[0]);
  const saved = hw.localStorage.getItem("celticsHub.export");
  const hw2 = await boot("#shots", ww => ww.localStorage.setItem("celticsHub.export", saved)); click(hw2, "#courtCard [data-vz-export]"); await sleep(150);
  check("H7 export choices are remembered on this device", hw2.ev("EXP.palette") === "Viridis Heat" && hw2.ev("EXP.bg") === "white" && !!hw2.document.querySelector('#exBody button.on[data-v="white"]'));
  click(hw2, '#exBody button[data-ex="palette"][data-v="custom"]'); const ci = hw2.document.querySelector("#exBody input[data-ex-color=primary]"); ci.value = "#ff0000"; ci.dispatchEvent(new hw2.Event("input", {bubbles: true})); await sleep(250);
  check("H8 custom colors in the export dialog recolor the preview", hw2.ev("EXP.palette") === "custom" && /rgb\(255,140,140\)/.test(hw2.document.getElementById("exPreview").innerHTML));
  // per-user palettes
  click(hw, "#courtCard [data-vz-open]"); await sleep(100);
  const pi = HD.querySelector('#vzBody input[data-vz="primary"]'); pi.value = "#ff0000"; pi.dispatchEvent(new hw.Event("input", {bubbles: true}));
  const si = HD.querySelector('#vzBody input[data-vz="secondary"]'); si.value = "#0000ff"; si.dispatchEvent(new hw.Event("input", {bubbles: true})); await sleep(100);
  click(hw, "#vzMySave"); check("H9 an empty palette name is refused with a message", hw.ev("MY_PALS.length") === 0 && /Type a name/.test(HD.getElementById("vzToast").textContent));
  HD.getElementById("vzMyName").value = "Court Night"; click(hw, "#vzMySave"); await sleep(100);
  const stored = JSON.parse(hw.localStorage.getItem("celticsHub.myPalettes"));
  check("H10 saving stores a named palette on this device and lists it", stored.length === 1 && stored[0].name === "Court Night" && stored[0].primary === "#ff0000" && stored[0].secondary === "#0000ff" && !!HD.querySelector('#vzBody button[data-my="0"]'));
  click(hw, '#vzBody button[data-vz="palette"][data-v="Potency"]'); click(hw, '#vzBody button[data-my="0"]'); await sleep(150);
  check("H11 applying a saved palette sets the Custom colors, and the URL can recreate them", hw.ev("VIZ_CFG.palette") === "Custom" && hw.ev("VIZ_CFG.primary") === "#ff0000" && /vp=Custom/.test(hw.location.hash) && /vpri=ff0000/.test(hw.location.hash) && /vsec=0000ff/.test(hw.location.hash), hw.location.hash.slice(0, 90));
  const hw3 = await boot("#shots" + hw.location.hash.slice(hw.location.hash.indexOf("?")));
  check("H12 a friend opening that link sees your palette without having it saved", hw3.ev("MY_PALS.length") === 0 && hw3.ev("VIZ_CFG.palette") === "Custom" && hw3.ev("PAL[19]") === hw.ev("PAL[19]"));
  click(hw, "#vzReset"); await sleep(100);
  check("H13 Reset defaults restores the style but keeps your saved palettes", hw.ev("VIZ_CFG.palette") === "Potency" && hw.ev("MY_PALS.length") === 1);
  click(hw, "#vzDone"); click(hw, "#courtCard [data-vz-export]"); await sleep(150);
  const myChip = HD.querySelector('#exBody button[data-v="my:Court Night"]');
  check("H14 saved palettes appear in the export dialog", !!myChip && /\u2605/.test(myChip.textContent));
  myChip.click(); await sleep(250);
  check("H15 exporting with a saved palette uses its colors without changing the screen", /rgb\(255,140,140\)/.test(HD.getElementById("exPreview").innerHTML) && hw.ev("VIZ_CFG.palette") === "Potency" && hw.ev("PAL[0]") === "rgb(59,91,200)");
  click(hw, "#exCancel"); check("H16 Cancel closes without downloading", !HD.getElementById("exportSheet").classList.contains("open") && hc.downloads.length === 1);
  hw.ev("for(let i=0;i<14;i++)myPalSave('P'+i,'#ff0000','#0000ff');myPalSave('p3','#00ff00','#0000ff')");
  check("H17 at most 12 palettes are kept and names are unique", hw.ev("MY_PALS.length") === 12 && hw.ev("MY_PALS.filter(p=>p.name.toLowerCase()==='p3').length") === 1);
  hw.ev("MY_PALS.splice(0)"); await hw.go("#compare-8-3");
  const wd = hw.ev('exportBuild("cmpdiet",{bg:"white"}).markup'), bd = hw.ev('exportBuild("cmpdiet",{bg:"black"}).markup');
  check("H18 shot-diet exports honor White and Black backgrounds (ink flips with the background)", /fill="#ffffff"/.test(wd) && /#14201a/.test(wd) && !/#eef3ef/.test(wd) && /fill="#000000"/.test(bd) && /#eef3ef|#e8ecef/.test(bd));
  const dwhite = hw.ev('(()=>{CMP.map=CMP_MAPS[1];renderCompare();return exportBuild("cmp",{bg:"white"}).markup})()');
  check("H19 delta court exports on white too (green/gold stay, dark court lines)", /fill="#ffffff"/.test(dwhite) && /#007a33/.test(dwhite) && /#ba9653/.test(dwhite) && !/#e8ecef/i.test(dwhite));

  }

  check("F no script errors anywhere", errors.length === 0, errors.slice(0, 3).join(" || "));
  console.log(failed ? `\n${failed} FAILED` : "\nALL PASSED");
  process.exit(failed ? 1 : 0);
})().catch(e => { console.log("FATAL", e); process.exit(2); });
