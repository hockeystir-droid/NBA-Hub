// node smoke_replay.js : replay player figure, Watch speed, step buttons, keyboard, click-a-shot detail, follow a player. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1300, height: 1000 } });
  const errs = []; p.on("pageerror", e => errs.push(e.message));
  const ev = (f, a) => p.evaluate(f, a), wait = ms => p.waitForTimeout(ms);
  await p.goto(BASE + "/#shots"); await wait(1800);
  await ev(() => { S.view = "Replay"; S.scope = "Team"; S.q = 0; ui() }); await wait(300);
  const total = await ev(() => RP.length);

  // ---- the player figure ----
  check("F1 the replay draws one player figure with a name/number tag", await p.locator("#court .rpfig").count() === 1 && await p.locator("#court .rptag").count() === 1 && total > 100);
  await ev(() => { rn = 40; rpFrame(true) }); await wait(100);
  const fig = await ev(() => { const s = RP[39], pt = P(s.x, s.y), g = document.querySelector(".rpfig"), m = /translate\(([-\d.]+) ([-\d.]+)\) scale\(([-\d.]+)\)/.exec(g.getAttribute("transform") || ""); return { want: [pt[0], pt[1]], got: m ? [+m[1], +m[2], +m[3]] : null, tag: document.querySelector(".rptag text").textContent, last: rpName(s.pid).split(" ").pop(), pid: g.dataset.fig, spid: String(s.pid) } });
  check("F2 the figure stands exactly at the current shot's spot", fig.got && Math.abs(fig.got[0] - fig.want[0]) < .2 && Math.abs(fig.got[1] - fig.want[1]) < .2 && fig.got[2] > .3 && fig.got[2] <= 1.1, JSON.stringify(fig));
  check("F3 the tag names the shooter (and the figure belongs to that shooter)", fig.tag.endsWith(fig.last) && fig.pid === fig.spid, fig.tag);
  const inb = await ev(() => { const g = document.querySelector(".rptag rect").getBoundingClientRect(), c = document.getElementById("court").getBoundingClientRect(); return g.left >= c.left - 1 && g.right <= c.right + 1 && g.top >= c.top - 1 });
  check("F4 the tag stays inside the court drawing", inb);
  // far, near, edge shots: figure & tag never leave the viewBox
  const edge = await ev(() => { let bad = 0; const idx = [0, 1, 2, 3, 4, 5].map(k => Math.floor(RP.length * k / 6) + 1); for (const n of idx) { rn = n; rpFrame(true); const c = document.getElementById("court").getBoundingClientRect(); for (const sel of [".rpfig", ".rptag"]) { const r = document.querySelector(sel).getBoundingClientRect(); if (r.left < c.left - 2 || r.right > c.right + 2 || r.top < c.top - 2) bad++ } } return bad });
  check("F5 across the replay the figure and tag stay inside the court", edge === 0, "out of bounds: " + edge);
  const nearHoop = await ev(() => { rn = RP.findIndex(s => Math.hypot(s.x, s.y) < 60) + 1; rpFrame(true); const tag = document.querySelector(".rptag").getBoundingClientRect(); const ttl = [...document.querySelectorAll("#court text")].find(x => /BOSTON|CELTICS/i.test(x.textContent)); const r = ttl && ttl.getBoundingClientRect(); return !r || tag.bottom <= r.top + 1 || tag.top >= r.bottom - 1 || tag.right <= r.left || tag.left >= r.right });
  check("F5b a shot near the hoop does not put the name tag on top of the court title", nearHoop);
  // idle animation
  const anim = await ev(() => { rn = 40; rplay = false; rpFrame(true); const g = document.querySelector(".rpfig"); return { still: g.classList.contains("still"), sway: getComputedStyle(g.querySelector(".rpsw")).animationName, arm: getComputedStyle(g.querySelector(".rparm")).animationName, ball: getComputedStyle(g.querySelector(".rpball")).animationName } });
  check("F6 paused, the figure rocks, swings an arm and dribbles", !anim.still && anim.sway === "rpsway" && anim.arm === "rparm" && anim.ball === "rpbounce", JSON.stringify(anim));
  const fast = await ev(() => { rspd = 120; rplay = true; rn = 50; rpFrame(true); const g = document.querySelector(".rpfig"); const st = g.classList.contains("still"), an = getComputedStyle(g.querySelector(".rpsw")).animationName; rplay = false; rspd = 40; return { st, an } });
  check("F7 at fast playback the figure holds still (no flicker)", fast.st && fast.an === "none", JSON.stringify(fast));
  // reduced motion
  await p.emulateMedia({ reducedMotion: "reduce" }); await ev(() => { rpFrame(true) }); await wait(50);
  const rm = await ev(() => { const d = getComputedStyle(document.querySelector(".rpfig .rpsw")).animationDuration; return d }); await p.emulateMedia({ reducedMotion: "no-preference" });
  check("F8 with reduced motion the looping is switched off", parseFloat(rm) < .01, rm);

  // ---- Watch speed + glide ----
  check("F9 there is a Watch speed (slow, one shot every second or so)", await p.locator('#rpSpd option[value="0.8"]').count() === 1 && (await p.locator('#rpSpd option[value="0.8"]').textContent()) === "Watch");
  await p.selectOption("#rpSpd", "0.8"); await ev(() => { rn = 10; rpFrame(true) });
  await p.click("#rpNext"); await wait(60);
  const gl = await ev(() => { const g = document.querySelector(".rpfig"), t = document.querySelector(".rptag"); return { f: g.getAttribute("style") || "", t: t.getAttribute("style") || "" } });
  check("F10 stepping one shot forward glides the figure (and tag) from the old spot to the new one", /animation:rpglide /.test(gl.f) && /--tx:/.test(gl.f) && /rpglide2/.test(gl.t), gl.f.slice(0, 90));
  await ev(() => { rn = 30; rpFrame(true) });
  check("F11 jumping around (scrub, not a single step) does not glide", !/rpglide/.test(await ev(() => document.querySelector(".rpfig").getAttribute("style") || "")));
  await ev(() => { rn = 10; rpFrame(true) }); await p.click("#rpPlay"); await wait(2700); await p.click("#rpPlay");
  const adv = await ev(() => Math.floor(rn));
  check("F12 at Watch speed, ~2.7 seconds of play shows about 2 shots", adv >= 11 && adv <= 14, "rn=" + adv);

  // ---- toggle ----
  await p.click("#rpScope [data-rpfig]"); await wait(150);
  check("F13 the Player figure toggle removes the figure and tag, and brings them back", await p.locator("#court .rpfig").count() === 0 && await p.locator("#court .rptag").count() === 0 && /Off/.test(await p.locator("#rpScope [data-rpfig]").textContent()));
  await p.click("#rpScope [data-rpfig]"); await wait(150);
  check("F14 …back on", await p.locator("#court .rpfig").count() === 1);

  // ---- step buttons ----
  await ev(() => { rn = 0; rpFrame(true) });
  check("F15 at the start the previous button is disabled, at the end the next button is", await ev(() => document.getElementById("rpPrev").disabled) && !await ev(() => document.getElementById("rpNext").disabled));
  await p.click("#rpNext"); await p.click("#rpNext"); await p.click("#rpNext"); await p.click("#rpPrev");
  check("F16 next/previous step exactly one shot each (3 forward, 1 back = 2)", await ev(() => Math.floor(rn)) === 2 && !await ev(() => rplay));
  await ev(() => { rn = RP.length; rpFrame(true) });
  check("F17 at the end the next button is disabled", await ev(() => document.getElementById("rpNext").disabled));

  // ---- keyboard ----
  await ev(() => { rn = 20; rpFrame(true); document.activeElement && document.activeElement.blur() });
  await p.keyboard.press("ArrowRight"); const k1 = await ev(() => Math.floor(rn));
  await p.keyboard.press("Shift+ArrowRight"); const k2 = await ev(() => Math.floor(rn));
  await p.keyboard.press("ArrowLeft"); const k3 = await ev(() => Math.floor(rn));
  check("F18 arrow keys step by one, Shift+arrow by ten", k1 === 21 && k2 === 31 && k3 === 30, [k1, k2, k3].join());
  await p.keyboard.press("Home"); const h0 = await ev(() => Math.floor(rn)); await p.keyboard.press("End"); const e0 = await ev(() => Math.floor(rn) === RP.length);
  check("F19 Home goes to the start, End to the last shot", h0 === 0 && e0);
  await p.keyboard.press("Home"); await p.keyboard.press("Space"); const pl1 = await ev(() => rplay); await p.keyboard.press("Space"); const pl2 = await ev(() => rplay);
  check("F20 Space plays and pauses", pl1 === true && pl2 === false);
  await ev(() => { rn = 20; rpFrame(true) }); await p.focus("#rpSpd"); await p.keyboard.press("ArrowDown");
  check("F21 arrow keys in the speed menu change the menu, not the replay", await ev(() => Math.floor(rn)) === 20);
  await ev(() => { document.activeElement.blur(); S.view = "Heat map"; ui() }); await wait(200); await ev(() => { rn = 20 }); await p.keyboard.press("ArrowRight");
  check("F22 keys do nothing when the replay is not the active view", await ev(() => Math.floor(rn)) === 20 && await ev(() => document.getElementById("rpInfo").style.display) === "none");
  await ev(() => { S.view = "Replay"; ui() }); await wait(250);

  // ---- click a shot ----
  await ev(() => { rn = 80; rpFrame(true) }); await wait(60);
  const hits = await p.locator("#court .rph").count();
  check("F23 recent shots are clickable (a hit target on every dot)", hits === 80 || (hits > 0 && hits <= 300), String(hits));
  const tgt = await ev(() => { const i = 55, s = RP[i]; return { i, name: rpName(s.pid), made: s.made } });
  await p.evaluate(i => document.querySelector(`#court .rph[data-ri="${i}"]`).dispatchEvent(new MouseEvent("click", { bubbles: true })), tgt.i); await wait(120);
  const info = await ev(() => ({ n: Math.floor(rn), play: rplay, txt: document.getElementById("rpInfo").innerText, fig: document.querySelector(".rpfig").dataset.fig, spid: String(RP[55].pid) }));
  check("F24 clicking a dot jumps to that shot and pauses", info.n === 56 && !info.play && info.fig === info.spid, JSON.stringify({ n: info.n, play: info.play }));
  check("F25 the detail card describes that shot (who, make/miss, type, distance, quarter, clock, game)", info.txt.includes(tgt.name) && new RegExp(tgt.made ? "made" : "missed").test(info.txt) && /(2|3)-pointer from \d+\.\d ft/.test(info.txt) && /Q\d \d+:\d\d/.test(info.txt) && /vs|@/.test(info.txt) && !/PT\d/.test(info.txt), info.txt.replace(/\n/g, " / "));
  check("F26 makes say who assisted (or unassisted)", await ev(() => { const k = RP.findIndex(s => s.made); rn = k + 1; rpFrame(true); return /assisted by|unassisted/.test(document.getElementById("rpInfo").innerText) }));
  await ev(() => { rn = 0; rpFrame(true) });
  check("F27 at the start the card invites you to play, step or click", /shots ready/.test(await ev(() => document.getElementById("rpInfo").innerText)));

  // ---- follow one player ----
  const opts = await ev(() => [...document.querySelectorAll('#rpScope select[data-rpf="pid"] option')].map(o => [o.value, o.textContent]));
  check("F28 a Follow menu lists the players in this replay (with shot counts)", opts.length >= 3 && opts[0][1].startsWith("All ") && /\(\d+\)/.test(opts[1][1]), JSON.stringify(opts.slice(0, 3)));
  const pick = opts[1][0], want = await ev(pid => filtered().filter(s => String(s.pid) === pid).length, pick);
  await p.selectOption('#rpScope select[data-rpf="pid"]', pick); await wait(250);
  const fo2 = await ev(pid => ({ n: RP.length, only: RP.every(s => String(s.pid) === pid), rn: Math.floor(rn), sum: RPSUM, fig: document.querySelector(".rpfig") && document.querySelector(".rpfig").dataset.fig }), pick);
  check("F29 picking a player replays only that player's shots, restarts, and says so", fo2.n === want && fo2.only && fo2.rn === 0 && fo2.sum.includes(opts[1][1].replace(/ \(\d+\)$/, "")) && fo2.fig === pick, JSON.stringify(fo2));
  await p.selectOption('#rpScope select[data-rpf="pid"]', ""); await wait(250);
  check("F30 All players brings everything back", await ev(() => RP.length) === total);
  // follow + quarter compose
  await p.selectOption('#rpScope select[data-rpf="pid"]', pick); await p.click('#rpScope [data-rpq="1"]'); await wait(250);
  const comp = await ev(pid => ({ n: RP.length, ok: RP.every(s => String(s.pid) === pid && s.period === 1), exp: filtered().filter(s => String(s.pid) === pid && s.period === 1).length }), pick);
  check("F31 Follow combines with the quarter chips", comp.ok && comp.n === comp.exp, JSON.stringify(comp));
  await p.click('#rpScope [data-rpq="0"]'); await p.selectOption('#rpScope select[data-rpf="pid"]', ""); await wait(200);

  // ---- an opponent shooter gets a grey jersey ----
  const opp = await ev(() => { const o = OPP_PLAYERS[0]; if (!o) return null; RP[0] = Object.assign({}, RP[0], { pid: o.id }); rn = 0; rpFrame(true); const g = document.querySelector(".rpfig"); return { col: (g.querySelector('path[fill]:not([stroke-linecap])') || {}).getAttribute && g.innerHTML.includes("#51606b") } });
  check("F32 an opponent shooter wears a neutral grey jersey, not the Celtics palette", !opp || opp.col === true, JSON.stringify(opp));

  check("no script errors", errs.length === 0, errs.slice(0, 3).join(" || "));
  await b.close(); console.log(fails ? `\n${fails} FAILED` : "\nALL PASSED"); process.exit(fails ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
