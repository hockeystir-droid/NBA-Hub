const {chromium}=require('playwright');
const goV=async(p,v)=>{const g=await p.evaluate(v=>labGroupOf(v),v);await p.click(`#labCard [data-labg="${g}"]`);await p.waitForTimeout(150);await p.click(`#labCard [data-labv="${v}"]`)};
(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:1300,height:950}});const errs=[];p.on('pageerror',e=>errs.push(e.message));
let f=0;const ok=(n,c,x)=>{console.log((c?'PASS ':'FAIL ')+n+(c?'':' '+(x||'')));if(!c)f++};
await p.goto('http://localhost:8765/#shots');await p.evaluate(()=>{try{localStorage.clear()}catch(e){}});await p.reload();await p.waitForTimeout(2500);
const view=async v=>{await p.locator('#view button',{hasText:new RegExp('^'+v+'$')}).click();await p.waitForTimeout(500)};
ok('B1 every shot chart starts at 80% blend',await p.evaluate(()=>S.blend===80&&document.getElementById('blendR').value==='80'&&document.getElementById('blendV').textContent==='80'),await p.evaluate(()=>S.blend));
await view('Heat map');ok('B2 blend slider shows on the hexagon heat map',await p.locator('#blendBar').isVisible());
ok('B3 the heat map is blended at 80% (soft filter on the hexagons)',await p.evaluate(()=>!!document.querySelector('#hmBlur')));
for(const v of ['Zones','Radial','Distance']){await view(v);ok('B4 '+v+' has no blend slider and stays crisp',!(await p.locator('#blendBar').isVisible())&&await p.evaluate(()=>!document.querySelector('#court g[filter]')&&!document.querySelector('#court filter')))}
await view('Heat map');
await p.evaluate(()=>{const r=document.getElementById('blendR');r.value=0;r.dispatchEvent(new Event('input',{bubbles:true}))});await p.waitForTimeout(400);
ok('B6 sliding to 0 gives crisp hexagon tiles',await p.evaluate(()=>!document.querySelector('#hmBlur')&&S.blend===0));
await p.reload();await p.waitForTimeout(2500);
ok('B7 a chosen 0 is remembered after a reload',await p.evaluate(()=>S.blend===0));
await p.evaluate(()=>{localStorage.removeItem('celticsHub.blend')});await p.reload();await p.waitForTimeout(2500);
await p.locator('#vgroup button',{hasText:/^When$/}).click();await p.waitForTimeout(300);await view('Quarters');ok('B8 blend slider hides on views without tiles',!(await p.locator('#blendBar').isVisible()));
// lab shot zones stay crisp
await p.goto('http://localhost:8765/#stats');await p.waitForTimeout(2500);
await goV(p,'zones');await p.waitForTimeout(600);
ok('B9 the Player lab shot zones have no blend slider and no blur',await p.locator('#labBl').count()===0&&await p.locator('#labCard filter').count()===0);
ok('B11 no page errors',errs.length===0,errs.join('|'));
await b.close();process.exit(f?1:0)})();
