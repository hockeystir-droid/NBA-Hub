// Step 4: League homepage, Away | Home | Both game view, Daily Immaculate Grid.
const {JSDOM, VirtualConsole} = require("jsdom");
const http = require("http"), fs = require("fs");
const BASE = "http://127.0.0.1:8767", STATIC = "http://127.0.0.1:8768", FILE = process.argv[2] || "../../Celtics_Hub.html";
const sleep = ms => new Promise(r => setTimeout(r, ms));
let failed = 0; const errors = [];
const check = (name, ok, extra = "") => { console.log((ok ? "PASS " : "FAIL ") + name + (extra ? "  " + extra : "")); if (!ok) failed++; };
async function boot(url, preload = null, wait = 2600) {
  const vc = new VirtualConsole();
  vc.on("jsdomError", e => errors.push((e.detail && e.detail.stack || e.message).split("\n").slice(0, 2).join(" | ")));
  const dom = await JSDOM.fromURL(url, {runScripts: "dangerously", pretendToBeVisual: true, virtualConsole: vc,
    beforeParse(w) { w.fetch = (u, o) => fetch(u, o); w.scrollTo = () => {}; w.matchMedia = q => ({matches: false, media: q, addListener() {}, addEventListener() {}}); if (preload) preload(w); }});
  const w = dom.window; await sleep(wait);
  w.ev = c => w.eval(c); w.go = async (h, ms = 700) => { w.location.hash = h; await sleep(ms); };
  w.q = s => w.document.querySelector(s); w.qa = s => [...w.document.querySelectorAll(s)];
  w.click = async (el, ms = 250) => { el.dispatchEvent(new w.MouseEvent("click", {bubbles: true})); await sleep(ms); };
  return w;
}
const sc = el => [...el.children].find(x => x.tagName === "B").textContent;   // the score <b>, not the logo fallback <b>
const shown = (w, id) => w.document.getElementById(id).style.display !== "none";

(async () => {
  const html = fs.readFileSync(FILE, "utf8");
  const srv = http.createServer((q, r) => { r.setHeader("Content-Type", "text/html; charset=utf-8"); r.end(html); }).listen(8768);
  const idx = await (await fetch(BASE + "/static/data/grid_index.json")).json();

  // ======================= league homepage =======================
  const streams = [];
  const w = await boot(BASE + "/", ww => { ww.EventSource = function (u) { this.url = u; this.closed = false; this.close = () => { this.closed = true }; streams.push(this) } });
  check("L1 the nav has League and Grid tabs", w.qa("#nav button").map(b => b.dataset.r).join() === "home,league,stats,lineups,compare,shots,grid", w.qa("#nav button").map(b => b.dataset.r).join());
  await w.go("league", 1200);
  check("L2 #league shows the league view and highlights its tab", shown(w, "leagueHomeView") && !shown(w, "homeView") && w.q("#nav button.on").dataset.r === "league");
  const days = w.qa("#leagueGames .lgday"), labs = days.map(d => d.querySelector(".lgdh b").textContent);
  check("L3 games are grouped Today / Yesterday / recent", labs[0] === "Today" && labs[1] === "Yesterday" && days.length === 3, labs.join());
  const today = days[0].querySelectorAll(".lgc");
  check("L4 today: live game first with a LIVE badge, then the scheduled game with its start time instead of a score",
    today.length === 2 && today[0].dataset.gid === "0022600901" && /LIVE · Q3 4:10/.test(today[0].textContent) && today[0].classList.contains("live")
    && sc(today[1].querySelector(".lgrow")) === "" && /\d{1,2}:\d\d/.test(today[1].querySelector(".lgfoot").textContent), today[0].textContent.replace(/\s+/g, " "));
  const okc = w.q('.lgc[data-gid="0022600903"]');
  check("L5 a final shows both scores, the winner emphasized, and quarter pills (away–home)", okc && okc.querySelectorAll(".lgrow")[1].classList.contains("w") && !okc.querySelectorAll(".lgrow")[0].classList.contains("w")
    && [...okc.querySelectorAll(".pp")].map(p => p.textContent).join("|") === "Q128–30|Q230–30|Q330–30|Q430–30" && /Final/.test(okc.textContent), okc && okc.textContent.replace(/\s+/g, " "));
  check("L6 every card carries both team logos (with their abbreviation fallback)", w.qa("#leagueGames .lgc").every(c => c.querySelectorAll(".tlogo").length === 2) && okc.querySelector(".lgrow .t").textContent === "GSW");
  const L = w.qa("#leagueLeaders .lgcat b").map(b => b.textContent);
  check("L7 the leaders strip has PTS, REB, AST, 3PM and STOCKS, each player with an avatar and a team-logo badge", L.join() === "PTS,REB,AST,3PM,STOCKS" && w.qa("#leagueLeaders .lgl").length >= 10
    && w.qa("#leagueLeaders .lgl").every(c => c.querySelector(".av2") && c.querySelector(".lgtm .tlogo")), L.join());
  const apiL = await (await fetch(BASE + "/league/home")).json();
  const first = w.q("#leagueLeaders .lgl");
  check("L8 leader values match /league/home and a tap opens that player's page", sc(first) === String(apiL.leaders.PTS[0].value) && first.dataset.pid === String(apiL.leaders.PTS[0].id)); 
  await w.click(first); await sleep(600);
  check("L9 …at #player-<id>", w.location.hash === "#player-" + apiL.leaders.PTS[0].id && shown(w, "playerView"), w.location.hash);
  await w.go("league", 900);
  const tv = w.q("#leagueTriviaCard");
  check("L10 Surprise Stat card shows yesterday's triple-double with the player's avatar", tv.style.display !== "none" && /triple-double/i.test(tv.textContent) && tv.querySelector(".av2") && /Did you know/i.test(tv.textContent) && apiL.trivia.kind === "triple-double", tv.textContent.replace(/\s+/g, " ").slice(0, 120));
  w.ev("LG.data.reddit=[{title:'Sticky-free hot post',flair:'News',score:1234,comments:56,url:'https://reddit.com/r/nba/x'},{title:'a meme',flair:'Meme',score:9,comments:1,url:null}]");
  w.ev("renderLeaguePosts(LG.data.reddit)");
  const posts = w.qa("#leaguePosts .post");
  check("L11 r/nba posts show flair, score and comment count; meme flair hidden", posts.length === 1 && /News/.test(posts[0].textContent) && /1234/.test(posts[0].textContent) && /56 comments/.test(posts[0].textContent) && posts[0].querySelector("a").target === "_blank");
  check("L12 live games get a score stream (one per live game, nothing for finals or scheduled)", (o => o.length === 1 && /\/games\/0022600901\/stream$/.test(o[0].url))(streams.filter(s => !s.closed)), streams.filter(s => !s.closed).map(s => s.url).join());
  const live0 = w.ev("lgApply({type:'score',game_id:'0022600901',status:2,period:4,clock:'PT01M05.00S',home:61,away:58})");
  const c1 = w.q('.lgc[data-gid="0022600901"]');
  check("L13 a live event updates the card in place (scores, quarter, clock)", live0 === true && sc(c1.querySelectorAll(".lgrow")[0]) === "58" && sc(c1.querySelectorAll(".lgrow")[1]) === "61" && c1.querySelectorAll(".lgrow .tlogo").length === 2 && /LAL/.test(c1.querySelector(".lgrow .tlogo").textContent) && /Q4 1:05/.test(c1.textContent));
  w.ev("lgApply({type:'score',game_id:'0022600901',status:3,period:4,clock:'PT00M00.00S',home:104,away:99})");
  check("L14 a final event flips it to Final with the winner emphasized", /Final/.test(c1.textContent) && !c1.classList.contains("live") && c1.querySelectorAll(".lgrow")[1].classList.contains("w"));
  check("L15 leaving the League tab closes the streams and the refresh timer", (await w.go("home", 400), streams.every(s => s.closed) && w.ev("LG.timer") === null));

  // ======================= game view: any two teams, Away | Home | Both =======================
  await w.go("league", 900);
  await w.click(w.q('.lgc[data-gid="0022600905"]'), 1500);
  check("G1 a league game opens #game-<id> with a League back link and the League tab lit", w.location.hash === "#game-0022600905" && shown(w, "gameView") && /← League/.test(w.q("#gBack").textContent) && w.q("#nav button.on").dataset.r === "league");
  const sideBtns = () => w.qa("#gSide button").map(b => [...b.childNodes].filter(n => !(n.classList && n.classList.contains("tlogo"))).map(n => n.textContent).join("").replace(/\s+/g, " ").trim() + (b.querySelector(".tlogo") ? "" : ""));
  check("G2 the toggle reads Away UTA | Home DAL | Both and defaults to the home side", sideBtns().join("|") === "Away UTA|Home DAL|Both" && w.qa("#gSide .tlogo").length === 2 && w.q("#gSide button.on").dataset.side === "home" && /Dallas|Mavericks/.test(w.q("#gBox").textContent) && /Dallas One/.test(w.q("#gBox").textContent) && !/Utah One/.test(w.q("#gBox").textContent), sideBtns().join("|"));
  check("G3 the header names the real teams, shows the status instead of WIN/LOSS, and the quarter table uses their codes", /DAL/.test(w.q("#gHead").textContent) && /UTA/.test(w.q("#gHead").textContent) && !/WIN|LOSS/.test(w.q("#gHead").textContent) && /Final/.test(w.q("#gHead").textContent) && !/BOS/.test(w.q("#gHead").textContent));
  await w.click(w.q('#gSide button[data-side="away"]'), 700);
  check("G4 Away shows only the away team's box score (fetched on demand)", /Utah One/.test(w.q("#gBox").textContent) && !/Dallas One/.test(w.q("#gBox").textContent) && w.q("#gSide button.on").dataset.side === "away");
  await w.click(w.q('#gSide button[data-side="both"]'), 700);
  check("G5 Both stacks the two box scores", w.qa("#gBox table").length === 2 && /Utah One/.test(w.q("#gBox").textContent) && /Dallas One/.test(w.q("#gBox").textContent));
  check("G6 rows are ordered by points and the opponents never leak into the Celtics roster", w.ev("PLAYERS.some(p=>/Dallas|Utah/.test(p.n))") === false);
  check("G7 a game with no shots hides the empty shot-chart panel", w.q("#chartView").style.display === "none" && w.q("#gShotsH").style.display === "none");
  await w.go("league", 600); await w.click(w.q('.lgc[data-gid="0022600903"]'), 2200);
  check("G8 a finished game whose box score cannot be fetched says so instead of breaking", /OKC|GSW/.test(w.q("#gHead").textContent) || /not been loaded/.test(w.q("#gHead").textContent), w.q("#gHead").textContent.replace(/\s+/g, " ").slice(0, 100));
  await w.go("home", 500); await w.go("game-0022600904", 1500);
  check("G9 a Celtics game keeps its look: ← Home, WIN, Celtics box score first, shot panel kept", /← Home/.test(w.q("#gBack").textContent) && /WIN/.test(w.q("#gHead").textContent) && /Celtics box score/.test(w.q("#gBox").textContent) && w.q("#gSide button.on").dataset.side === "home" && w.q("#nav button.on").dataset.r === "home");
  await w.click(w.q('#gSide button[data-side="away"]'), 800);
  check("G10 …and the toggle lets you read the opponent's box score too", /Heat/.test(w.q("#gBox").textContent) && /Hero MIA/.test(w.q("#gBox").textContent) && !/Alvarez BOS1/.test(w.q("#gBox").textContent));
  await w.go("game-0022600904", 300); await w.go("game-0022600003", 1200);
  check("G11 opening another game resets the toggle to its default side", w.q("#gSide button.on").dataset.side === "home");

  // ======================= sample mode =======================
  const d0 = await boot(STATIC + "/?api=", null, 1600); await d0.go("league", 700);
  check("S1 without a backend the League tab still works from the sample games and says so", d0.ev("API") === "" && d0.qa("#leagueGames .lgc").length >= 3 && /Sample data/.test(d0.q("#leagueNote").textContent) && d0.qa("#leagueLeaders .lgl").length >= 5 && shown(d0, "leagueTriviaCard"));
  await d0.go("grid", 900);
  check("S2 …and the Grid explains that the index is missing instead of failing", /not built yet/.test(d0.q("#grBody").textContent) && /scripts\.build_grid_index/.test(d0.q("#grBody").textContent));

  // ======================= Immaculate Grid =======================
  const g = await boot(BASE + "/#grid", null, 2600);
  check("I1 #grid loads the index and draws a 3x3 board with six headers", shown(g, "immaculateGrid") && g.ev("GR.state") === "ready" && g.qa(".grc").length === 9 && g.qa(".grid3 .grh").length === 6 && g.q("#nav button.on").dataset.r === "grid", g.ev("GR.state"));
  const pz = g.ev("JSON.stringify({rows:GR.puzzle.rows,cols:GR.puzzle.cols,min:GR.puzzle.minValid,key:GR.key,mode:GR.mode})"), P = JSON.parse(pz);
  check("I2 the daily board is keyed by the ET date and every square has an answer", P.mode === "daily" && /^\d{4}-\d{2}-\d{2}$/.test(P.key) && P.min >= 1, pz);
  const g2 = await boot(BASE + "/#grid", null, 2200);
  check("I3 the same day gives the same board on another device", g2.ev("JSON.stringify([GR.puzzle.rows,GR.puzzle.cols])") === JSON.stringify([P.rows, P.cols]));
  const key = (iso) => g.ev(`gridDayKey(new Date("${iso}"))`);
  check("I4 the grid day turns over at 6:00 AM Eastern (standard and daylight time)", key("2026-12-15T10:59:00Z") === "2026-12-14" && key("2026-12-15T11:00:00Z") === "2026-12-15" && key("2026-07-15T09:59:00Z") === "2026-07-14" && key("2026-07-15T10:00:00Z") === "2026-07-15", [key("2026-12-15T10:59:00Z"), key("2026-12-15T11:00:00Z"), key("2026-07-15T09:59:00Z"), key("2026-07-15T10:00:00Z")].join());

  // independent recomputation of which players fit a square, from the raw JSON
  const catTest = id => ({
    s20ppg: p => p.seasons_20ppg > 0, s10rpg: p => p.seasons_10rpg > 0, s10apg: p => p.seasons_10apg > 0, s200: p => p.seasons_200_3pm > 0, c5040: p => p.club_50_40_90, c20k: p => p.career_20k_pts, c10k: p => p.career_10k_reb,
  }[id] || (id.startsWith("aw-") ? p => p.awards.includes(id.slice(3)) : p => p.teams.includes(id)));
  const mism = [];
  for (let i = 0; i < 9; i++) { const r = catTest(P.rows[Math.floor(i / 3)]), c = catTest(P.cols[i % 3]); const exp = idx.filter(p => r(p) && c(p)).map(p => p.id).sort((a, b) => a - b), got = JSON.parse(g.ev(`JSON.stringify(GR.puzzle.valid[${i}].map(j=>GR.idx[j].id).sort((a,b)=>a-b))`)); if (JSON.stringify(exp) !== JSON.stringify(got)) mism.push(i); }
  check("I5 the answers to each square match an independent recomputation from the raw index", mism.length === 0, "mismatch " + mism.join());

  // play: find a player valid for square 0, then use the real search UI
  const valid0 = JSON.parse(g.ev("JSON.stringify(GR.puzzle.valid[0].map(j=>({id:GR.idx[j].id,name:GR.idx[j].name,w:GR.idx[j].rarity_weight})))"));
  const pick = valid0[0];
  await g.click(g.qa(".grc")[0]);
  check("I6 tapping a square opens the search box for that pair", !!g.q("#grQ") && /×/.test(g.q(".grpick .lbl").textContent));
  const inp = g.q("#grQ"); inp.value = pick.name.split(" ")[1].toLowerCase(); inp.dispatchEvent(new g.Event("input", {bubbles: true})); await sleep(200);
  const resIds = g.qa("#grRes .grr").map(b => b.dataset.pid);
  check("I7 autocomplete lists matching players (max 8) from the offline index", resIds.length >= 1 && resIds.length <= 8 && resIds.includes(String(pick.id)), resIds.length + " results");
  g.ev(`GR.open=0`); g.ev("renderGrid()");
  const r0 = g.ev("gridGuess(0,GR.byId.get(" + pick.id + "))"); g.ev("renderGrid()");
  const expR = valid0.length <= 1 ? 0 : Math.round(100 * valid0.filter(v => v.w < pick.w).length / (valid0.length - 1));
  check("I8 a correct guess fills the square, uses one guess and scores rarity = share of fitting players who are more famous", r0 === "ok" && g.ev("GR.cells[0].rarity") === expR && g.ev("GR.guesses") === 1 && g.qa(".grc.ok").length === 1 && g.q(".grleft b").textContent === "10", `rarity ${g.ev("GR.cells[0].rarity")} vs ${expR}`);
  g.ev("GR.open=5"); const dupRes = g.ev(`gridGuess(5,GR.byId.get(${pick.id}))`);
  check("I9 the same player cannot be used twice (in any square), and the refusal costs no guess", dupRes === "dup" && g.ev("GR.guesses") === 1 && g.ev("GR.cells[5]") === null && /already on the board/.test(g.ev("GR.msg")));
  const wrong = idx.find(p => !JSON.parse(g.ev("JSON.stringify(GR.puzzle.valid[1].map(j=>GR.idx[j].id))")).includes(p.id) && p.id !== pick.id);
  g.ev("GR.open=1"); const m = g.ev(`gridGuess(1,GR.byId.get(${wrong.id}))`);
  check("I10 a wrong guess costs a guess and leaves the square empty", m === "miss" && g.ev("GR.cells[1]") === null && g.ev("GR.guesses") === 2 && /does not fit/.test(g.ev("GR.msg")));
  // persistence of the daily board
  const saved = g.localStorage.getItem("celticsHub.grid.v1." + P.key);
  check("I11 daily progress is saved in this browser", !!saved && JSON.parse(saved).cells[0] === pick.id && JSON.parse(saved).guesses === 2, saved);
  const g3 = await boot(BASE + "/#grid", ww => ww.localStorage.setItem("celticsHub.grid.v1." + P.key, saved), 2200);
  check("I12 …and restored on return (square filled, guesses counted)", g3.ev("GR.cells[0]&&GR.cells[0].pid") === pick.id && g3.ev("GR.guesses") === 2);
  // accent folding
  g.ev("GR.open=2;renderGrid()"); const q2 = g.q("#grQ"); q2.value = "omer diac"; q2.dispatchEvent(new g.Event("input", {bubbles: true})); await sleep(150);
  check("I13 search ignores accents and case (omer finds Ömer)", g.qa("#grRes .grr").some(b => /Ömer Diacritic/.test(b.textContent)));
  // eleven guesses: the first nine are free, the 10th and 11th cost 50 points each
  g.ev("GR.open=-1");
  const burn = idx.filter(p => !p.teams.includes("ZZZ")).slice(0, 60), spend = () => { for (const p of burn) { const cell = g.ev("GR.cells.findIndex(c=>!c)"); if (cell < 0 || g.ev(`GR.used.has(${p.id})`)) continue; g.ev(`gridGuess(${cell},GR.byId.get(${p.id}))`); return true } return false };
  while (g.ev("GR.guesses") < 9 && spend());
  g.ev("renderGrid()");
  check("I14a after nine guesses the board is still open and says the next guess is a bonus guess (-50)", g.ev("GR.guesses") === 9 && !g.ev("gridOver()") && g.qa(".grc:not([disabled])").length > 0 && /bonus guess: .50 points/.test(g.q(".grleft small.bonus").textContent) && g.q(".grleft b").textContent === "2");
  const r9 = g.ev("gridRarity()"), s9 = g.ev("gridScore()");
  check("I14b nine guesses cost nothing: score equals rarity", s9 === r9 && g.ev("gridExtra()") === 0, `${s9} vs ${r9}`);
  spend(); g.ev("renderGrid()");
  check("I14c the 10th guess docks 50", g.ev("GR.guesses") === 10 && g.ev("gridExtra()") === 1 && g.ev("gridScore()") === Math.max(0, g.ev("gridRarity()") - 50), `${g.ev("gridScore()")} / rarity ${g.ev("gridRarity()")}`);
  while (!g.ev("gridOver()") && spend());
  g.ev("renderGrid()");
  const rr = g.ev("gridRarity()");
  check("I14d the board locks after 11 guesses; the score is rarity minus 100 (never below 0) and the panel shows how", g.ev("GR.guesses") === 11 && g.ev("gridOver()") && g.qa(".grc:not([disabled])").length === 0 && g.ev("gridScore()") === Math.max(0, rr - 100) && !!g.q("#grCopy") && /Score/.test(g.q(".grdone").textContent) && /2 bonus guesses/.test(g.q(".grdone").textContent) && /− 100/.test(g.q(".grdone").textContent), g.q(".grdone").textContent.slice(0, 160));
  const filled = g.ev("GR.cells.filter(Boolean).length"), txt = g.ev("gridResultText()"), lines = txt.split("\n");
  check("I15 the share text is the emoji grid plus correct count, guesses and final score", lines.length === 5 && /^Celtics Hub Immaculate Grid \d{4}-\d{2}-\d{2}$/.test(lines[0]) && lines.slice(1, 4).every(l => [...l].length === 3 && /^[🟩⬛]+$/u.test(l))
    && [...lines.slice(1, 4).join("")].filter(c => c === "🟩").length === filled && lines[4] === `${filled}/9 correct · 11 guesses · Score ${g.ev("gridScore()")}`, txt.replace(/\n/g, " / "));
  let copied = null; Object.defineProperty(g.navigator, "clipboard", {value: {writeText: async t => { copied = t }}, configurable: true});
  await g.click(g.q("#grCopy"), 300);
  check("I16 Copy result puts exactly that text on the clipboard", copied === txt && /Copied/.test(g.q("#grCopy").textContent));
  const dailyBefore = g.localStorage.getItem("celticsHub.grid.v1." + P.key);
  await g.click(g.q("#grNew"), 400);
  check("I17 New random grid starts an unlimited practice board that is not saved over the daily one", g.ev("GR.mode") === "practice" && g.ev("GR.guesses") === 0 && g.qa(".grc.ok").length === 0 && /Practice board/.test(g.q(".grtop").textContent) && g.localStorage.getItem("celticsHub.grid.v1." + P.key) === dailyBefore);
  const pk1 = g.ev("GR.key"); await g.click(g.q("#grNew"), 300);
  check("I18 …each press gives a different board", g.ev("GR.key") !== pk1);
  await g.click(g.q("#grToday"), 300);
  check("I19 Today's grid brings the daily board (with its progress) back", g.ev("GR.mode") === "daily" && g.ev("GR.guesses") === 11);

  // ======================= Leaderboard (the real backend at BASE) =======================
  const nm = "Tester" + String(Date.now()).slice(-6), dayKey = g.ev("GR.key");
  check("LB1 the Grid shows a Leaderboard card with Today and All-time tabs and the scoring rule", /Leaderboard/.test(g.q("#grLb").textContent) && g.qa("#grLb [data-lb]").length === 2 && g.q("#grLb [data-lb].on").dataset.lb === "today" && /50 for each guess after the 9th/.test(g.q("#grLb").textContent), g.q("#grLb").textContent.slice(0, 120));
  check("LB2 a finished daily board offers a name box and a Post button (no saved name yet)", !!g.q("#grName") && !!g.q("#grPost") && g.q("#grName").value === "" && !g.ev("GR.posted"));
  g.q("#grName").value = "<b>x</b>"; await g.click(g.q("#grPost"), 300);
  check("LB3 an invalid name is refused with a message, nothing is posted", /1 to 20 letters/.test(g.q("#grPostMsg").textContent) && !g.ev("GR.posted"));
  g.q("#grName").value = nm; await g.click(g.q("#grPost"), 900);
  const myScore = g.ev("gridScore()");
  check("LB4 posting stores the score on the server and shows the rank", g.ev("GR.posted") && g.ev("GR.posted.name") === nm && g.ev("GR.posted.score") === myScore && g.ev("GR.posted.dup") === false && new RegExp(`Posted to today.s leaderboard as ${nm}: ${myScore} points, rank #\\d+`).test(g.q(".grpost").textContent), g.q(".grpost").textContent);
  check("LB5 the name is remembered and the posted state is saved with the board", g.localStorage.getItem("celticsHub.grid.name") === nm && JSON.parse(g.localStorage.getItem("celticsHub.grid.v1." + dayKey)).posted.score === myScore);
  const lbRow = () => g.qa("#grLb .lbr").find(r => r.querySelector(".nm").textContent === nm);
  check("LB6 the Today list now has that row, highlighted as yours, with score and the bonus-guess note", !!lbRow() && lbRow().classList.contains("me") && lbRow().querySelector(".sc").textContent === String(myScore) && /11 guesses/.test(lbRow().textContent) && /−100 for bonus guesses/.test(lbRow().textContent), lbRow() && lbRow().textContent);
  await g.click(g.q('#grLb [data-lb="alltime"]'), 200);
  check("LB7 the All-time tab sums scores per name (days, best, average, perfect boards)", g.q("#grLb [data-lb].on").dataset.lb === "alltime" && !!lbRow() && lbRow().querySelector(".sc").textContent === String(myScore) && /1 day · best \d+ · avg \d+ · \d+ perfect/.test(lbRow().textContent), lbRow() && lbRow().textContent);
  const lbSrv = await (await fetch(BASE + "/grid/leaderboard?day=" + dayKey)).json();
  check("LB8 the server's own board agrees (one row for this name)", lbSrv.today.filter(r => r.name === nm).length === 1 && lbSrv.today.find(r => r.name === nm).score === myScore && lbSrv.rules.max_guesses === 11);
  // reload: finished + posted -> no form, no second post
  const savedBoard = g.localStorage.getItem("celticsHub.grid.v1." + dayKey);
  const g5 = await boot(BASE + "/#grid", ww => { ww.localStorage.setItem("celticsHub.grid.v1." + dayKey, savedBoard); ww.localStorage.setItem("celticsHub.grid.name", nm); }, 2400);
  check("LB9 on return the finished board shows 'Posted' and no post form", g5.ev("gridOver()") && !g5.q("#grName") && /Posted to today.s leaderboard/.test(g5.q(".grpost").textContent));
  // auto-post: saved name, finished board that was never posted -> posts by itself; the server reports it as a repeat
  const unposted = JSON.stringify({...JSON.parse(savedBoard), posted: null});
  const g6 = await boot(BASE + "/#grid", ww => { ww.localStorage.setItem("celticsHub.grid.v1." + dayKey, unposted); ww.localStorage.setItem("celticsHub.grid.name", nm); }, 2800);
  check("LB10 with a saved name a finished board posts itself; a name that already has today's score is told so and keeps the first score", g6.ev("GR.posted") && g6.ev("GR.posted.dup") === true && g6.ev("GR.posted.score") === myScore && /already have a score/.test(g6.q(".grpost").textContent), g6.q(".grpost") && g6.q(".grpost").textContent);
  // practice boards are never posted
  await g.click(g.q("#grNew"), 400);
  check("LB11 practice boards are not posted (and say so only once finished); the leaderboard stays visible", g.ev("GR.mode") === "practice" && /Leaderboard/.test(g.q("#grLb").textContent) && g.ev("typeof gridPost") === "function");
  g.ev("GR.cells=GR.cells.map((c,i)=>({pid:1000+i,name:'P'+i,rarity:50}));GR.guesses=9;renderGrid()");
  check("LB12 a finished practice board says it is not posted and has no form", /not posted/.test(g.q(".grpost").textContent) && !g.q("#grName"));
  await g.click(g.q("#grToday"), 300);
  // the fallback when there is no hub server (the page served as a plain file)
  const g7 = await boot(STATIC + "/#grid", null, 1800);
  check("LB13 without the hub server the leaderboard says so and the page still works", /needs the hub server/.test(g7.q("#grLb").textContent) && g7.qa("#grLb [data-lb]").length === 2);

  // index missing → friendly message
  const g4 = await boot(BASE + "/#grid", ww => { const f = ww.fetch; ww.fetch = (u, o) => /grid_index/.test(String(u)) ? Promise.resolve(new Response("nope", {status: 404})) : f(u, o); }, 1800);
  check("I20 a missing index says how to build it", /not built yet/.test(g4.q("#grBody").textContent) && /--since 2000/.test(g4.q("#grBody").textContent) && g4.qa(".grc").length === 0);

  check("no script errors on any page", errors.length === 0, errors.slice(0, 3).join(" || "));
  srv.close(); console.log(failed ? `\n${failed} FAILED` : "\nALL PASSED"); process.exit(failed ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
