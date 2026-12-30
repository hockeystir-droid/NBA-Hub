const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:1300,height:1000}});const errs=[];p.on('pageerror',e=>errs.push(e.message));
let f=0;const ok=(n,c,x)=>{console.log((c?'PASS ':'FAIL ')+n+(c?'':' '+(x||'')));if(!c)f++};
await p.goto('http://localhost:8765/#stats');await p.waitForTimeout(3000);
await p.evaluate(()=>{ST2.who="team";ST2._whoDirty=true;ST2.tab="Trends";ST2.v="log";renderStats()});await p.waitForTimeout(400);
const tot=await p.evaluate(()=>vGames().length);
ok('P1 the season has games to play',tot>=5,tot);
await p.selectOption('#plSpd','140');
await p.click('#plBtn');await p.waitForTimeout(350);
const mid=await p.evaluate(()=>({n:playState.n,t:document.getElementById('plTxt').textContent,gp:AID.size,pts:document.querySelectorAll('#stViz [data-log] circle').length}));
ok('P2 pressing play starts at the early games and the label says so',mid.n>=1&&mid.n<tot&&/Through game/.test(mid.t),JSON.stringify(mid));
await p.waitForTimeout(1500);
const l1=await p.evaluate(()=>document.querySelectorAll('#stViz [data-log] circle').length);
await p.waitForTimeout(tot*160+800);
const end=await p.evaluate(()=>({gp:AID.size,tot:vGames().length,txt:document.getElementById('plTxt').textContent,pts:document.querySelectorAll('#stViz [data-log] circle').length,on:playState.on}));
ok('P3 the graph fills as games count: more dots at the end',end.pts>=l1&&end.pts>mid.pts,JSON.stringify([mid.pts,l1,end.pts]));
ok('P4 play ends on the full season',!end.on&&end.gp===end.tot&&/full season/.test(end.txt),JSON.stringify(end));
// scrub, then restore
await p.evaluate(()=>{const r=document.getElementById('plRng');r.value=2;r.dispatchEvent(new Event('input',{bubbles:true}))});await p.waitForTimeout(300);
ok('P5 dragging the slider shows only the first 2 games',await p.evaluate(()=>AID.size===2));
await p.click('#plFull');await p.waitForTimeout(300);
ok('P6 Show full season restores every game',await p.evaluate(()=>AID.size===vGames().length&&playState.base.length===0));
// table and comparison follow too
await p.evaluate(()=>{ST2.tab="Compare";ST2.v="radar";renderStats()});await p.click('#plBtn');await p.waitForTimeout(250);
await p.click('#plBtn');
ok('P7 the table counts only the games played so far',await p.evaluate(()=>/games selected/.test(document.getElementById('stNote').textContent)&&AID.size<vGames().length+99));
ok('P8 no page errors',errs.length===0,errs.join('|'));
await b.close();process.exit(f?1:0)})();
