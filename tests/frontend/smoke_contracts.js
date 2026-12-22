// node smoke_contracts.js : team page > Contracts tab (server call mocked). Server on :8765.
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
const data = { team: "BOS", error: "", fetched: Math.floor(Date.now() / 1000), seasons: ["2026-27", "2027-28", "2028-29"], totals: [80e6, 70e6, 40e6],
  players: [{ name: "Test Player One", slug: "", age: 28, salaries: [50e6, 40e6, 40e6], options: ["", "", "PO"], guaranteed: 90e6 }, { name: "Test Player Two", slug: "", age: 25, salaries: [30e6, 30e6, null], options: ["", "TO", ""], guaranteed: 30e6 }] };
(async () => {
  const b = await chromium.launch(), errs = [], ctx = await b.newContext({ viewport: { width: 1100, height: 900 } }), p = await ctx.newPage();
  p.on("pageerror", e => errs.push(e.message)); let mode = "ok", n = 0;
  await ctx.route("**/team/*/contracts", r => { n++; r.fulfill({ contentType: "application/json", body: JSON.stringify(mode === "ok" ? data : { team: "BOS", error: "paused after Basketball-Reference refused a request" }) }); });
  await p.goto(BASE + "/#team-BOS"); await p.waitForTimeout(1500);
  check("C1 team page has a Contracts tab", await p.evaluate(() => !!document.querySelector('#tmTabs button[data-tmtab="contracts"]')));
  await p.click('#tmTabs button[data-tmtab="contracts"]'); await p.waitForTimeout(900);
  const t = await p.evaluate(() => ({ vis: document.getElementById("tmCt").style.display !== "none", txt: document.getElementById("tmContracts").textContent, rows: document.querySelectorAll("#tmContracts .ctT tbody tr").length, bars: document.querySelectorAll("#tmContracts .ctB i").length }));
  check("C2 tab shows the table and one bar per season", t.vis && t.rows === 2 && t.bars === 3, JSON.stringify([t.vis, t.rows, t.bars]));
  check("C3 money formatted and options marked", /\$50\.0M/.test(t.txt) && /PO/.test(t.txt) && /TO/.test(t.txt) && /\$80\.0M/.test(t.txt));
  check("C4 missing year shows a dash", /–/.test(t.txt));
  check("C5 source note and link", /Basketball-Reference/.test(t.txt) && await p.evaluate(() => !!document.querySelector('#tmContracts a[href*="basketball-reference.com/contracts/BOS.html"]')));
  check("C6 other tab panes hidden", await p.evaluate(() => document.getElementById("tmOv").style.display === "none"));
  await p.click('#tmTabs button[data-tmtab="overview"]'); await p.click('#tmTabs button[data-tmtab="contracts"]'); await p.waitForTimeout(500);
  check("C7 second visit uses the page's copy, one request", n === 1, n);
  await p.goto(BASE + "/?a=1#team-MIA-contracts"); await p.waitForTimeout(1500); mode = "err";
  await p.goto(BASE + "/?b=1#team-NYK-contracts"); await p.waitForTimeout(1500);
  const e = await p.evaluate(() => document.getElementById("tmContracts").textContent);
  check("C8 failure explains why and offers retry", /not available right now/.test(e) && /refused a request/.test(e) && await p.evaluate(() => !!document.querySelector("[data-ctretry]")));
  await p.setViewportSize({ width: 390, height: 800 }); mode = "ok"; await p.goto(BASE + "/?c=1#team-BOS-contracts"); await p.waitForTimeout(1500);
  check("C9 no sideways page scroll on a phone", await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  check("C10 no page errors", errs.length === 0, errs.join("|"));
  await b.close(); console.log(fails ? fails + " FAILED" : "ALL PASSED"); process.exit(fails ? 1 : 0);
})();
