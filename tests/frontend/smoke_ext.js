const {chromium}=require('playwright');
const goV=async(p,v)=>{const g=await p.evaluate(v=>labGroupOf(v),v);await p.click(`#labCard [data-labg="${g}"]`);await p.waitForTimeout(150);await p.click(`#labCard [data-labv="${v}"]`)};
(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:1300,height:950}});const errs=[];p.on('pageerror',e=>errs.push(e.message));
let f=0;const ok=(n,c,x)=>{console.log((c?'PASS ':'FAIL ')+n+(c?'':' '+(x||'')));if(!c)f++};
const games=[],rows=[],shots=[];for(let i=0;i<12;i++){const id='9000'+i;games.push({id,date:'2026-11-'+String(i+1).padStart(2,'0'),team:'MIA',opp:'BOS',home:i%2===0,win:i%3>0,us:100,them:98});rows.push({game:id,min:30+i%5,pts:15+(i*7)%13,reb:4+i%4,ast:3+i%3,stl:1,blk:0,tov:2,fgm:6,fga:13,fg3m:2,fg3a:5,ftm:3,fta:4,pm:i-5})}
for(let i=0;i<60;i++)shots.push({x:(i*37%440)-220,y:(i*53%300),made:i%2,is_three:i%5===0?1:0,period:1,clock:'5:00',game_id:'90000',seq:i});
let hits=0;await p.route('**/player/*/season*',r=>{hits++;r.fulfill({contentType:'application/json',body:JSON.stringify({games,rows,shots})})});
await p.goto('http://localhost:8765/#stats');await p.evaluate(()=>{try{localStorage.clear()}catch(e){}});await p.reload();await p.waitForTimeout(3000);
// rank beside table values
await p.evaluate(()=>document.querySelector('button[data-s="show"][data-v="Values + rank"]').click());await p.waitForTimeout(500);
ok('E1 "Values + rank" puts a rank beside each table value',await p.locator('#stTbl sup.rk').count()>10,await p.locator('#stTbl sup.rk').count());
ok('E2 the first rank reads like #3',/^#\d+$/.test(await p.locator('#stTbl sup.rk').first().innerText()));
await p.evaluate(()=>document.querySelector('button[data-fx="mode"][data-v="Per 36"]').click());await p.waitForTimeout(400);
await p.reload();await p.waitForTimeout(3000);
ok('E3 per 36 and the rank display are remembered after a reload',await p.evaluate(()=>ST2.mode==='Per 36'&&ST2.show==='Values + rank'),await p.evaluate(()=>ST2.mode+'|'+ST2.show));
// pick a player from another team
const pid=await p.evaluate(()=>{const a=LEAGUE.find(x=>x.team==='MIA'&&x.gp);ST2.sel=[String(a.pid)];ST2._whoDirty=true;renderStats();return String(a.pid)});await p.waitForTimeout(600);
await goV(p,'form');await p.waitForTimeout(1200);
ok('E4 another team\'s player gets a rolling-form line from the NBA game log',await p.locator('#labCard svg polyline').count()===1&&hits>=1,await p.locator('#labCard').innerText());
await goV(p,'hot');await p.waitForTimeout(500);
ok('E5 and a hot/cold strip with one cell per game',await p.locator('#labCard svg rect').count()===12,await p.locator('#labCard svg rect').count());
await goV(p,'zones');await p.waitForTimeout(500);
ok('E6 and shot zones from the NBA shot chart',await p.locator('#labCard .zoneC svg polygon').count()===9&&(await p.locator('#labCard .zoneC small').innerText()).includes('60 shots'),await p.locator('#labCard').innerText());
await p.evaluate(()=>{ST2.sel=[];ST2.who="sel";ST2._whoDirty=true;renderStats()});await p.waitForTimeout(300);
await p.selectOption('#whoAddTeam','NYK');await p.waitForTimeout(400);
const items=await p.locator('#whoDD button[data-di] small').allInnerTexts();
ok('E8 picking a team in the add box lists only that team\'s players',items.length>=2&&items.every(x=>x==='NYK'),items.join());
await p.locator('#whoDD button[data-di]').first().dispatchEvent('mousedown');await p.waitForTimeout(500);
await p.selectOption('#whoAddTeam','CHI');await p.waitForTimeout(300);await p.locator('#whoDD button[data-di]').first().dispatchEvent('mousedown');await p.waitForTimeout(500);
ok('E9 players from two different teams can be compared',await p.evaluate(()=>ST2.sel.length===2&&new Set(ST2.sel.map(id=>LEAGUE.find(a=>String(a.pid)===id).team)).size===2),await p.evaluate(()=>JSON.stringify(ST2.sel)));
await p.fill('#whoAdd','jones');await p.selectOption('#whoAddTeam','');await p.fill('#whoAdd','jones');await p.waitForTimeout(300);
ok('E10 any-team search still finds players by name',await p.locator('#whoDD button[data-di]').count()>=1);
ok('E7 no page errors',errs.length===0,errs.join('|'));
await b.close();process.exit(f?1:0)})();
