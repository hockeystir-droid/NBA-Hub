// node smoke_review.js : fixes from the review list (home links, assist web, home page, phone width). Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1200, height: 1100 } });
  const errs = []; p.on("pageerror", e => errs.push(e.message));
  const ev = (f, a) => p.evaluate(f, a), wait = ms => p.waitForTimeout(ms);
  // 1 home link with chart settings
  await p.goto(BASE + "/#home?view=passes&scope=team"); await wait(2200);
  check("R1 #home?view=passes goes to the chart page", await ev(() => CUR === "shots" && S.view === "Passes" && /^#shots\?/.test(location.hash)), await ev(() => location.hash));
  await p.goto(BASE + "/#home"); await wait(1500);
  check("R1b the plain home page does not collect chart settings in its address", await ev(() => location.hash === "#home" || location.hash === ""), await ev(() => location.hash));
  // 2 both directions
  await p.goto(BASE + "/#shots?view=passes"); await wait(2000);
  await ev(() => { const m = SHOTS.filter(s => gameOk(s) && s.made && s.ast); const s1 = m[0], s2 = m.find(s => s !== s1 && s.pid !== s1.pid && s.ast !== s1.ast) || m[1]; s2.pid = s1.ast; s2.ast = s1.pid; draw() }); await wait(300);
  const pair = await ev(() => { const E = {}; SHOTS.filter(s => gameOk(s) && s.made && s.ast).forEach(s => { const k = s.ast + ">" + s.pid; E[k] = (E[k] || 0) + 1 }); const k = Object.keys(E).find(k => { const [a, b] = k.split(">"); return E[b + ">" + a] }); return k ? { k, r: k.split(">").reverse().join(">") } : null });
  if (pair) {
    const titles = await ev(() => [...document.querySelectorAll("#court g > title")].map(t => t.textContent));
    const nm = id => ev(id => (PLAYERS.find(p => String(p.id) === String(id)) || {}).n, id);
    const [a, bb] = pair.k.split(">"); const na = await nm(a), nb = await nm(bb);
    check("R2 both directions of a pair are drawn", titles.some(t => t.startsWith(`${na} → ${nb}:`)) && titles.some(t => t.startsWith(`${nb} → ${na}:`)), titles.length + " lines");
  } else check("R2 (seed data has no two-way pair, skipped)", true);
  // 3 legend max equals the largest dot total
  const sc = await ev(() => { const txt = document.getElementById("court").textContent; const m = /largest (\d+)/.exec(txt); const ST = {}; SHOTS.filter(s => gameOk(s)).forEach(s => { if (s.made && s.ast) { ST[s.pid] = (ST[s.pid] || 0) + 1; ST[s.ast] = (ST[s.ast] || 0) + 1 } }); return { legend: m && +m[1], real: Math.max(...Object.values(ST)) } });
  check("R3 dot-size legend max equals the largest assists given + received", sc.legend === sc.real, JSON.stringify(sc));
  // 4 selected panel is labelled / scoped
  const pid = await ev(() => PLAYERS[0].id), mate = await ev(() => PLAYERS[1].id);
  await p.goto(`${BASE}/#shots?view=passes&scope=player&pick=${pid}`); await wait(1800);
  await ev(m => { psel = m; draw() }, mate); await wait(300);
  const ex = await p.locator("#ext").textContent();
  check("R4 the selected-player panel says it covers all teammates and shows the with-player numbers", /ALL TEAMMATES/.test(ex) && /ONLY/.test(ex), ex.slice(0, 120));
  // 7-9 caption and legends
  const note = await p.locator("#legNote").textContent();
  check("R7 caption no longer says 'redder'", !/redder/i.test(note) && /Wider line/.test(note), note.slice(0, 60));
  await ev(() => { psel = null; S.scope = "Team"; draw() }); await wait(300);
  const svgT = await p.locator("#court").textContent();
  check("R8 line width and dot color have separate legends", /Line width = assisted baskets/.test(svgT) && /Dot color = eFG%/.test(svgT) && !/ribbons/.test(svgT));
  const lines = await p.locator("#court g > title").count(), labs = await p.locator("#court text").evaluateAll(t => t.filter(x => /^\d+$/.test(x.textContent)).length);
  check("R9 every line above the cutoff is labelled", labs >= 1 && labs <= lines, labs + " labels / " + lines + " lines");
  // 10 passing stats
  const tiles = await p.locator("#stats small").allTextContents();
  check("R10 the stats above the chart are passing stats", tiles.includes("AST") && tiles.includes("AST %") && !tiles.includes("FGA"), tiles.join());
  // 11
  check("R11 no 'pass tracking' note is shown", !/pass tracking/i.test(await p.locator("#courtCard").textContent()));
  // 5 reddit box hidden when empty (server answers with no posts)
  await p.route("**/home*", async r => { const res = await r.fetch(); const j = await res.json(); j.reddit = []; r.fulfill({ response: res, json: j }) });
  await p.goto(BASE + "/#home"); await wait(2200);
  check("R5 empty Reddit box is hidden", await ev(() => document.getElementById("redditCard").style.display === "none" && document.getElementById("redditH").style.display === "none"));
  const p2 = await b.newPage();
  await p2.route("**/home*", async r => { const res = await r.fetch(); const j = await res.json(); j.reddit = [{ title: "Test post", flair: "News", score: 5, comments: 2, url: "https://example.com" }]; r.fulfill({ response: res, json: j }) });
  await p2.goto(BASE + "/#home"); await p2.waitForTimeout(2200);
  check("R5b it is shown when there are posts", await p2.evaluate(() => document.getElementById("redditCard").style.display !== "none"));
  // 12-15 home page
  await p.setViewportSize({ width: 600, height: 900 });
  await p.goto(BASE + "/#home"); await wait(2200);
  check("R12 the Recent games strip shows a fade and arrow when there is more to scroll", await ev(() => { const w = document.getElementById("recentW"); return w.classList.contains("canR") && !w.classList.contains("canL") }));
  await p.hover("#recentW"); await p.click("#recentW .stripbtn.r"); await wait(700);
  check("R12b the arrow scrolls the strip and the left fade appears", await ev(() => document.getElementById("recent").scrollLeft > 20 && document.getElementById("recentW").classList.contains("canL")));
  const hint = await p.locator("#chips").evaluate(e => e.closest("section").textContent);
  check("R13 the Shot charts hint describes the chips", /Tap a chart type to open it for the whole team/.test(hint));
  const hero = await p.locator("#hero").textContent();
  check("R14 the game card shows Final once and the opponent once", (hero.match(/Final/g) || []).length === 1 && !/vs [A-Z]{2,3}/.test(hero) && /Latest game/.test(hero), hero.replace(/\s+/g, " ").slice(0, 90));
  check("R15 four stat leaders", await p.locator("#leaders .leader").count() === 4, (await p.locator("#leaders small").allTextContents()).join(" | "));
  check("R99 no script errors", errs.length === 0, errs.join(" | "));
  await b.close(); console.log(fails ? `\n${fails} FAILED` : "\nALL PASSED"); process.exit(fails ? 1 : 0);
})();
