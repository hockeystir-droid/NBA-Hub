// Logos, mascot, avatars and the Last Game MVP banner, against the real backend. Run after seed.py with the server up.
const {JSDOM, VirtualConsole} = require("jsdom");
const fs = require("fs");
const BASE = "http://127.0.0.1:8765", FILE = process.argv[2] || "../../Celtics_Hub.html";
const sleep = ms => new Promise(r => setTimeout(r, ms));
let failed = 0;
const check = (name, ok, extra = "") => { console.log((ok ? "PASS " : "FAIL ") + name + (extra ? "  " + extra : "")); if (!ok) failed++; };
function open(html, url) {
  const errors = [], vc = new VirtualConsole();
  vc.on("jsdomError", e => errors.push((e.detail && e.detail.stack || e.message).split("\n")[0]));
  vc.on("error", (...a) => errors.push(a.join(" ").slice(0, 160)));
  const dom = new JSDOM(html, {runScripts: "dangerously", pretendToBeVisual: true, url, virtualConsole: vc,
    beforeParse(w) { w.fetch = (u, o) => fetch(u, o); w.scrollTo = () => {}; w.matchMedia = () => ({matches: false, addListener() {}, addEventListener() {}}); }});
  return {dom, w: dom.window, d: dom.window.document, errors};
}
const fire = (w, el, type) => el.dispatchEvent(new w.Event(type));

(async () => {
  const src = fs.readFileSync(FILE, "utf8");
  // ---------- live mode
  const {w, d, errors} = open(src.replace('const API=window.CELTICS_API||"";', `const API="${BASE}";`), BASE + "/");
  await sleep(2500);
  const home = await (await fetch(BASE + "/home")).json(), mvp = home.mvp;
  check("backend sends an mvp object", mvp && mvp.person_id && mvp.name && mvp.opp, JSON.stringify(mvp));

  // top bar
  const top = d.getElementById("topLogo");
  check("top bar shows the BOS logo (with the shamrock as fallback text)", top.querySelector("img").src === `${BASE}/static/logos/BOS.svg` && top.textContent.includes("☘"));
  // hero + banner
  const ban = d.getElementById("mvpBanner");
  check("MVP banner is shown", ban.style.display !== "none" && /LAST GAME MVP · VS/i.test(ban.textContent), ban.textContent.replace(/\s+/g, " ").slice(0, 90));
  check("banner kicker/name/stats match /home", ban.textContent.includes(`VS ${mvp.opp}`) && ban.textContent.includes(mvp.name) &&
        ban.textContent.includes(`${mvp.pts} PTS`) && ban.textContent.includes(`${mvp.reb} REB`) && ban.textContent.includes(`${mvp.ast} AST`));
  const logo = ban.querySelector(".tlogo img"), av = ban.querySelector(".av2 img");
  check("banner shows the team logo and points at the avatar URL", logo && logo.src === `${BASE}/static/logos/BOS.svg` && ban.querySelector(".tlogo").title === "BOS" && !ban.querySelector(".tmasc") && av.src === `${BASE}/static/avatars/${mvp.person_id}.png`);
  fire(w, logo, "error");
  check("missing logo falls back to the team abbreviation", !ban.querySelector(".tlogo img") && ban.querySelector(".tlogo b").textContent === "BOS");
  const ini = ban.querySelector(".av2 span"); fire(w, av, "load");
  check("loaded avatar hides the initials", ini.style.visibility === "hidden");
  const av2 = d.querySelector("#leaders .av2 img"), card = av2.parentNode; fire(w, av2, "error");
  check("missing avatar is removed, initials stay", !av2.isConnected && card.querySelector("span").textContent.length > 0 && card.querySelector("span").style.visibility !== "hidden");
  const logoImg = d.querySelector("#hero .tlogo img"); fire(w, logoImg, "error");
  check("missing logo is removed, abbreviation stays", !logoImg.isConnected && d.querySelector("#hero .tlogo b").textContent === "BOS");
  check("hero shows two team logos", d.querySelectorAll("#hero .tlogo").length === 2);
  check("4 leaders have avatars", d.querySelectorAll("#leaders .leader .av2").length === 4);
  check("recent games show opponent logos", d.querySelectorAll("#recent .chip .tlogo").length >= 5 && /^[A-Z]{3}$/.test(d.querySelector("#recent .chip .tlogo").title));
  check("upcoming games show opponent logos", d.querySelectorAll("#next .row .tlogo").length === 2, [...d.querySelectorAll("#next .row .tlogo")].map(x => x.title).join(","));
  // the asset URLs the page builds really resolve on the backend
  const ok = await fetch(`${BASE}/static/logos/BOS.svg`), gone = await fetch(`${BASE}/static/avatars/99999.png`);
  check("backend serves the URLs the page builds (200 / clean 404)", ok.status === 200 && gone.status === 404);

  // banner opens the player
  ban.dispatchEvent(new w.MouseEvent("click", {bubbles: true}));
  check("tapping the banner opens the MVP's player page", w.location.hash === `#player-${mvp.person_id}`, w.location.hash);
  await sleep(300);
  const ph = d.getElementById("pHead");
  check("player header has avatar and MVP badge", ph.querySelector(".av2") && ph.querySelector(".mvpb") && ph.querySelector(".av2").style.getPropertyValue("--s") === "72px");
  const other = [...Array(10).keys()].map(i => i + 1).find(i => i !== mvp.person_id); w.location.hash = `#player-${other}`; await sleep(300);
  check("other players get an avatar but no MVP badge", d.getElementById("pHead").querySelector(".av2") && !d.getElementById("pHead").querySelector(".mvpb"));

  // stats table
  w.location.hash = "#stats"; await sleep(400);
  const badges = d.querySelectorAll("#stTbl .mvpb");
  check("stats table marks exactly the MVP", badges.length === 1 && badges[0].closest("tr").dataset.pid === String(mvp.person_id));
  check("stats rows carry 32px avatar thumbnails", d.querySelectorAll("#stTbl td.pl .thumb .av2").length === 10 && d.querySelector("#stTbl .thumb .av2").style.getPropertyValue("--s") === "32px");

  // compare
  w.location.hash = `#compare-${mvp.person_id}-${other}`; await sleep(400);
  const ch = d.getElementById("cmpHead");
  check("compare header: two avatars, MVP badge on the right player", ch.querySelectorAll(".av2").length === 2 && ch.querySelectorAll(".mvpb").length === 1 &&
        ch.querySelector(".av2 img").src.endsWith(`/avatars/${mvp.person_id}.png`));

  // game view
  w.location.hash = `#game-${mvp.game_id}`; await sleep(600);
  const gh = d.getElementById("gHead");
  check("game scoreboard shows both team logos", gh.querySelectorAll(".gscore .tlogo").length === 2 && gh.querySelectorAll(".gscore .tlogo")[1].title === mvp.opp, gh.textContent.replace(/\s+/g, " ").slice(0, 60));

  // filter pills
  w.location.hash = "#stats"; await sleep(200);
  w.eval('GF.opp.add("MIA");recompute();renderFbar()');
  const chip = d.querySelector('#fChips .fchip[data-clear="opp"]');
  check("opponent filter chip carries a logo", chip && chip.querySelector(".tlogo") && chip.querySelector(".tlogo").title === "MIA");
  check("live mode: no script errors", errors.length === 0, errors.slice(0, 3).join(" | "));

  // ---------- demo mode (no backend, as when the file is opened directly)
  const demo = open(src, "http://localhost/");   // API stays ""
  await sleep(1500);
  const db = demo.d.getElementById("mvpBanner");
  check("demo mode: banner computed from the sample games", db.style.display !== "none" && /LAST GAME MVP/i.test(db.textContent), db.textContent.replace(/\s+/g, " ").slice(0, 80));
  check("demo mode: images point at /static (and fall back when absent)", demo.d.querySelector("#hero .tlogo img").getAttribute("src") === "/static/logos/BOS.svg" && demo.d.querySelectorAll(".tlogo b, .av2 span").length > 5);
  check("demo mode: no script errors", demo.errors.length === 0, demo.errors.slice(0, 3).join(" | "));

  console.log(failed ? `\n${failed} FAILED` : "\nALL PASSED");
  process.exit(failed ? 1 : 0);
})();
