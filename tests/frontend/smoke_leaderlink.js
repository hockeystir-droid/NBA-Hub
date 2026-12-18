// node smoke_leaderlink.js : team-page stat leaders and roster open the player page, also for players outside your tracked team. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [], p = await (await b.newContext({ viewport: { width: 1200, height: 900 } })).newPage();
  p.on("pageerror", e => errs.push(e.message));
  await p.route("**/stars/sync", r => r.abort());
  await p.goto(BASE + "/#team-MIA"); await p.waitForTimeout(2200);
  const n = await p.evaluate(() => document.querySelectorAll("#tmLead .lgl[data-pid]").length);
  check("V1 MIA page shows stat leaders", n >= 1, String(n));
  const pid = await p.evaluate(() => document.querySelector("#tmLead .lgl[data-pid]").dataset.pid);
  await p.click("#tmLead .lgl[data-pid]"); await p.waitForTimeout(800);
  check("V2 clicking a leader opens the player page, not Compare", await p.evaluate(x => location.hash === "#player-" + x, pid), await p.evaluate(() => location.hash));
  check("V3 non-tracked player page shows name and star (bio) and the season line", await p.evaluate(() => { const h = document.getElementById("pHead"), b = document.getElementById("pBio"); return getComputedStyle(document.getElementById("playerView")).display !== "none" && /all NBA games/.test(h.textContent) && /PTS/.test(h.textContent) && b.querySelector("button.star") && !/^#\d+/.test(b.querySelector("h2").textContent.trim()); }));
  check("V4 game log and splits cards are hidden for them", await p.evaluate(() => getComputedStyle(document.getElementById("pLog").parentNode).display === "none"));
  await p.goBack(); await p.waitForTimeout(600);
  await p.click("#tmPlayers tbody a"); await p.waitForTimeout(600);
  check("V5 roster names also open the player page", await p.evaluate(() => /^#player-\d+$/.test(location.hash)));
  const cel = await p.evaluate(() => String(PLAYERS[0].id));
  await p.evaluate(x => { location.hash = "player-" + x }, cel); await p.waitForTimeout(900);
  check("V6 a Celtic still gets the full page back", await p.evaluate(() => getComputedStyle(document.getElementById("pLog").parentNode).display !== "none" && getComputedStyle(document.getElementById("pRadar")).display !== "none"));
  check("V7 no page errors", errs.length === 0, errs.join("|").slice(0, 200));
  await b.close(); process.exit(fails ? 1 : 0);
})();
