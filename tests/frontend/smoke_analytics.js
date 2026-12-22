// node smoke_analytics.js : rest curve, quarter fingerprint, run detector, leverage card, league player map. Server :8765, seeded DB.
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
  await p.goto(BASE + "/?an=1#team-BOS-schedule"); await p.waitForTimeout(4500);
  const v = await p.evaluate(() => ({ rest: getComputedStyle(document.getElementById("tmRest")).display, restBars: document.querySelectorAll("#tmRest .anBar").length,
    q: document.querySelectorAll("#tmQtr rect").length, qt: document.getElementById("tmQtr").textContent, runs: document.querySelectorAll("#tmRuns svg g[data-lkg]").length, chips: document.querySelectorAll("#tmRuns .anList a").length, rt: document.getElementById("tmRuns").textContent }));
  check("H1 rest card lists at least one rest bucket", v.rest !== "none" && v.restBars >= 1, JSON.stringify([v.rest, v.restBars]));
  check("H2 quarter fingerprint draws 4 bars with labels", v.q >= 4 && /Q1/.test(v.qt) && /Q4/.test(v.qt), v.q);
  check("H3 run detector draws a bar pair per game", v.runs >= 6, v.runs);
  check("H4 run chips link to games and read like 12-0", v.chips >= 2 && /\d+-0/.test(v.rt));
  check("H5 run chip goes to the game page", await p.evaluate(() => /^#game-/.test(document.querySelector("#tmRuns .anList a").getAttribute("href"))));
  await p.goto(BASE + "/?an=2#team-BOS"); await p.waitForTimeout(2500);
  check("H6 none of these show on the Overview tab", await p.evaluate(() => document.getElementById("tmSc").style.display === "none"));
  await p.goto(BASE + "/?an=3#team-BOS-clutch"); await p.waitForTimeout(4500);
  const lv = await p.evaluate(() => ({ d: getComputedStyle(document.getElementById("tmLev")).display, rows: document.querySelectorAll("#tmLev .anBar").length, t: document.getElementById("tmLev").textContent }));
  check("H7 leverage card on the Clutch tab with player rows", lv.d !== "none" && lv.rows >= 1 && /\d\.\d\d/.test(lv.t), JSON.stringify([lv.d, lv.rows]));
  await p.goto(BASE + "/?an=4#league"); await p.waitForTimeout(2500);
  await p.evaluate(() => { const r = (i, o) => Object.assign({ pid: 1000 + i, name: "P" + i, team: i % 5 === 0 ? "BOS" : "T" + (i % 6), gp: 40, min: 40 * (20 + i % 15), pts: 40 * (6 + i % 25), reb: 40 * (2 + i % 12), ast: 40 * (1 + i % 9), stl: 40, blk: 40 * (i % 3) * .5, tov: 40 * 2, fga: 40 * (5 + i % 12), fg3a: 40 * (i % 7), fta: 40 * 3, fg3m: 0, fgm: 0, ftm: 0, pm: 0, net: 0, q: 0 }, o); NBA_ALL = Array.from({ length: 60 }, (_, i) => r(i)); archDraw(); });
  const ar = await p.evaluate(() => ({ dots: document.querySelectorAll("#archCard circle").length, bos: document.querySelectorAll("#archCard circle.bos").length, leg: document.querySelectorAll("#archCard .arLeg button").length }));
  check("H8 player map draws a dot per qualifying player", ar.dots >= 40 && ar.bos >= 1 && ar.leg === 6, JSON.stringify(ar));
  await p.click('#archCard [data-arrole="Big"]'); await p.waitForTimeout(150);
  check("H9 role filter dims the others", await p.evaluate(() => { const c = [...document.querySelectorAll("#archCard circle")]; return c.some(x => x.getAttribute("opacity") === "0.08") && c.some(x => x.getAttribute("opacity") === "0.85") }));
  await p.click('#archCard [data-arx="eff"]'); await p.waitForTimeout(150);
  check("H10 second map and team picker", await p.evaluate(() => /True shooting/.test(document.getElementById("archCard").textContent)) );
  await p.selectOption("#arTeam", "BOS"); await p.waitForTimeout(150);
  check("H11 team filter keeps only that team bright", await p.evaluate(() => { const c = [...document.querySelectorAll("#archCard circle")]; const br = c.filter(x => x.getAttribute("opacity") !== "0.08"); return br.every(x => x.classList.contains("bos")) }));
  await p.click("#archCard circle.bos"); await p.waitForTimeout(300);
  check("H12 clicking a dot opens that player", await p.evaluate(() => /^#player-/.test(location.hash)), await p.evaluate(() => location.hash));
  await p.setViewportSize({ width: 390, height: 800 }); await p.goto(BASE + "/?an=5#team-BOS-schedule"); await p.waitForTimeout(4000);
  check("H13 phone: no sideways scroll", await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  check("H14 no page errors", errs.length === 0, errs.join("|"));
  await p.setViewportSize({ width: 1100, height: 1000 }); await p.goto(BASE + "/?an=6#team-BOS-schedule"); await p.waitForTimeout(4000);
  for (const [id, f] of [["tmRest", "rest"], ["tmQtr", "qtr"], ["tmRuns", "runs"]]) { const el = await p.$("#" + id); if (el) await el.screenshot({ path: "/tmp/an_" + f + ".png" }); }
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
})();
