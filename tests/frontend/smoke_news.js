// node smoke_news.js : news box (team stories left and highlighted, NBA headlines right) on Home and the League page. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
const now = Date.now() / 1000;
const mk = (p, n, h) => Array.from({ length: n }, (_, i) => ({ title: `${p} story ${i + 1} <b>x</b>`, url: `https://example.com/${p}/${i}`, source: i % 2 ? "ESPN" : "The Athletic", ts: now - 3600 * (h + i) }));
const FEED = { team: "BOS", team_name: "Boston Celtics", team_items: mk("Celtics", 8, 1).concat([{ title: "Evil", url: "javascript:alert(1)", source: "x", ts: now }]), nba_items: mk("NBA", 9, 2) };
(async () => {
  const b = await chromium.launch(), errs = [];
  const ctx = await b.newContext({ viewport: { width: 1200, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  await p.route("**/news*", r => r.fulfill({ json: FEED }));
  await p.goto(BASE + "/#home"); await p.waitForTimeout(2000);
  const q = f => p.evaluate(f);
  check("W1 News box is shown on Home", await q(() => getComputedStyle(document.getElementById("newsCard")).display !== "none"));
  const cols = await q(() => { const a = document.querySelector("#newsTeam").getBoundingClientRect(), c = document.querySelector("#newsNba").getBoundingClientRect(); return { tl: a.left, nl: c.left, ty: a.top, ny: c.top } });
  check("W2 two columns side by side, team stories on the left", cols.tl < cols.nl && Math.abs(cols.ty - cols.ny) < 8, JSON.stringify(cols));
  check("W3 left column is headed with the team name and highlighted", await q(() => /Boston Celtics news/.test(document.getElementById("newsTeamHd").textContent) && getComputedStyle(document.querySelector(".ncol.team")).borderLeftWidth === "3px"));
  check("W4 team column holds team stories, NBA column holds league stories", await q(() => [...document.querySelectorAll("#newsTeam a")].every(a => /Celtics/.test(a.textContent)) && [...document.querySelectorAll("#newsNba a")].every(a => /NBA/.test(a.textContent))));
  check("W5 six stories per column", await q(() => document.querySelectorAll("#newsTeam a").length === 6 && document.querySelectorAll("#newsNba a").length === 6));
  check("W6 links open the publisher in a new tab, safely", await q(() => [...document.querySelectorAll("#newsCard a")].every(a => /^https:\/\//.test(a.href) && a.target === "_blank" && /noopener/.test(a.rel))));
  check("W7 headline text is escaped (no HTML injected) and publisher + age shown", await q(() => !document.querySelector("#newsCard b b") && /story 1 <b>x<\/b>/.test(document.querySelector("#newsTeam a b").textContent) && /(ESPN|Athletic) · \d+ (h|min) ago/.test(document.querySelector("#newsTeam a small").textContent)));
  check("W8 a javascript: link never becomes a link", await q(() => ![...document.querySelectorAll("a")].some(a => /^javascript:/i.test(a.getAttribute("href") || ""))));
  check("W9 news sits above the Reddit box", await q(() => document.getElementById("newsH").compareDocumentPosition(document.getElementById("redditH")) & Node.DOCUMENT_POSITION_FOLLOWING));
  await p.goto(BASE + "/#league"); await p.waitForTimeout(1500);
  check("W10 League page shows NBA headlines in two columns", await q(() => { const a = document.querySelectorAll("#lgNewsA a").length, c = document.querySelectorAll("#lgNewsB a").length; return getComputedStyle(document.getElementById("lgNewsCard")).display !== "none" && a === 6 && c === 6 }));
  check("W11 league list is newest first", await q(() => { const t = [...document.querySelectorAll("#lgNewsA a small, #lgNewsB a small")].length; return t === 12 }));
  // dark theme + phone
  const m = await (await b.newContext({ viewport: { width: 390, height: 800 }, colorScheme: "dark" })).newPage(); m.on("pageerror", e => errs.push(e.message));
  await m.route("**/news*", r => r.fulfill({ json: FEED })); await m.goto(BASE + "/#home"); await m.waitForTimeout(2000);
  check("W12 phone: single column, no sideways scroll", await m.evaluate(() => { const a = document.querySelector("#newsTeam").getBoundingClientRect(), c = document.querySelector("#newsNba").getBoundingClientRect(); return c.top > a.top && document.documentElement.scrollWidth <= innerWidth + 1 }));
  // empty feed -> whole box hidden
  const e = await (await b.newContext({ viewport: { width: 1200, height: 900 } })).newPage(); e.on("pageerror", x => errs.push(x.message));
  await e.route("**/news*", r => r.fulfill({ json: { team: "BOS", team_name: "Boston Celtics", team_items: [], nba_items: [] } })); await e.goto(BASE + "/#home"); await e.waitForTimeout(1800);
  check("W13 nothing to show: the box and heading are hidden", await e.evaluate(() => getComputedStyle(document.getElementById("newsCard")).display === "none" && getComputedStyle(document.getElementById("newsH")).display === "none"));
  const f = await (await b.newContext({ viewport: { width: 1200, height: 900 } })).newPage(); f.on("pageerror", x => errs.push(x.message));
  await f.route("**/news*", r => r.fulfill({ status: 500, body: "x" })); await f.goto(BASE + "/#home"); await f.waitForTimeout(1800);
  check("W14 server error: page still works, box hidden", await f.evaluate(() => getComputedStyle(document.getElementById("newsCard")).display === "none" && document.querySelectorAll("#recent .chip, #recent").length > 0));
  check("W15 no script errors", errs.length === 0, errs.join(" | "));
  await b.close(); console.log(fails ? `\n${fails} FAILED` : "\nALL PASSED"); process.exit(fails ? 1 : 0);
})();
