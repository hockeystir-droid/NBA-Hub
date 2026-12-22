// node smoke_games.js : Games hub, Cryptoquip, Daily trivia, Who am I, Higher or lower, Stat guess. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
const teams = ["BOS", "LAL", "MIA", "NYK", "CHI", "DEN"];
const IDX = Array.from({ length: 60 }, (_, i) => ({ id: 1000 + i, name: "Player Number" + String.fromCharCode(65 + (i % 26)) + i, teams: [teams[i % 6], teams[(i + 1) % 6]], awards: i % 3 ? ["All-Star"] : [], seasons_20ppg: i % 5, seasons_10rpg: 0, seasons_10apg: 0, seasons_200_3pm: 0, club_50_40_90: false, career_20k_pts: false, career_10k_reb: false, rarity_weight: 0.2 + (i % 5) / 10 }));
(async () => {
  const b = await chromium.launch(), errs = [];
  const ctx = await b.newContext({ viewport: { width: 1000, height: 1000 }, permissions: ["clipboard-read", "clipboard-write"] }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  const J = o => ({ contentType: "application/json", body: JSON.stringify(o) });
  await p.route("**/static/data/grid_index.json", r => r.fulfill(J(IDX)));
  await p.route("**/player/*/profile", r => r.fulfill(J({ bio: { position: "G", height: "6-4", school: "Duke", draft: { year: 2015, pick: 12 } } })));
  await p.goto(BASE + "/?gm=1#games"); await p.waitForTimeout(1500);
  const N = s => p.evaluate(s => document.querySelectorAll(s).length, s);
  check("M1 Games tab in the nav, highlighted", await p.evaluate(() => { const b = document.querySelector('#nav button[data-r="games"]'); return !!b && b.classList.contains("on") }));
  check("M2 hub shows the game cards plus the Grid", await N("#gmBody .gmCard") === 11);
  // Cryptoquip
  await p.click('a[href="#games-crypto"]'); await p.waitForTimeout(500);
  check("C1 board draws letters", await N("#gmBody .cqC[data-cqc]") > 15);
  const plain = await p.evaluate(() => CRQ.plain);
  await p.evaluate(() => { const t = CRQ.plain.replace(/[^A-Z]/g, "")[0]; CRQ.sel = CRQ.map[t]; cqRender() });
  await p.keyboard.press("Q"); await p.waitForTimeout(100);
  check("C2 typing fills the selected letter and moves on", await p.evaluate(() => Object.values(CRQ.guess).includes("Q")));
  for (let i = 0; i < 3; i++) await p.click('[data-cqhint="1"]');
  check("C3 hints are counted", await p.evaluate(() => CRQ.hints === 3));
  await p.evaluate(() => { cqCipherOf().forEach(c => { CRQ.guess[c] = cqPlainOf(c) }); cqCheck(); cqRender() }); await p.waitForTimeout(100);
  check("C4 solving shows the result and saves daily", await p.evaluate(() => CRQ.done && gmStat("crypto").streak === 1 && gmRec("crypto").done));
  await p.reload(); await p.waitForTimeout(1500);
  check("C5 reload keeps the solved daily", await p.evaluate(() => CRQ.done === true));
  // Trivia
  await p.goto(BASE + "/?gm=2#games-trivia"); await p.waitForTimeout(1200);
  check("T1 first question with four options", await N("#gmBody .trO") === 4);
  for (let i = 0; i < 5; i++) { await p.click("#gmBody .trO"); await p.click("[data-trnext]"); }
  check("T2 finishing shows a score out of 5", await p.evaluate(() => /\d \/ 5/.test(document.getElementById("gmBody").textContent)) && await p.evaluate(() => gmStat("trivia").streak === 1));
  // Who am I
  await p.goto(BASE + "/?gm=3#games-whoami"); await p.waitForTimeout(1500);
  check("W1 first clue shown, input present", await N("#gmBody .whC li") === 1 && await N("#whIn") === 1);
  await p.fill("#whIn", "player number"); await p.waitForTimeout(200);
  check("W2 suggestions appear", await N("#whOpts button") > 0);
  const wrong = await p.evaluate(() => WH.idx.find(x => x.id !== WH.ans.id).id);
  await p.evaluate(id => whGuess(id), wrong);
  check("W3 a wrong guess reveals the next clue", await N("#gmBody .whC li") === 2);
  await p.waitForTimeout(500);
  await p.evaluate(() => whGuess(WH.ans.id)); await p.waitForTimeout(100);
  check("W4 correct guess wins and shows the name", await p.evaluate(() => WH.win && /Yes!/.test(document.getElementById("gmBody").textContent)));
  // Higher or lower and Stat guess need league stats; mock them if the seeded server has too few
  const pool = await p.evaluate(() => gmPool().length);
  if (pool < 8) await p.evaluate(() => { LEAGUE = Array.from({ length: 20 }, (_, i) => ({ pid: 500 + i, name: "Hoop Guy" + i, team: "BOS", gp: 40, min: 40 * 30, pts: 40 * (8 + i), reb: 40 * (3 + (i % 7)), ast: 40 * (2 + (i % 5)), stl: 40 * 1, blk: 40 * 0.5, tov: 40 * 2 })); });
  await p.goto(BASE + "/?gm=4#games-hilo"); await p.waitForTimeout(1500);
  if (pool < 8) { await p.evaluate(() => { LEAGUE = Array.from({ length: 20 }, (_, i) => ({ pid: 500 + i, name: "Hoop Guy" + i, team: "BOS", gp: 40, min: 40 * 30, pts: 40 * (8 + i), reb: 40 * (3 + (i % 7)), ast: 40 * (2 + (i % 5)), stl: 40, blk: 20, tov: 80 })); hlEnter() }); }
  check("H1 two players shown, hidden value on the second", await N("#gmBody .hlP") === 2 && await p.evaluate(() => /\?/.test(document.querySelector(".hlRow").textContent)));
  await p.click('[data-hl="hi"]'); await p.waitForTimeout(150);
  check("H2 guess reveals the value", await p.evaluate(() => !/\?/.test(document.querySelector(".hlRow").textContent)));
  await p.evaluate(() => { HL.over = false; HL.reveal = false; const k = HL.stat[0]; hlGuess(gmPG(HL.b, k) > gmPG(HL.a, k) ? "lo" : "hi") }); await p.waitForTimeout(100);
  check("H3 a wrong guess ends the run", await p.evaluate(() => HL.over));
  await p.goto(BASE + "/?gm=5#games-statguess"); await p.waitForTimeout(1200);
  await p.evaluate(() => { if (!SG.p) { LEAGUE = Array.from({ length: 20 }, (_, i) => ({ pid: 500 + i, name: "Hoop Guy" + i, team: "BOS", gp: 40, min: 1200, pts: 40 * (8 + i), reb: 160, ast: 120, stl: 40, blk: 20, tov: 80 })); sgEnter() } });
  check("S1 player and input shown", await N("#sgIn") === 1 && await N("#gmBody .sgHead") === 1);
  await p.fill("#sgIn", "0.5"); await p.click('[data-sgok="1"]'); await p.waitForTimeout(100);
  check("S2 a guess is listed with a hint", await p.evaluate(() => /higher/.test(document.querySelector(".sgList").textContent)));
  await p.evaluate(() => sgGuess(SG.target)); await p.waitForTimeout(100);
  check("S3 exact guess wins", await p.evaluate(() => SG.win));
  check("M3 streaks survive a reload", await p.evaluate(() => JSON.parse(localStorage.getItem("celticsHub.games")).s.crypto.streak === 1));
  await p.goto(BASE + "/?gm=6#games"); await p.waitForTimeout(1000);
  check("M4 hub marks finished games", await p.evaluate(() => /done today/.test(document.getElementById("gmBody").textContent)));
  const ph = await (await b.newContext({ viewport: { width: 390, height: 800 } })).newPage();
  ph.on("pageerror", e => errs.push(e.message));
  await ph.route("**/static/data/grid_index.json", r => r.fulfill(J(IDX)));
  let over = [];
  for (const g of ["", "-crypto", "-trivia", "-whoami"]) { await ph.goto(BASE + "/?p=" + g + "#games" + g); await ph.waitForTimeout(1200); const w = await ph.evaluate(() => document.documentElement.scrollWidth); if (w > 392) over.push(g + ":" + w) }
  check("M5 no sideways scroll on a phone", over.length === 0, over.join(" "));
  check("M6 no script errors", errs.length === 0, errs.slice(0, 3).join(" | "));
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
})();
