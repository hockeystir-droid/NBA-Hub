// node smoke_showall.js : Stats page "Show all"
const { chromium } = require("playwright");
const BASE = "http://127.0.0.1:8765";
let fails = 0; const check = (n, ok, d = "") => { console.log((ok ? "PASS " : "FAIL ") + n + (d ? "  [" + d + "]" : "")); if (!ok) fails++; };
(async () => {
  const b = await chromium.launch(), errs = [], p = await (await b.newContext({ viewport: { width: 1300, height: 1000 } })).newPage();
  p.on("pageerror", e => errs.push(e.message));
  await p.goto(BASE + "/?sa=1#stats"); await p.waitForTimeout(2500);
  check("A1 Show all button exists, off by default", await p.evaluate(() => { const x = document.querySelector("button[data-stall]"); return !!x && x.getAttribute("aria-pressed") === "false" }));
  await p.evaluate(() => document.querySelector("button[data-stall]").click()); await p.waitForTimeout(900);
  check("A2 everything is visible: table, graph, scatter, charts, views", await p.evaluate(() => ["stTblCard", "stGraph", "stScatter", "stCharts", "stViz"].every(id => getComputedStyle(document.getElementById(id)).display !== "none")));
  check("A3 all sub-views stacked (compare, roster, trends, impact)", await p.evaluate(() => document.querySelectorAll("#stViz .stAllS").length === 15));
  check("A4 every chart view shown", await p.evaluate(() => document.querySelectorAll("#stCharts .cvPanel").length === SC_VIEWS.length));
  check("A5 persisted", await p.evaluate(() => localStorage.getItem("celticsHub.stAll") === "1"));
  await p.evaluate(() => document.querySelector('button[data-st="Roster"]').click()); await p.waitForTimeout(500);
  check("A6 clicking a tab leaves Show all", await p.evaluate(() => !ST2.all && document.querySelectorAll("#stViz .stAllS").length === 0));
  check("A7 no page errors", errs.length === 0, errs.join("|").slice(0, 300));
  await b.close(); process.exit(fails ? 1 : 0);
})();
