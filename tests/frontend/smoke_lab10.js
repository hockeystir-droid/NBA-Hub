const {chromium}=require('playwright');
const goV=async(p,v)=>{const g=await p.evaluate(v=>labGroupOf(v),v);await p.click(`#labCard [data-labg="${g}"]`);await p.waitForTimeout(150);await p.click(`#labCard [data-labv="${v}"]`);await p.waitForTimeout(500)};
(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:1300,height:950}});const errs=[];p.on('pageerror',e=>errs.push(e.message));
let f=0;const ok=(n,c,x)=>{console.log((c?'PASS ':'FAIL ')+n+(c?'':' '+(x||'')));if(!c)f++};
const prof=(pk)=>JSON.stringify({bio:{},regular:[[2008,19,10],[2009,20,13],[2010,21,17],[2011,22,22],[2012,23,25],[2013,24,27]].map(([y,a,pt],i)=>({season:y+'-'+String((y+1)%100).padStart(2,'0'),team:'BOS',age:a+pk,gp:70,min:30+i,pts:pt+pk,reb:5+i/2,ast:2+i/3,tov:2,ts:52+i})),playoffs:[]});
let n=0;await p.route('**/player/*/profile',r=>r.fulfill({contentType:'application/json',body:prof((n++)%3)}));
await p.goto('http://localhost:8765/#stats');await p.evaluate(()=>{try{localStorage.removeItem('celticsHub.who');localStorage.removeItem('celticsHub.lab')}catch(e){}});await p.reload();await p.waitForTimeout(3000);
for(const i of [0,1]){await p.click('#whoAdd');await p.waitForTimeout(250);await p.locator('#whoDD button[data-di]').first().click();await p.waitForTimeout(500)}
const cnt=s=>p.locator('#labCard '+s).count();
await goV(p,'duel');ok('N1 duel: a tug-of-war bar per stat and a scoreboard',await cnt('svg rect')>=18&&/categories won/.test(await p.locator('#labCard').innerText()),await cnt('svg rect'));
await goV(p,'twins');ok('N2 twins: the player plus three matches overlaid',await cnt('svg polygon')>=4+4,await cnt('svg polygon'));
await goV(p,'race');await p.waitForTimeout(800);ok('N3 career race: slider and a bar per player',await cnt('#labRA')===1&&await cnt('.raceR')>=2,await cnt('.raceR'));
await p.evaluate(()=>{const r=document.getElementById('labRA');r.value=21;r.dispatchEvent(new Event('input',{bubbles:true}))});await p.waitForTimeout(200);
ok('N3b scrubbing changes the chart without losing the slider',await cnt('#labRA')===1&&/age 21/.test(await p.locator('#raceBody').innerText()+await p.locator('#raceBody svg').innerHTML()));
await goV(p,'print');ok('N4 fingerprint: a smooth outline per player',await cnt('svg path[fill-opacity]')>=2,await cnt('svg path[fill-opacity]'));
await goV(p,'era');await p.waitForTimeout(800);ok('N5 era: adjusted lines drawn',await cnt('svg polyline')>=2&&/era-adjusted/.test(await p.locator('#labCard').innerText()),await cnt('svg polyline'));
await goV(p,'slope');ok('N6 slope: a line per stat joining two players',await cnt('svg line[stroke-width="2.6"]')>=8,await cnt('svg line[stroke-width="2.6"]'));
await p.selectOption('#labSM','seasons');await p.waitForTimeout(800);ok('N6b slope seasons mode shows rows',await cnt('#labS1')===1&&await cnt('svg line[stroke-width="3"]')>=4,await cnt('svg line[stroke-width="3"]'));
await goV(p,'mount');ok('N7 mountain: filled area plus ridges',await cnt('svg path')>=3,await cnt('svg path'));
await goV(p,'chem');ok('N8 chemistry grid draws a cell grid',await cnt('svg rect')>=9||/No lineup data/.test(await p.locator('#labCard').innerText()),await cnt('svg rect'));
await goV(p,'gstrip');ok('N9 game strip draws cells or says why not',await cnt('svg rect')>=3||/game log|Loading/i.test(await p.locator('#labCard').innerText()),await cnt('svg rect'));
await goV(p,'zduel');ok('N10 shot-zone duel: three courts',await cnt('.zoneC')===3||/Loading|Could not|Pick/.test(await p.locator('#labCard').innerText()),await cnt('.zoneC'));
ok('N11 no page errors',errs.length===0);if(errs.length)console.log(errs);
console.log(f?f+' FAILED':'ALL PASSED');await b.close();process.exit(f?1:0)})()
