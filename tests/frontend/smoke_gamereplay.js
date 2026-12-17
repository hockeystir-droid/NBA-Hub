// node smoke_gamereplay.js : five-player strip, "Watch this game", scoreboard, Game Flow playhead + click-to-jump, jersey numbers. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1300, height: 1000 } });
  const errs = []; p.on("pageerror", e => errs.push(e.message));
  const ev = (f, a) => p.evaluate(f, a), wait = ms => p.waitForTimeout(ms);
  await p.goto(BASE + "/#shots"); await wait(1800);
  const gid = await ev(() => GAMES[0].id);
  const plays = await (await fetch(`${BASE}/games/${gid}/plays?after=0`)).json();
  const elapsed = (per, clock) => { const m = /PT(\d+)M([\d.]+)S/.exec(clock || ""), rem = m ? +m[1] * 60 + +m[2] : 0; return per <= 4 ? (per - 1) * 720 + (720 - rem) : 2880 + (per - 5) * 300 + (300 - rem) };
  const scoreAt = t => { let h = 0, a = 0; for (const q of plays) { const H = parseInt(q.score_home, 10), A = parseInt(q.score_away, 10); if (isNaN(H) || isNaN(A)) continue; if (elapsed(q.period || 1, q.clock) <= t) { h = Math.max(h, H); a = Math.max(a, A) } } return [h, a] };
  await p.goto(`${BASE}/#game-${gid}`); await wait(2600);

  // ================= Watch this game =================
  check("W1 the game page has a ▶ Watch this game button", await p.locator("#gWatch").count() === 1 && /Watch this game/.test(await p.locator("#gWatch").textContent()));
  check("W2 before pressing it the scoreboard and the five-player strip are hidden", await ev(() => document.getElementById("rpBoard").style.display) !== "flex" && await ev(() => document.getElementById("rpStrip").style.display) !== "block");
  await p.click("#gWatch"); await wait(500);
  const w = await ev(() => ({ view: S.view, scope: S.scope, game: [...new Set(RP.map(s => s.game))], n: RP.length, exp: SHOTS.filter(s => s.game === GAME_LOCK).length, play: rplay, spd: rspd, sel: document.getElementById("rpSpd").value, gl: GAME_LOCK }));
  check("W3 it opens the Replay for this game only, at Watch speed, and starts playing", w.view === "Replay" && w.game.length === 1 && w.game[0] === w.gl && w.n === w.exp && w.n > 20 && w.play === true && w.spd === .8 && w.sel === "0.8", JSON.stringify(w));
  await p.click("#rpPlay"); await wait(100);   // pause
  await ev(() => { rn = 0; rpFrame(true) }); await wait(200);
  const b0 = await ev(() => ({ disp: document.getElementById("rpBoard").style.display, txt: document.getElementById("rpBoard").innerText.replace(/\s+/g, " ") }));
  check("W4 the scoreboard shows 0–0 and TIP-OFF before the first shot", b0.disp === "flex" && /TIP-OFF/.test(b0.txt) && /\b0\b.*\b0\b/.test(b0.txt), b0.txt);
  // scoreboard equals the play-by-play score at the time of each of several shots
  const idxs = await ev(() => [0, 1, 2, 3, 4, 5, 6].map(k => Math.floor(RP.length * k / 7) + 5).filter(i => i < RP.length));
  let bad = [];
  for (const i of idxs) {
    const r = await ev(i => { rn = i; rpFrame(true); const s = RP[i - 1]; return { t: rpTime(s), home: +document.querySelector("#rpBoard [data-home]").textContent, away: +document.querySelector("#rpBoard [data-away]").textContent, clk: document.querySelector("#rpBoard .clk").textContent, want: clockAt(rpTime(s)) } }, i);
    const [h, a] = scoreAt(r.t);
    if (r.home !== h || r.away !== a || r.clk !== r.want) bad.push({ i, r, h, a });
  }
  check("W5 at 6 moments in the game the scoreboard equals the play-by-play score (free throws included) and the game clock", bad.length === 0 && idxs.length >= 5, JSON.stringify(bad.slice(0, 1)));
  const orient = await ev(() => { const g = GAMES.find(x => x.id === GAME_LOCK), tms = [...document.querySelectorAll("#rpBoard .tm")].map(x => x.textContent.trim()); return { away: tms[0], home: tms[1], gHome: g.home, opp: g.opp } });
  check("W6 away team on the left, home team on the right", orient.gHome ? (orient.home.startsWith("BOS") || /BOS$/.test(orient.home)) && /MIA/.test(orient.away) : /BOS/.test(orient.away), JSON.stringify(orient));
  const lead = await ev(() => { rn = RP.length; rpFrame(true); const h = +document.querySelector("#rpBoard [data-home]").textContent, a = +document.querySelector("#rpBoard [data-away]").textContent; return { h, a, hl: document.querySelector("#rpBoard [data-home]").classList.contains("lead"), al: document.querySelector("#rpBoard [data-away]").classList.contains("lead") } });
  check("W7 the leading side's score is emphasised", (lead.h > lead.a) === lead.hl && (lead.a > lead.h) === lead.al, JSON.stringify(lead));

  // ---- Game Flow playhead ----
  const head = async i => ev(i => { rn = i; rpFrame(true); const l = document.querySelector("#gFlow svg #flowHead"); return l ? +l.getAttribute("x1") : null }, i);
  const hx1 = await head(Math.floor(idxs[0])), hx2 = await head(Math.floor(idxs[idxs.length - 1]));
  check("W8 a gold playhead sits on the Game Flow chart and moves right as the replay advances", hx1 != null && hx2 != null && hx1 >= 34 && hx2 <= 486 && hx2 > hx1 + 20, `${hx1} -> ${hx2}`);
  const T = await ev(() => FLOW[GAME_LOCK].T), want = 1500;
  const box = await p.locator("#gFlow svg").boundingBox();
  await p.locator("#gFlow svg").scrollIntoViewIfNeeded();
  const box2 = await p.locator("#gFlow svg").boundingBox();
  const vx = 34 + (486 - 34) * want / T;
  await p.mouse.click(box2.x + vx / 500 * box2.width, box2.y + box2.height * .5); await wait(200);
  const jump = await ev(() => { const n = Math.floor(rn), s = RP[n - 1], nx = RP[n]; return { n, play: rplay, t: s ? rpTime(s) : null, tn: nx ? rpTime(nx) : Infinity, hx: +document.querySelector("#flowHead").getAttribute("x1") } });
  check("W9 clicking the Game Flow chart shows the game as of that moment (shots up to it played, the next one still ahead) and pauses", jump.n > 0 && !jump.play && jump.t <= want + 8 && jump.tn >= want - 8 && jump.hx <= vx + 3 && vx - jump.hx < 60, JSON.stringify({ ...jump, want, vx }));
  await ev(() => { S.view = "Heat map"; ui() }); await wait(200);
  check("W10 leaving the Replay view removes the playhead, scoreboard and strip", await p.locator("#gFlow svg #flowHead").count() === 0 && await ev(() => document.getElementById("rpBoard").style.display) === "none" && await ev(() => document.getElementById("rpStrip").style.display) === "none");
  await ev(() => { S.view = "Replay"; ui() }); await wait(250);

  // ================= five-player strip =================
  check("S1 with no lineup data the strip stays hidden (nothing to show)", await ev(() => document.getElementById("rpStrip").style.display) === "none");
  await ev(() => {
    const ids = PLAYERS.map(x => x.id);
    [9001, 9002, 9003, 9004, 9005].forEach((id, k) => { if (!OPP_PLAYERS.some(o => o.id === id)) OPP_PLAYERS.push({ id, n: "Opp Player" + k, team: "MIA" }) });
    SHOTS.forEach(s => { const i = ids.indexOf(s.pid); const five = [0, 1, 2, 3, 4].map(k => ids[(i + k) % ids.length]); s.lineup = five.join("-"); s.oppOn = [9001, 9002, 9003, 9004, 9005] });
    draw();
  });
  await wait(300);
  await ev(() => { rn = 30; rpFrame(true) }); await wait(150);
  const st = await ev(() => { const el = document.getElementById("rpStrip"), rows = [...el.querySelectorAll(".five")], s = RP[29]; return { disp: el.style.display, rows: rows.map(r => r.children.length), labels: [...el.querySelectorAll(".rowl")].map(x => x.textContent), shooter: [...el.querySelectorAll(".rpchip.shooter")].map(c => c.querySelector(".nm").textContent), want: rpName(s.pid).split(" ").pop(), first: [...rows[0].children].map(c => c.querySelector(".nm").textContent), lineup: lineupIds(s).map(i => rpName(i).split(" ").pop()) } });
  check("S2 the strip shows the five on the floor, with a second row for the defenders when their names are known", st.disp === "block" && st.rows.join() === "5,5" && st.labels.join() === "On the floor,Defending", JSON.stringify(st));
  check("S3 the first row is exactly the shooter's lineup, and the shooter is the one highlighted", JSON.stringify(st.first) === JSON.stringify(st.lineup) && st.shooter.length === 1 && st.shooter[0] === st.want, JSON.stringify([st.first, st.lineup, st.shooter, st.want]));
  await p.click("#rpNext"); await wait(100);
  const st2 = await ev(() => ({ shooter: [...document.querySelectorAll("#rpStrip .rpchip.shooter .nm")].map(x => x.textContent), want: rpName(RP[Math.floor(rn) - 1].pid).split(" ").pop() }));
  check("S4 stepping to the next shot updates who is highlighted", st2.shooter.length === 1 && st2.shooter[0] === st2.want, JSON.stringify(st2));
  // numbers: roster/box score
  const nums = await ev(() => [...document.querySelectorAll("#rpStrip .five")[0].querySelectorAll(".rpchip small")].map(x => x.textContent));
  check("S5 jersey numbers show under each name when the hub knows them", nums.some(t => /^#\d+/.test(t)), JSON.stringify(nums));
  // follow by clicking a chip
  const pick = await ev(() => document.querySelector("#rpStrip .rpchip.clk").dataset.follow);
  await p.click(`#rpStrip .rpchip.clk[data-follow="${pick}"]`); await wait(250);
  const fol = await ev(pick => ({ only: RP.every(s => String(s.pid) === pick), n: RP.length, sel: document.querySelector('#rpScope select[data-rpf="pid"]') && document.querySelector('#rpScope select[data-rpf="pid"]').value }), pick);
  check("S6 clicking a player in the strip follows that player (Follow menu agrees)", fol.only && fol.n > 0 && fol.sel === pick, JSON.stringify(fol));
  await p.click(`#rpStrip .rpchip.clk[data-follow="${pick}"]`); await wait(250);
  check("S7 clicking them again stops following", await ev(() => RPF.pid) === "" && await ev(() => RP.length) > fol.n);
  // defenders with unknown names are not shown as #ids
  await ev(() => { SHOTS.forEach(s => { s.oppOn = [7001, 7002, 7003, 7004, 7005] }); draw() }); await wait(200); await ev(() => { rn = 10; rpFrame(true) }); await wait(100);
  check("S8 defenders whose names are unknown are left out rather than shown as numbers", await ev(() => document.querySelectorAll("#rpStrip .five").length) === 1);
  // Space on a focused chip toggles play once (not twice)
  await ev(() => { rplay = false; rn = 12; rpFrame(true); document.querySelector("#rpStrip .rpchip.clk").focus() });
  await p.keyboard.press("Enter"); await wait(150);
  check("S9 Enter on a focused chip follows (keyboard works)", await ev(() => RPF.pid) !== "");
  await ev(() => { RPF.pid = ""; draw() }); await wait(200);
  // fast playback does not rebuild the strip every frame
  const cnt = await ev(async () => { let c = 0; const el = document.getElementById("rpStrip"); const mo = new MutationObserver(m => c += m.length); mo.observe(el, { childList: true }); rspd = 400; rn = 0; rpPlay(); await new Promise(r => setTimeout(r, 1000)); rplay = false; mo.disconnect(); rspd = 40; return c });
  check("S10 at Turbo speed the strip refreshes a few times a second, not every frame", cnt > 0 && cnt <= 20, "mutations in 1s: " + cnt);

  // ================= jersey numbers from box scores =================
  const jn = await ev(() => { const g = GBOX[GAME_LOCK]; const bs = g && Object.values(g)[0], pl = bs && bs.players.filter(x => x.jersey); const x = pl && pl[0]; if (!x) return null; const pi = PLAYERS.find(y => String(y.id) === String(x.id)); return { id: x.id, jersey: String(x.jersey), num: rpNum(x.id), inPlayers: !!(pi && pi.num) } });
  check("J1 numbers from the loaded box score are used (rpNum falls back to them)", jn && jn.num === jn.jersey, JSON.stringify(jn));
  const tag = await ev(() => { const x = Object.values(GBOX[GAME_LOCK])[0].players.find(y => y.jersey); const s = RP.findIndex(q => String(q.pid) === String(x.id)); if (s < 0) return null; rn = s + 1; rpFrame(true); return { tag: document.querySelector(".rptag text").textContent, jersey: String(x.jersey) } });
  check("J2 the figure's tag shows that number", !tag || tag.tag.startsWith("#" + tag.jersey + " "), JSON.stringify(tag));

  // ================= leaving the game =================
  await ev(() => { rn = 0; rpFrame(true); rpPlay() }); await wait(300);
  await ev(() => { location.hash = "#home" }); await wait(1500);
  check("G1 leaving the game page stops the replay", await ev(() => rplay) === false);
  check("no script errors", errs.length === 0, errs.slice(0, 3).join(" || "));
  await b.close(); console.log(fails ? `\n${fails} FAILED` : "\nALL PASSED"); process.exit(fails ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
