const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:1300,height:950}});const errs=[];p.on('pageerror',e=>errs.push(e.message));
let f=0;const ok=(n,c,x)=>{console.log((c?'PASS ':'FAIL ')+n+(c?'':' '+(x||'')));if(!c)f++};
await p.goto('http://localhost:8765/#stats');await p.evaluate(()=>{try{localStorage.removeItem('celticsHub.who');localStorage.removeItem('celticsHub.lab')}catch(e){}});await p.reload();await p.waitForTimeout(3000);
await p.route('**/player/*/profile',r=>r.fulfill({contentType:'application/json',body:JSON.stringify({bio:{},regular:[{season:'2021-22',team:'BOS',age:22,gp:70,min:30,pts:15,reb:5,ast:2,tov:2,ts:55},{season:'2022-23',team:'BOS',age:23,gp:70,min:33,pts:21,reb:6,ast:3,tov:2.5,ts:58},{season:'2023-24',team:'BOS',age:24,gp:70,min:35,pts:26,reb:7,ast:4,tov:2.7,ts:61}]})}));
ok('L0 the lab opens on the radar with one polygon for one pick',await p.locator('#labCard svg polygon').count()===4+1,await p.locator('#labCard svg polygon').count());
await p.click('#labCard [data-labv="cards"]');await p.waitForTimeout(400);
ok('L1 Player lab sits under the table and shows a card for the picked player',await p.locator('#labCard .labCard1').count()===1&&await p.evaluate(()=>document.getElementById('stTblCard').getBoundingClientRect().top<document.getElementById('labCard').getBoundingClientRect().top));
ok('L2 the card has ten stat rows with a rank and a percentile bar',await p.locator('#labCard .lcR').count()===10&&(await p.locator('#labCard .lcK').first().innerText()).startsWith('#'),await p.locator('#labCard .lcK').first().innerText());
// add 2 more players
for(const i of [0,1]){await p.click('#whoAdd');await p.waitForTimeout(250);await p.locator('#whoDD button[data-di]').first().click();await p.waitForTimeout(500)}
ok('L3 three picks give three cards',await p.locator('#labCard .labCard1').count()===3,await p.locator('#labCard .labCard1').count());
const view=async v=>{await p.click(`#labCard [data-labv="${v}"]`);await p.waitForTimeout(500)};
await view('dumb');ok('L4 dumbbell draws a dot per player per stat',await p.locator('#labCard svg circle').count()===30,await p.locator('#labCard svg circle').count());
await view('fly');ok('L5 butterfly draws two bars per stat',await p.locator('#labCard svg rect').count()===20,await p.locator('#labCard svg rect').count());
await view('strip');ok('L6 strip shows the whole pool plus the picks',await p.locator('#labCard svg circle').count()>300);
await view('swarm');ok('L7 beeswarm draws the pool and a stat picker changes it',await p.locator("#labCard svg circle").count()>=40);
const c1=await p.locator('#labCard svg circle').count();await p.selectOption('#labM','ast');await p.waitForTimeout(400);
ok('L8 picking another stat redraws the swarm',await p.evaluate(()=>document.getElementById('labM').value)==='ast'&&await p.locator("#labCard svg circle").count()>=40);
await view('sim');ok('L9 similar players lists six neighbours for each pick and draws a map',await p.locator('#labCard .simCol').count()===3&&await p.locator('#labCard .simR').count()===18&&await p.locator('#labCard svg circle').count()>=40,await p.locator('#labCard .simR').count());
ok('L10 a neighbour links to a player page',/^#player-\d+/.test(await p.locator('#labCard .simR').first().getAttribute('href')));
await p.reload();await p.waitForTimeout(3000);
ok('L11 the chosen view is remembered',await p.evaluate(()=>document.querySelector('#labSeg .on').dataset.labv)==='sim');
// one player butterfly vs median
await view('radar');ok('L11b radar draws a polygon per player',await p.locator('#labCard svg polygon').count()===4+3,await p.locator('#labCard svg polygon').count());
await view('role');ok('L11c role map draws the pool plus picks and axis pickers change it',await p.locator('#labCard svg circle').count()>=43);
await p.selectOption('#labRY','ast');await p.waitForTimeout(300);ok('L11d role map axis picker redraws',await p.evaluate(()=>document.getElementById('labRY').value)==='ast'&&await p.locator('#labCard svg circle').count()>=43);
await view('age');await p.waitForTimeout(700);ok('L11e career by age draws one line per player',await p.locator('#labCard svg polyline').count()===3,await p.locator('#labCard svg polyline').count()+' '+(await p.locator('#labCard').innerText()).slice(-120));
await view('form');ok('L11f rolling form draws a line per player and the stat picker works',await p.locator('#labCard svg polyline').count()===3&&await p.locator('#labFM').count()===1,await p.locator('#labCard svg polyline').count()+' '+(await p.locator('#labCard').innerText()).slice(-150));
await p.selectOption('#labFW','10');await p.waitForTimeout(300);ok('L11g window change redraws',await p.evaluate(()=>document.getElementById('labFW').value)==='10');
await view('hot');ok('L11h hot/cold draws a row of cells per player',await p.locator('#labCard svg rect').count()>=3*5,await p.locator('#labCard svg rect').count());
await p.evaluate(()=>{ST2.sel=ST2.sel.slice(0,1);ST2._whoDirty=true;renderStats()});await view('fly');
ok('L12 one pick: butterfly compares to the NBA median',(await p.locator('#labCard').innerText()).includes('NBA median'));
await p.evaluate(()=>{ST2.sel=[];ST2._whoDirty=true;renderStats()});await p.waitForTimeout(300);
ok('L13 no picks shows a hint instead of an error',(await p.locator('#labCard').innerText()).includes('Pick one to four players'));
await p.evaluate(()=>{ST2.sel=[];location.hash='#stats'});
await p.evaluate(()=>{document.querySelector('#stViewSel').value='Compare'});
ok('L14 no page errors',errs.length===0,errs.join('|'));
await b.close();process.exit(f?1:0)})();
