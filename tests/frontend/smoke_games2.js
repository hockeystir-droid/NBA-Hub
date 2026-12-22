// node smoke_games2.js : Career path, Word search, Crossword, Team Pairs grid, streak sync. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
const T = "ATL BOS BKN CHA CHI CLE DAL DEN DET GSW HOU IND LAC LAL MEM MIA MIL MIN NOP NYK OKC ORL PHI PHX POR SAC SAS TOR UTA WAS".split(" ");
const IDX = Array.from({ length: 500 }, (_, i) => ({ id: 1000 + i, name: "Hoop Star" + String.fromCharCode(65 + (i % 26)) + i, teams: [T[i % 30], T[(i * 7 + 3) % 30], T[(i * 11 + 5) % 30]].filter((t, k, a) => a.indexOf(t) === k), awards: i % 3 ? ["All-Star"] : [], seasons_20ppg: i % 5, seasons_10rpg: 0, seasons_10apg: 0, seasons_200_3pm: 0, club_50_40_90: false, career_20k_pts: false, career_10k_reb: false, rarity_weight: 0.1 + (i % 6) / 10 }));
(async () => {
  const b = await chromium.launch(), errs = [];
  const ctx = await b.newContext({ viewport: { width: 1000, height: 1000 }, permissions: ["clipboard-read", "clipboard-write"] }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  const J = o => ({ contentType: "application/json", body: JSON.stringify(o) });
  await p.route("**/static/data/grid_index.json", r => r.fulfill(J(IDX)));
  const N = s => p.evaluate(s => document.querySelectorAll(s).length, s);
  await p.goto(BASE + "/?g2=1#games"); await p.waitForTimeout(1500);
  check("A1 hub has 10 cards plus the Grid", await N("#gmBody .gmCard") === 11);
  // Career path
  await p.goto(BASE + "/?g2=2#games-career"); await p.waitForTimeout(1500);
  check("B1 team trail of the mystery player is shown", await N("#gmBody .cpAns .cpT") >= 2);
  await p.evaluate(() => { const o = WH.idx.find(x => x.id !== CP.ans.id); cpGuess(o.id) }); await p.waitForTimeout(100);
  check("B2 a guess shows its own trail and a shared-teams count", await N("#gmBody .cpG .cpTr") === 1 && await p.evaluate(() => /teams shared/.test(document.querySelector(".cpG").textContent)));
  await p.evaluate(() => cpGuess(CP.ans.id)); await p.waitForTimeout(100);
  check("B3 the right guess wins and records a streak", await p.evaluate(() => CP.win && gmStat("career").streak === 1));
  // Word search
  await p.goto(BASE + "/?g2=3#games-wordsearch"); await p.waitForTimeout(1200);
  check("C1 12 by 12 grid and 9 words", await N("#wsGrid .wsC") === 144 && await N(".wsList span") === 9);
  const w0 = await p.evaluate(() => WS.words[0]);
  const cell = (r, c) => `#wsGrid [data-ws="${r},${c}"]`;
  await p.click(cell(w0.r, w0.c)); await p.click(cell(w0.r + w0.dr * (w0.w.length - 1), w0.c + w0.dc * (w0.w.length - 1))); await p.waitForTimeout(150);
  check("C2 tapping a word's first and last letters finds it", await p.evaluate(w => WS.found[w] === 1, w0.w) && await N(".wsList .f") === 1);
  const w1 = await p.evaluate(() => WS.words[1]);
  const a = await (await p.$(cell(w1.r + w1.dr * (w1.w.length - 1), w1.c + w1.dc * (w1.w.length - 1)))).boundingBox(), z = await (await p.$(cell(w1.r, w1.c))).boundingBox();
  await p.mouse.move(a.x + a.width / 2, a.y + a.height / 2); await p.mouse.down(); await p.mouse.move(z.x + z.width / 2, z.y + z.height / 2, { steps: 6 }); await p.mouse.up(); await p.waitForTimeout(150);
  check("C3 dragging across a word (backwards) finds it", await p.evaluate(w => WS.found[w] === 1, w1.w));
  await p.click(cell(0, 0)); await p.click(cell(0, 1)); await p.waitForTimeout(100);
  check("C4 a wrong pair is rejected with a message", await p.evaluate(() => /Not a word|straight/.test(document.querySelector(".grmsg").textContent)));
  await p.evaluate(() => { WS.words.slice(1).forEach(x => { if (!WS.found[x.w]) wsMark(x.w, true) }); const w = WS.words[0]; if (WS.found[w.w]) { delete WS.found[w.w]; WS.foundCells = new Set(); WS.words.slice(1).forEach(x => { delete WS.found[x.w]; wsMark(x.w, true) }) } wsTry([w.r, w.c], [w.r + w.dr * (w.w.length - 1), w.c + w.dc * (w.w.length - 1)]) });
  check("C5 finding the last word finishes the puzzle and saves it", await p.evaluate(() => WS.done));
  // Crossword
  await p.goto(BASE + "/?g2=4#games-crossword"); await p.waitForTimeout(1200);
  check("D1 crossword has at least 9 words and a grid", await p.evaluate(() => CW.words.length >= 9) && await N("#cwGrid .cwC") > 30);
  check("D2 every word fits the grid letters (no conflicts)", await p.evaluate(() => { const g = new Map(); let ok = true; CW.words.forEach(w => { for (let i = 0; i < w.a.length; i++) { const r = w.r + (w.dir === "D" ? i : 0), c = w.col + (w.dir === "A" ? i : 0), k = r + "," + c; if (g.has(k) && g.get(k) !== w.a[i]) ok = false; g.set(k, w.a[i]) } }); return ok }));
  check("D3 clues are listed for Across and Down", await N(".cwClues li") === await p.evaluate(() => CW.words.length));
  await p.keyboard.press("Q"); await p.waitForTimeout(100);
  check("D4 typing puts a letter in the selected cell and moves on", await p.evaluate(() => Object.values(CW.ent).includes("Q")));
  await p.click('[data-cwcheck="1"]'); await p.waitForTimeout(100);
  check("D5 Check marks a wrong letter", await N("#cwGrid .cwC.bad") >= 1);
  await p.click('[data-cwreveal="1"]'); await p.waitForTimeout(100);
  check("D6 Reveal fills the word", await p.evaluate(() => { const w = cwCur(); return w && [...w.a].every((ch, i) => CW.ent[(w.r + (w.dir === "D" ? i : 0)) + "," + (w.col + (w.dir === "A" ? i : 0))] === ch) }));
  await p.evaluate(() => { CW.words.forEach(w => { for (let i = 0; i < w.a.length; i++) CW.ent[(w.r + (w.dir === "D" ? i : 0)) + "," + (w.col + (w.dir === "A" ? i : 0))] = w.a[i] }); cwCheckDone(); cwPersist(); cwRender() });
  check("D7 completing the grid solves it and counts a streak", await p.evaluate(() => CW.done && gmStat("crossword").streak === 1));
  await p.goto(BASE + "/?g2=5#games-crossword"); await p.waitForTimeout(1200);
  check("D8 reload keeps the solved daily crossword", await p.evaluate(() => CW.done));
  // Team Pairs grid
  await p.goto(BASE + "/?g2=6#grid"); await p.waitForTimeout(2000);
  await p.click('[data-grvar="pairs"]'); await p.waitForTimeout(500);
  check("E1 Team pairs board: 9 cells, both axes are teams", await N("#grBody .grc") === 9 && await p.evaluate(() => /Team Pairs/.test(document.getElementById("grBody").textContent) && GR.puzzle.rows.every(r => /^[A-Z]{3}$/.test(r)) && GR.puzzle.cols.every(r => /^[A-Z]{3}$/.test(r))));
  check("E2 pairs boards are not posted to the leaderboard", await p.evaluate(() => { GR.guesses = 11; renderGrid(); return /not posted/.test(document.getElementById("grBody").textContent) }));
  await p.click('[data-grvar="classic"]'); await p.waitForTimeout(400);
  check("E3 switching back gives the classic board", await p.evaluate(() => GR.variant === "classic" && /Immaculate/.test(document.getElementById("grBody").textContent)));
  check("E4 no separate Grid tab; the Grid page lights up Games", await p.evaluate(() => !document.querySelector('#nav button[data-r="grid"]') && document.querySelector('#nav button[data-r="games"]').classList.contains("on")));
  // streak sync between two devices (real server)
  const day = await p.evaluate(() => gmDay());
  const c2 = await b.newContext({ viewport: { width: 1000, height: 800 } }), q = await c2.newPage();
  q.on("pageerror", e => errs.push(e.message));
  await q.route("**/static/data/grid_index.json", r => r.fulfill(J(IDX)));
  await p.goto(BASE + "/?g2=7#games"); await p.waitForTimeout(1500);
  await p.evaluate(() => gmSync()); await p.waitForTimeout(1200);
  await q.goto(BASE + "/?g2=8#games"); await q.waitForTimeout(2500);
  check("F1 a second device receives the streaks from the server", await q.evaluate(() => gmStat("crypto").streak >= 0 && gmStat("career").streak === 1 && gmStat("crossword").streak === 1));
  check("F2 and today's finished crossword", await q.evaluate(() => { const r = gmRec("crossword"); return !!r && r.done === true }));
  const ph = await (await b.newContext({ viewport: { width: 390, height: 800 } })).newPage();
  ph.on("pageerror", e => errs.push(e.message));
  await ph.route("**/static/data/grid_index.json", r => r.fulfill(J(IDX)));
  let over = [];
  for (const g of ["-career", "-wordsearch", "-crossword"]) { await ph.goto(BASE + "/?p=" + g + "#games" + g); await ph.waitForTimeout(1300); const w = await ph.evaluate(() => document.documentElement.scrollWidth); if (w > 392) over.push(g + ":" + w) }
  await ph.goto(BASE + "/?p=grid#grid"); await ph.waitForTimeout(1500); await ph.click('[data-grvar="pairs"]').catch(() => {}); await ph.waitForTimeout(400);
  const gw = await ph.evaluate(() => document.documentElement.scrollWidth); if (gw > 392) over.push("grid:" + gw);
  check("G1 no sideways scroll on a phone", over.length === 0, over.join(" "));
  check("G2 no script errors", errs.length === 0, errs.slice(0, 3).join(" | "));
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
})();
