const {JSDOM, VirtualConsole} = require("jsdom");
const fs = require("fs");
const BASE = "http://127.0.0.1:8765";
const html = fs.readFileSync(process.argv[2] || "../../Celtics_Hub.html", "utf8").replace('const API=window.CELTICS_API||"";', `const API="${BASE}";`);
const errors = [];
const vc = new VirtualConsole();
vc.on("jsdomError", e => errors.push("jsdomError: " + (e.detail && e.detail.stack || e.message).split("\n")[0]));
vc.on("error", (...a) => errors.push("console.error: " + a.join(" ").slice(0, 200)));
const sleep = ms => new Promise(r => setTimeout(r, ms));
let failed = 0;
const check = (name, ok, extra = "") => { console.log((ok ? "PASS " : "FAIL ") + name + (extra ? "  " + extra : "")); if (!ok) failed++; };

(async () => {
  const dom = new JSDOM(html, {runScripts: "dangerously", pretendToBeVisual: true, url: BASE + "/", virtualConsole: vc,
    beforeParse(w) { w.fetch = (u, o) => fetch(u, o); w.scrollTo = () => {}; w.matchMedia = w.matchMedia || (() => ({matches: false, addListener() {}, addEventListener() {}})); }});
  const w = dom.window, d = w.document;
  await sleep(2500);
  w.location.hash = "#stats"; await sleep(400);
  const nLeague = w.eval("LEAGUE.length"), nOO = w.eval("ONOFF.players.length"), nGames = w.eval("GAMES.length");
  check("page loaded live data", nLeague === 40 && nOO > 100 && nGames === 12, `LEAGUE=${nLeague} ONOFF.players=${nOO} GAMES=${nGames}`);
  const heads = () => [...d.querySelectorAll("#stTbl thead th")].map(t => t.textContent.replace(/[▾▴ ]/g, "").trim());
  const rows = () => [...d.querySelectorAll("#stTbl tbody tr")];
  const cell = (tr, label) => parseFloat(tr.children[heads().indexOf(label)].textContent.replace("+", ""));
  check("stats table renders Celtics rows", rows().length === 10, `${rows().length} rows`);
  const clickChip = (key, val) => { const b = d.querySelector(`button[data-s="${key}"][data-v="${val}"]`); if (!b) throw new Error(`no chip ${key}=${val}`); b.click(); };

  // backend truth to compare against
  const api = await (await fetch(BASE + "/stats?team=BOS&min_gp=1&min_mpg=1")).json();
  const byId = Object.fromEntries(api.map(p => [String(p.id), p]));
  const mismatch = (mode, field, label) => {
    clickChip("mode", mode);
    let worst = 0, n = 0;
    rows().forEach(tr => { const p = byId[tr.dataset.pid]; if (!p) return; n++; worst = Math.max(worst, Math.abs(cell(tr, label) - p[field].pts)); });
    return [worst, n];
  };
  let [worst, n] = mismatch("Per 75", "per_75", "PTS");
  check("Per 75 PTS in the browser equals backend /stats per_75", worst <= 0.15 && n === 10, `max diff ${worst.toFixed(2)} over ${n} players`);
  [worst, n] = mismatch("Per 100", "per_100", "PTS");
  check("Per 100 PTS in the browser equals backend /stats per_100", worst <= 0.15 && n === 10, `max diff ${worst.toFixed(2)}`);
  clickChip("mode", "Per game");
  const pg = rows().every(tr => Math.abs(cell(tr, "PTS") - byId[tr.dataset.pid].per_game.pts) <= 0.15);
  check("Per game PTS equals backend per_game", pg);

  // net rating from front-end on/off math vs backend
  const netOk = rows().every(tr => { const p = byId[tr.dataset.pid]; return p.impact.net_rtg == null || Math.abs(cell(tr, "NET") - p.impact.net_rtg) <= 0.2; });
  check("NET column (front-end on/off math) equals backend net_rtg", netOk);

  // league percentile shading uses /league
  check("League percentile note mentions NBA players", /percentiles vs \d+ NBA players/.test(d.getElementById("stNote").textContent), d.getElementById("stNote").textContent.slice(0, 90));

  // presets
  clickChip("preset", "Scoring"); check("Scoring preset trims columns", heads().length === 1 + 7, heads().join(","));
  clickChip("preset", "All"); check("All preset restores columns", heads().length === 16);

  // percentile bars
  clickChip("show", "Bars"); check("Bars mode draws percentile bars", d.querySelectorAll("#stTbl td.pbar i").length > 50, `${d.querySelectorAll("#stTbl td.pbar i").length} bars`);
  clickChip("show", "Percentiles"); check("Percentiles mode shows ranks", /^\d{1,2}$/.test(rows()[0].children[3].textContent.trim()));
  clickChip("show", "Values");

  // scatter
  const sc = () => d.getElementById("stScatter");
  const mine = () => sc().querySelectorAll('circle[style*="var(--green)"]').length, grey = () => sc().querySelectorAll('circle[style*="opacity:.35"]').length;
  check("scatter draws Celtics + NBA dots", mine() === 10 && grey() === 30, `green ${mine()} grey ${grey()}`);
  const sy = sc().querySelector('select[data-sc="y"]'); sy.value = "ast"; sy.dispatchEvent(new w.Event("change", {bubbles: true})); await sleep(50);
  check("changing Y axis re-renders", /AST versus/.test(sc().querySelector("svg").getAttribute("aria-label")));
  clickChip("lg", "Off"); check("NBA players toggle hides grey dots", grey() === 0 && mine() === 10);
  const dot = sc().querySelector("circle[data-pid]"); dot.dispatchEvent(new w.MouseEvent("click", {bubbles: true}));
  check("tapping a dot opens the player", /^#player-\d+$/.test(w.location.hash), w.location.hash);

  // player page + compare still work in the new modes
  w.location.hash = "#stats"; await sleep(100); clickChip("mode", "Per 100");
  w.location.hash = "#compare-1-2"; await sleep(300);
  check("compare view renders in Per 100", d.getElementById("compareView").style.display !== "none");

  check("no script errors", errors.length === 0, errors.slice(0, 3).join(" | "));
  console.log(failed ? `\n${failed} FAILED` : "\nALL PASSED");
  process.exit(failed ? 1 : 0);
})();
