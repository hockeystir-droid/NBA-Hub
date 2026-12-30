const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:1300,height:1000}});const errs=[];p.on('pageerror',e=>errs.push(e.message));
let f=0;const ok=(n,c,x)=>{console.log((c?'PASS ':'FAIL ')+n+(c?'':' '+(x||'')));if(!c)f++};
await p.goto('http://localhost:8765/#stats');await p.waitForTimeout(3000);
await p.evaluate(()=>{localStorage.removeItem('celticsHub.trend');ST2.who="team";ST2._whoDirty=true;renderStats()});
// bubbles and game log through the Visuals tab
for(const [v,key,tab] of [['bubbles','bubbles','Roster'],['log','log','Trends']]){
 await p.evaluate(([v,tab])=>{ST2.tab=tab;ST2.v=v;renderStats()},[v,tab]);await p.waitForTimeout(500);
 const has=await p.locator(`#stViz [data-trend="${key}"]`).count();
 ok(`T-${key}a a trend line button is on the graph`,has===1);if(!has)continue;
 ok(`T-${key}b the line is off at first`,await p.evaluate(()=>!document.querySelector('#stViz line[data-fit]')));
 await p.locator(`#stViz [data-trend="${key}"]`).click();await p.waitForTimeout(400);
 ok(`T-${key}c turning it on draws a line and an equation`,await p.evaluate(()=>!!document.querySelector('#stViz line[data-fit]')&&/R\u00b2/.test(document.querySelector('#stViz .fitEqT').textContent)));
 const pt=await p.evaluate(()=>{const l=document.querySelector('#stViz line[data-fit]'),s=l.ownerSVGElement,m=s.getScreenCTM(),P=(f)=>{const q=s.createSVGPoint();q.x=+l.getAttribute('x1')*(1-f)+ +l.getAttribute('x2')*f;q.y=+l.getAttribute('y1')*(1-f)+ +l.getAttribute('y2')*f;const r=q.matrixTransform(m);return[r.x,r.y]};return[P(.3),P(.6)]});
 await p.mouse.move(pt[0][0],pt[0][1]);await p.mouse.move(pt[1][0],pt[1][1]);await p.waitForTimeout(150);
 ok(`T-${key}d hovering shows coordinates`,await p.evaluate(()=>{const h=document.querySelector('#stViz .fitHov');return h&&h.style.display!=='none'&&/\(on the line\)/.test(h.textContent)}));
 await p.locator(`#stViz [data-trend="${key}"]`).click();await p.waitForTimeout(300);
 ok(`T-${key}e off again removes it`,await p.evaluate(()=>!document.querySelector('#stViz line[data-fit]')));
}
// game log: any number of players, each a different colour
await p.evaluate(()=>{ST2.tab="Trends";ST2.v="log";renderStats()});await p.waitForTimeout(400);
const n=await p.locator('#stViz [data-vpick]').count();
for(let i=0;i<Math.min(8,n);i++){const bt=p.locator('#stViz [data-vpick]:not(.on)').first();if(await bt.count())await bt.click();await p.waitForTimeout(150)}
const cols=await p.evaluate(()=>[...document.querySelectorAll('#stViz [data-roll]')].map(e=>e.getAttribute('stroke')));
ok('T-log-many picks beyond 3 stay selected, each with its own colour',cols.length>=6&&new Set(cols).size===cols.length,JSON.stringify(cols));
// options menu
ok('T-opt1 the graph has a Graph options menu holding its settings',await p.evaluate(()=>!!document.querySelector('#stViz details.gopt select')));
await p.locator('#stViz details.gopt summary').first().click();await p.waitForTimeout(200);
ok('T-opt2 it hides',await p.evaluate(()=>!document.querySelector('#stViz details.gopt').open));
await p.reload();await p.waitForTimeout(2500);
await p.evaluate(()=>{ST2.tab="Trends";ST2.v="log";renderStats()});await p.waitForTimeout(500);
ok('T-opt3 hidden state is remembered',await p.evaluate(()=>!document.querySelector('#stViz details.gopt').open));
ok('T-err no page errors',errs.length===0,errs.join('|'));
await b.close();process.exit(f?1:0)})();
