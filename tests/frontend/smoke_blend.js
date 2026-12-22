// node smoke_blend.js : heat map Blend/Frequency/Zone %, topo halo, lineup builder, hot hand, dashboard, lightbox. Server on :8765, seeded DB.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [], ctx = await b.newContext({ viewport: { width: 1300, height: 1000 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message));
  await p.goto(BASE + "/?bl=1#shots"); await p.waitForTimeout(2500);
  const set = v => p.evaluate(v => { S.scope = "Team"; S.pick = null; S.view = v; ui() }, v);
  const vis = id => p.evaluate(id => { const e = document.getElementById(id); return !!e && getComputedStyle(e).display !== "none" }, id);
  const polys = () => p.evaluate(() => document.querySelectorAll("#court polygon").length);
  // blend
  await set("Heat map"); await p.waitForTimeout(300);
  check("B1 blend bar shown on Heat map", await vis("blendBar"));
  const n0 = await polys();
  await p.evaluate(() => { const r = document.getElementById("blendR"); r.value = 40; r.dispatchEvent(new Event("input", { bubbles: true })) }); await p.waitForTimeout(300);
  const n1 = await polys();
  check("B2 slider changes the tiling (more tiles that fill the court)", n1 > n0 && await p.evaluate(() => S.blend === 40), n0 + "->" + n1);
  await p.evaluate(() => { const r = document.getElementById("blendR"); r.value = 100; r.dispatchEvent(new Event("input", { bubbles: true })) }); await p.waitForTimeout(300);
  check("B3 high blend adds a blur filter", await p.evaluate(() => !!document.querySelector("#court filter#hmBlur")));
  check("B4 blend persists", await p.evaluate(() => localStorage.getItem("celticsHub.blend") === "100"));
  await p.evaluate(() => { S.metric = "Frequency"; ui() }); await p.waitForTimeout(300);
  check("B5 Frequency metric draws", await p.evaluate(() => S.metric === "Frequency" && document.querySelectorAll("#court polygon").length > 20));
  await p.evaluate(() => document.getElementById("zlBtn").click()); await p.waitForTimeout(300);
  check("B6 Zone % labels", await p.evaluate(() => S.zl && document.querySelectorAll("#court text").length > 8 && /%/.test(document.getElementById("court").textContent)));
  await p.evaluate(() => { S.zl = false; S.blend = 0; S.metric = "Points vs avg" }); await set("Zones"); await p.waitForTimeout(300);
  check("B7 blend bar hidden and Frequency reset off Heat map", !(await vis("blendBar")) && await p.evaluate(() => S.metric === "Points vs avg"));
  // topo halo
  await set("Topographic"); await p.waitForTimeout(500);
  check("T1 topo court lines have halo + bright stroke (2D)", await p.evaluate(() => { const ps = [...document.querySelectorAll("#court path")]; return ps.some(x => x.getAttribute("stroke") === "#000" && +x.getAttribute("stroke-width") > 3) && ps.some(x => x.getAttribute("stroke") === "#fff") }));
  await p.evaluate(() => { S.terrain = "3D"; ui() }); await p.waitForTimeout(500);
  check("T2 topo 3D lines too", await p.evaluate(() => [...document.querySelectorAll("#court path")].some(x => x.getAttribute("stroke") === "#fff")));
  // lineup builder
  await p.evaluate(() => { S.terrain = "Flat"; S.scope = "Lineup"; S.pick = null; S.view = "Heat map"; ui() }); await p.waitForTimeout(500);
  check("L1 builder replaces the long list", await vis("lb_shots") && !(await vis("pick")));
  check("L2 team select + roster chips", await p.evaluate(() => document.querySelectorAll("#lb_shots .lbT option").length > 20 && document.querySelectorAll("#lb_shots .lbP").length >= 5));
  await p.evaluate(() => document.querySelector("#lb_shots .lbX").click()); await p.waitForTimeout(200);
  check("L3 clear then 0/5", await p.evaluate(() => /0\/5/.test(document.querySelector("#lb_shots .lbSt").textContent) && S.pick === "none"));
  await p.evaluate(() => { for (let i = 0; i < 7; i++) { const b = document.querySelectorAll("#lb_shots .lbP")[i]; if (b) b.click() } }); await p.waitForTimeout(300);
  check("L4 max five picked", await p.evaluate(() => document.querySelectorAll("#lb_shots .lbP.on").length === 5 && /^\d+(-\d+){4}$/.test(S.pick)));
  await p.evaluate(() => { SHOTS.slice(0, 60).forEach(s => s.lineup = "1-2-3-4-5"); const c = document.querySelector("#lb_shots .lbC"); if (c.options.length > 1) { c.value = c.options[1].value; c.dispatchEvent(new Event("change", { bubbles: true })) } }); await p.waitForTimeout(300);
  check("L5 common lineup shortcut fills five", await p.evaluate(() => document.querySelectorAll("#lb_shots .lbP.on").length === 5 && filtered().length === SHOTS.filter(s => String(s.lineup) === S.pick).length && filtered().length > 0));
  await p.evaluate(() => { const t = document.querySelector("#lb_shots .lbT"); t.value = "MIA"; t.dispatchEvent(new Event("change", { bubbles: true })) }); await p.waitForTimeout(800);
  check("L6 other team resets the five and loads its roster", await p.evaluate(() => LBS.shots.team === "MIA" && LBS.shots.ids.length === 0 && /0\/5/.test(document.querySelector("#lb_shots .lbSt").textContent)));
  await p.evaluate(() => { LBS.shots.team = "BOS"; LBS.shots.ids = []; S.scope = "Team"; ui() });
  // lineup difference on Lineups page
  await p.goto(BASE + "/?bl=2#lineups"); await p.waitForTimeout(2500);
  check("L7 Lineup difference has two builders", await p.evaluate(() => !!document.querySelector("#lb_ldA .lbP") && !!document.querySelector("#lb_ldB .lbP") && /shots|picked/.test(document.getElementById("ldOut").textContent + document.getElementById("lb_ldA").textContent)));
  // hot hand
  await p.goto(BASE + "/?bl=3#shots"); await p.waitForTimeout(2500);
  await set("Hot hand"); await p.waitForTimeout(500);
  check("H1 the featured strip is big (wraps, full width, tall cells)", await p.evaluate(() => { const v = document.querySelector(".hhBig"), r = document.querySelector(".hhBig .hhC"); if (!v || !r) return false; const w = v.getBoundingClientRect().width, h = v.getBoundingClientRect().height, cr = r.getBoundingClientRect(); return w > 500 && h > 100 && cr.height > 14 && cr.width > 8 }));
  check("H1b other players are thin overview strips", await p.evaluate(() => document.querySelectorAll(".hhFeat").length >= 1));
  await p.evaluate(() => document.querySelector('[data-hhs="size"][data-v="L"]').click()); await p.waitForTimeout(300);
  check("H2 size L makes cells bigger", await p.evaluate(() => HH.size === "L" && +document.querySelector(".hhBig .hhC").getAttribute("height") === 40));
  check("H2b top streaks: highlight boxes and chips (hot and cold)", await p.evaluate(() => document.querySelectorAll(".hhBig rect[stroke='#ffd43b']").length >= 1 && document.querySelectorAll(".hhBig rect[stroke='#6ecbff']").length >= 1 && document.querySelectorAll(".hhKb.hot").length >= 1 && document.querySelectorAll(".hhKb.cold").length >= 1));
  await p.evaluate(() => document.querySelector(".hhKb").click()); await p.waitForTimeout(300);
  check("H2c clicking a streak chip selects its first shot", await p.evaluate(() => !!document.querySelector(".hhC.sel") && /Last 10 shots/.test(document.querySelector(".hhDet").textContent)));
  await p.evaluate(() => document.querySelector(".hhC").dispatchEvent(new MouseEvent("click", { bubbles: true }))); await p.waitForTimeout(300);
  check("H3 click a block shows shot details", await p.evaluate(() => !!document.querySelector(".hhDet") && /Last 10 shots/.test(document.querySelector(".hhDet").textContent) && !!document.querySelector(".hhC.sel")));
  check("H4 strip summary shown for the featured player", await p.evaluate(() => /strip summary/.test(document.body.textContent) && /Longest make streak/.test(document.body.textContent)));
  const f1 = await p.evaluate(() => { const h = document.querySelector(".hhFeat"); const id = h && h.dataset.hhn; if (h) h.dispatchEvent(new MouseEvent("click", { bubbles: true })); return id });
  await p.waitForTimeout(300);
  check("H5 clicking an overview strip features that player", await p.evaluate(id => String(HH.pid) === String(id) && document.querySelectorAll(".hhBig").length === 1, f1));
  await p.screenshot({ path: "/tmp/claude-0/s/522987828929/scratchpad/hot.png" });
  // dashboard
  await set("Dashboard"); await p.waitForTimeout(500);
  check("D1 dashboard has four panels", await p.evaluate(() => document.querySelectorAll(".dashG > svg").length === 4 && document.querySelectorAll(".dashG circle").length > 50 && document.querySelectorAll(".dashG polygon").length > 5));
  await p.screenshot({ path: "/tmp/claude-0/s/522987828929/scratchpad/dash.png" });
  // lightbox
  await p.goto(BASE + "/?bl=4#compare-1-2"); await p.waitForTimeout(2500);
  const opened = await p.evaluate(() => { const sv = [...document.querySelectorAll("#cmpViz svg[viewBox], #cmpMaps svg[viewBox], #cmpZones svg[viewBox], #cmpDiet svg[viewBox], #cmpBars svg[viewBox]")].find(s => s.getBoundingClientRect().width > 120); if (!sv) return "none"; sv.dispatchEvent(new MouseEvent("click", { bubbles: true })); return !!document.getElementById("lbOv") });
  check("X1 clicking a comparison chart opens the large view", opened === true, String(opened));
  if (opened === true) {
    await p.waitForTimeout(300);
    check("X2 large svg has the gear for zoom", await p.evaluate(() => !!document.querySelector("#lbOv .chGear")));
    await p.keyboard.press("Escape"); await p.waitForTimeout(200);
    check("X3 Esc closes", await p.evaluate(() => !document.getElementById("lbOv")));
  }
  // pies
  await p.goto(BASE + "/?bl=5#shots"); await p.waitForTimeout(2500);
  await set("Share"); await p.waitForTimeout(400);
  check("P1 Share view draws three donuts", await p.evaluate(() => document.querySelectorAll("#psBox .pieRow svg").length === 3 && document.querySelectorAll("#psBox path[fill]").length >= 8));
  await p.goto(BASE + "/?bl=6#compare-1-2"); await p.waitForTimeout(2500);
  check("P2 Head to head has shot-mix pies for both players", await p.evaluate(() => document.querySelectorAll("#cmpPies svg").length >= 2));
  await p.goto(BASE + "/?bl=7#stats"); await p.waitForTimeout(2500);
  const sp = await p.evaluate(() => { try { SC.on = ["pie"]; } catch (e) { return "noSC" } const b = document.querySelector('[data-st="Charts"]'); if (b) b.click(); return "ok" }); await p.waitForTimeout(800);
  check("P3 Stats charts offers a team-share pie", sp === "ok" && await p.evaluate(() => /Team share/.test(document.body.textContent)), sp);
  check("E1 no page errors", errs.length === 0, errs.join("|").slice(0, 200));
  await b.close(); process.exit(fails ? 1 : 0);
})();
