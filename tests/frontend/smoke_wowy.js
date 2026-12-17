// node smoke_wowy.js : the face-based On/off combinations card in the Lineups tab. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1300, height: 1000 } });
  const errs = []; p.on("pageerror", e => errs.push(e.message));
  const ev = (f, a) => p.evaluate(f, a), wait = ms => p.waitForTimeout(ms);
  await p.goto(BASE + "/#lineups"); await wait(2200);
  check("W1 the card and face tray exist", await p.locator("#wwTray button").count() >= 5, await p.locator("#wwTray button").count() + " faces");
  check("W2 two players are selected by default", await p.locator("#wwTray button.on").count() === 2);
  let rows = await p.locator("#wwTbl tbody tr").count();
  check("W3 team row plus up to 4 combination rows", rows >= 3 && rows <= 5, rows + " rows");
  check("W4 each row shows one face per picked player", await ev(() => [...document.querySelectorAll("#wwTbl .wwF")].every(f => f.children.length === 2)));
  check("W5 sitting players carry an OFF badge", await p.locator("#wwTbl .wo b").count() > 0);
  check("W6 NET pills are present", await p.locator("#wwTbl .wwNet").count() === rows - 1);
  check("W7 deltas are shown under ORtg", await p.locator("#wwTbl .wwD").count() > 0);
  // all-on row matches the pair data from /onoff
  const chk = await ev(async () => {
    const ids = WW.sel, d = await fetch(API + "/wowy?players=" + ids.join(",")).then(r => r.json());
    const all = d.rows.find(r => r.on.length === 2);
    const pr = ONOFF.pairs.filter(r => r.a === Math.min(...ids) && r.b === Math.max(...ids) && inG(r));
    return { a: all && all.secs, b: pr.reduce((x, r) => x + r.secs, 0) };
  });
  check("W8 both-on minutes match the pair totals", chk.a === chk.b && chk.a > 0, JSON.stringify(chk));
  // select a third, then a 5th (replaces the oldest)
  const ids = await ev(() => [...document.querySelectorAll("#wwTray button")].map(b => b.dataset.p));
  const off = ids.filter(i => !JSON.parse(JSON.stringify([])).includes(i));
  for (const i of ids.slice(0, 6)) { if (!(await p.locator(`#wwTray button[data-p="${i}"].on`).count())) { await p.click(`#wwTray button[data-p="${i}"]`); await wait(500); } }
  check("W9 never more than 4 selected", await p.locator("#wwTray button.on").count() === 4);
  check("W10 four picks give up to 16 rows of faces", await ev(() => document.querySelectorAll("#wwTbl .wwF").length) >= 3);
  // deselect all
  for (const i of ids) { if (await p.locator(`#wwTray button[data-p="${i}"].on`).count()) await p.click(`#wwTray button[data-p="${i}"]`); }
  await wait(400);
  check("W11 empty selection shows a prompt", /at least one/i.test(await p.locator("#wwTbl").textContent()));
  // games filter is passed along
  await p.click(`#wwTray button[data-p="${ids[0]}"]`); await wait(400);
  let url = ""; p.on("request", r => { if (/\/wowy/.test(r.url())) url = r.url(); });
  await ev(() => { const g = GAMES[0].id; GF.off.add(GAMES[1].id); recompute(); renderLineups(); }); await wait(600);
  check("W12 narrowing the Games selector sends the game list", /games=/.test(url), url);
  check("W13 no script errors", errs.length === 0, errs.join(" | "));
  await p.setViewportSize({ width: 390, height: 800 }); await wait(300);
  await p.locator("#wwCard").screenshot({ path: process.env.SHOT || "/tmp/ww_phone.png" });
  await b.close(); console.log(fails ? `\n${fails} FAILED` : "\nALL PASSED"); process.exit(fails ? 1 : 0);
})();
