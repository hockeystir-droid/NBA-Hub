// node smoke_withalone.js : the "With / alone" card on player pages. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1200, height: 1000 } });
  const errs = []; p.on("pageerror", e => errs.push(e.message));
  const ev = (f, a) => p.evaluate(f, a), wait = ms => p.waitForTimeout(ms);
  await p.goto(BASE + "/#stats"); await wait(1800);
  const pid = await ev(() => PLAYERS[0].id);
  await p.goto(`${BASE}/#player-${pid}`); await wait(1500);
  check("A1 the card shows with a teammate tray", await p.locator("#pWA .waTray button").count() >= 3);
  check("A2 one teammate is picked by default (gold ring)", await p.locator("#pWA .waTray button.on").count() === 1);
  check("A3 header shows both sample sizes", /With .* game/.test(await p.locator("#pWA .waHd").textContent()) && /Without .* game/.test(await p.locator("#pWA .waHd").textContent()));
  check("A4 the OUT badge sits on the teammate in the 'without' column", await p.locator("#pWA .waHd .wo b").count() === 1);
  const n1 = await p.locator("#pWA .waRow").count();
  check("A5 Overview lists 11 stats", n1 === 11, n1);
  // values match a hand computation for PTS
  const chk = await ev(() => {
    const M = WA.mate, P = new Set(STAT_ROWS.filter(r => String(r.pid) === String(M) && r.min > 0).map(r => r.game));
    const mine = STAT_ROWS.filter(r => String(r.pid) === String(PL_ID) && r.min > 0);
    const w = mine.filter(r => P.has(r.game)), a = mine.filter(r => !P.has(r.game));
    const avg = x => x.length ? (x.reduce((s, r) => s + r.pts, 0) / x.length).toFixed(1) : "–";
    const row = [...document.querySelectorAll("#pWA .waRow")].find(r => r.querySelector(".k").textContent === "PTS");
    const v = row.querySelectorAll(".v");
    return { exp: [avg(w), avg(a)], got: [v[0].textContent, v[1].textContent] };
  });
  check("A6 PTS per game with / without match a hand computation", JSON.stringify(chk.exp) === JSON.stringify(chk.got), JSON.stringify(chk));
  // modes
  await p.click('#pWA [data-wamode="Totals"]'); await wait(200);
  const tot = await ev(() => { const r = [...document.querySelectorAll("#pWA .waRow")].find(r => r.querySelector(".k").textContent === "PTS"); return r.querySelector(".v").textContent });
  check("A7 Totals shows whole-number points", /^\d+$/.test(tot), tot);
  await p.click('#pWA [data-wamode="Per 36"]'); await wait(200);
  const p36 = await ev(() => { const r = [...document.querySelectorAll("#pWA .waRow")].find(r => r.querySelector(".k").textContent === "PTS"); return r.querySelector(".v").textContent });
  check("A8 Per 36 shows a decimal", /^\d+\.\d$/.test(p36), p36);
  await p.click('#pWA [data-wamode="Per 100"]'); await wait(200);
  check("A9 Per 100 renders without errors", await p.locator("#pWA .waRow").count() === 11);
  // tabs
  for (const [t, n] of [["Scoring", 12], ["Playmaking", 5], ["Shooting", 7], ["Team", 4]]) {
    await p.click(`#pWA [data-watab="${t}"]`); await wait(150);
    const c = await p.locator("#pWA .waRow").count();
    check(`A10 ${t} tab has ${n} rows`, c === n, c);
  }
  // switch teammate
  const cur = await ev(() => String(WA.mate));
  const other = (await ev(() => [...document.querySelectorAll("#pWA .waTray button")].map(b => b.dataset.wam))).find(m => m !== cur);
  await p.click(`#pWA [data-wam="${other}"]`); await wait(200);
  check("A11 picking another teammate switches the comparison", (await ev(() => String(WA.mate))) === other);
  check("A12 the tab and mode survive a teammate change", await ev(() => WA.tab === "Team" && WA.mode === "Per 100"));
  // another player's page re-picks a default teammate
  const pid2 = await ev(() => PLAYERS[1].id);
  await p.goto(`${BASE}/#player-${pid2}`); await wait(1000);
  check("A13 another player gets their own default teammate", await ev(() => String(WA.pid) === String(PL_ID) && String(WA.mate) !== String(PL_ID)));
  check("A14 no script errors", errs.length === 0, errs.join(" | "));
  await b.close(); console.log(fails ? `\n${fails} FAILED` : "\nALL PASSED"); process.exit(fails ? 1 : 0);
})();
