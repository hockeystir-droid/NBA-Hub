// 3D topographic map: the court is the zero plane. Its lines must not move with the data.
const {JSDOM, VirtualConsole} = require("jsdom");
const fs = require("fs");
const BASE = "http://127.0.0.1:8765", FILE = process.argv[2] || "../../Celtics_Hub.html";
const sleep = ms => new Promise(r => setTimeout(r, ms));
let failed = 0; const errors = [];
const check = (name, ok, extra = "") => { console.log((ok ? "PASS " : "FAIL ") + name + (extra ? "  " + extra : "")); if (!ok) failed++; };
const SRC = fs.readFileSync(FILE, "utf8").replace('const API=window.CELTICS_API||"";', `const API="${BASE}";`);
(async () => {
  const vc = new VirtualConsole(); vc.on("jsdomError", e => errors.push(String(e.message).slice(0, 160)));
  const dom = new JSDOM(SRC, {runScripts: "dangerously", pretendToBeVisual: true, url: BASE + "/#shots?view=topo", virtualConsole: vc,
    beforeParse(w) { w.fetch = (u, o) => fetch(u, o); w.scrollTo = () => {}; w.matchMedia = () => ({matches: false, addListener() {}, addEventListener() {}}); }});
  const w = dom.window; await sleep(2800); const ev = c => w.eval(c);
  const court = () => [...w.document.querySelectorAll('#court path[stroke-linejoin="round"][pointer-events="none"]')].map(p => p.getAttribute("d"));
  const order = () => { const k = [...w.document.querySelectorAll("#court > *")]; const first = k.findIndex(e => e.getAttribute && (e.getAttribute("stroke-linejoin") === "round" && e.getAttribute("pointer-events") === "none")), quad = k.findIndex(e => e.tagName === "path" && /^rgb\(/.test(e.getAttribute("fill") || "")); return [first, quad]; };
  ev('S.view="Topographic";S.terrain="3D";S.hgt="Potency";S.q=0;S.yaw=0;S.pitch=42;ui()'); await sleep(250);
  const base = court();
  check("T1 the 3D map draws court lines", base.length >= 8 && ev("S.terrain") === "3D", base.length + " line paths");
  const quads = w.document.querySelectorAll('#court path[fill^="rgb("]').length;
  check("T2 the terrain surface is drawn (so there is data to move the lines)", quads > 100, quads + " surface tiles");
  ev('S.hgt="Volume";ui()'); await sleep(250);
  check("T3 switching height from potency to volume leaves every court line exactly where it was", JSON.stringify(court()) === JSON.stringify(base));
  ev('S.hgt="Potency";S.q=1;ui()'); await sleep(250);
  check("T4 changing the shots (quarter filter) leaves the court lines exactly where they were", JSON.stringify(court()) === JSON.stringify(base) && ev("T3.hi") !== undefined);
  ev("S.q=0;ui()"); await sleep(200);
  const [li, qi] = order();
  check("T5 the court lines are drawn on top of the surface, so the court stays readable over the hills", li >= 0 && qi >= 0 && li > qi, `first tile at ${qi}, lines at ${li}`);
  ev("S.pitch=90;ui()"); await sleep(200);
  const top = court();
  ev('S.pitch=90;S.hgt="Volume";ui()'); await sleep(200);
  check("T6 seen from straight above the lines are also unchanged by height mode", JSON.stringify(top) === JSON.stringify(court()));
  ev("S.pitch=42;S.yaw=35;ui()"); await sleep(200);
  check("T7 rotating the chart still moves the lines (they are a plane in the scene, not stuck to the screen)", JSON.stringify(court()) !== JSON.stringify(base));
  // ground truth: with zero height everything on the floor projects the same way as the 2D formula for that pitch/yaw
  ev("S.yaw=0;S.pitch=42;ui()"); await sleep(200);
  const pts = court()[0].match(/-?\d+\.?\d*/g).map(Number);
  const proj = (x, y) => { const ph = 42 * Math.PI / 180, cp = Math.cos(ph), sp = Math.sin(ph), dy = y - 134, yr = dy, dep = -yr * cp, s = 900 / (900 + dep) * .78; return [250 + x * s, 345 - (-yr * sp) * s]; };
  const first = ev("(()=>{const p=[-250,-52.5];return p})()");
  const e = proj(first[0], first[1]);
  check("T8 a baseline corner lands where a point at height 0 should (independent projection)", Math.abs(pts[0] - e[0]) < .2 && Math.abs(pts[1] - e[1]) < .2, `got ${pts[0]},${pts[1]} expected ${e[0].toFixed(1)},${e[1].toFixed(1)}`);
  check("no script errors", errors.length === 0, errors.slice(0, 2).join(" || "));
  console.log(failed ? `\n${failed} FAILED` : "\nALL PASSED"); process.exit(failed ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
