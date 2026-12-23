const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:1300,height:900}});const errs=[];p.on('pageerror',e=>errs.push(e.message));
let f=0;const ok=(n,c,x)=>{console.log((c?'PASS ':'FAIL ')+n+(c?'':' '+(x||'')));if(!c)f++};
await p.goto('http://localhost:8765/#league');await p.waitForTimeout(2500);
ok('K1 score card rows carry team color',await p.evaluate(()=>{document.body.insertAdjacentHTML('beforeend','<div id="kt">'+lgCard({game_id:'x',away:'MIA',home:'NYK',away_score:90,home_score:100,status:3})+'</div>');const r=[...document.querySelectorAll('#kt .lgrow')].map(e=>e.style.borderLeftColor);return r.length===2&&r[0]!==r[1]&&r.every(Boolean)}));
await p.goto('http://localhost:8765/?x=2#stats');await p.waitForTimeout(2000);await p.click('[data-stall]');await p.waitForTimeout(2500);
ok('K2 league dots in scatter use team colors',await p.evaluate(()=>{const c=[...document.querySelectorAll('#stScatter circle[data-pid]')].map(e=>e.style.fill);return new Set(c.filter(x=>x&&!/var/.test(x))).size>1}));
ok('no page errors '+errs.join('|'),errs.length===0);
await b.close();process.exit(f?1:0)})();
