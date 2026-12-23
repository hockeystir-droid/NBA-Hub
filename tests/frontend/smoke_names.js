const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:1300,height:900}});const errs=[];p.on('pageerror',e=>errs.push(e.message));
let f=0;const ok=(n,c,x)=>{console.log((c?'PASS ':'FAIL ')+n+(c?'':' '+(x||'')));if(!c)f++};
await p.goto('http://localhost:8765/#game-0022600001');await p.waitForTimeout(3500);
const r=await p.evaluate(()=>({opp:pInfo(105).n,rp:rpName(105),ps:psNm(106),cache:Object.keys(NAMEC).length}));
ok('R1 opponent players resolve to names',!/^#/.test(r.opp||'#')&&!/^#/.test(r.rp)&&!/^#/.test(r.ps),JSON.stringify(r));
await p.evaluate(()=>{ncAdd(999,'Test Person')});ok('R2 cache lookup',await p.evaluate(()=>psNm(999)==='Test Person'&&pInfo(999).n==='Test Person'));
ok('no page errors '+errs.join('|'),errs.length===0);
await b.close();process.exit(f?1:0)})();
