// node smoke_winprob.js : Margin / Win probability toggle on the game page. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [], p = await b.newPage({ viewport: { width: 1200, height: 1000 } });
  p.on("pageerror", e => errs.push(e.message));
  await p.goto(BASE + "/#shots"); await p.waitForTimeout(1800);
  const gid = await p.evaluate(() => GAMES[0].id);
  await p.goto(BASE + "/?w=1#game-" + gid); await p.waitForTimeout(2600);
  check("M1 the flow card opens on Margin with both buttons", await p.evaluate(() => /Game flow/.test(document.querySelector("#gFlow .lbl").textContent) && document.querySelectorAll("#flowMode button").length === 2 && document.querySelector('#flowMode button[data-fm="margin"]').classList.contains("on")));
  const m = await p.evaluate(() => ({ a: wpOf(0, 0, 2880), b: wpOf(10, 2400, 2880), c: wpOf(-10, 2400, 2880), d: wpOf(5, 2880, 2880), e: wpOf(0, 2800, 2880), f: wpOf(3, 2820, 2880), g: wpOf(15, 600, 2880) }));
  check("M2 model sanity: tip-off 50%, up 10 with 8 min left is a big favourite, mirrored when down, final is 100/0", Math.abs(m.a - .5) < .001 && m.b > .88 && m.b < .98 && Math.abs(m.b + m.c - 1) < .001 && m.d === 1 && m.e === .5 && m.f > .8 && m.g > .5 && m.g < .9, JSON.stringify(m));
  await p.click('#flowMode button[data-fm="wp"]'); await p.waitForTimeout(400);
  const w = await p.evaluate(() => ({ lbl: document.querySelector("#gFlow .lbl").textContent, on: document.querySelector('#flowMode button[data-fm="wp"]').classList.contains("on"), path: document.querySelectorAll("#gFlow svg path").length, ax: [...document.querySelectorAll("#gFlow svg text")].map(t => t.textContent).join(" "), note: (document.getElementById("wpNote") || {}).textContent || "", runs: document.querySelectorAll("#gFlow .runpill").length }));
  check("M3 Win probability: relabelled, button lit, chart drawn with a 0/50/100% axis", /Win probability/.test(w.lbl) && w.on && w.path >= 3 && /100%/.test(w.ax) && /50%/.test(w.ax) && /0%/.test(w.ax), w.ax);
  check("M4 summary names the peak, the low and the biggest swing, no run pills", /peaked at \d+%/.test(w.note) && /bottomed out at \d+%/.test(w.note) && /Q\d|OT/.test(w.note) && w.runs === 0, w.note);
  const e = await p.evaluate(() => { const s = wpStats(FLOW[GAME_LOCK]).s; return { first: s[0].w, last: s[s.length - 1].w, all: s.every(x => x.w >= 0 && x.w <= 1), win: FLOW[GAME_LOCK].final > 0 }; });
  check("M5 starts at 50% and ends at 100% for a win (0% for a loss); every value is between 0 and 1", Math.abs(e.first - .5) < .001 && e.last === (e.win ? 1 : 0) && e.all, JSON.stringify(e));
  await p.click('#flowMode button[data-fm="margin"]'); await p.waitForTimeout(300);
  check("M6 back to Margin restores the run pills or the no-runs note", await p.evaluate(() => /Game flow/.test(document.querySelector("#gFlow .lbl").textContent) && (document.querySelectorAll("#gFlow .runpill").length > 0 || /No 10-point runs/.test(document.getElementById("gFlow").textContent))));
  await p.click('#flowMode button[data-fm="wp"]'); await p.goto(BASE + "/?w=2#game-" + gid); await p.waitForTimeout(2200);
  check("M7 the choice sticks for the next game opened", await p.evaluate(() => /Win probability/.test(document.querySelector("#gFlow .lbl").textContent)));
  const ph = await b.newPage({ viewport: { width: 390, height: 800 }, hasTouch: true }); ph.on("pageerror", x => errs.push(x.message));
  await ph.goto(BASE + "/?w=3#game-" + gid); await ph.waitForTimeout(2600);
  check("M8 phone: no sideways scroll", await ph.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  check("M9 no page errors", errs.length === 0, errs.join("|").slice(0, 200));
  await b.close(); process.exit(fails ? 1 : 0);
})();
