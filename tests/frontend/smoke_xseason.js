// node smoke_xseason.js : "Across seasons" card on the Compare page (profile endpoint mocked). Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
const row = (season, team, pts, extra = {}) => Object.assign({ season, team, age: 25, gp: 70, gs: 70, min: 34, pts, reb: 7, ast: 5, stl: 1, blk: 1, tov: 3, fg: 48, fg3: 37, ft: 85, ts: 60 }, extra);
const PROF = {
  A: { bio: { name: "Alpha" }, regular: [row("2021-22", "BOS", 20), row("2022-23", "TOT", 27, { tov: 2 }), row("2022-23", "BOS", 15), row("2022-23", "MIA", 12), row("2023-24", "MIA", 31)], playoffs: [row("2022-23", "MIA", 25)], career: {} },
  B: { bio: { name: "Bravo" }, regular: [row("2019-20", "NYK", 12), row("2020-21", "NYK", 14, { tov: 1 })], playoffs: [], career: {} } };
(async () => {
  const b = await chromium.launch(), errs = [], ctx = await b.newContext({ viewport: { width: 1300, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  await ctx.route("**/stars/sync", r => r.abort());
  let calls = [], fail = false;
  await ctx.route("**/player/*/profile", r => { const id = r.request().url().match(/player\/(\d+)\/profile/)[1]; calls.push(id); if (fail) return r.fulfill({ status: 500, body: "x" }); r.fulfill({ contentType: "application/json", body: JSON.stringify(PROF[id === IDS[0] ? "A" : "B"]) }); });
  let IDS = [];
  await p.goto(BASE + "/#home"); await p.waitForTimeout(1800);
  IDS = await p.evaluate(() => PLAYERS.slice(0, 2).map(x => String(x.id)));
  await p.goto(BASE + "/?x=1#compare-" + IDS[0] + "-" + IDS[1]); await p.waitForTimeout(2500);
  check("X1 the card shows and fetched both players once", await p.evaluate(() => $("xsCard").style.display !== "none") && calls.length === 2 && new Set(calls).size === 2, calls.join());
  const t = await p.evaluate(() => ({ sel: [...document.querySelectorAll("#xsCard select")].map(s => [...s.options].map(o => o.value + "|" + o.textContent).join(";")), cur: [...document.querySelectorAll("#xsCard select")].map(s => s.value), txt: document.getElementById("xsCard").textContent }));
  check("X2 a traded season appears once, using the combined (TOT) line", t.sel[0].split(";").length === 3 && /2022-23\|2022-23 · TOT · 27\.0 pts/.test(t.sel[0]), t.sel[0]);
  check("X3 each side defaults to the player's latest season", t.cur[0] === "2023-24" && t.cur[1] === "2020-21", t.cur.join());
  const rowv = k => p.evaluate(k => { const tr = [...document.querySelectorAll("#xsCard tbody tr")].find(r => r.firstElementChild.textContent.startsWith(k)); return [...tr.children].map(c => c.textContent.trim()).concat([...tr.children].map(c => c.className)); }, k);
  let r = await rowv("PTS");
  check("X4 PTS 31.0 vs 14.0, diff +17.0, the higher is marked good", r[1] === "31.0" && r[2] === "14.0" && r[3] === "+17.0" && /tsgood/.test(r[5]) && !/tsgood/.test(r[6]), r.join("|"));
  await p.selectOption('#xsCard select[data-xssel="a"]', "2021-22"); await p.waitForTimeout(200);
  r = await rowv("PTS");
  check("X5 picking another season for A updates the table (20.0, diff +6.0)", r[1] === "20.0" && r[3] === "+6.0", r.join());
  await p.click('#xsCard [data-xspeak="a"]'); await p.waitForTimeout(200);
  check("X6 Peak scoring season jumps A to 2023-24", await p.evaluate(() => document.querySelector('#xsCard select[data-xssel="a"]').value) === "2023-24");
  r = await rowv("TOV");
  check("X7 turnovers: lower is better, so the lower one is marked good", r[1] === "3.0" && r[2] === "1.0" && /tsgood/.test(r[6]) && !/tsgood/.test(r[5]), r.join());
  r = await rowv("FG%");
  check("X8 percentages show % and the diff is in points", /48\.0%/.test(r[1]) && r[3] === "0.0 pts", r.join());
  await p.click('#xsCard [data-xspo="1"]'); await p.waitForTimeout(200);
  check("X9 Playoffs when one player has none says so instead of breaking", await p.evaluate(() => /no playoff seasons/.test($("xsCard").textContent)));
  await p.click('#xsCard [data-xspo="0"]'); await p.waitForTimeout(200);
  check("X10 back to Regular season restores the table", await p.evaluate(() => document.querySelectorAll("#xsCard tbody tr").length === 12));
  await p.click("#cmpSwap"); await p.waitForTimeout(1200);
  const x11 = await p.evaluate(() => document.querySelector("#xsCard thead").textContent); check("X11 swapping players swaps the columns without refetching", /2020-21.*2023-24/.test(x11) && calls.length === 2, x11 + " calls=" + calls.length);
  await p.setViewportSize({ width: 390, height: 800 }); await p.waitForTimeout(300);
  check("X12 no overflow at phone width", await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2));
  fail = true; calls.length = 0; await p.setViewportSize({ width: 1300, height: 1000 });
  await p.goto(BASE + "/?x=2#compare-" + IDS[1] + "-" + IDS[0]); await p.waitForTimeout(500);
  await p.evaluate(() => { delete PF.cache[CMP.a]; delete PF.cache[CMP.b]; xsRender(); }); await p.waitForTimeout(1200);
  check("X13 when the profile endpoint fails it says so politely", await p.evaluate(() => /isn.t available right now/.test($("xsCard").textContent)));
  check("X14 no page errors", errs.length === 0, errs.join("|"));
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASS"); process.exit(fails ? 1 : 0);
})();
