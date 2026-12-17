// node smoke_phone.js : phone-width layout (360 and 390 px wide) and the copy-link button. Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch();
  const errs = [];
  for (const W of [360, 390]) {
    const ctx = await b.newContext({ viewport: { width: W, height: 800 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2, permissions: ["clipboard-read", "clipboard-write"] });
    const p = await ctx.newPage(); p.on("pageerror", e => errs.push(e.message));
    const ev = (f, a) => p.evaluate(f, a), wait = ms => p.waitForTimeout(ms);
    const overflow = async () => ev(() => { const de = document.documentElement; const wide = [...document.querySelectorAll("body *")].filter(el => { if (el.closest(".twrap,.strip,.seg,.htabs,.tabs,.psbox,.chips,svg,.stripw,.lgstrip")) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.right > innerWidth + 1 && getComputedStyle(el).position !== "fixed" }).slice(0, 3).map(e => e.tagName + "." + (e.className || e.id)); return { sw: de.scrollWidth, iw: innerWidth, wide } });
    const pages = [["home", "#home"], ["league", "#league"], ["stats", "#stats"], ["lineups", "#lineups"], ["shots", "#shots"], ["passes web", "#shots?view=passes"], ["passes matrix", "#shots?view=passes&pmode=matrix"], ["passes where", "#shots?view=passes&pmode=where"], ["passes zones", "#shots?view=passes&pmode=zones"], ["replay", "#shots?view=replay"]];
    for (const [n, h] of pages) {
      await p.goto(BASE + "/" + h); await wait(1700);
      const o = await overflow();
      check(`M${W} ${n}: no sideways page scroll`, o.sw <= o.iw + 1 && o.wide.length === 0, JSON.stringify(o));
      if (W === 360 && ["home", "passes matrix", "passes where", "lineups"].includes(n)) await p.screenshot({ path: `/tmp/claude-0/s/522987828929/scratchpad/ph_${n.replace(" ", "_")}.png`, fullPage: false });
    }
    await p.goto(BASE + "/#shots"); await wait(1500); const gid = await ev(() => GAMES[0].id), pid = await ev(() => PLAYERS[0].id);
    for (const [n, h] of [["game", "#game-" + gid], ["player", "#player-" + pid], ["compare", `#compare-${pid}-${await ev(() => PLAYERS[1].id)}`]]) {
      await p.goto(BASE + "/" + h); await wait(2000);
      const o = await overflow(); check(`M${W} ${n}: no sideways page scroll`, o.sw <= o.iw + 1 && o.wide.length === 0, JSON.stringify(o));
    }
    // tap targets on the chart controls
    await p.goto(BASE + "/#shots?view=passes"); await wait(1500);
    const small = await ev(() => [...document.querySelectorAll("#psMode button, .vtbtn, #vgroup button")].filter(b => { const r = b.getBoundingClientRect(); return r.width > 0 && r.height < 40 }).map(b => b.textContent.trim().slice(0, 12)));
    check(`M${W} chart buttons are at least 40px tall`, small.length === 0, small.join());
    // copy link
    await p.click("[data-copylink]"); await wait(300);
    const cp = await ev(() => ({ t: document.querySelector("[data-copylink]").textContent, url: window.__lastCopied }));
    check(`M${W} copy link copies the address with the settings`, /copied/i.test(cp.t) && /view=passes/.test(cp.url), JSON.stringify(cp));
    await ctx.close();
  }
  check("M99 no script errors", errs.length === 0, errs.join(" | "));
  await b.close(); console.log(fails ? `\n${fails} FAILED` : "\nALL PASSED"); process.exit(fails ? 1 : 0);
})();
