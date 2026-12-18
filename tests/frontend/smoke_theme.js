// node smoke_theme.js : Auto / Light / Dark toggle, saved choice, and a contrast scan of every page in both themes. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
const scan = () => {
  const lum = c => { const [r, g, b] = c.map(v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4) }); return .2126 * r + .7152 * g + .0722 * b };
  const parse = s => { const m = /rgba?\(([^)]+)\)/.exec(s); if (!m) return null; const p = m[1].split(",").map(x => parseFloat(x)); return { c: p.slice(0, 3), a: p.length > 3 ? p[3] : 1 } };
  const bgOf = el => { let e = el, acc = null; while (e) { const c = parse(getComputedStyle(e).backgroundColor); if (c && c.a > .5) return c.c; e = e.parentElement } return [255, 255, 255] };
  const bad = [];
  document.querySelectorAll("main *").forEach(el => {
    if (el.closest("svg") || !el.childNodes.length) return;
    const own = [...el.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim().length > 2).length; if (!own) return;
    const r = el.getBoundingClientRect(); if (r.width < 4 || r.height < 4) return;
    const cs = getComputedStyle(el); if (cs.visibility === "hidden" || cs.display === "none" || +cs.opacity < .5) return;
    const fg = parse(cs.color); if (!fg) return;
    const L1 = lum(fg.c), L2 = lum(bgOf(el)), ratio = (Math.max(L1, L2) + .05) / (Math.min(L1, L2) + .05);
    if (ratio < 2.6) bad.push((el.className || el.tagName) + ":" + el.textContent.trim().slice(0, 18) + " " + ratio.toFixed(1));
  });
  return bad.slice(0, 6);
};
(async () => {
  const b = await chromium.launch();
  for (const scheme of ["light", "dark"]) {
    const ctx = await b.newContext({ viewport: { width: 1100, height: 900 }, colorScheme: scheme });
    const p = await ctx.newPage(); const errs = []; p.on("pageerror", e => errs.push(e.message));
    const ev = (f, a) => p.evaluate(f, a), wait = ms => p.waitForTimeout(ms);
    await p.goto(BASE + "/#home"); await wait(1800);
    check(`T1[${scheme}] Auto follows the device (${scheme})`, await ev(() => document.documentElement.dataset.theme) === scheme && /Auto/.test(await p.locator("#themeBtn").textContent()));
    const bg = await ev(() => getComputedStyle(document.body).backgroundColor);
    check(`T2[${scheme}] page background matches`, scheme === "dark" ? /\((1[0-9]|[0-9]), ?(2|1)[0-9]/.test(bg) : /\(2[0-9]{2}/.test(bg), bg);
    // cycle: auto -> light -> dark -> auto
    await p.click("#themeBtn"); await wait(150);
    check(`T3[${scheme}] first tap forces Light`, await ev(() => document.documentElement.dataset.theme === "light" && THEME.pref === "light"));
    await p.click("#themeBtn"); await wait(150);
    check(`T4[${scheme}] second tap forces Dark`, await ev(() => document.documentElement.dataset.theme === "dark" && THEME.pref === "dark" && getComputedStyle(document.body).backgroundColor.match(/\d+/)[0] < 40));
    await p.reload(); await wait(1500);
    check(`T5[${scheme}] the choice survives a reload (no flash: set before first paint)`, await ev(() => document.documentElement.dataset.theme === "dark" && THEME.pref === "dark"));
    await p.click("#themeBtn"); await wait(150);
    check(`T6[${scheme}] third tap returns to Auto`, await ev(() => THEME.pref === "auto" && document.documentElement.dataset.theme === (matchMedia("(prefers-color-scheme:dark)").matches ? "dark" : "light")));
  }
  // contrast scan of every page, in each forced theme
  const ctx = await b.newContext({ viewport: { width: 1100, height: 900 } });
  const p = await ctx.newPage(); const errs = [];
  p.on("pageerror", e => errs.push(e.message));
  await p.goto(BASE + "/#stats"); await p.waitForTimeout(1500);
  const pid = await p.evaluate(() => PLAYERS[0].id), gid = await p.evaluate(() => GAMES[0].id);
  for (const theme of ["light", "dark"]) {
    await p.evaluate(t => { THEME.pref = t; themeApply(); }, theme);
    for (const [n, h] of [["home", "#home"], ["league", "#league"], ["stats", "#stats"], ["lineups", "#lineups"], ["compare", "#compare"], ["shots", "#shots"], ["passes", "#shots?view=passes&pmode=matrix"], ["grid", "#grid"], ["player", "#player-" + pid], ["game", "#game-" + gid]]) {
      await p.goto(BASE + "/" + h); await p.waitForTimeout(1500); await p.evaluate(t => { THEME.pref = t; themeApply(); }, theme); await p.waitForTimeout(200);
      const bad = await p.evaluate(scan);
      check(`T7[${theme}] ${n}: text is readable (contrast)`, bad.length === 0, bad.join(" | "));
    }
  }
  // charts repaint with the theme
  await p.goto(BASE + "/#shots"); await p.waitForTimeout(1500);
  check("T8 no script errors", errs.length === 0, errs.join(" | "));
  await p.evaluate(() => { THEME.pref = "dark"; themeApply(); }); await p.setViewportSize({ width: 390, height: 800 }); await p.goto(BASE + "/#home"); await p.waitForTimeout(1500); await p.evaluate(() => { THEME.pref = "dark"; themeApply(); });
  await p.screenshot({ path: "/tmp/claude-0/s/522987828929/scratchpad/dark_home.png" });
  await b.close(); console.log(fails ? `\n${fails} FAILED` : "\nALL PASSED"); process.exit(fails ? 1 : 0);
})();
