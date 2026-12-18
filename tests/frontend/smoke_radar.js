// node smoke_radar.js : player profile radar + percentile bars. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1100, height: 1000 } });
  const errs = []; p.on("pageerror", e => errs.push(e.message));
  const ev = (f, a) => p.evaluate(f, a), wait = ms => p.waitForTimeout(ms);
  await p.goto(BASE + "/#stats"); await wait(1800);
  const pid = await ev(() => PLAYERS.map(p => ({ id: p.id, g: aggAll(p.id) })).sort((a, b) => b.g.min - a.g.min)[0].id);
  await p.goto(`${BASE}/#player-${pid}`); await wait(1500);
  check("D1 the radar draws eight axes and a filled shape", await p.locator("#pRadar svg polygon").count() >= 5 && (await p.locator("#pRadar svg text").allTextContents()).filter(t => /Scoring|Efficiency|Playmaking|Ball security|Rebounding|Steals|Blocks|3-pt/.test(t)).length === 8);
  check("D2 eleven percentile bars with numbers 1 to 99", await ev(() => { const r = [...document.querySelectorAll("#pRadar .rdRow")]; return r.length === 11 && r.every(x => { const v = x.querySelector(".p").textContent; return v === "" || (+v >= 1 && +v <= 99) }) }));
  const want = await ev(pid => { const r = rdProfile(pid, RD.mode).out; return Math.min(99, Math.max(1, Math.round(r.pts.p * 100))) }, pid);
  const got = await ev(() => +[...document.querySelectorAll("#pRadar .rdRow")].find(r => r.querySelector(".k").textContent === "PTS").querySelector(".p").textContent);
  check("D3 the PTS percentile shown matches the league percentile code", want === got, got + " vs " + want);
  const pts1 = await ev(() => document.querySelector("#pRadar svg polygon[stroke-width='2.2']").getAttribute("points"));
  await p.click('#pRadar [data-rdm="Per game"]'); await wait(250);
  const pts2 = await ev(() => document.querySelector("#pRadar svg polygon[stroke-width='2.2']").getAttribute("points"));
  check("D4 switching to Per game changes the shape", pts1 !== pts2 && await ev(() => RD.mode === "Per game"));
  await p.click('#pRadar [data-rdm="Per 100"]'); await wait(250);
  check("D5 Per 100 works too", await p.locator("#pRadar .rdRow").count() === 11);
  // compare
  const other = await ev(pid => PLAYERS.find(p => String(p.id) !== String(pid) && aggAll(p.id).gp > 0).id, pid);
  await p.selectOption("#rdCmp", String(other)); await wait(250);
  check("D6 comparing with a teammate adds a second shape and numbers", await p.locator("#pRadar svg polygon[stroke-width='2']").count() === 1 && /Gold is/.test(await p.locator("#pRadar .note").textContent()));
  await p.selectOption("#rdCmp", ""); await wait(200);
  check("D7 clearing the comparison removes it", await p.locator("#pRadar svg polygon[stroke-width='2']").count() === 0);
  // turnovers are reversed
  const mono = await ev(() => { const L = PLAYERS.map(p => ({ a: aggAll(p.id), id: p.id })).filter(x => x.a.gp >= 3 && x.a.min / x.a.gp >= 10).map(x => rdProfile(x.id, "Per 36").out.tov).filter(o => o.p != null).sort((a, b) => a.v - b.v); let ok = L.length >= 4; for (let i = 1; i < L.length; i++) if (L[i].p > L[i - 1].p + 1e-9) ok = false; return { ok, n: L.length } });
  check("D8 turnovers are reversed: more turnovers never ranks higher", mono.ok, JSON.stringify(mono));
  // fallback to the Celtics rotation when the league feed is empty
  await ev(() => { window.__lg = LEAGUE.slice(); LEAGUE.length = 0; renderRadar(PL_ID) }); await wait(250);
  const t = await p.locator("#pRadar").textContent();
  check("D9 without league data it ranks within the Celtics rotation and says so", /the Celtics rotation/.test(t) && /Tracking more teams/.test(t) && await p.locator("#pRadar .rdRow").count() === 11);
  await ev(() => { LEAGUE.push(...window.__lg); renderRadar(PL_ID) });
  // phone
  await p.setViewportSize({ width: 360, height: 800 }); await p.goto(`${BASE}/#player-${pid}`); await wait(1500);
  const ov = await ev(() => ({ sw: document.documentElement.scrollWidth, iw: innerWidth }));
  check("D10 no sideways scroll on a phone", ov.sw <= ov.iw + 1, JSON.stringify(ov));
  await p.locator("#pRadar").screenshot({ path: "/tmp/claude-0/s/522987828929/scratchpad/radar_phone.png" });
  await p.setViewportSize({ width: 1000, height: 900 }); await wait(300);
  await p.locator("#pRadar").screenshot({ path: "/tmp/claude-0/s/522987828929/scratchpad/radar_desk.png" });
  check("D11 no script errors", errs.length === 0, errs.join(" | "));
  await b.close(); console.log(fails ? `\n${fails} FAILED` : "\nALL PASSED"); process.exit(fails ? 1 : 0);
})();
