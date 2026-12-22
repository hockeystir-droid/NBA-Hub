// node smoke_admin.js : the Server admin page (admin calls mocked). Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
const status = { uptime_s: 93784, season: "2026-27", team: "BOS", tracked_teams: ["BOS", "MIA"],
  db: { path: "celtics.db", mb: 120.5, wal_mb: 4.1, tables: { games: 1200, plays: 50000, shots: 9000, player_games: 400, players: 30, stints: 5, stars: 3, notes: 1, gamesync: 4, grid_scores: null }, games_by_status: { "3": 1100, "2": 1, "1": 99 }, newest_final: { game_id: "1", start_utc: "2026-12-20T00:00:00Z", home: "BOS", away: "MIA" }, oldest_game: "2024-10-22T23:00:00Z" },
  caches: { files: 12, mb: 3.4 }, backup: { repo: true, count: 8, latest: "celtics-2026-12-20.db.gz", age_hours: 40, size_mb: 22.5 },
  security: { passcode_set: false, reddit_oauth: false, allowed_origins: ["*"] }, feeds: { reddit: { BOS: "ok (15 posts)" }, news: {} }, almanac_pdf: true };
(async () => {
  const b = await chromium.launch(), errs = [];
  const mk = async (mode) => { const ctx = await b.newContext({ viewport: { width: 1100, height: 900 } }), p = await ctx.newPage(); p.on("pageerror", e => errs.push(e.message)); const calls = [];
    await ctx.route("**/admin/**", r => { const u = new URL(r.request().url()).pathname; calls.push(r.request().method() + " " + u);
      if (mode === "locked") return r.fulfill({ status: 401, contentType: "application/json", body: '{"detail":"Passcode needed"}' });
      if (mode === "closed") return r.fulfill({ status: 403, contentType: "application/json", body: '{"detail":"Admin is only open from the server itself until SYNC_PASSCODE is set in .env"}' });
      if (u.endsWith("/admin/reddit")) { calls.push("BODY " + r.request().postData()); return r.fulfill({ contentType: "application/json", body: JSON.stringify({ ok: true, message: "Saved. Reddit accepted the sign-in." }) }); }
      const body = u.endsWith("/status") ? status : u.endsWith("/integrity") ? { result: "ok", pages: 1000 } : u.endsWith("/clear-caches") ? { memory_entries: 5, files_removed: 12 } : { ok: true, output: "snapshot saved: x" };
      r.fulfill({ contentType: "application/json", body: JSON.stringify(body) }); });
    return [ctx, p, calls]; };
  let [ctx, p, calls] = await mk("ok");
  await p.goto(BASE + "/#games"); await p.waitForTimeout(1200);
  check("A1 Games hub links to Server admin", await p.evaluate(() => !!document.querySelector('#gmBody a[href="#admin"]')));
  await p.goto(BASE + "/?a=1#admin"); await p.waitForTimeout(1500);
  const t = await p.evaluate(() => ({ vis: document.getElementById("adminView").style.display !== "none", txt: document.getElementById("adBody").textContent }));
  check("A2 admin page shows", t.vis && /Server admin/.test(t.txt));
  check("A3 uptime, season, db size", /1d 2h/.test(t.txt) && /2026-27/.test(t.txt) && /120.5 MB/.test(t.txt));
  check("A4 warns when no passcode", /No SYNC_PASSCODE/.test(t.txt));
  check("A5 warns when backup is old", /40 hours old/.test(t.txt));
  check("A6 row counts listed", /50,000/.test(t.txt));
  check("A7 other pages hidden", await p.evaluate(() => document.getElementById("homeView").style.display === "none"));
  await p.click('button[data-adact="clear-caches"]'); await p.waitForTimeout(200);
  check("A8 first tap only asks to confirm", /Tap again to confirm/.test(await p.evaluate(() => document.getElementById("adBody").textContent)) && !calls.some(c => /clear-caches/.test(c)));
  await p.click('button[data-adact="clear-caches"]'); await p.waitForTimeout(600);
  check("A9 second tap POSTs and shows the result", calls.includes("POST /admin/clear-caches") && /Cleared 5 saved responses and 12 cache files/.test(await p.evaluate(() => document.getElementById("adBody").textContent)));
  await p.click('button[data-adact="integrity"]'); await p.click('button[data-adact="integrity"]'); await p.waitForTimeout(500);
  check("A10 integrity result", /Integrity check: ok/.test(await p.evaluate(() => document.getElementById("adBody").textContent)));
  await p.click('button[data-adact="backup"]'); await p.waitForTimeout(100); await p.click('button[data-adact="backup"]'); await p.waitForTimeout(500);
  check("A11 backup output shown", /snapshot saved/.test(await p.evaluate(() => document.getElementById("adBody").textContent)));
  check("A16 reddit block present, secret field masked, no secret shown", await p.evaluate(() => document.getElementById("adRsec").type === "password" && /Reddit sign-in/.test(document.getElementById("adBody").textContent)));
  await p.click('button[data-adred="save"]'); await p.waitForTimeout(200);
  check("A17 empty save asks for both", /Enter both/.test(await p.evaluate(() => document.getElementById("adBody").textContent)));
  await p.fill("#adRid", "abcdefgh12"); await p.fill("#adRsec", "sssss-1234"); await p.click('button[data-adred="save"]'); await p.waitForTimeout(600);
  check("A18 save POSTs both values and shows the result", calls.some(c => /BODY .*abcdefgh12.*sssss-1234/.test(c)) && /Reddit accepted/.test(await p.evaluate(() => document.getElementById("adBody").textContent)));
  check("A19 the secret is not left on the page", await p.evaluate(() => !document.getElementById("adBody").innerHTML.includes("sssss-1234") || document.getElementById("adRsec").value === ""));
  await p.setViewportSize({ width: 390, height: 800 }); await p.waitForTimeout(300);
  check("A12 no sideways scroll on a phone", await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  await ctx.close();
  [ctx, p] = await mk("closed"); await p.goto(BASE + "/?b=1#admin"); await p.waitForTimeout(1200);
  check("A13 refused from outside explains why", /only open from the server itself/.test(await p.evaluate(() => document.getElementById("adBody").textContent)));
  await ctx.close();
  [ctx, p] = await mk("locked"); await p.goto(BASE + "/?c=1#admin"); await p.waitForTimeout(1500);
  check("A14 locked asks for the passcode", /passcode/i.test(await p.evaluate(() => document.getElementById("adBody").textContent)) && await p.evaluate(() => !!document.getElementById("passBar")));
  check("A15 no page errors", errs.length === 0, errs.join("|"));
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
})();
