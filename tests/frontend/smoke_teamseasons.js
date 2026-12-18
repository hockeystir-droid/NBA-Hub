// node smoke_teamseasons.js : team pages: season picker, past-season view, season-by-season history. Server on :8765 (NBA endpoints are mocked).
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
const YEARS = []; for (let y = 2025; y >= 2010; y--) { const res = y === 2023 ? "champion" : y === 2021 ? "finals" : y % 3 ? "playoffs" : "missed"; YEARS.push({ season: `${y}-${String((y + 1) % 100).padStart(2, "0")}`, year: y + 1, name: y < 2013 ? "Boston Celtics" : "Boston Celtics", w: 40 + (y % 20), l: 42 - (y % 20), pct: (40 + (y % 20)) / 82, seed: res === "missed" ? 9 : 3, conf_n: 15, po_w: res === "missed" ? 0 : 8, po_l: res === "missed" ? 0 : 5, result: res }) }
YEARS.reverse();
(async () => {
  const b = await chromium.launch(), errs = [];
  const ctx = await b.newContext({ viewport: { width: 1200, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  await p.route("**/team/*/years", r => r.fulfill({ json: YEARS }));
  await p.route("**/seasons", r => r.fulfill({ json: { current: "2026-27", tracked_teams: ["BOS"], seasons: [{ season: "2026-27", types: ["regular"] }, { season: "2025-26", types: ["regular", "playoffs"] }] } }));
  await p.route(/\/team\/BOS\?season=2025-26/, r => r.fulfill({ json: { team: "BOS", season: "2025-26", record: { w: 51, l: 31, pct: .622, home: "30-11", away: "21-20", l10: "6-4", streak: "W2", ppg: 115.2, opp_ppg: 110.1, net: 5.1 }, conf_rank: 3, standings: [{ team: "BOS", w: 51, l: 31, streak: "W2", rank: 1, gb: 0 }], results: [{ id: "x1", date: "2026-04-10", opp: "NYK", home: true, us: 110, them: 100, win: true }], upcoming: [], history: { name: "Boston Celtics", since: "1946", titles: [], titles_through: 2026, story: "s", conference: "East", division: "Atlantic", finals: [] } } }));
  const sel = () => p.evaluate(() => { const s = document.getElementById("tmSeason"); return s ? { n: s.options.length, groups: [...s.querySelectorAll("optgroup")].map(g => g.label), v: s.value } : null });
  await p.goto(BASE + "/?a=1#team-BOS"); await p.waitForTimeout(2000);
  const s0 = await sel();
  check("E1 season picker: current + stored group + earlier group", s0 && s0.groups.length === 2 && /stored/i.test(s0.groups[0]) && /Earlier/.test(s0.groups[1]) && s0.v === "", JSON.stringify(s0));
  check("E2 picker lists stored 2025-26 and earlier seasons, not the current twice", await p.evaluate(() => { const o = [...document.querySelectorAll("#tmSeason option")].map(x => x.value); return o.includes("2025-26") && o.includes("2010-11") && o.filter(v => v === "2026-27").length === 0 }));
  await p.selectOption("#tmSeason", "2025-26"); await p.waitForTimeout(1200);
  check("E3 a stored past season shows its record and a season pill, in the address", await p.evaluate(() => /2025-26/.test(document.getElementById("tmHead").textContent) && /51-31/.test(document.getElementById("tmHead").textContent) && location.hash === "#team-BOS?ts=2025-26"));
  check("E4 past season: results from that season, players/news not shown as current", await p.evaluate(() => /NYK/.test(document.getElementById("tmResults").textContent) && /only shown for the current season/.test(document.getElementById("tmPlayers").textContent) && document.getElementById("tmNewsCard").style.display === "none" && document.getElementById("tmLead").style.display === "none"));
  await p.selectOption("#tmSeason", "2011-12"); await p.waitForTimeout(1200);
  check("E5 an earlier season with no stored games falls back to the NBA summary", await p.evaluate(() => /no games stored for 2011-12/i.test(document.getElementById("tmHead").textContent) && /\d+-\d+/.test(document.getElementById("tmHead").textContent) && /No games stored/.test(document.getElementById("tmResults").textContent)));
  await p.selectOption("#tmSeason", ""); await p.waitForTimeout(1000);
  check("E6 back to the current season clears the link and the past-season notes", await p.evaluate(() => location.hash === "#team-BOS" && !/summary from/.test(document.getElementById("tmHead").textContent)));
  await p.goto(BASE + "/?a=2#team-BOS-history"); await p.waitForTimeout(2000);
  check("E7 History: a bar per season and a table of the latest 12", await p.evaluate(() => document.querySelectorAll("#tmYearsSvg g[data-tmyear]").length === 16 && document.querySelectorAll("#tmYearsTbl tbody tr").length === 12));
  await p.click('button[data-tmallyears]'); await p.waitForTimeout(300);
  check("E8 Show all lists every season", await p.evaluate(() => document.querySelectorAll("#tmYearsTbl tbody tr").length === 16));
  check("E9 champion and Finals rows are labelled", await p.evaluate(() => /NBA champions/.test(document.getElementById("tmYearsTbl").textContent) && /Lost in the Finals/.test(document.getElementById("tmYearsTbl").textContent)));
  await p.click('#tmYearsTbl tr[data-tmyear="2025-26"]'); await p.waitForTimeout(1200);
  check("E10 tapping a season row opens that season's overview", await p.evaluate(() => location.hash === "#team-BOS?ts=2025-26" && document.getElementById("tmOv").style.display !== "none"));
  await p.goto(BASE + "/?a=3#team-BOS-schedule?ts=2025-26"); await p.waitForTimeout(1800);
  check("E11 deep link keeps tab and season", await p.evaluate(() => document.getElementById("tmSc").style.display !== "none" && document.getElementById("tmSeason").value === "2025-26"));
  await p.click('#tmTabs button[data-tmtab="history"]'); await p.waitForTimeout(500);
  check("E12 switching tabs keeps the season", await p.evaluate(() => /\?ts=2025-26$/.test(location.hash)));
  await p.goto(BASE + "/?a=4#team-BOS?ts=junk"); await p.waitForTimeout(1500);
  check("E13 a bad season in the link is ignored", await p.evaluate(() => document.getElementById("tmSeason").value === ""));
  // NBA site unreachable: no years, no stored seasons
  const q = await (await b.newContext({ viewport: { width: 1200, height: 900 } })).newPage();
  q.on("pageerror", e => errs.push(e.message));
  await q.route("**/team/*/years", r => r.fulfill({ json: [] }));
  await q.route("**/seasons", r => r.fulfill({ json: { current: "2026-27", seasons: [{ season: "2026-27", types: ["regular"] }] } }));
  await q.goto(BASE + "/?b=1#team-MIA-history"); await q.waitForTimeout(1800);
  check("E14 nothing extra to pick: no season picker and no empty history section", await q.evaluate(() => !document.getElementById("tmSeason") && !document.getElementById("tmYearsSvg")));
  const ph = await (await b.newContext({ viewport: { width: 390, height: 800 } })).newPage();
  ph.on("pageerror", e => errs.push(e.message));
  await ph.route("**/team/*/years", r => r.fulfill({ json: YEARS }));
  await ph.route("**/seasons", r => r.fulfill({ json: { current: "2026-27", seasons: [{ season: "2026-27", types: ["regular"] }] } }));
  let over = [];
  for (const h of ["team-BOS", "team-BOS-history", "team-BOS?ts=2012-13"]) { await ph.goto(BASE + "/?p=" + h + "#" + h); await ph.waitForTimeout(1500); const w = await ph.evaluate(() => document.documentElement.scrollWidth); if (w > 392) over.push(h + ":" + w) }
  check("E15 no sideways page scroll on a phone", over.length === 0, over.join(" "));
  check("E16 no script errors", errs.length === 0, errs.slice(0, 3).join(" | "));
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
})();
