const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:1300,height:1100}});const errs=[];p.on('pageerror',e=>errs.push(e.message));
let f=0;const ok=(n,c,x)=>{console.log((c?'PASS ':'FAIL ')+n+(c?'':' '+(x||'')));if(!c)f++};
await p.goto('http://localhost:8765/#stats');await p.waitForTimeout(3000);
await p.evaluate(()=>{ST2.who="team";ST2._whoDirty=true;ST2.fun="Off";ST2.fit="On";renderStats()});await p.waitForTimeout(500);
ok('F1 funnel is off at first',await p.evaluate(()=>!document.querySelector('#stScatter path[data-fun]')));
await p.evaluate(()=>document.querySelector('#stScatter button[data-s="fun"]').click());await p.waitForTimeout(400);
const r=await p.evaluate(()=>({u:!!document.querySelector('#stScatter path[data-fun=up]'),l:!!document.querySelector('#stScatter path[data-fun=lo]'),t:[...document.querySelectorAll('#stScatter .funEq')].map(t=>t.textContent)}));
ok('F2 funnel draws an upper and a lower curve',r.u&&r.l,JSON.stringify(r));
ok('F3 each curve is named with its fit type and R\u00b2',r.t.length===2&&/Upper average \([a-z]+\) \u2013 [\w ()\/]+: .* R\u00b2 = /.test(r.t[0])&&/Lower average/.test(r.t[1]),JSON.stringify(r.t));
await p.screenshot({path:'/tmp/claude-0/s/522987828929/scratchpad/funnel.png',clip:{x:0,y:0,width:1300,height:1100}});
const m=await p.evaluate(()=>{let seed=7;const R=()=>(seed=(seed*16807)%2147483647)/2147483647;const pts=[];for(let i=0;i<300;i++){const x=1+R()*9,mid=2+8/x,w=.15*mid+.2;pts.push([x,mid+(R()*2-1)*w*2])}const e=envFit(pts);return e&&[e.up.type,e.lo.type,e.up.r2>.9,e.lo.r2>.9]});
ok('F4 a 1/x-shaped funnel is traced with a curve, not a straight line',m&&m[0]!=='straight line'&&m[2]&&m[3],JSON.stringify(m));
const lin=await p.evaluate(()=>{let seed=3;const R=()=>(seed=(seed*16807)%2147483647)/2147483647;const pts=[];for(let i=0;i<200;i++){const x=R()*10;pts.push([x,3+2*x+(R()-.5)*2])}const e=envFit(pts);return e&&e.up.type});
ok('F4b a straight band keeps straight lines',lin==='straight line',lin);
await p.evaluate(()=>{ST2.fun="Off";ST2.curve="Off";ST2.funl="Off";renderStats()});await p.waitForTimeout(300);
for(const [k,sel,lab] of [['curve','#stScatter path[data-curve]','best curve'],['funl','#stScatter path[data-fmode=line]','line funnel'],['fun','#stScatter path[data-fmode=curve]','curve funnel']]){
 await p.evaluate(k=>document.querySelector('#stScatter button[data-s="'+k+'"]').click(),k);await p.waitForTimeout(300);
 ok('F6 '+lab+' draws',await p.evaluate(s=>!!document.querySelector(s),sel));
}
ok('F7 all three equations are listed under the graph',await p.evaluate(()=>document.querySelectorAll('#stScatter .fitEqT').length)>=4);
ok('F8 the best curve is labelled with its type and R\u00b2',await p.evaluate(()=>/Best curve \u2013 .*R\u00b2 = /.test(document.querySelector('#stScatter .curveEq').textContent)));
ok('F5 no page errors',errs.length===0,errs.join('|'));
await b.close();process.exit(f?1:0)})();
