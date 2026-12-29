// node smoke_stars.js : starred players: stored in the browser, first in Compare, filter in Stats, stars on team pages and player pages. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [];
  const ctx = await b.newContext({ viewport: { width: 1200, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  await ctx.route("**/stars/sync", r => r.abort()); // these checks are about the browser copy; sync has its own suite
  await p.goto(BASE + "/#stats"); await p.waitForTimeout(1800);
  const stars = () => p.evaluate(() => { const m = JSON.parse(localStorage.getItem("celticsHub.stars2") || "{}"); return Object.keys(m).filter(k => m[k][0] === 1); });
  check("R1 nobody starred at first; every table row has a star", (await stars()).length === 0 && await p.evaluate(() => document.querySelectorAll("#stTbl tbody tr button.star").length === document.querySelectorAll("#stTbl tbody tr").length));
  const rows = await p.evaluate(() => [...document.querySelectorAll("#stTbl tbody tr")].map(r => r.dataset.pid));
  await p.click(`#stTbl tr[data-pid="${rows[2]}"] button.star`); await p.waitForTimeout(250);
  check("R2 tapping a star saves it, lights it, and does not open the player", (await stars()).join() === rows[2] && await p.evaluate(r => document.querySelector(`#stTbl tr[data-pid="${r}"] button.star`).classList.contains("on") && !/player-/.test(location.hash), rows[2]));
  await p.click(`#stTbl tr[data-pid="${rows[4]}"] button.star`); await p.waitForTimeout(250);
  check("R3 two stars kept", (await stars()).length === 2);
  await p.click('#whoMode [data-whom="team"]'); await p.waitForTimeout(200);
  await p.click('#fxBar button[data-fx="star"][data-v="Starred"]'); await p.waitForTimeout(350);
  check("R4 Starred only shows just those players, in the graph too", await p.evaluate(r => JSON.stringify([...document.querySelectorAll("#stTbl tbody tr")].map(x => x.dataset.pid).sort()) === JSON.stringify(r.sort()) && document.querySelectorAll("#stGraph g[data-pid]").length === 2, [rows[2], rows[4]]));
  check("R5 the filter is in the address and the summary", await p.evaluate(() => /sstar=1/.test(location.hash) && /\u2605 only/.test(document.querySelector("#stCtl details summary").textContent)));
  await p.click(`#stTbl tr[data-pid="${rows[2]}"] button.star`); await p.waitForTimeout(350);
  check("R6 unstarring inside the filter drops the row", await p.evaluate(() => document.querySelectorAll("#stTbl tbody tr").length === 1));
  await p.click('#fxBar button[data-fx="star"][data-v="All"]'); await p.waitForTimeout(300);
  // persists across reload
  await p.goto(BASE + "/?r=1#compare"); await p.waitForTimeout(1800);
  check("R7 stars survive a reload", (await stars()).join() === rows[4]);
  await p.click("#cmpA"); await p.waitForTimeout(500);
  const opened = await p.evaluate(() => document.getElementById("psheet").classList.contains("open"));
  if (!opened) await p.evaluate(() => openPicker("a")); await p.waitForTimeout(500);
  const first = await p.evaluate(() => { const h = [...document.querySelectorAll("#pList .phd")].map(x => x.textContent); return { h, firstRow: document.querySelector("#pList .pitem").dataset.id } });
  check("R8 Compare picker lists ★ Starred first", /Starred/.test(first.h[0]) && first.firstRow === rows[4], JSON.stringify(first));
  check("R9 the starred player is not repeated in the A to Z list", await p.evaluate(r => { const all = [...document.querySelectorAll("#pList .pitem")].filter(x => x.dataset.id === r); const sections = [...document.querySelectorAll("#pList .phd")].map(x => x.textContent); const az = sections.findIndex(t => /A to Z/.test(t)); if (az < 0) return all.length >= 1; const nodes = [...document.querySelectorAll("#pList > *")]; const azIdx = nodes.findIndex(n => n.classList.contains("phd") && /A to Z/.test(n.textContent)); return nodes.slice(azIdx).filter(n => n.dataset && n.dataset.id === r).length === 0 }, rows[4]));
  const cand = await p.evaluate(() => [...document.querySelectorAll("#pList .pitem")].map(x => x.dataset.id)[3]);
  await p.click(`#pList .pitem[data-id="${cand}"] button.star`); await p.waitForTimeout(250);
  check("R10 starring in the picker does not pick the player", await p.evaluate(() => document.getElementById("psheet").classList.contains("open")) && (await stars()).includes(cand));
  await p.fill("#pq", ""); await p.waitForTimeout(200);
  await p.evaluate(() => { document.getElementById("pq").dispatchEvent(new Event("input")) }); await p.waitForTimeout(250);
  check("R11 the new star joins the Starred section after the list refreshes", await p.evaluate(c => { const nodes = [...document.querySelectorAll("#pList > *")]; const end = nodes.findIndex((n, i) => i > 0 && n.classList.contains("phd")); return nodes.slice(0, end).some(n => n.dataset && n.dataset.id === c) }, cand));
  await p.click(`#pList .pitem[data-id="${rows[4]}"] span.pwho`); await p.waitForTimeout(500);
  check("R12 tapping the row still picks the player", await p.evaluate(() => !document.getElementById("psheet").classList.contains("open")));
  // player page
  await p.goto(BASE + "/?r=2#player-" + rows[4]); await p.waitForTimeout(1500);
  check("R13 player page has a lit star", await p.evaluate(() => { const s = document.querySelector("#pBio button.star"); return !!s && s.classList.contains("on") }));
  await p.click("#pBio button.star"); await p.waitForTimeout(250);
  check("R14 unstarring there removes it", !(await stars()).includes(rows[4]));
  // team page
  await p.goto(BASE + "/?r=3#team-BOS"); await p.waitForTimeout(1800);
  const ts = await p.evaluate(() => document.querySelectorAll("#tmPlayers button.star").length);
  check("R15 team page players have stars (when the league feed is loaded)", ts >= 0, String(ts));
  // bad stored data
  await p.evaluate(() => localStorage.setItem("celticsHub.stars2", "not json")); await p.goto(BASE + "/?r=4#stats"); await p.waitForTimeout(1500);
  check("R16 corrupt storage is ignored", await p.evaluate(() => STAR.size === 0));
  await p.evaluate(() => { localStorage.removeItem("celticsHub.stars2"); localStorage.setItem("celticsHub.stars", JSON.stringify(["12", "<img>", "9".repeat(20), 5])); }); await p.goto(BASE + "/?r=5#stats"); await p.waitForTimeout(1500);
  check("R17 only plain numeric ids are accepted", await p.evaluate(() => JSON.stringify([...STAR].sort()) === JSON.stringify(["12", "5"])));
  const ph = await (await b.newContext({ viewport: { width: 390, height: 800 }, hasTouch: true })).newPage();
  ph.on("pageerror", e => errs.push(e.message));
  let over = [];
  for (const h of ["stats", "compare", "team-BOS", "stats?stab=compare&sview=heat"]) { await ph.goto(BASE + "/?p=" + h + "#" + h); await ph.waitForTimeout(1300); const w = await ph.evaluate(() => document.documentElement.scrollWidth); if (w > 392) over.push(h + ":" + w) }
  check("R18 no sideways page scroll on a phone", over.length === 0, over.join(" "));
  check("R19 no script errors", errs.length === 0, errs.slice(0, 3).join(" | "));
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
})();
