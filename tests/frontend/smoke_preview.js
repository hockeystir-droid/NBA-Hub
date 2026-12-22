// node smoke_preview.js : Preview tab on the team page (all endpoints mocked). Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
const J = o => ({ contentType: "application/json", body: JSON.stringify(o) });
const ABB = ["BOS", "NYK", "MIA", "CHI", "LAL", "DEN"];
const BASE_COLS = [["gp", "GP", "n0", 1], ["pts", "PTS", "n1", 1], ["reb", "REB", "n1", 1], ["ast", "AST", "n1", 1], ["fgp", "FG%", "pct", 1], ["tpp", "3P%", "pct", 1], ["tov", "TOV", "n1", 0]];
const ADV_COLS = [["gp", "GP", "n0", 1], ["ortg", "ORtg", "n1", 1], ["drtg", "DRtg", "n1", 0], ["net", "Net", "n1", 1], ["pace", "Pace", "n1", 1], ["efg", "eFG%", "pct", 1], ["tovp", "TOV%", "pct", 0]];
const feed = (m, cols) => ({ season: "2026-27", type: "regular", measure: m, per: "pg", per_applies: m === "base", cols: cols.map(c => ({ k: c[0], label: c[1], kind: c[2], hi: !!c[3] })),
  teams: ABB.map((a, i) => ({ abbr: a, name: a, v: Object.fromEntries(cols.map(c => [c[0], c[2] === "pct" ? .5 - i * .01 : c[0] === "gp" ? 20 : 110 + (c[3] ? -i : i)])) })) });
const stand = (w) => ({ East: [{ abbr: "BOS", name: "Boston Celtics", seed: 2, w, l: 82 - w }, { abbr: "NYK", name: "New York Knicks", seed: 3, w: 51, l: 31 }], West: [{ abbr: "LAL", name: "Lakers", seed: 4, w: 53, l: 29 }] });
const ROSTER = { coach: "Joe Mazzulla", players: [{ id: 1628369, name: "Jayson Tatum", num: "0", pos: "F", ht: "6-8", wt: 210, age: 28, exp: 9, school: "Duke" }, { id: 77, name: "Rook Ie", num: "7", pos: "G", ht: "6-3", wt: null, age: 19, exp: 0, school: "" }] };
const SHOTS = { total: { fga: 1000, fgm: 470, tpa: 400, tpm: 150 }, bins: [[10, 2, 80, 55], [10, 3, 10, 3], [2, 2, 40, 17], [18, 2, 30, 13]],
  zones: [{ z: "Above the Break 3", fga: 400, fgm: 140, lg_fga: 40000, lg_fgm: 14400 }, { z: "Restricted Area", fga: 300, fgm: 200, lg_fga: 30000, lg_fgm: 19000 }, { z: "Mid-Range", fga: 200, fgm: 80, lg_fga: 25000, lg_fgm: 10000 }, { z: "Left Corner 3", fga: 100, fgm: 50, lg_fga: 5000, lg_fgm: 2000 }] };
(async () => {
  const b = await chromium.launch(), errs = [], ctx = await b.newContext({ viewport: { width: 1300, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  const calls = []; let fail = {};
  await ctx.route("**/stars/sync", r => r.abort());
  const R = (pat, name, fn) => ctx.route(pat, r => { calls.push(r.request().url()); fail[name] ? r.fulfill({ status: 500, body: "x" }) : r.fulfill(J(fn(new URL(r.request().url())))); });
  await R("**/league/standings*", "stand", u => stand(/2025-26/.test(u.search) ? 56 : 15));
  await R("**/team/*/playoffs*", "po", u => ({ season: "x", series: [{ round: 1, name: "First Round", opp: "MIA", w: 4, l: 1, status: "won", games: [] }, { round: 2, name: "Conference Semifinals", opp: "NYK", w: 1, l: 4, status: "lost", games: [] }] }));
  await R("**/team/*/roster*", "ro", () => ROSTER);
  await R("**/team/*/shotmap*", "sm", () => SHOTS);
  await R("**/league/team-stats*", "ts", u => u.searchParams.get("measure") === "adv" ? feed("adv", ADV_COLS) : feed("base", BASE_COLS));
  await p.goto(BASE + "/#team-BOS"); await p.waitForTimeout(1800);
  { const tt = await p.evaluate(() => [...document.querySelectorAll("#tmTabs button")].map(b => b.textContent).join()); check("V1 team tabs in order", tt === "Overview,Preview,Stats,Schedule,Contracts,History,Clutch", tt); }
  check("V2 Overview does not load preview data", calls.filter(u => /roster|shotmap|team-stats/.test(u)).length === 0);
  await p.click('#tmTabs button[data-tmtab="preview"]'); await p.waitForTimeout(2200);
  const t = await p.evaluate(() => ({ head: document.getElementById("pvHead").textContent.replace(/\s+/g, " "), stats: document.getElementById("pvStats").textContent.replace(/\s+/g, " "), ro: document.getElementById("pvRoster").textContent.replace(/\s+/g, " "), sh: document.getElementById("pvShots").textContent.replace(/\s+/g, " "), hash: location.hash }));
  check("V3 opens at #team-BOS-preview", t.hash.startsWith("#team-BOS-preview"));
  check("V4 header: last season record and seed, this season's record, playoff series and coach", /2025-26/.test(t.head) && /56.26/.test(t.head) && /2nd in the East/.test(t.head) && /15.67/.test(t.head) && /Won 4.1/.test(t.head) && /Lost 1.4/.test(t.head) && /Joe Mazzulla/.test(t.head), t.head);
  check("V5 it asked for last season's standings and playoffs (2025-26)", calls.some(u => /standings\?season=2025-26/.test(u)) && calls.some(u => /playoffs\?season=2025-26/.test(u)), calls.join(" "));
  check("V6 stats tiles with ranks, strengths named", /PTS/.test(t.stats) && /#1 of 6/.test(t.stats) && /Strengths:/.test(t.stats) && /ORtg|PTS/.test(t.stats), t.stats.slice(0, 200));
  check("V7 turnovers: lowest is best (BOS has the lowest, so rank #1)", await p.evaluate(() => [...document.querySelectorAll("#pvStats .pvt")].some(d => /TOV/.test(d.textContent) && /#1 of/.test(d.textContent))));
  check("V8 roster: bio columns and the rookie shows R", /Jayson Tatum/.test(t.ro) && /6-8/.test(t.ro) && /Duke/.test(t.ro) && /Rook Ie/.test(t.ro) && await p.evaluate(() => [...document.querySelectorAll("#pvRoster tbody tr")].some(r => /Rook Ie/.test(r.textContent) && r.children[6].textContent === "R")));
  check("V9 roster player names link to player pages", await p.evaluate(() => !!document.querySelector('#pvRoster a[href="#player-1628369"]')));
  const sh = await p.evaluate(() => ({ cells: document.querySelectorAll("#pvShots svg rect[fill-opacity]").length, court: document.querySelectorAll("#pvShots svg path").length, rows: document.querySelectorAll("#pvShots tbody tr").length, txt: document.getElementById("pvShots").textContent.replace(/\s+/g, " ") }));
  check("V10 shot map: a court, one square per bin, a zone table", sh.cells === 4 && sh.court >= 5 && sh.rows === 4, JSON.stringify(sh).slice(0, 200));
  check("V11 shot summary: three-point share vs league, and zone diffs (Restricted Area 66.7% vs 63.3% = +3.3)", /40\.0% of their shots are threes/.test(sh.txt) && /\+3\.3/.test(sh.txt), sh.txt.slice(0, 300));
  const n0 = calls.length; await p.click('#tmTabs button[data-tmtab="stats"]'); await p.waitForTimeout(400); await p.click('#tmTabs button[data-tmtab="preview"]'); await p.waitForTimeout(600);
  check("V12 coming back to Preview does not refetch", calls.filter(u => /roster|shotmap/.test(u)).length === 2);
  fail = { sm: 1 }; await p.goto(BASE + "/?v=2#team-NYK-preview"); await p.waitForTimeout(2000);
  check("V13 a failed shot map shows a note with Try again while the rest still shows", await p.evaluate(() => /could not be loaded/.test(document.getElementById("pvShots").textContent) && !!document.getElementById("pvRetry") && /Jayson Tatum/.test(document.getElementById("pvRoster").textContent)));
  fail = {}; await p.click("#pvShots #pvRetry"); await p.waitForTimeout(1500);
  check("V14 retry brings the shot map in", await p.evaluate(() => document.querySelectorAll("#pvShots svg rect[fill-opacity]").length === 4));
  fail = { ro: 1 }; await p.goto(BASE + "/?v=3#team-MIA-preview"); await p.waitForTimeout(2000);
  check("V15 a failed roster is isolated too", await p.evaluate(() => /roster comes from the NBA site/.test(document.getElementById("pvRoster").textContent) && document.querySelectorAll("#pvStats .pvt").length > 5));
  fail = {}; calls.length = 0; await p.goto(BASE + "/?v=4#team-BOS-preview?ts=2024-25"); await p.waitForTimeout(2200);
  check("V16 a past season is requested via the season picker, with the season before it as 'last season'", calls.some(u => /season=2024-25/.test(u)) && calls.some(u => /standings\?season=2023-24/.test(u)) && !(await p.evaluate(() => /<th>PTS<\/th>/.test(document.getElementById("pvRoster").innerHTML))), calls.join(" "));
  const ph = await (await b.newContext({ viewport: { width: 390, height: 800 }, hasTouch: true })).newPage(); ph.on("pageerror", e => errs.push(e.message));
  await ph.route("**/stars/sync", r => r.abort());
  for (const [pat, fn] of [["**/league/standings*", () => stand(50)], ["**/team/*/playoffs*", () => ({ series: [] })], ["**/team/*/roster*", () => ROSTER], ["**/team/*/shotmap*", () => SHOTS], ["**/league/team-stats*", u => feed(u.searchParams.get("measure") === "adv" ? "adv" : "base", u.searchParams.get("measure") === "adv" ? ADV_COLS : BASE_COLS)]]) await ph.route(pat, r => r.fulfill(J(fn(new URL(r.request().url())))));
  await ph.goto(BASE + "/#team-BOS-preview"); await ph.waitForTimeout(2200);
  check("V17 phone: no sideways page scroll", await ph.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  check("V18 no page errors", errs.length === 0, errs.join("|").slice(0, 200));
  await b.close(); process.exit(fails ? 1 : 0);
})();
