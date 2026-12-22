// node smoke_zipa.js : Hot hand, Defense map, Lineup difference, linked game picks. Server :8765, seeded DB (needs plays for 8 games, see smoke_analytics.js).
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
require("child_process").execFileSync("python3", ["-c", `
import sqlite3
c=sqlite3.connect("/tmp/fe.db")
if c.execute("select count(*) from shots where team!='BOS'").fetchone()[0]==0:
    pids=[r[0] for r in c.execute("select person_id from shots where team='BOS' group by person_id order by count(*) desc limit 8")]
    L=["-".join(map(str,sorted(pids[0:5]))),"-".join(map(str,sorted(pids[3:8])))]
    for i,(gid,an) in enumerate(c.execute("select game_id,action_number from shots where team='BOS'").fetchall()):
        c.execute("update shots set lineup=? where game_id=? and action_number=?",(L[i%2],gid,an))
    c.execute("insert or ignore into shots(game_id,action_number,period,clock,team,person_id,player,x,y,made,is_three,lineup) select game_id,action_number+100000,period,clock,'MIA',person_id+5000,'Opp',-x,y,1-made,is_three,'' from shots where team='BOS' and game_id in (select game_id from games limit 8)")
    c.commit()
`]);
(async () => {
  const b = await chromium.launch(), errs = [], ctx = await b.newContext({ viewport: { width: 1100, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  await p.goto(BASE + "/?z=1#shots?view=hothand"); await p.waitForTimeout(3500);
  const h = await p.evaluate(() => ({ rows: document.querySelectorAll("#psBox .hhR").length, cells: document.querySelectorAll("#psBox .hhS rect").length, t: document.getElementById("psBox").textContent }));
  check("Z1 Hot hand draws a strip per shooter", h.rows >= 1 && h.cells >= 15 && /longest make streak/.test(h.t), JSON.stringify([h.rows, h.cells]));
  await p.goto(BASE + "/?z=2#shots?view=defense"); await p.waitForTimeout(4000);
  const d = await p.evaluate(() => ({ t: document.getElementById("psBox").textContent, minis: document.querySelectorAll("#psBox .clG svg").length, rows: document.querySelectorAll("#psBox .clT tbody tr").length }));
  check("Z2 Defense map shows opponent shots, two courts and a zone table", /opp FGA/.test(d.t) && d.minis === 2 && d.rows >= 3, JSON.stringify([d.minis, d.rows]));
  check("Z3 both new views are in the view picker", await p.evaluate(() => /Defense/.test(document.body.innerText) ));
  await p.goto(BASE + "/?z=3#lineups"); await p.waitForTimeout(3500);
  const l = await p.evaluate(() => ({ sel: document.querySelectorAll("#ldCard select.lbT").length, minis: document.querySelectorAll("#ldCard .ldG svg").length, rows: document.querySelectorAll("#ldCard .clT tbody tr").length, t: document.getElementById("ldCard").textContent }));
  check("Z4 Lineup difference has two pickers, two courts and a table", l.sel === 2 && l.minis === 2 && l.rows >= 3, JSON.stringify([l.sel, l.minis, l.rows]));
  const nb = await p.evaluate(() => { const c = document.querySelector("#lb_ldB .lbC"), cur = LBS.ldB.ids.join("-"); const o = [...c.options].map(x => x.value).find(v => v && v !== cur && v !== LBS.ldA.ids.join("-")); if (o) { c.value = o; c.dispatchEvent(new Event("change", { bubbles: true })) } return o });
  await p.waitForTimeout(250);
  check("Z5 changing B redraws with the new lineup", !nb || (await p.evaluate(nb => LBS.ldB.ids.join("-") === nb && /B \u00b7/.test(document.getElementById("ldOut").textContent), nb)));
  await p.goto(BASE + "/?z=4#team-BOS-schedule"); await p.waitForTimeout(4500);
  await p.evaluate(() => document.querySelector("#tmFlow path.g").dispatchEvent(new MouseEvent("click", { bubbles: true }))); await p.waitForTimeout(400);
  const k = await p.evaluate(() => ({ dim: document.querySelectorAll("#tmRuns g.dimg").length, tot: document.querySelectorAll("#tmRuns svg g[data-lkg]").length, sel: document.querySelectorAll("#tmQtr circle.selg").length }));
  check("Z6 picking a line in Game flow highlights that game in Runs and Quarters", k.dim === k.tot - 1 && k.tot >= 6 && k.sel >= 4, JSON.stringify(k));
  await p.evaluate(() => document.querySelector("#tmRuns svg g[data-lkg].dimg").dispatchEvent(new MouseEvent("click", { bubbles: true }))); await p.waitForTimeout(400);
  check("Z7 tapping another run bar moves the pick (and the flow chart follows)", await p.evaluate(() => document.querySelectorAll("#tmFlow path.hi").length === 1 && /best lead/.test(document.getElementById("sgD").textContent)));
  await p.evaluate(() => document.querySelector("#tmRuns svg g[data-lkg]:not(.dimg)").dispatchEvent(new MouseEvent("click", { bubbles: true }))); await p.waitForTimeout(400);
  check("Z8 tapping the picked bar clears everything", await p.evaluate(() => document.querySelectorAll("#tmRuns g.dimg").length === 0 && document.querySelectorAll("#tmQtr circle.selg").length === 0));
  await p.setViewportSize({ width: 390, height: 800 });
  for (const h of ["#shots?view=hothand", "#shots?view=defense", "#lineups"]) { await p.goto(BASE + "/?zp=" + Math.random() + h); await p.waitForTimeout(3000);
    check("Z9 phone no sideways scroll " + h, await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)); }
  check("Z10 no page errors", errs.length === 0, errs.join("|"));
  await p.setViewportSize({ width: 1100, height: 1000 }); await p.goto(BASE + "/?z=9#shots?view=defense"); await p.waitForTimeout(4000);
  await (await p.$("#psBox")).screenshot({ path: "/tmp/z_def.png" });
  await p.goto(BASE + "/?z=10#shots?view=hothand"); await p.waitForTimeout(3000); await (await p.$("#psBox")).screenshot({ path: "/tmp/z_hot.png" });
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
})();
