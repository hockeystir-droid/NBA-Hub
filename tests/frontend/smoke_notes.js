const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:1300,height:900}});const errs=[];p.on('pageerror',e=>errs.push(e.message));
let f=0;const ok=(n,c,x)=>{console.log((c?'PASS ':'FAIL ')+n+(c?'':' '+(x||'')));if(!c)f++};
await p.goto('http://localhost:8765/#stats');await p.waitForTimeout(2000);await p.click('[data-stall]');await p.waitForTimeout(2500);
const n=await p.locator('#statsView details.noteD').count();ok('N1 notes are collapsible',n>5,n);
ok('N2 collapsed by default',await p.evaluate(()=>[...document.querySelectorAll('#statsView details.noteD')].every(d=>!d.open)));
ok('N3 has basketball explanation',await p.evaluate(()=>[...document.querySelectorAll('#statsView details.noteD')].filter(d=>d.textContent.includes('In basketball terms')).length)>3);
await p.evaluate(()=>{const d=document.querySelector('#statsView details.noteD');d.scrollIntoView();d.querySelector('summary').click()});await p.waitForTimeout(400);
ok('N4 opens and applies to all',await p.evaluate(()=>[...document.querySelectorAll('details.noteD')].every(d=>d.open)));
await p.goto('http://localhost:8765/?x=5#shots');await p.waitForTimeout(2200);await p.evaluate(()=>{S.view='Hot hand';ui()});await p.waitForTimeout(1200);
ok('N5 shot chart note collapsible',await p.locator('#chartView details.noteD').count()>0);
ok('N6 hot hand explanation',await p.evaluate(()=>/Hot hand/.test([...document.querySelectorAll('#chartView details.noteD summary')].map(x=>x.textContent).join())));
await p.goto('http://localhost:8765/?x=7#player-109');await p.waitForTimeout(2500);
ok('C1 player page takes the player\'s team color (MIA is red)',await p.evaluate(()=>{const g=getComputedStyle(document.getElementById('playerView')).getPropertyValue('--green').trim().toLowerCase();return /^#/.test(g)&&g!=='#007a33'&&g!=='#2bb673'&&g!=='#007a33'}));
const gid=await p.evaluate(()=>{const g=(window.GAMES||[])[0];return g&&g.id});
if(gid){await p.goto('http://localhost:8765/?x=8#game-'+gid);await p.waitForTimeout(2500);ok('C2 game page themed',await p.evaluate(()=>!!document.getElementById('gameView').style.getPropertyValue('--tcl')))}
ok('no page errors '+errs.join('|'),errs.length===0);
await b.close();process.exit(f?1:0)})();
