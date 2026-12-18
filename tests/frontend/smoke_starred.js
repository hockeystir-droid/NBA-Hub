// node smoke_starred.js : the Starred tab and cross-device sync (server calls mocked). Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [];
  const mk = async (server) => {
    const ctx = await b.newContext({ viewport: { width: 1200, height: 900 } }), p = await ctx.newPage();
    p.on("pageerror", e => errs.push(e.message));
    server.posts = [];
    await ctx.route("**/stars/sync", async r => {
      if (server.down) return r.abort();
      const body = JSON.parse(r.request().postData()); server.posts.push(body);
      Object.entries(body.changes).forEach(([k, v]) => { if (!server.m[k] || v[1] > server.m[k][1]) server.m[k] = v; });
      r.fulfill({ contentType: "application/json", body: JSON.stringify(server.m) });
    });
    return [ctx, p];
  };
  const srv = { m: {} }, [ctx, p] = await mk(srv);
  await p.goto(BASE + "/#starred"); await p.waitForTimeout(1800);
  check("T1 nav has a Starred button and it is lit on the page", await p.evaluate(() => { const b = document.querySelector('#nav button[data-r="starred"]'); return !!b && b.classList.contains("on") && getComputedStyle(document.getElementById("starredView")).display !== "none"; }));
  check("T2 empty state explains how to star", await p.evaluate(() => /No starred players yet/.test(document.getElementById("stCards").textContent)) && await p.evaluate(() => document.getElementById("stTblWrap").style.display === "none"));
  check("T2b the star glyph renders (not escaped text)", await p.evaluate(() => !/\\u2605/.test(document.getElementById("nav").textContent + document.getElementById("starredView").textContent) && /\u2605 Starred/.test(document.getElementById("navStar").textContent)));
  check("T3 badge is empty with no stars", await p.evaluate(() => document.getElementById("starCount").textContent === ""));
  await p.goto(BASE + "/?a=1#stats"); await p.waitForTimeout(1800);
  const rows = await p.evaluate(() => [...document.querySelectorAll("#stTbl tbody tr")].slice(0, 3).map(r => r.dataset.pid));
  for (const id of rows) { await p.click(`#stTbl tr[data-pid="${id}"] button.star`); await p.waitForTimeout(150); }
  check("T4 badge counts stars", await p.evaluate(() => document.getElementById("starCount").textContent === "3"));
  await p.waitForTimeout(1000);
  check("T5 changes were POSTed to the server with timestamps", srv.posts.length >= 1 && rows.every(id => srv.m[id] && srv.m[id][0] === 1 && srv.m[id][1] > 1e12), JSON.stringify(srv.m).slice(0, 100));
  await p.click('#nav button[data-r="starred"]'); await p.waitForTimeout(500);
  check("T6 starred page lists a card and a table row for each", await p.evaluate(() => document.querySelectorAll("#stCards .stcard").length === 3 && document.querySelectorAll("#stFavT tbody tr").length === 3));
  check("T7 shows synced note", await p.evaluate(() => /Synced to your server/.test(document.getElementById("stSyncNote").textContent) && /3 players/.test(document.getElementById("stSyncNote").textContent)));
  await p.click('button[data-stsort="name"]'); await p.waitForTimeout(200);
  const names = await p.evaluate(() => [...document.querySelectorAll("#stCards .nm")].map(x => x.textContent.split(" ").slice(-1)[0]));
  check("T8 sort by name works", names.join() === [...names].sort((a, c) => a.localeCompare(c)).join(), names.join());
  await p.click('button[data-stsort="pts"]'); await p.waitForTimeout(200);
  const pts = await p.evaluate(() => [...document.querySelectorAll("#stFavT tbody tr")].map(r => parseFloat(r.children[4].textContent)));
  check("T9 sort by points is high to low", pts.every((v, i) => !i || pts[i - 1] >= v), pts.join());
  await p.click("#stCards .stcard"); await p.waitForTimeout(500);
  check("T10 clicking a card opens that player", await p.evaluate(() => /^#(player|compare)-/.test(location.hash)), await p.evaluate(() => location.hash));
  await p.goBack(); await p.waitForTimeout(500);
  await p.click("#stCards .stcard button.star"); await p.waitForTimeout(900);
  check("T11 unstar from the page removes the card, updates badge and server", await p.evaluate(() => document.querySelectorAll("#stCards .stcard").length === 2 && document.getElementById("starCount").textContent === "2") && Object.values(srv.m).filter(v => v[0] === 1).length === 2);
  // second device
  const [ctx2, p2] = await mk(srv);
  await p2.goto(BASE + "/#starred"); await p2.waitForTimeout(2200);
  check("T12 a second device sees the same stars after sync", await p2.evaluate(() => document.querySelectorAll("#stCards .stcard").length === 2 && document.getElementById("starCount").textContent === "2"));
  await p2.click("#stCards .stcard button.star"); await p2.waitForTimeout(1000);
  await p.evaluate(() => starSync()); await p.waitForTimeout(800);
  check("T13 unstar on device 2 reaches device 1 (tombstone beats the older star)", await p.evaluate(() => STAR.size === 1));
  // offline
  const off = { m: {}, down: true }, [c3, p3] = await mk(off);
  await p3.goto(BASE + "/?o=1#stats"); await p3.waitForTimeout(1500);
  const r3 = await p3.evaluate(() => document.querySelector("#stTbl tbody tr").dataset.pid);
  await p3.click(`#stTbl tr[data-pid="${r3}"] button.star`); await p3.waitForTimeout(1300);
  await p3.click('#nav button[data-r="starred"]'); await p3.waitForTimeout(400);
  check("T14 server down: star kept locally, page says this device only", await p3.evaluate(() => STAR.size === 1 && /this device only/.test(document.getElementById("stSyncNote").textContent)));
  off.down = false; await p3.evaluate(() => starSync()); await p3.waitForTimeout(800);
  check("T15 when the server comes back the local star is uploaded", off.m[r3] && off.m[r3][0] === 1);
  // junk from server ignored
  const junk = { m: { "abc": [1, 5], "12": [3, 5], "13": "x", "14": [1, 1700000000000] } }, [c4, p4] = await mk(junk);
  await p4.goto(BASE + "/#starred"); await p4.waitForTimeout(1800);
  check("T16 malformed server entries are ignored", await p4.evaluate(() => JSON.stringify([...STAR]) === '["14"]'), await p4.evaluate(() => JSON.stringify([...STAR])));
  // phone
  const ph = await (await b.newContext({ viewport: { width: 390, height: 800 }, hasTouch: true })).newPage();
  ph.on("pageerror", e => errs.push(e.message));
  await ph.route("**/stars/sync", r => r.abort());
  await ph.addInitScript(() => localStorage.setItem("celticsHub.stars2", JSON.stringify({ [window.__x || "1"]: [1, 1] })));
  await ph.goto(BASE + "/#starred"); await ph.waitForTimeout(1500);
  check("T17 no sideways scroll on a phone", await ph.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  check("T18 no page errors", errs.length === 0, errs.join("|").slice(0, 200));
  await b.close(); process.exit(fails ? 1 : 0);
})();
