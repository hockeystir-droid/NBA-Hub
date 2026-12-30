const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:1100,height:1100}});const errs=[];p.on('pageerror',e=>errs.push(e.message));
let f=0;const ok=(n,c,x)=>{console.log((c?'PASS ':'FAIL ')+n+(c?'':' '+(x||'')));if(!c)f++};
await p.goto('http://localhost:8765/#games-tmpath');await p.waitForTimeout(2500);
await p.click('button[data-gmmode="practice"]');await p.waitForTimeout(1200);
ok('T1 the game loads a start and a goal',await p.evaluate(()=>TP.st==="ready"&&TP.A&&TP.B&&TP.A!==TP.B&&TP.par>=2),await p.evaluate(()=>JSON.stringify({st:TP.st,par:TP.par})));
ok('T2 the hub lists the game',await p.evaluate(()=>GM_LIST.some(g=>g.id==="tmpath")));
// a wrong name (not a teammate) costs a point and says why
const bad=await p.evaluate(()=>{const last=TP.chain[0];const nb=tpNb(last);const x=TP.D.norm.find(q=>!nb.has(q.id)&&q.id!==last&&q.id!==TP.B);return x.id});
await p.fill('#tpIn',await p.evaluate(id=>tpN(id),bad));await p.waitForTimeout(150);
await p.click(`#tpOpts button[data-tppick="${bad}"]`);await p.waitForTimeout(200);
ok('T3 a non-teammate is refused with a reason',await p.evaluate(()=>TP.miss===1&&/never shared a team/.test(document.querySelector('.grmsg').textContent)&&TP.chain.length===1));
// hint, undo
await p.click('button[data-tphint]');await p.waitForTimeout(150);
ok('T4 a hint appears and costs a point',await p.evaluate(()=>TP.hints===1&&/good next player|finish/.test(document.querySelector(".tpHint").textContent)));
// play the shortest route by typing names
const route=await p.evaluate(()=>tpBfs(TP.A,TP.B));
for(const id of route.slice(1)){const nm=await p.evaluate(id=>tpN(id),id);await p.fill('#tpIn',nm);await p.waitForTimeout(100);await p.click(`#tpOpts button[data-tppick="${id}"]`);await p.waitForTimeout(150)}
ok('T5 following a shortest route wins',await p.evaluate(()=>TP.done&&TP.win&&TP.chain[TP.chain.length-1]===TP.B&&/Connected in/.test(document.querySelector('.whRes').textContent)));
ok('T6 every link on screen names the shared team and season',await p.evaluate(()=>document.querySelectorAll('.tpLk').length===TP.chain.length-1&&[...document.querySelectorAll('.tpLk')].every(e=>/[A-Z]{3} 20\d\d/.test(e.textContent))));
ok('T7 score reflects 1 hint and 1 wrong name',await p.evaluate(()=>/Score 8\/10/.test(document.querySelector('.whRes').textContent)),await p.evaluate(()=>document.querySelector('.whRes').textContent));
// give up shows the route
await p.click('button[data-gmnew]');await p.waitForTimeout(800);
await p.click('button[data-tpgive]');await p.waitForTimeout(200);
ok('T8 giving up reveals a shortest route',await p.evaluate(()=>TP.done&&!TP.win&&document.querySelectorAll('.tpChain').length===2));
ok('T9 no page errors',errs.length===0,errs.join('|'));
await b.close();process.exit(f?1:0)})();
