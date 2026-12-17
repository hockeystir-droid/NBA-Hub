// node smoke_boxshots.js : the "Shots" button on each box-score row opens that player's shots from this game. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1300, height: 1000 } });
  const errs = []; p.on("pageerror", e => errs.push(e.message));
  const ev = (f, a) => p.evaluate(f, a), wait = ms => p.waitForTimeout(ms);
  await p.goto(BASE + "/#shots"); await wait(1800);
  const gid = await ev(() => GAMES[0].id);
  await p.goto(`${BASE}/#game-${gid}`); await wait(2600);

  const rows = await ev(() => [...document.querySelectorAll("#gBox tbody tr")].map(tr => ({ pid: tr.dataset.pid, btn: !!tr.querySelector("button[data-shots]") })));
  const have = await ev(() => { const s = new Set(SHOTS.filter(z => z.game === GAME_LOCK).map(z => String(z.pid))); return [...s] });
  check("B1 the box score has rows", rows.length >= 5, rows.length + " rows");
  check("B2 a Shots button appears on exactly the rows whose player has shots in this game", rows.every(r => r.btn === have.includes(String(r.pid))) && rows.some(r => r.btn), JSON.stringify(rows.slice(0, 3)));
  check("B3 the caption tells you to tap Shots", /Shots/.test(await p.locator("#gBox .lbl").first().textContent()));

  const pid = rows.find(r => r.btn).pid;
  const want = await ev(pid => SHOTS.filter(z => z.game === GAME_LOCK && String(z.pid) === String(pid)).length, pid);
  await p.click(`#gBox button[data-shots="${pid}"]`); await wait(500);
  const st = await ev(pid => ({ scope: S.scope, pick: String(S.pick), view: S.view, n: SHOTS.filter(s => inScope(s)).length, hash: location.hash, vis: document.getElementById("chartView").style.display !== "none", y: Math.round(document.getElementById("chartView").getBoundingClientRect().top) }), pid);
  check("B4 clicking it sets the chart to that player", st.scope === "Player" && st.pick === String(pid), JSON.stringify(st));
  check("B5 the chart holds exactly that player's shots from this game", st.n === want && want > 0, `${st.n} vs ${want}`);
  check("B6 you stay on the game page and the chart is scrolled into view", st.hash.startsWith("#game-" + gid) && st.vis && st.y < 400, st.hash + " top=" + st.y);

  // from the replay: should drop to a still chart for that player
  await p.click("#gWatch"); await wait(400); await p.click("#rpPlay"); await wait(100);
  await ev(() => window.scrollTo(0, 0));
  await p.click(`#gBox button[data-shots="${pid}"]`); await wait(400);
  const st2 = await ev(() => ({ view: S.view, play: rplay, scope: S.scope }));
  check("B7 from the Replay view it switches to the Court chart and stops playing", st2.view === "Court" && st2.play === false && st2.scope === "Player", JSON.stringify(st2));
  // another player, then back to Team
  const pid2 = rows.filter(r => r.btn).map(r => r.pid).find(x => x !== pid);
  if (pid2) { await p.click(`#gBox button[data-shots="${pid2}"]`); await wait(300); check("B8 a second player replaces the first", await ev(() => String(S.pick)) === String(pid2)); }
  check("B9 the Both toggle keeps the buttons working", await (async () => { await p.click('#gSide button[data-side="both"]'); await wait(600); return (await p.locator("#gBox button[data-shots]").count()) > 0 })());
  check("B10 no script errors", errs.length === 0, errs.join(" | "));
  await b.close(); console.log(fails ? `\n${fails} FAILED` : "\nALL PASSED"); process.exit(fails ? 1 : 0);
})();
