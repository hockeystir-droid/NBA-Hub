// node smoke_tgcharts.js : team Schedule tab game charts. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [];
  const ctx = await b.newContext({ viewport: { width: 1200, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  // 14 played games per team, so every chart has data
  await p.route("**/team/*/schedule*", r => { const t = r.request().url().match(/team\/([A-Z]+)\//)[1]; const games = []; for (let i = 0; i < 14; i++) { const us = 95 + ((i * 7 + t.charCodeAt(0)) % 25), them = 96 + ((i * 11 + t.charCodeAt(1)) % 24); games.push({ id: "00225" + String(i).padStart(5, "0"), date: "2026-11-" + String(i + 1).padStart(2, "0"), status: "final", home: i % 2 === 0, opp: "BOS", us, them, win: us > them, rec: "0-0" }) } games.push({ id: "x1", date: "2026-12-30", status: "scheduled", home: true, opp: "CHI", start_utc: "2026-12-31T00:00:00Z" }); r.fulfill({ contentType: "application/json", body: JSON.stringify({ season: "2026-27", played: 14, remaining: 1, games }) }) });
  await p.goto(BASE + "/?g=1#team-NYK-schedule"); await p.waitForTimeout(2500);
  const N = s => p.evaluate(s => document.querySelectorAll(s).length, s);
  check("G1 card shows with 6 chips", await N("#tmGCharts") === 1 && await N("#tmGCharts .cvChip") === 6);
  check("G2 default panels: rolling + box", await p.evaluate(() => [...document.querySelectorAll("#tmGCharts .cvPanel")].map(x => x.dataset.tgid).join()) === "roll,box");
  check("G3 every panel has a colour legend naming both teams", await p.evaluate(() => [...document.querySelectorAll("#tmGCharts .cvPanel")].every(x => x.querySelector(".cvLeg") && /NYK/.test(x.querySelector(".cvLeg").textContent))));
  await p.click('#tmGCharts [data-tgall="1"]'); await p.waitForTimeout(300);
  check("G4 Show all gives 6 panels", await N("#tmGCharts .cvPanel") === 6);
  check("G5 each panel draws an svg", await p.evaluate(() => [...document.querySelectorAll("#tmGCharts .cvPanel")].every(x => x.querySelector("svg"))), await p.evaluate(() => [...document.querySelectorAll("#tmGCharts .cvPanel")].filter(x => !x.querySelector("svg")).map(x => x.dataset.tgid).join()));
  await p.click('#tmGCharts [data-tgp="roll"][data-tgw="10"]'); await p.waitForTimeout(200);
  check("G6 rolling window setting applies", await p.evaluate(() => /10-game/.test(document.querySelector('[data-tgid="roll"] svg').getAttribute("aria-label"))));
  await p.click('#tmGCharts [data-tgp="split"][data-tgm="win"]'); await p.waitForTimeout(200);
  check("G7 splits metric switches to Win %", await p.evaluate(() => /%/.test(document.querySelector('[data-tgid="split"] svg').textContent)));
  await p.click('#tmGCharts [data-tgl="two"]'); await p.waitForTimeout(200);
  check("G8 side-by-side layout class", await N("#tmGCharts .cvGrid.two") === 1);
  await p.selectOption("#tgCmp", "MIA"); await p.waitForTimeout(1500);
  check("G9 compare-with team change redraws legend", await p.evaluate(() => /MIA/.test(document.querySelector("#tmGCharts .cvLeg").textContent)));
  await p.click('#tmGCharts [data-tgx="traj"]'); await p.waitForTimeout(200);
  check("G10 remove a panel", await N("#tmGCharts .cvPanel") === 5);
  await p.reload(); await p.waitForTimeout(2500);
  check("G11 choices remembered", await N("#tmGCharts .cvPanel") === 5 && await N("#tmGCharts .cvGrid.two") === 1);
  await p.goto(BASE + "/?g=2#team-NYK-overview"); await p.waitForTimeout(1200);
  check("G12 hidden off the Schedule tab", await p.evaluate(() => document.getElementById("tmSc").style.display === "none"));
  const ph = await (await b.newContext({ viewport: { width: 390, height: 800 } })).newPage();
  ph.on("pageerror", e => errs.push(e.message));
  await ph.goto(BASE + "/?p=1#team-NYK-schedule"); await ph.waitForTimeout(2500);
  check("G13 no sideways scroll on a phone", await ph.evaluate(() => document.documentElement.scrollWidth) <= 392);
  check("G14 no script errors", errs.length === 0, errs.slice(0, 3).join(" | "));
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
})();
