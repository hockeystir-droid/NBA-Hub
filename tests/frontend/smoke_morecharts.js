// node smoke_morecharts.js : ridgeline, beeswarm, assist flow, stats extras, lineup on/off + bubbles + chord, four factors, calendar, waterfall
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [], ctx = await b.newContext({ viewport: { width: 1300, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  // mock four-factor league stats (seed has none)
  await p.route("**/league/team-stats?*measure=ff*", r => { const t = ["BOS", "MIA", "NYK", "CHI", "LAL", "DEN", "PHX", "GSW"].map((a, i) => ({ abbr: a, name: a, v: { efg: .52 + i * .004, fta: .24 + i * .003, tovp: .13 + i * .002, orebp: .26 + i * .003, oefg: .53 - i * .003, ofta: .25, otov: .13 + i * .001, oorb: .27 } })); r.fulfill({ contentType: "application/json", body: JSON.stringify({ season: "2026-27", type: "regular", measure: "ff", per: "pg", cols: [], teams: t }) }) });
  await p.goto(BASE + "/?mc=1#shots"); await p.waitForTimeout(2500);
  const view = async v => { await p.evaluate(v => { S.scope = "Team"; S.pick = null; S.view = v; ui() }, v); await p.waitForTimeout(400) };
  await view("Ridgeline"); check("C1 ridgeline: a ridge per shooter", await p.evaluate(() => document.querySelectorAll("#psBox svg path[fill]").length >= 5));
  await view("Beeswarm"); check("C2 beeswarm: lots of dots", await p.evaluate(() => document.querySelectorAll("#psBox svg circle").length > 200));
  await view("Assist flow"); check("C3 assist flow: ribbons and nodes", await p.evaluate(() => document.querySelectorAll("#psBox svg path").length >= 3 && document.querySelectorAll("#psBox svg rect").length >= 4));
  await view("Heat map"); await p.evaluate(() => { S.metric = "Shot quality"; ui() }); await p.waitForTimeout(300);
  check("C4 heat map Shot quality metric", await p.evaluate(() => S.metric === "Shot quality" && document.querySelectorAll("#court polygon").length > 10));
  await view("Heat check"); check("C4b heat check: a flame or ice card per shooter, window control works", await p.evaluate(() => document.querySelectorAll(".hcCard").length >= 3 && document.querySelectorAll(".hcCard svg.hcF").length >= 3));
  await p.evaluate(() => document.querySelector('[data-hcw="25"]').click()); await p.waitForTimeout(300);
  check("C4c window 25 applies", await p.evaluate(() => HCK.win === 25 && /Last 25/.test(document.querySelector(".hcCard").textContent)));
  // stats extras
  await p.goto(BASE + "/?mc=2#stats"); await p.waitForTimeout(2500);
  await p.evaluate(() => { document.querySelector('[data-st="Charts"]').click(); SC.on = ["tree", "dumb", "slope", "pizza"]; document.querySelector('[data-st="Table"]').click(); document.querySelector('[data-st="Charts"]').click() }); await p.waitForTimeout(800);
  check("C5 treemap, dumbbell, slope, pizza all draw", await p.evaluate(() => { const P = [...document.querySelectorAll("#stCharts .cvPanel")]; return P.length === 4 && P.every(x => x.querySelector("svg")) && P[0].querySelectorAll("rect[fill]").length >= 3 && P[3].querySelectorAll("path[fill]").length >= 5 }));
  // lineups page: inject on/off
  await p.goto(BASE + "/?mc=3#lineups"); await p.waitForTimeout(2500);
  const ids = await p.evaluate(() => PLAYERS.slice(0, 6).map(x => x.id));
  await p.evaluate(ids => {
    const G = [...new Set(SHOTS.map(s => s.game))].slice(0, 3), mk = (o) => Object.assign({ secs: 1200, pf: 100, pa: 95, qf: 90, qa: 90 }, o);
    ONOFF = { players: [], pairs: [], lineups: [], teams: [] };
    G.forEach(g => { ONOFF.teams.push(mk({ game: g, secs: 2880, pf: 110, pa: 100, qf: 100, qa: 100 })); ids.forEach((id, i) => ONOFF.players.push(mk({ game: g, pid: id, pf: 90 + i * 4, pa: 88 + i, qf: 80, qa: 80 }))); for (let i = 0; i < ids.length; i++)for (let j = i + 1; j < ids.length; j++)ONOFF.pairs.push(mk({ game: g, a: Math.min(ids[i], ids[j]), b: Math.max(ids[i], ids[j]), secs: 600 + 60 * (i + j), pf: 50 + i, pa: 48, qf: 45, qa: 45 })); ONOFF.lineups.push(mk({ game: g, lineup: ids.slice(0, 5).join("-"), secs: 600 })); ONOFF.lineups.push(mk({ game: g, lineup: ids.slice(1, 6).join("-"), secs: 500, pf: 60, pa: 50, qf: 50, qa: 50 })) });
    renderLineups();
  }, ids); await p.waitForTimeout(500);
  check("C6 on/off bars", await p.evaluate(() => document.querySelectorAll("#ooCard svg").length >= 3 && document.querySelectorAll("#ooCard rect[fill='#2fb36a']").length >= 5));
  check("C7 lineup bubbles", await p.evaluate(() => document.querySelectorAll("#ooCard svg:nth-of-type(1) circle, #ooCard circle").length >= 2));
  check("C8 chord ribbons", await p.evaluate(() => [...document.querySelectorAll("#ooCard svg")].some(s => s.querySelectorAll("path").length >= 12)));
  // team pages
  await p.goto(BASE + "/?mc=4#team-BOS-stats"); await p.waitForTimeout(3000);
  check("C9 four factors card", await p.evaluate(() => { const e = document.getElementById("tmFF"); return !!e && getComputedStyle(e).display !== "none" && e.querySelectorAll("rect").length >= 8 }));
  await p.goto(BASE + "/?mc=5#team-BOS-schedule"); await p.waitForTimeout(3000);
  check("C10 calendar squares", await p.evaluate(() => document.querySelectorAll("#tmCal rect[fill^='rgba']").length >= 1 && document.querySelector('#tmCal svg').viewBox.baseVal.width >= 620));
  // game waterfall
  await p.goto(BASE + "/?mc=6#game-0022600001"); await p.waitForTimeout(3000);
  check("C11 waterfall bars", await p.evaluate(() => { const e = document.getElementById("gWater"); return !!e && getComputedStyle(e).display !== "none" && e.querySelectorAll("rect[rx]").length >= 5 }));
  check("C12 no page errors", errs.length === 0, errs.join("|").slice(0, 300));
  await b.close(); process.exit(fails ? 1 : 0);
})();
