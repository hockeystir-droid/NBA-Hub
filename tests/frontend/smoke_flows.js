// node smoke_flows.js : team page Schedule tab > Game flow spaghetti. Server on :8765 with the seeded DB.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
require("child_process").execFileSync("python3", ["-c", `
import sqlite3
c=sqlite3.connect("/tmp/fe.db")
if c.execute("select count(*) from plays where game_id='0022600003'").fetchone()[0]==0:
    for gi in range(3,9):
        gid="00226%05d"%gi
        c.execute("insert or ignore into plays select ?,action_number,period,clock,team,person_id,player,action_type,sub_type,description,score_home, score_away+(case when action_number%2 then ? else 0 end),lineup from plays where game_id='0022600001'",(gid,gi*2-4))
    c.commit()
`]);
(async () => {
  const b = await chromium.launch(), errs = [], ctx = await b.newContext({ viewport: { width: 1100, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  await p.goto(BASE + "/?fl=1#team-BOS-schedule"); await p.waitForTimeout(3500);
  const n = await p.evaluate(() => document.querySelectorAll("#tmFlow path[data-sg]").length);
  check("G1 card shows one line per game", n >= 8, n);
  check("G2 card is on the Schedule tab only", await p.evaluate(() => getComputedStyle(document.getElementById("tmFlow")).display !== "none" && document.getElementById("tmSc").style.display !== "none"));
  check("G3 lines are colored by result", await p.evaluate(() => !!document.querySelector("#tmFlow path.g.w") && !!document.querySelector("#tmFlow path.g.l")));
  const all = await p.evaluate(() => document.querySelectorAll("#tmFlow path[data-sg]").length);
  await p.click('#tmFlow [data-sgf="w"]'); await p.waitForTimeout(200);
  const w = await p.evaluate(() => ({ n: document.querySelectorAll("#tmFlow path[data-sg]").length, l: document.querySelectorAll("#tmFlow path.g.l").length }));
  check("G4 Wins filter keeps only wins", w.n > 0 && w.n <= all && w.l === 0, JSON.stringify(w));
  await p.click('#tmFlow [data-sgf="all"]'); await p.waitForTimeout(200);
  await p.evaluate(() => { const e = document.querySelector("#tmFlow path.g"); e.dispatchEvent(new MouseEvent("click", { bubbles: true })); });
  await p.waitForTimeout(200);
  const hi = await p.evaluate(() => ({ svg: document.querySelector("#tmFlow svg").classList.contains("hasHi"), hi: document.querySelectorAll("#tmFlow path.hi").length, d: document.getElementById("sgD").textContent, link: !!document.querySelector('#sgD a[href^="#game-"]') }));
  check("G5 clicking a line highlights it and shows its details", hi.svg && hi.hi === 1 && /best lead/.test(hi.d) && hi.link, JSON.stringify(hi));
  await p.evaluate(() => document.querySelector("#tmFlow path.g.hi").dispatchEvent(new MouseEvent("click", { bubbles: true }))); await p.waitForTimeout(200);
  check("G6 clicking it again clears the highlight", await p.evaluate(() => !document.querySelector("#tmFlow svg").classList.contains("hasHi")));
  await p.evaluate(() => { const o = document.querySelector("#tmFlow path.g:not(.hi)"); o.dispatchEvent(new MouseEvent("mouseover", { bubbles: true })); }); await p.waitForTimeout(200);
  check("G7 hovering a line highlights it", await p.evaluate(() => document.querySelectorAll("#tmFlow path.hi").length === 1));
  check("G8 zero line and quarter marks are drawn", await p.evaluate(() => !!document.querySelector("#tmFlow .zero") && /Q4/.test(document.querySelector("#tmFlow svg").textContent)));
  await p.goto(BASE + "/?fl=2#team-BOS"); await p.waitForTimeout(2500);
  check("G9 hidden on the Overview tab", await p.evaluate(() => document.getElementById("tmSc").style.display === "none"));
  await p.goto(BASE + "/?fl=3#team-MIA-schedule"); await p.waitForTimeout(3000);
  check("G10 another team loads its own lines (or hides when none)", await p.evaluate(() => { const e = document.getElementById("tmFlow"); return e.style.display === "none" || e.querySelectorAll("path[data-sg]").length > 0 }));
  await p.setViewportSize({ width: 390, height: 800 }); await p.goto(BASE + "/?fl=4#team-BOS-schedule"); await p.waitForTimeout(3000);
  check("G11 phone: no sideways scroll", await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  check("G12 no page errors", errs.length === 0, errs.join("|"));
  await p.setViewportSize({ width: 1100, height: 1000 }); await p.goto(BASE + "/?fl=5#team-BOS-schedule"); await p.waitForTimeout(3000);
  await p.evaluate(() => document.querySelector("#tmFlow path.g").dispatchEvent(new MouseEvent("click", { bubbles: true }))); await p.waitForTimeout(300);
  await (await p.$("#tmFlow")).screenshot({ path: "/tmp/flow.png" });
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
})();
