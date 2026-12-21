// node smoke_statz.js : statistical profile (z-scores, Wilson, consistency, similarity) + team Stats z-score mode. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
const near = (a, b, e = .01) => a != null && Math.abs(a - b) <= e;
(async () => {
  const b = await chromium.launch(), errs = [], ctx = await b.newContext({ viewport: { width: 1300, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  await ctx.route("**/stars/sync", r => r.abort());
  await p.goto(BASE + "/#home"); await p.waitForTimeout(1500);
  const m = await p.evaluate(() => { const sd = STX.sd([2, 4, 4, 4, 5, 5, 7, 9]), w = STX.wilson(50, 100), w0 = STX.wilson(0, 10);
    return { sd, mean: STX.mean([2, 4, 4, 4, 5, 5, 7, 9]), cdf: STX.cdf(1.96), cdf0: STX.cdf(0), w, w0, pz: STX.propZ(60, 100, .5), pct: STX.pctile([1, 2, 3, 4], 3), none: STX.sd([5]), zz: STX.z(5, 3, 0) }; });
  check("Z1 sample SD of [2,4,4,4,5,5,7,9] = 2.138 (n-1)", near(m.sd, 2.138, .001) && near(m.mean, 5, 1e-9), m.sd);
  check("Z2 normal cdf: 1.96 -> 0.975, 0 -> 0.5", near(m.cdf, .975, .001) && near(m.cdf0, .5, 1e-6));
  check("Z3 Wilson 50/100 = 40.4%-59.6%; 0/10 starts at 0 and stays below 30%", near(m.w[0], .404, .002) && near(m.w[1], .596, .002) && m.w0[0] === 0 && m.w0[1] < .3, JSON.stringify(m.w));
  check("Z4 proportion z: 60/100 vs 50% = 2.0", near(m.pz, 2, 1e-6));
  check("Z5 percentile (ties count half): 3 in [1,2,3,4] = 0.625; one value has no SD; zero SD gives no z", near(m.pct, .625) && m.none === null && m.zz === null);
  // synthetic league: 40 players, pts 0..39 (so pts/g mean 19.5), everyone otherwise equal except TOV
  await p.evaluate(() => { const mk = i => ({ pid: 9000 + i, name: "P" + i, team: "BOS", gp: 50, min: 1500, pts: 50 * i, reb: 50 * (i % 7 + 2), ast: 50 * (i % 5 + 1), stl: 50, blk: 50, tov: 50 * (i % 3 + 1), fgm: 20 * i + 100, fga: 40 * i + 400, fg3m: 100, fg3a: 300, ftm: 100, fta: 130 });
    LEAGUE = Array.from({ length: 40 }, (_, i) => mk(i)); _stxC = null; });
  const z = await p.evaluate(() => { const P = stxPool(), a = LEAGUE[30], pr = stxProfile(a, P); const pts = LEAGUE.map(x => x.pts / x.gp), mu = STX.mean(pts), sd = STX.sd(pts);
    const lo = stxProfile(LEAGUE[0], P), t0 = LEAGUE[2], t2 = LEAGUE[0]; return { n: P.pool.length, ptsz: pr.pts.z, exp: (30 - mu) / sd, tov: stxProfile(LEAGUE[2], P).tov.z, tovx: -((LEAGUE[2].tov / 50) - STX.mean(LEAGUE.map(x => x.tov / 50))) / STX.sd(LEAGUE.map(x => x.tov / 50)), p: pr.pts.p, comp: stxComposite(pr) }; });
  check("Z6 pool is all 40 qualified players", z.n === 40);
  check("Z7 points z-score matches the hand calculation", near(z.ptsz, z.exp, 1e-9), z.ptsz + " vs " + z.exp);
  check("Z8 turnovers are sign-flipped (fewer = better)", near(z.tov, z.tovx, 1e-9), z.tov + " vs " + z.tovx);
  check("Z9 percentile of the 31st best of 40 is 75.6% and the composite is a number", near(z.p, 30.5 / 40, 1e-9) && typeof z.comp === "number", z.p);
  // small pool = not enough data
  await p.evaluate(() => { LEAGUE = LEAGUE.slice(0, 10); _stxC = null; });
  check("Z10 under 30 qualified players gives no profile", await p.evaluate(() => Object.keys(stxProfile(LEAGUE[3], stxPool())).length === 0));
  // similarity: restore, a clone should be closest
  const sim = await p.evaluate(() => { const mk = i => ({ pid: 9000 + i, name: "P" + i, team: "BOS", gp: 50, min: 1500, pts: 50 * i, reb: 50 * (i % 7 + 2), ast: 50 * (i % 5 + 1), stl: 50 + (i % 4) * 10, blk: 50 + (i % 6) * 5, tov: 50 * (i % 3 + 1), fgm: 20 * i + 100, fga: 40 * i + 400, fg3m: 100 + i * 3, fg3a: 300, ftm: 100, fta: 130 });
    LEAGUE = Array.from({ length: 40 }, (_, i) => mk(i)); LEAGUE.push(Object.assign(mk(20), { pid: 9999, name: "Clone", pts: 50 * 20 + 5 })); _stxC = null; const s = stxSimilar(9020, 3); return s.map(x => x.a.name); });
  check("Z11 the near-clone is the closest statistical match", sim[0] === "Clone", sim.join());
  // player page renders the card
  await p.evaluate(() => { LEAGUE.forEach(a => a.id = a.pid); });
  const card = await p.evaluate(() => { const old = $("pStat"); if (!old) return null; renderPStat(9030, [{ r: { min: 30, pts: 10, reb: 5, ast: 3 } }, { r: { min: 30, pts: 20, reb: 5, ast: 3 } }, { r: { min: 30, pts: 30, reb: 5, ast: 3 } }, { r: { min: 30, pts: 20, reb: 5, ast: 3 } }, { r: { min: 30, pts: 20, reb: 5, ast: 3 } }, { r: { min: 30, pts: 20, reb: 5, ast: 3 } }]);
    return { t: old.textContent, shown: old.style.display !== "none", bars: old.querySelectorAll(".zrow").length, ow: document.documentElement.scrollWidth <= innerWidth + 2 }; });
  check("Z12 the card exists, is shown and draws z-bars, the Wilson table and consistency", card && card.shown && card.bars >= 7 && /Shooting: how sure/.test(card.t) && /Consistency/.test(card.t) && /Closest statistical matches/.test(card.t), card && card.t.slice(0, 120));
  check("Z13 a past season (no items) hides the card", await p.evaluate(() => { renderPStat(9030, null); return $("pStat").style.display === "none" }));
  // team stats z mode
  const ABB = ["BOS", "NYK", "MIA", "CHI", "LAL", "DEN"], cols = [["gp", "GP", 1], ["pts", "PTS", 1], ["tov", "TOV", 0], ["fgp", "FG%", 1]];
  const feed = { season: "2026-27", type: "regular", measure: "base", per: "pg", per_applies: true, cols: cols.map(c => ({ k: c[0], label: c[1], kind: c[0] === "fgp" ? "pct" : c[0] === "gp" ? "n0" : "n1", hi: !!c[2] })), teams: ABB.map((a, i) => ({ abbr: a, name: a + " Team", v: { gp: 20, pts: 120 - i * 2, tov: 12 + i, fgp: .5 - i * .01 } })) };
  await ctx.route("**/league/team-stats*", r => r.fulfill({ contentType: "application/json", body: JSON.stringify(feed) }));
  await p.goto(BASE + "/?x=1#team-BOS-stats"); await p.waitForTimeout(1800);
  check("Z14 there is a Values | Z-scores switch, on Values by default", await p.evaluate(() => !!document.querySelector("#tmStats [data-tsz]") && /2026|120\.0/.test(document.querySelector("#tmStats .tstbl").textContent)));
  await p.click('#tmStats [data-tsz="1"]'); await p.waitForTimeout(400);
  const t = await p.evaluate(() => { const rows = [...document.querySelectorAll("#tmStats .tstbl tbody tr")], head = [...document.querySelectorAll("#tmStats .tstbl thead th")].map(x => x.textContent.trim()); const bos = rows.find(r => /BOS/.test(r.textContent)), den = rows.find(r => /DEN/.test(r.textContent)), avg = document.querySelector("#tmStats .tstbl tr.avg");
    const cell = (r, k) => r.children[head.findIndex(h => h.startsWith(k))].textContent.trim(); return { head, bosPts: cell(bos, "PTS"), bosTov: cell(bos, "TOV"), denTov: cell(den, "TOV"), gp: cell(bos, "GP"), avg: avg.textContent, avgz: cell(bos, "Avg z"), stored: localStorage.getItem("celticsHub.tsZ") }; });
  // pts 120..110 -> mean 115, sample sd 3.742; BOS z = +1.336 ; tov 12..17 mean 14.5 sd 1.871; BOS fewest -> +1.336
  check("Z15 PTS z for the top team is +1.3 (hand: (120-115)/3.742)", t.bosPts === "+1.3", t.bosPts);
  check("Z16 TOV is flipped: the team with most turnovers is -1.3, fewest +1.3", t.bosTov === "+1.3" && t.denTov === "\u22121.3", t.bosTov + " " + t.denTov);
  check("Z17 GP stays a plain number, there is an Avg z column and the league row shows 0.0", t.gp === "20" && t.head.includes("Avg z") && /0\.0/.test(t.avg) && /^\+1\./.test(t.avgz), JSON.stringify(t));
  check("Z18 the choice persists", t.stored === "1");
  await p.reload(); await p.waitForTimeout(1500);
  check("Z19 after a reload it is still in Z-scores mode", await p.evaluate(() => /Avg z/.test(document.querySelector("#tmStats .tstbl thead").textContent)));
  await p.click('#tmStats [data-tsz="0"]'); await p.waitForTimeout(300);
  check("Z20 back to Values shows real numbers", await p.evaluate(() => /120\.0/.test(document.querySelector("#tmStats .tstbl").textContent) && !/Avg z/.test(document.querySelector("#tmStats .tstbl thead").textContent)));
  await p.goto(BASE + "/?x=2#team-BOS-preview"); await p.waitForTimeout(2500);
  check("Z21 preview tiles show the SD gap next to the rank", await p.evaluate(() => /#1 of 6 \u00b7 \+1\.3 SD/.test(document.getElementById("tmPv").textContent)), await p.evaluate(() => document.getElementById("tmPv").textContent.slice(0, 200)));
  await p.setViewportSize({ width: 390, height: 800 }); await p.goto(BASE + "/?x=3#team-BOS-stats"); await p.waitForTimeout(1500); await p.click('#tmStats [data-tsz="1"]'); await p.waitForTimeout(300);
  check("Z22 no page overflow at phone width in Z mode", await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2));
  check("Z23 no page errors", errs.length === 0, errs.join("|"));
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASS"); process.exit(fails ? 1 : 0);
})();
