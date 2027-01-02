// node smoke_tables.js : replay narrowing, best-fit line, row highlight / name links / header sorting on every table. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1300, height: 900 } });
  const errs = []; p.on("pageerror", e => errs.push(e.message));
  const go = async h => { await p.goto(BASE + "/" + h); await p.waitForTimeout(1800) };
  const ev = f => p.evaluate(f);
  const col = (tbl, label) => p.evaluate(([t, l]) => { const T = document.querySelector(t + " table"); const hs = [...T.tHead.rows[0].cells].map(h => h.textContent.replace(/[▾▴ ]/g, "").trim()); const i = hs.indexOf(l.replace(/ /g, "")); return [...T.tBodies[0].rows].filter(r => r.cells.length === hs.length).map(r => parseFloat(r.cells[i].textContent.replace(/[+%]/g, ""))) }, [tbl, label]);
  const names = tbl => p.evaluate(t => [...document.querySelectorAll(t + " table tbody tr")].map(r => { const c = r.cells[0].cloneNode(true); c.querySelectorAll(".rk,.thumb,small,.mvpb,svg").forEach(x => x.remove()); return c.textContent.trim() }), tbl);
  const sorted = (a, dir) => a.every((v, i) => i === 0 || isNaN(v) || isNaN(a[i - 1]) || (dir < 0 ? a[i - 1] >= v : a[i - 1] <= v));
  const clickTh = (tbl, label) => p.evaluate(([t, l]) => { const h = [...document.querySelectorAll(t + " table thead th")].find(x => x.textContent.replace(/[▾▴ ]/g, "").trim() === l.replace(/ /g, "")); h.click() }, [tbl, label]);

  // ================= REPLAY =================
  await go("#shots"); await ev(() => { S.view = "Heat map"; S.scope = "Team"; S.q = 0; ui() });
  const total = await ev(() => filtered().length);
  await ev(() => { S.view = "Replay"; ui() }); await p.waitForTimeout(300);
  check("R1 replay starts with every shot the chart filters allow", await ev(() => RP.length) === total && total > 100, `${total}`);
  check("R2 replay has game, quarter controls", await p.locator('#rpScope select[data-rpf="game"]').count() === 1 && await p.locator("#rpScope [data-rpq]").count() >= 5);
  const g1 = await ev(() => RP[0].game);
  await p.selectOption('#rpScope select[data-rpf="game"]', g1); await p.waitForTimeout(250);
  const r2 = await ev(() => ({ n: RP.length, games: [...new Set(RP.map(s => s.game))], exp: SHOTS.filter(s => gameOk(s) && s.game === RP[0].game).length }));
  check("R3 picking one game replays only that game", r2.games.length === 1 && r2.games[0] === g1 && r2.n === r2.exp && r2.n < total, JSON.stringify(r2));
  await p.click('#rpScope [data-rpq="1"]'); await p.click('#rpScope [data-rpq="2"]'); await p.waitForTimeout(250);
  const r3 = await ev(() => ({ qs: [...new Set(RP.map(s => s.period))].sort(), n: RP.length, exp: SHOTS.filter(s => gameOk(s) && s.game === RPF.game && (s.period === 1 || s.period === 2)).length }));
  check("R4 quarter chips combine (Q1+Q2 only)", JSON.stringify(r3.qs) === "[1,2]" && r3.n === r3.exp, JSON.stringify(r3));
  check("R5 the chart says what is being replayed", await ev(() => /Q1\+Q2/.test(RPSUM) && /vs|@/.test(RPSUM) && document.getElementById("court").textContent.includes("Q1+Q2")), await ev(() => RPSUM));
  await p.click('#rpScope [data-rpq="0"]'); await p.selectOption('#rpScope select[data-rpf="game"]', ""); await p.waitForTimeout(250);
  check("R6 All / All games brings everything back", await ev(() => RP.length) === total);
  // a clicked area carries into the replay
  await ev(() => { S.view = "Zones"; ui() }); await p.waitForTimeout(200);
  const zone = await ev(() => { const el = document.querySelector("#court path[data-z]"); return el && el.dataset.z });
  await p.evaluate(z => document.querySelector(`#court path[data-z="${CSS.escape(z)}"]`).dispatchEvent(new MouseEvent("click", { bubbles: true })), zone);
  await ev(() => { S.view = "Replay"; ui() }); await p.waitForTimeout(300);
  const ra = await ev(() => ({ n: RP.length, ok: RP.every(s => region(s) === zsel), exp: filtered().filter(s => region(s) === zsel).length, chip: !!document.querySelector("#rpScope [data-rparea]") }));
  check("R7 a clicked zone limits the replay to that zone", ra.ok && ra.n === ra.exp && ra.n > 0 && ra.n < total && ra.chip, JSON.stringify(ra));
  await p.click("#rpScope [data-rparea]"); await p.waitForTimeout(250);
  check("R8 the area chip turns the limit off", await ev(() => RP.length) === total);
  await p.click("#rpScope [data-rparea]");
  await ev(() => { S.scope = "Player"; S.pick = PLAYERS[0].id; ui() }); await p.waitForTimeout(250);
  check("R9 player scope still narrows the replay", await ev(() => RP.every(s => String(s.pid) === String(S.pick)) && RP.length > 0));
  await ev(() => { S.scope = "Team"; S.pick = null; zsel = null; ASEL = null; RPF.area = true; ui() });
  const gid = await ev(() => GAMES[0].id); await go("#game-" + gid); await ev(() => { S.view = "Replay"; ui() }); await p.waitForTimeout(300);
  const rg = await ev(() => ({ games: [...new Set(RP.map(s => s.game))], hasSel: !!document.querySelector('#rpScope select[data-rpf="game"]') }));
  check("R10 on a game page the replay is that game only", rg.games.length === 1 && rg.games[0] === gid && !rg.hasSel, JSON.stringify(rg));

  // ================= BEST FIT =================
  await go("#stats"); await p.selectOption('#stViewSel',"Scatter"); await p.waitForTimeout(500);
  const fitInfo = async () => p.evaluate(() => {
    const L = document.querySelector("svg line[data-fit]"), C = [...document.querySelectorAll("#stScatter circle[data-pid]")].map(c => [+c.getAttribute("cx"), +c.getAttribute("cy")]);
    if (!L) return null; const n = C.length, mx = C.reduce((a, c) => a + c[0], 0) / n, my = C.reduce((a, c) => a + c[1], 0) / n; let sxx = 0, syy = 0, sxy = 0; C.forEach(c => { sxx += (c[0] - mx) ** 2; syy += (c[1] - my) ** 2; sxy += (c[0] - mx) * (c[1] - my) });
    const x1 = +L.getAttribute("x1"), y1 = +L.getAttribute("y1"), x2 = +L.getAttribute("x2"), y2 = +L.getAttribute("y2"), yAtMx = y1 + (y2 - y1) * (mx - x1) / (x2 - x1);
    const note = document.getElementById("fitNote").textContent, rn = parseFloat(/r = (-?[\d.]+)/.exec(note)[1]);
    return { rDom: -sxy / Math.sqrt(sxx * syy), rNote: rn, centroidGap: Math.abs(yAtMx - my), slopeScreen: (y2 - y1) / (x2 - x1), x: ST2.x, y: ST2.y, note, n }
  });
  const f1 = await fitInfo();
  check("B1 a best-fit line is drawn", !!f1, f1 && f1.note.slice(0, 90));
  check("B2 the line goes through the middle of the dots (least squares)", f1 && f1.centroidGap < 1.2, f1 && f1.centroidGap.toFixed(2));
  check("B3 the r on the page matches r worked out from the dots", f1 && Math.abs(f1.rDom - f1.rNote) < .02, f1 && `${f1.rDom.toFixed(3)} vs ${f1.rNote}`);
  check("B4 slope direction matches the sign of r", f1 && (f1.slopeScreen < 0) === (f1.rNote > 0));
  await p.selectOption('select[data-sc="y"]', "tov"); await p.waitForTimeout(300);
  const f2 = await fitInfo();
  check("B5 changing the Y stat changes the line", f2 && f2.y === "tov" && f2.note !== f1.note && Math.abs(f2.slopeScreen - f1.slopeScreen) > 1e-3 && Math.abs(f2.rDom - f2.rNote) < .02, f2 && f2.note.slice(0, 80));
  await p.selectOption('select[data-sc="x"]', "min"); await p.waitForTimeout(300);
  const f3 = await fitInfo(); check("B6 changing the X stat changes it again", f3 && f3.x === "min" && f3.note !== f2.note && Math.abs(f3.rDom - f3.rNote) < .02);
  const nLg = await ev(() => document.querySelectorAll("#stScatter circle[data-pid]").length);
  await p.click('#stScatter button[data-s="lg"]'); await p.waitForTimeout(300);
  const f4 = await fitInfo(); check("B7 NBA dots off refits on Celtics only", f4 && f4.n < nLg && /Celtics/.test(f4.note) && Math.abs(f4.rDom - f4.rNote) < .02, f4 && `${f4.n} of ${nLg}`);
  await p.click('#stScatter button[data-s="fit"]'); await p.waitForTimeout(250);
  check("B8 Best fit off removes the line", await fitInfo() === null);
  await p.click('#stScatter button[data-s="fit"]'); await p.click('#stScatter button[data-s="lg"]');

  // ================= TABLES =================
  await p.selectOption('#stViewSel',"Table"); await p.waitForTimeout(300);
  const hash = () => ev(() => location.hash.split("?")[0]);
  await p.locator("#stTbl tbody tr:nth-child(2) td:nth-child(4)").click(); await p.waitForTimeout(250);
  check("T1 stats: clicking a cell highlights the row (and does not leave)", await ev(() => document.querySelectorAll("#stTbl tr.rsel").length === 1 && document.querySelectorAll("#stTbl tr.rsel")[0].rowIndex === 2) && await hash() === "#stats");
  await p.locator("#stTbl tbody tr:nth-child(4) td:nth-child(5)").click();
  check("T2 only one row stays highlighted", await ev(() => document.querySelectorAll("#stTbl tr.rsel").length === 1 && document.querySelector("#stTbl tr.rsel").rowIndex === 4));
  await p.locator("#stTbl tbody tr:nth-child(4) td:nth-child(5)").click();
  check("T3 clicking the highlighted row again clears it", await ev(() => document.querySelectorAll("#stTbl tr.rsel").length === 0));
  await clickTh("#stTbl", "REB"); await p.waitForTimeout(200); let a = await col("#stTbl", "REB");
  check("T4 stats: first header click sorts biggest first", sorted(a, -1), a.join(","));
  await clickTh("#stTbl", "REB"); await p.waitForTimeout(200); a = await col("#stTbl", "REB");
  check("T5 stats: second click flips to smallest first", sorted(a, 1), a.join(","));
  await clickTh("#stTbl", "Player"); await p.waitForTimeout(200); let nm = await names("#stTbl");
  check("T6 stats: Player header sorts A to Z, then Z to A", JSON.stringify(nm) === JSON.stringify([...nm].sort((x, y) => x.localeCompare(y))) && (await clickTh("#stTbl", "Player"), await p.waitForTimeout(200), JSON.stringify(await names("#stTbl")) === JSON.stringify([...nm].reverse())), nm.slice(0, 3).join(","));
  const pid = await ev(() => document.querySelector("#stTbl tbody tr").dataset.pid);
  await p.locator("#stTbl tbody tr:first-child td.pl").click(); await p.waitForTimeout(300);
  check("T7 stats: clicking the player name opens their page", await hash() === "#player-" + pid, await hash());

  // player page: game log + splits
  await p.waitForTimeout(500);
  check("T8 player page has the game log table", await p.locator("#pLog table").count() === 1);
  await clickTh("#pLog", "PTS"); a = await col("#pLog", "PTS"); const okLog1 = sorted(a, -1);
  await clickTh("#pLog", "PTS"); a = await col("#pLog", "PTS");
  check("T9 game log sorts on a header, both directions", okLog1 && sorted(a, 1), a.join(","));
  await p.locator("#pLog tbody tr:nth-child(2) td:nth-child(3)").click();
  check("T10 game log: clicking a stat cell highlights, stays on the page", await ev(() => document.querySelectorAll("#pLog tr.rsel").length === 1) && (await hash()) === "#player-" + pid);
  const gidLog = await ev(() => document.querySelector("#pLog tr.rsel").dataset.gid);
  await p.locator("#pLog tr.rsel td.pl").click(); await p.waitForTimeout(400);
  check("T11 game log: clicking the game opens that game", await hash() === "#game-" + gidLog, await hash());
  const hasSplits = await p.evaluate(() => { location.hash = "player-" + PLAYERS[0].id; return true }); await p.waitForTimeout(500);
  if (await p.locator("#pSplits table").count()) { await clickTh("#pSplits", "PTS"); a = await col("#pSplits", "PTS"); check("T12 splits table sorts", sorted(a, -1), a.join(",")) } else check("T12 splits table sorts", false, "no splits table");

  // box score
  await go("#game-" + gid); await p.waitForTimeout(500);
  const boxSel = "#gBox"; const nBoxTables = await p.locator(boxSel + " table").count();
  check("T13 game page has tables", nBoxTables >= 1, String(nBoxTables));
  const hasBox = await p.evaluate(() => [...document.querySelectorAll("#gBox table")].some(t => [...t.tHead.rows[0].cells].some(h => h.textContent === "PTS")));
  if (hasBox) {
    await p.evaluate(() => { const t = [...document.querySelectorAll("#gBox table")].find(t => [...t.tHead.rows[0].cells].some(h => h.textContent === "PTS")); t.id = "boxT"; t.parentElement.id = t.parentElement.id || "boxW" });
    const sel = await p.evaluate(() => "#" + document.getElementById("boxT").parentElement.id);
    await clickTh(sel, "PTS"); a = await col(sel, "PTS"); const d1 = sorted(a, -1);
    await clickTh(sel, "PTS"); a = await col(sel, "PTS");
    check("T14 box score sorts on PTS both ways", d1 && sorted(a, 1), a.join(","));
    await p.locator(sel + " tbody tr:nth-child(2) td:nth-child(3)").click();
    check("T15 box score: clicking a stat cell highlights the row", await p.locator(sel + " tr.rsel").count() === 1);
    const bp = await ev(() => document.querySelector("#gBox tr.rsel").dataset.pid);
    await p.locator("#gBox tr.rsel td.pl").click(); await p.waitForTimeout(400);
    check("T16 box score: clicking the player opens their page", await hash() === "#player-" + bp, await hash());
  } else { check("T14 box score sorts", false, "no box score table in seed"); }

  // lineups + with/without: the seed has one lineup and no pairs, so inject rows with the same markup the app renders
  await go("#lineups");
  const inject = () => p.evaluate(() => {
    const head = ["Lineup", "MIN", "NET", "ORtg"], mk = (k, n, m, net, o) => `<tr data-k="${k}"><td class="pl">${n}</td><td>${m}</td><td>${net}</td><td>${o}</td></tr>`;
    document.getElementById("lnTbl").innerHTML = `<table class="st"><thead><tr>${head.map((h, i) => `<th${i ? "" : ' class="pl"'}>${h}</th>`).join("")}</tr></thead><tbody>` + mk("1-2-3-4-5", "Starters", "120.5", "+4.2", "118") + mk("2-3-4-5-6", "Bench", "35.2", "-6.1", "101") + mk("1-3-4-5-6", "Small ball", "–", "+10.0", "125") + mk("1-2-4-5-6", "Closers", "80.0", "+1.1", "110") + `</tbody></table>`;
    document.getElementById("wowyTbl").innerHTML = `<table class="st"><thead><tr><th class="pl">Teammate</th><th>Together MIN</th><th>NET</th></tr></thead><tbody><tr><td class="pl">Alvarez</td><td>300:10</td><td>+2.0</td></tr><tr><td class="pl">Brooks</td><td>45:30</td><td>-3.5</td></tr><tr><td class="pl">Chen</td><td>120:00</td><td>+8.0</td></tr></tbody></table>`;
  });
  await inject(); await p.waitForTimeout(200);
  await clickTh("#lnTbl", "MIN"); a = await col("#lnTbl", "MIN");
  check("T17 lineups sort on MIN biggest first, dashes last", JSON.stringify(a.map(x => isNaN(x) ? null : x)) === "[120.5,80,35.2,null]", a.join(","));
  await clickTh("#lnTbl", "MIN"); a = await col("#lnTbl", "MIN");
  check("T17b second click flips it, dashes still last", JSON.stringify(a.map(x => isNaN(x) ? null : x)) === "[35.2,80,120.5,null]", a.join(","));
  await clickTh("#lnTbl", "NET"); await inject(); await p.waitForTimeout(300); a = await col("#lnTbl", "NET");
  check("T18 the sort survives the table being redrawn", JSON.stringify(a) === "[10,4.2,-6.1,1.1]".replace("-6.1,1.1", "1.1,-6.1"), a.join(","));
  await clickTh("#lnTbl", "Lineup"); nm = await names("#lnTbl");
  check("T18b the name column sorts A to Z", JSON.stringify(nm) === JSON.stringify(["Bench", "Closers", "Small ball", "Starters"]), nm.join(","));
  await p.locator("#lnTbl tbody tr:nth-child(2) td:nth-child(3)").click();
  check("T19 lineups: clicking a cell highlights, does not navigate", await p.locator("#lnTbl tr.rsel").count() === 1 && await hash() === "#lineups");
  await clickTh("#lnTbl", "MIN"); await inject(); await p.waitForTimeout(300);
  check("T20 the highlight survives re-sorting and redrawing", await p.locator("#lnTbl tr.rsel").count() === 1);
  const lk = await ev(() => document.querySelector("#lnTbl tr.rsel").dataset.k);
  await p.locator("#lnTbl tr.rsel td.pl").click(); await p.waitForTimeout(400);
  check("T21 lineups: clicking the lineup opens its shot chart in Lineup scope", await hash() === "#shots" && await ev(() => S.scope === "Lineup"), await ev(() => location.hash));
  await go("#lineups"); await p.waitForTimeout(1200); await inject(); await p.waitForTimeout(300);
  await clickTh("#wowyTbl", "Together MIN"); a = await col("#wowyTbl", "Together MIN");
  check("T22 with/without sorts mm:ss minutes as time (300:10 > 120:00 > 45:30)", a.length === 3 && (await names("#wowyTbl")).join() === "Alvarez,Chen,Brooks", (await names("#wowyTbl")).join());
  await p.locator("#wowyTbl tbody tr:nth-child(1) td.pl").click();
  check("T22b rows with no page just highlight when the name is clicked", await p.locator("#wowyTbl tr.rsel").count() === 1 && await hash() === "#lineups");
  check("T23 no script errors", errs.length === 0, errs.join("; "));
  await b.close(); console.log(fails ? `\n${fails} FAILED` : "\nALL PASSED"); process.exit(fails ? 1 : 0);
})();
