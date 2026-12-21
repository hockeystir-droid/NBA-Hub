// node smoke_digest.js : Starred > Daily digest (player season + team schedule mocked). Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [], ctx = await b.newContext({ viewport: { width: 1200, height: 900 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  const today = new Date().toISOString().slice(0, 10);
  const games = [], rows = [];
  for (let i = 0; i < 6; i++) { games.push({ id: "00" + i, date: i === 5 ? today : "2026-11-0" + (i + 1), team: "BOS", opp: "MIA", home: i % 2 === 0, win: true }); rows.push({ game: "00" + i, pts: i === 5 ? 50 : 18, reb: i === 5 ? 11 : 5, ast: 4, stl: 1, blk: 0, fg3m: 2 }); }
  await ctx.route("**/player/*/season*", r => r.fulfill({ contentType: "application/json", body: JSON.stringify({ games, rows, shots: [] }) }));
  await ctx.route("**/team/BOS/schedule*", r => r.fulfill({ contentType: "application/json", body: JSON.stringify({ games: [{ id: "x1", date: "2027-01-02", opp: "NYK", home: false, status: "upcoming" }] }) }));
  await ctx.route("**/stars/sync", r => r.fulfill({ contentType: "application/json", body: JSON.stringify(JSON.parse(r.request().postData()).changes) }));
  await p.addInitScript(() => localStorage.setItem("celticsHub.stars2", JSON.stringify({ "1628369": [1, Date.now()], "1627759": [1, Date.now()] })));
  await p.goto(BASE + "/#starred"); await p.waitForTimeout(2500);
  const t = await p.evaluate(() => { const d = document.getElementById("stDigest"); return { show: d.style.display !== "none", txt: d.textContent, rows: d.querySelectorAll("tbody tr").length, alerts: d.querySelectorAll(".dgA").length, nw: d.querySelectorAll(".dgA.new").length } });
  check("D1 digest card shows", t.show && /Daily digest/.test(t.txt));
  check("D2 one row per starred player", t.rows === 2, t.rows);
  check("D3 last game line", /W @ MIA/.test(t.txt) && /50/.test(t.txt));
  check("D4 standout alerts (50 pts, double-double)", t.alerts === 2 && /50 points/.test(t.txt) && /double-double/.test(t.txt));
  check("D5 new alerts marked NEW", t.nw === 2 && /NEW/.test(t.txt));
  check("D6 hot marker for last-5 above average", await p.evaluate(() => !!document.querySelector("#stDigest .hot")));
  check("D7 next game", /@ NYK/.test(t.txt));
  await p.waitForTimeout(300);
  await p.reload(); await p.waitForTimeout(2500);
  check("D8 after viewing, alerts no longer NEW", await p.evaluate(() => document.querySelectorAll("#stDigest .dgA.new").length === 0));
  check("D9 no page errors", errs.length === 0, errs.join("|"));
  await p.goto(BASE + "/?b=1#starred"); await p.evaluate(() => localStorage.setItem("celticsHub.stars", "{}")); 
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
})();
