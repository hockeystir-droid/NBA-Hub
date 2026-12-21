// node smoke_notes.js : player notes (card on the player page, Starred list, sync with the server). Server on :8765 with the real /notes endpoints.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [], ctx = await b.newContext({ viewport: { width: 1300, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  await p.request.post(BASE + "/notes/sync", { data: { changes: {} } });
  await p.goto(BASE + "/#home"); await p.waitForTimeout(1800);
  const pid = await p.evaluate(() => String(PLAYERS[0].id)), pid2 = await p.evaluate(() => String(PLAYERS[1].id));
  await p.goto(BASE + "/?x=1#player-" + pid); await p.waitForTimeout(2000);
  check("N1 the player page has a My notes card with an empty box", await p.evaluate(() => !!$("pNoteTa") && $("pNoteTa").value === "" && $("pNote").offsetParent !== null));
  await p.click("#pNoteTa"); await p.keyboard.type("Great <b>cutter</b> & shooter. Watch his corner 3s.\nSecond line.", { delay: 5 }); await p.waitForTimeout(300);
  check("N2 typing saves on this device straight away, with a character count", await p.evaluate(pid => JSON.parse(localStorage.getItem("celticsHub.notes"))[pid][0].startsWith("Great <b>cutter</b>") && /\/2000/.test($("pNoteN").textContent), pid));
  await p.waitForTimeout(2500);
  const srv = await (await p.request.get(BASE + "/notes")).json();
  check("N3 it syncs to the server after a short pause", srv[pid] && srv[pid][0].includes("Second line.") && srv[pid][0].includes("<b>cutter</b>"), JSON.stringify(srv).slice(0, 120));
  check("N4 the status line says it is synced and the page did not turn the HTML into markup", await p.evaluate(() => /synced to your server/.test($("pNoteSt").textContent) && !document.querySelector("#pNote b")));
  check("N5 typing was not interrupted: still focused, text intact after the sync", await p.evaluate(() => document.activeElement.id === "pNoteTa" && $("pNoteTa").value.endsWith("Second line.")));
  await p.goto(BASE + "/?x=2#player-" + pid); await p.waitForTimeout(1800);
  check("N6 after a reload the note is still there", await p.evaluate(() => $("pNoteTa").value.startsWith("Great <b>cutter</b>")));
  // second device: empty localStorage, same server
  const p2 = await (await b.newContext({ viewport: { width: 1300, height: 1000 } })).newPage();
  await p2.goto(BASE + "/?x=3#player-" + pid); await p2.waitForTimeout(2500);
  check("N7 a second device with nothing saved receives the note from the server", await p2.evaluate(() => $("pNoteTa").value.startsWith("Great <b>cutter</b>")));
  await p2.click("#pNoteTa"); await p2.keyboard.press("Control+End"); await p2.keyboard.type(" Edited on phone."); await p2.waitForTimeout(2800);
  await p.goto(BASE + "/?x=4#player-" + pid); await p.waitForTimeout(2500);
  check("N8 an edit from the other device arrives here", await p.evaluate(() => /Edited on phone\./.test($("pNoteTa").value)));
  await p.goto(BASE + "/?x=5#player-" + pid2); await p.waitForTimeout(1500); await p.click("#pNoteTa"); await p.keyboard.type("Second player note"); await p.waitForTimeout(2800);
  await p.goto(BASE + "/?x=6#starred"); await p.waitForTimeout(1800);
  const l = await p.evaluate(() => ({ shown: $("stNotes").style.display !== "none", rows: document.querySelectorAll("#stNotes .nrow").length, first: document.querySelector("#stNotes .nrow").textContent, href: document.querySelector("#stNotes .nrow").getAttribute("href") }));
  check("N9 the Starred page lists every player with a note, newest edit first, linking to the player", l.shown && l.rows === 2 && /Second player note/.test(l.first) && l.href === "#player-" + pid2, JSON.stringify(l));
  await p.goto(BASE + "/?x=7#player-" + pid); await p.waitForTimeout(1500); await p.click("#pNoteTa"); await p.keyboard.press("Control+A"); await p.keyboard.press("Delete"); await p.waitForTimeout(2800);
  const srv2 = await (await p.request.get(BASE + "/notes")).json();
  check("N10 clearing the box deletes the note on the server too (empty tombstone)", srv2[pid] && srv2[pid][0] === "");
  await p.goto(BASE + "/?x=8#starred"); await p.waitForTimeout(1500);
  check("N11 and it drops off the Starred list", await p.evaluate(() => document.querySelectorAll("#stNotes .nrow").length === 1));
  // offline: server unreachable -> still saves locally, says so
  await p.goto(BASE + "/?x=9#player-" + pid); await p.waitForTimeout(1500);
  await p.context().route("**/notes/sync", r => r.abort());
  await p.click("#pNoteTa"); await p.keyboard.type("offline note"); await p.waitForTimeout(2800);
  check("N12 with the server unreachable it still saves locally and says so", await p.evaluate(pid => JSON.parse(localStorage.getItem("celticsHub.notes"))[pid][0] === "offline note" && /this device/.test($("pNoteSt").textContent), pid), await p.evaluate(() => $("pNoteSt").textContent));
  await p.setViewportSize({ width: 390, height: 800 }); await p.waitForTimeout(300);
  check("N13 no page overflow on a phone", await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2));
  await p.request.post(BASE + "/notes/sync", { data: { changes: {} } });
  check("N14 no page errors", errs.length === 0, errs.join("|"));
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASS"); process.exit(fails ? 1 : 0);
})();
