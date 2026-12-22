// Phase 1 bug fixes, deployment glue, reduced-motion / touch rules, and a check of the Step 1 pieces already in the page.
const {JSDOM, VirtualConsole} = require("jsdom");
const http = require("http"), fs = require("fs");
const BASE = "http://127.0.0.1:8765", STATIC = "http://127.0.0.1:8766", FILE = process.argv[2] || "../../Celtics_Hub.html";
const sleep = ms => new Promise(r => setTimeout(r, ms));
let failed = 0; const errors = [];
const check = (name, ok, extra = "") => { console.log((ok ? "PASS " : "FAIL ") + name + (extra ? "  " + extra : "")); if (!ok) failed++; };

async function boot(url, preload = null, wait = 2600) {
  const vc = new VirtualConsole();
  vc.on("jsdomError", e => errors.push((e.detail && e.detail.stack || e.message).split("\n").slice(0, 2).join(" | ")));
  const dom = await JSDOM.fromURL(url, {runScripts: "dangerously", pretendToBeVisual: true, virtualConsole: vc,
    beforeParse(w) { w.fetch = (u, o) => fetch(u, o); w.scrollTo = () => {}; w.matchMedia = q => ({matches: false, media: q, addListener() {}, addEventListener() {}}); if (preload) preload(w); }});
  const w = dom.window; await sleep(wait);
  w.ev = c => w.eval(c); w.go = async h => { w.location.hash = h; await sleep(450); };
  return w;
}
const allCss = w => [...w.document.styleSheets].flatMap(ss => [...ss.cssRules].map(r => r.cssText)).join("\n");

(async () => {
  const html = fs.readFileSync(FILE, "utf8");
  const srv = http.createServer((q, r) => { r.setHeader("Content-Type", "text/html; charset=utf-8"); r.end(html); }).listen(8766);

  // ======================= deployment =======================
  const root = await fetch(BASE + "/"), rootHtml = await root.text(), lite = await (await fetch(BASE + "/lite")).text();
  check("D1 the backend serves the full hub at / (with its own address injected) and the small page at /lite",
    root.ok && /window\.CELTICS_API=location\.origin/.test(rootHtml) && rootHtml.indexOf("CELTICS_API=location.origin") < rootHtml.indexOf("celticsHub.api") && /id="homeView"/.test(rootHtml)
    && /id="view-stats"/.test(lite) && !/CELTICS_API/.test(lite) && root.headers.get("cache-control") === "no-cache");
  const w = await boot(BASE + "/"), D = w.document;
  check("D2 opened from the backend it goes live with no setup", w.CELTICS_API === BASE && w.ev("API") === BASE && w.ev("LEAGUE.length") > 0 && w.ev("GAMES.length") === 12 && D.querySelector(".top .badge").style.display === "none", `league ${w.ev("LEAGUE.length")}, games ${w.ev("GAMES.length")}`);
  const s1 = await boot(STATIC + "/?api=" + BASE + "/");
  check("D3 a plain file / static host works with ?api= (trailing slash tolerated) and remembers it", s1.ev("API") === BASE && s1.ev("LEAGUE.length") > 0 && s1.localStorage.getItem("celticsHub.api") === BASE + "/");
  const s2 = await boot(STATIC + "/", ww => ww.localStorage.setItem("celticsHub.api", BASE));
  check("D4 later visits need no parameter", s2.ev("API") === BASE && s2.ev("LEAGUE.length") > 0);
  const s3 = await boot(STATIC + "/?api=", ww => ww.localStorage.setItem("celticsHub.api", BASE), 1500);
  check("D5 ?api= with nothing clears it and falls back to sample data", s3.ev("API") === "" && s3.localStorage.getItem("celticsHub.api") === null && s3.ev("LEAGUE.length") >= 400);
  const s4 = await boot(STATIC + "/?api=javascript:alert(1)", null, 1200);
  check("D6 addresses that are not http(s) are ignored", s4.ev("API") === "");

  // ======================= Phase 1 bug fixes =======================
  const p = await boot(BASE + "/#shots"), PD = p.document;
  const src = p.ev("passes.toString()");
  p.ev('S.view="Passes";ui()'); await sleep(250); const passesDrew = /ASSIST WEB/.test(PD.getElementById("court").textContent);
  p.ev('S.view="Heat map";ui()'); await sleep(200);
  check("P1 Bug 1: assist web no longer shadows base(); shot charts still work after it", !/const base=/.test(src) && /qShots/.test(src) && passesDrew && p.ev("typeof base")==="function" && p.ev("base(0,0,0)") === 1.3 && PD.querySelectorAll("#court circle, #court polygon").length > 30);

  const h = await boot(BASE + "/#home");
  check("P2a Bug 2: starting on Home no longer draws the hidden shot chart", h.document.getElementById("court").innerHTML === "", "court is empty until its tab is opened");
  const dl1 = await boot(BASE + "/#shots-player-3"), dl2 = await boot(BASE + "/#shots?scope=player&pick=3&view=passes");
  check("P2b Bug 2: deep links to a player survive startup (route decides, ui does not overwrite)", dl1.ev("S.scope") === "Player" && String(dl1.ev("S.pick")) === "3" && dl1.document.getElementById("pick").value === "3" && dl2.ev("S.view") === "Passes" && String(dl2.ev("S.pick")) === "3" && /scope=player&pick=3/.test(dl1.location.hash), dl1.location.hash);
  const bad = await boot(BASE + "/#shots?scope=player&pick=99999");
  check("P2c Bug 2: an unknown player in a link falls back to a real one instead of crashing", bad.ev("PLAYERS.some(p=>String(p.id)===String(S.pick))") && bad.document.querySelectorAll("#court circle").length > 10);
  p.ev('S.scope="Player";S.pick="3";ui()'); await sleep(150);
  const mine = p.ev('SHOTS.filter(s=>String(s.pid)==="3").length'), seen = p.ev("filtered().length");
  check("P2d Bug 2: ids compare as strings (pick '3' finds player 3's shots)", mine > 0 && seen === mine, `${seen}/${mine}`);
  p.ev('S.scope="Team";S.pick=null;ui()');

  const c0 = p.ev("courtLines()");
  const thrown = p.ev('(()=>{try{courtLines(()=>{throw new Error("projection failed")});return false}catch(e){return true}})()');
  p.ev("T3={F:null,Z:null,tt:()=>0,mk:[]}"); const t3 = p.ev("(()=>{try{render3();return false}catch(e){return true}})()");
  check("P3 Bug 3: a failure while drawing in 3D leaves 2D court lines untouched (no shared projection to restore)", thrown && t3 && p.ev("courtLines()") === c0 && p.ev("typeof PJ") === "undefined");
  p.ev("T3=null");

  const q = JSON.parse(p.ev(`JSON.stringify((()=>{const f=homeFromApi,Q=[25,25,25,25,20,20,20,20],g={game_id:"1",home:"BOS",away:"MIA",home_score:100,away_score:90,status:3,period:4,clock:"PT00M00.0S"};
    const a=f({latest:{...g,periods:{home:[25,25,25,25],away:[20,20,20,20]}},leaders:{PTS:{id:1,player:"A",value:20}},recent:null,upcoming:{game_id:"2",home:"ORL",away:"BOS",start_utc:"2026-12-20T00:00:00Z"},reddit:undefined});
    const b=f({latest:[{...g,periods:JSON.stringify({home:[25,25,25,25],away:[20,20,20,20]})}],leaders:{PTS:[{id:2,player:"B",value:11}]}});
    const c=f({latest:{...g,periods:"not json"}}),d=f(null),e=f({}),h=f({latest:[],leaders:{PTS:[]},recent:[null]});
    return{aQ:JSON.stringify(a.latest.quarters)===JSON.stringify(Q),aLead:a.leaders[0].v,aRecent:a.recent.length,aNext:a.next.length,bQ:JSON.stringify(b.latest.quarters)===JSON.stringify(Q),bLead:b.leaders[0].v,
     cQ:c.latest.quarters,dNull:d.latest===null,eNull:e.latest===null,hOk:h.latest===null&&h.leaders.length===0&&h.recent.length===0}})())`));
  check("P4 Bug 4: /home parsing accepts object or array, string or object periods, and survives missing parts", q.aQ && q.aLead === 20 && q.aRecent === 0 && q.aNext === 1 && q.bQ && q.bLead === 11 && q.cQ === null && q.dNull && q.eNull && q.hOk, JSON.stringify(q).slice(0, 120));

  let raf = 0; const rafOrig = p.requestAnimationFrame.bind(p); p.requestAnimationFrame = f => { raf++; return rafOrig(f); };
  p.ev('S.view="Replay";ui()'); await sleep(350);
  check("P5a Bug 5: opening Replay does not start playback", p.ev("rplay") === false && p.ev("rn") === 0 && raf <= 1 && PD.getElementById("rpPlay").textContent === "Play", `animation frames requested: ${raf}`);
  p.ev("window.__n=0;const __o=statsRow;statsRow=function(d){__n++;return __o(d)}");
  p.ev("rn=10;rpFrame(true)"); const n1 = p.ev("__n"); p.ev("rpFrame()"); p.ev("rn=10.6;rpFrame()"); const n2 = p.ev("__n"); p.ev("rn=11;rpFrame()"); const n3 = p.ev("__n");
  check("P5b Bug 5: frame statistics are computed once per shot, not once per animation tick", n1 === 1 && n2 === 1 && n3 === 2, `${n1} -> ${n2} -> ${n3}`);
  p.ev("rn=0;rpFrame(true)"); click(p, "#rpPlay"); await sleep(600); const moved = p.ev("rn"); click(p, "#rpPlay"); await sleep(100); const stopped = p.ev("rn"); await sleep(250);
  check("P5c Bug 5: Play starts it, Pause stops it", moved > 5 && p.ev("rplay") === false && p.ev("rn") === stopped, `reached ${moved.toFixed(1)} shots`);
  p.ev("rn=7;rplay=false;rpFrame(true)"); p.ev('vizSet("markerScale",1.2);vizChanged()'); await sleep(200);
  check("P5d Bug 5: restyling the chart keeps the replay where it was (paused)", p.ev("rn") === 7 && p.ev("rplay") === false);
  p.ev("S.q=2;ui()"); await sleep(150);
  check("P5e Bug 5: changing the shots shown (quarter) rewinds it", p.ev("rn") === 0 && p.ev("rplay") === false); p.ev("S.q=0;ui()");

  p.ev('S.view="Zones";ui()'); await sleep(150);
  const setSel = () => p.ev('rsel={k:1,j:2};psel=5;zsel="At the rim";dsel=3'), sel = () => JSON.stringify(p.ev("[rsel,psel,zsel,dsel]"));
  setSel(); p.ev("draw()"); const kept = sel();
  setSel(); p.ev('S.scope="Player";S.pick=3;draw()'); const afterScope = sel();
  setSel(); p.ev("S.q=2;draw()"); const afterQ = sel();
  p.ev('S.scope="Team";S.pick=null;S.q=0;draw()'); setSel(); p.ev("GF.last=5;gChanged()"); const afterFilter = sel();
  check("P6 Bug 6: selections survive plain redraws but reset when scope, player, quarter or games change", kept === '[{"k":1,"j":2},5,"At the rim",3]' && afterScope === "[null,null,null,null]" && afterQ === "[null,null,null,null]" && afterFilter === "[null,null,null,null]", `${kept.slice(0, 30)} | ${afterScope} | ${afterQ} | ${afterFilter}`);
  p.ev("GF.last=0;gChanged()");

  // ======================= reduced motion + touch =======================
  const css = allCss(p);
  const rm = await boot(BASE + "/#shots", ww => { ww.matchMedia = qq => ({matches: /reduce/.test(qq), media: qq, addListener() {}, addEventListener() {}}); }, 1800);
  check("R1 reduced-motion and 44px touch-target rules are in place, and smooth scrolling respects the setting", /prefers-reduced-motion/.test(css) && /pointer:\s*coarse/.test(css) && /min-height:\s*44px/.test(css) && rm.ev("SMOOTH()") === "auto" && p.ev("SMOOTH()") === "smooth");

  // ======================= Step 1 pieces already in the page =======================
  const mqBig = [...p.document.styleSheets].flatMap(ss => [...ss.cssRules]).filter(r => r.media && /min-width:\s*960px/.test(r.media.mediaText) && r.cssRules.length >= 10).length;
  check("S1 desktop split-screen layout: from 960px the page widens to 1120px and the chart + stats sit in two columns", mqBig >= 1 && /@media \(min-width:960px\)\{[\s\S]*?main\{max-width:1120px[^}]*\}[\s\S]*?\.split\{display:grid;grid-template-columns:1\.2fr 1fr/.test(html));
  const g = await boot(BASE + "/#game-0022600001", null, 3200), GD = g.document;
  const gm = await (await fetch(BASE + "/games/0022600001")).json(), plays = await (await fetch(BASE + "/games/0022600001/plays?after=0")).json();
  const margin = gm.game.home_score - gm.game.away_score;           // Boston is the home team in the seeded games
  const flowSvg = GD.querySelector("#gFlow svg"), finalLbl = flowSvg && [...flowSvg.querySelectorAll("text.tb")].map(t => t.textContent).pop();
  check("S2 Game-Flow worm: drawn from play-by-play, ends at the real final margin, shows overtime", !!flowSvg && parseInt(String(finalLbl).replace("\u2212", "-"), 10) === margin && /OT/.test(flowSvg.textContent), `final ${finalLbl} vs ${margin}`);
  // independent run detection: 10+ points for one side while the other scores at most 2
  const ev = []; let ph = 0, pa = 0; plays.sort((a, b) => a.action_number - b.action_number).forEach(pl => { const hh = +pl.score_home, aa = +pl.score_away; if (hh > ph) ev.push({team: 1, pts: hh - ph}); if (aa > pa) ev.push({team: -1, pts: aa - pa}); ph = hh; pa = aa; });
  let anyRun = false; for (const side of [1, -1]) for (let i = 0; i < ev.length; i++) { if (ev[i].team !== side) continue; let f = 0, a = 0; for (let j = i; j < ev.length; j++) { if (ev[j].team === side) f += ev[j].pts; else a += ev[j].pts; if (a > 2) break; if (f >= 10) anyRun = true; } }
  const pills = [...GD.querySelectorAll("#gFlow .runpill")].map(x => x.textContent), okPills = pills.every(t => { const m = /(\d+)\u2013(\d+) run/.exec(t); return m && +m[1] >= 10 && +m[2] <= 2; });
  check("S3 scoring-run pills only appear for real runs (10+ unanswered by more than 2) and are shown whenever one exists", okPills && pills.length <= 3 && (pills.length > 0) === anyRun, `${pills.length} pills; independent scan finds a run: ${anyRun}`);
  const pb = await boot(BASE + "/#player-3", null, 2800), cb = await boot(BASE + "/#compare-8-3", null, 2800);
  const pt = pb.document.getElementById("pBlurb").textContent.replace(/\s+/g, " ").trim(), ct = cb.document.getElementById("cBlurb").textContent.replace(/\s+/g, " ").trim();
  check("S4 scouting blurbs are present on the player and compare pages", pt.length > 60 && /Diallo|BOS3/.test(pt) && ct.length > 60, `"${pt.slice(0, 90)}..."`);

  check("Z no script errors anywhere", errors.length === 0, errors.slice(0, 3).join(" || "));
  srv.close(); console.log(failed ? `\n${failed} FAILED` : "\nALL PASSED"); process.exit(failed ? 1 : 0);
})().catch(e => { console.log("FATAL", e); process.exit(2); });
function click(w, sel) { const b = w.document.querySelector(sel); if (!b) throw new Error("missing " + sel); b.click(); }
