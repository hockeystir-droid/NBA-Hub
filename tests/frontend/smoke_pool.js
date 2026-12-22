// node smoke_pool.js : Games > Prediction pool and On this day (server calls mocked). Server on :8765, fresh DB.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [], ctx = await b.newContext({ viewport: { width: 1100, height: 900 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  const et = d => new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York", year: "numeric", month: "2-digit", day: "2-digit" }).format(d);
  const day = et(new Date(Date.now() - 6 * 36e5)), prev = et(new Date(Date.now() - 6 * 36e5 - 864e5)), nxt = et(new Date(Date.now() - 6 * 36e5 + 864e5));
  const fut = new Date(Date.now() + 5 * 36e5).toISOString(), old = new Date(Date.now() - 30 * 36e5).toISOString();
  const slate = { [day]: [{ game_id: "T1", start_utc: fut, status: 1, home: "BOS", away: "MIA" }, { game_id: "T2", start_utc: old, status: 2, home: "NYK", away: "CHI" }],
    [nxt]: [{ game_id: "T3", start_utc: fut, status: 1, home: "DEN", away: "LAL" }],
    [prev]: [{ game_id: "P1", start_utc: old, status: 3, home: "BOS", away: "MIA", home_score: 100, away_score: 90 }, { game_id: "P2", start_utc: old, status: 3, home: "NYK", away: "CHI", home_score: 80, away_score: 95 }] };
  await ctx.route("**/pool/slate*", r => r.fulfill({ contentType: "application/json", body: JSON.stringify(slate) }));
  await ctx.route("**/onthisday*", r => r.fulfill({ contentType: "application/json", body: JSON.stringify({ md: "12-21", games: [{ game_id: "O1", date: "2024-12-21", home: "BOS", away: "MIA", home_score: 110, away_score: 99, top: { person_id: 1628369, player: "Jayson Tatum", pts: 33, reb: 8, ast: 5 } }] }) }));
  await ctx.route("**/gamesync/sync", r => r.fulfill({ contentType: "application/json", body: JSON.stringify(Object.fromEntries(Object.entries(JSON.parse(r.request().postData()).changes))) }));
  await p.addInitScript(([prev]) => { if (!localStorage.getItem("seeded")) { localStorage.setItem("seeded", "1"); localStorage.setItem("celticsHub.games", JSON.stringify({ s: {}, d: { ["picks|" + prev]: { p: { P1: "BOS", P2: "NYK" }, u: Date.now() } } })); } }, [prev]);
  await p.goto(BASE + "/#games"); await p.waitForTimeout(1500);
  check("P1 hub has both cards", await p.evaluate(() => !!document.querySelector('a[href="#games-pool"]') && !!document.querySelector('a[href="#games-today"]')));
  check("P2 pool card shows record from past picks", await p.evaluate(() => /1 of 2 correct/.test(document.querySelector('a[href="#games-pool"]').textContent)));
  await p.goto(BASE + "/?a=1#games-pool"); await p.waitForTimeout(1800);
  const t = await p.evaluate(() => ({ txt: document.getElementById("gmBody").textContent, cards: document.querySelectorAll(".plC").length, dis: document.querySelectorAll(".plC button:disabled").length }));
  check("P3 pool lists today, tomorrow and earlier games", t.cards === 5, t.cards);
  check("P4 locked/live/final games are disabled (T2 live, P1, P2)", t.dis === 6, t.dis);
  check("P5 accuracy and streak from earlier picks", /50%/.test(t.txt) && /1\/2/.test(t.txt));
  check("P6 final result shows correct and missed", /✔ correct/.test(t.txt) && /✖ missed/.test(t.txt));
  await p.click('button[data-plg="T1"][data-plpick="BOS"]'); await p.waitForTimeout(200);
  check("P7 pick highlights and says saved", await p.evaluate(() => !!document.querySelector('button[data-plg="T1"][data-plpick="BOS"].on') && /Pick saved/.test(document.getElementById("gmBody").textContent)));
  const saved = await p.evaluate(() => JSON.parse(localStorage.getItem("celticsHub.games")).d["picks|" + Object.keys(JSON.parse(localStorage.getItem("celticsHub.games")).d).filter(k => k.startsWith("picks|")).sort().pop().slice(6)]);
  check("P8 pick stored with a timestamp", saved && saved.p.T1 === "BOS" && saved.u > 1e12);
  await p.click('button[data-plg="T1"][data-plpick="MIA"]'); await p.waitForTimeout(150);
  check("P9 pick can be changed before tip-off", await p.evaluate(() => !!document.querySelector('button[data-plg="T1"][data-plpick="MIA"].on') && !document.querySelector('button[data-plg="T1"][data-plpick="BOS"].on')));
  await p.goto(BASE + "/?b=1#games-today"); await p.waitForTimeout(1500);
  check("O1 on-this-day lists the game and top scorer", await p.evaluate(() => /2024/.test(document.getElementById("gmBody").textContent) && /Jayson Tatum/.test(document.getElementById("gmBody").textContent)));
  const md0 = await p.evaluate(() => OT.md); await p.click('button[data-otgo="1"]'); await p.waitForTimeout(500);
  check("O2 next-day button moves the date", await p.evaluate(m => OT.md !== m, md0));
  await p.click('button[data-otgo="0"]'); await p.waitForTimeout(500);
  check("O3 Today button returns", await p.evaluate(m => OT.md === m, md0));
  await p.setViewportSize({ width: 390, height: 800 }); await p.goto(BASE + "/?c=1#games-pool"); await p.waitForTimeout(1500);
  check("P10 no sideways scroll on a phone", await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  check("P11 no page errors", errs.length === 0, errs.join("|"));
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
})();
