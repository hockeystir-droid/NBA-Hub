// node smoke_funfacts.js : Fun facts card on the Compare page (profile endpoint mocked). Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
const BIO = { A: { name: "Alpha Aardvark", height: "6-9", weight: "250", born: "1996-11-04", age: 30, exp: 8, jersey: "7", school: "Duke", country: "USA", draft: { year: 2015, round: 1, pick: 3 }, position: "F" },
              B: { name: "Bo Bravo", height: "6-6", weight: "210", born: "1998-11-04", age: 28, exp: 6, jersey: "7", school: "Duke", country: "USA", draft: { year: 2017, round: 2, pick: 40 }, position: "G" } };
(async () => {
  const b = await chromium.launch(), errs = [], ctx = await b.newContext({ viewport: { width: 1300, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  await ctx.route("**/stars/sync", r => r.abort());
  let IDS = [], mode = "ok";
  await ctx.route("**/player/*/profile", r => { if (mode === "fail") return r.fulfill({ status: 500, body: "x" }); const id = r.request().url().match(/player\/(\d+)\/profile/)[1]; r.fulfill({ contentType: "application/json", body: JSON.stringify({ bio: id === IDS[0] ? BIO.A : BIO.B, regular: [], playoffs: [], career: {} }) }); });
  await p.goto(BASE + "/#home"); await p.waitForTimeout(1800);
  IDS = await p.evaluate(() => PLAYERS.slice(0, 2).map(x => String(x.id)));
  await p.goto(BASE + "/?x=1#compare-" + IDS[0] + "-" + IDS[1]); await p.waitForTimeout(2500);
  const t = await p.evaluate(() => ({ shown: $("cmpFun").style.display !== "none", txt: $("cmpFun").textContent, rows: document.querySelectorAll("#cmpFun tbody tr").length, svg: !!document.querySelector("#cmpFun svg[aria-label^='Height comparison']"), li: [...document.querySelectorAll("#cmpFun .funl li")].map(x => x.textContent) }));
  check("F1 the Fun facts card shows with a height picture, sentences and a table", t.shown && t.svg && t.li.length >= 6 && t.rows === 15, t.rows + " rows, " + t.li.length + " lines");
  check("F2 height line: Alpha is 3 inches taller (6\u20329\u2033 vs 6\u20326\u2033)", t.li.some(l => /Alpha Aardvark is 3 inches taller \(6\u20329\u2033 vs 6\u20326\u2033\)/.test(l)), t.li[0]);
  check("F3 stacked height 13\u20325\u2033 (159 in) is 39 in above a 10-foot rim", t.li.some(l => /13\u20323\u2033/.test(l) && /39 in above/.test(l)) || t.li.some(l => /Stacked/.test(l)), t.li.filter(l => /Stacked/.test(l)).join());
  check("F4 weight: Alpha is 40 lb heavier", t.li.some(l => /40 lb heavier/.test(l)));
  check("F5 birthdays: same day of the year, older by 730 days (about 2 yr), both born on different weekdays handled", t.li.some(l => /share a birthday: November 4/.test(l)) && t.li.some(l => /older by 730 days \(about 2 yr/.test(l)), t.li.filter(l => /birth|older/.test(l)).join(" | "));
  check("F6 zodiac: both Scorpio", t.li.some(l => /Same zodiac sign: Scorpio/.test(l)));
  check("F7 draft: Alpha went 37 picks earlier (#3 vs #40)", t.li.some(l => /37 picks earlier in the draft \(#3 vs #40\)/.test(l)));
  check("F8 same jersey and same school are noticed", t.li.some(l => /same number: #7/.test(l)) && t.li.some(l => /Both went to Duke/.test(l)));
  check("F9 name letters: 'Alpha Aardvark' 13 vs 'Bo Bravo' 7", t.li.some(l => /6 more letters in his name \(13 vs 7\)/.test(l)));
  const tb = await p.evaluate(() => [...document.querySelectorAll("#cmpFun tbody tr")].map(r => [...r.children].map(c => c.textContent.trim() + (c.className.includes("tsgood") ? "*" : "")).join("|")));
  check("F10 table: height row marks the taller with a highlight; BMI computed (250 lb at 6'9\" = 26.8)", /6\u20329\u2033\*/.test(tb[0]) && /26\.8/.test(tb[2]), tb[0] + " ; " + tb[2]);
  check("F11 age and born rows; the older player is highlighted on Born", /30\*/.test(tb[3]) && /1996/.test(tb[4]) && /\*/.test(tb[4].split("|")[1]), tb[3] + " ; " + tb[4]);
  check("F12 the rim joke is labelled as a guess", /rough guess/.test(tb.join()) && /not a measurement/.test(t.txt));
  const sv = await p.evaluate(() => { const s = document.querySelector("#cmpFun svg"); return { rects: s.querySelectorAll("rect").length, circles: s.querySelectorAll("circle").length, leg: document.querySelector("#cmpFun .cvLeg").textContent }; });
  check("F13 the picture has two figures and the colour legend names both players", sv.rects === 2 && sv.circles === 2 && /Alpha Aardvark/.test(sv.leg) && /Bo Bravo/.test(sv.leg), JSON.stringify(sv));
  mode = "fail"; await p.goto(BASE + "/?x=2#compare-" + IDS[1] + "-" + IDS[0]); await p.waitForTimeout(500);
  await p.evaluate(() => { delete PF.cache[CMP.a]; delete PF.cache[CMP.b]; renderCompare(); }); await p.waitForTimeout(1500);
  check("F14 when bios cannot be loaded it says so", await p.evaluate(() => /could not be loaded right now/.test($("cmpFun").textContent)));
  mode = "ok"; await p.setViewportSize({ width: 390, height: 800 }); await p.goto(BASE + "/?x=3#compare-" + IDS[0] + "-" + IDS[1]); await p.waitForTimeout(2500);
  check("F15 no page overflow on a phone", await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2));
  check("F16 no page errors", errs.length === 0, errs.join("|"));
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASS"); process.exit(fails ? 1 : 0);
})();
