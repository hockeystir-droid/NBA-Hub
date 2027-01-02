const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:1300,height:1100}});const errs=[];p.on('pageerror',e=>errs.push(e.message));
let f=0;const ok=(n,c,x)=>{console.log((c?'PASS ':'FAIL ')+n+(c?'':' '+(x||'')));if(!c)f++};
await p.goto('http://localhost:8765/#home');await p.waitForTimeout(1500);
await p.click('#nav button[data-r="videos"]');await p.waitForTimeout(500);
ok('V1 Videos opens from the top bar',await p.evaluate(()=>location.hash==='#videos'&&document.getElementById('videosView').style.display!=='none'));
ok('V2 nineteen chart cards',await p.locator('.vdCard').count()===19);
ok('V3 comet and age race default to Jayson Tatum',await p.evaluate(()=>{const t=document.querySelector('.vdCard[data-vk="comet"] .vdChips').textContent;return t.includes('Jayson Tatum')&&!t.includes('Pierce')}));
await p.click('button[data-vdgo="skyline"]');
let ready=false;for(let i=0;i<60&&!ready;i++){await p.waitForTimeout(2000);ready=await p.locator('#vdBox-skyline video').count()>0}
ok('V4 skyline video appears when it is finished',ready);
const info=ready?await p.evaluate(async()=>{const v=document.querySelector('#vdBox-skyline video');await new Promise(r=>v.readyState>=1?r():v.addEventListener('loadedmetadata',r,{once:true}));return {w:v.videoWidth,h:v.videoHeight,d:v.duration,dl:document.getElementById('vdDl-skyline').href}}):{};
ok('V5 it is a 1280x720 clip with a download link',info.w===1280&&info.h===720&&info.d>3&&/\.mp4$/.test(info.dl||''),JSON.stringify(info));
await p.click('button[data-vdgo="comet"]');let msg='';for(let i=0;i<40&&msg.length<10;i++){await p.waitForTimeout(2000);msg=await p.locator('#vdErr-comet').innerText()}ok('V6 a chart that cannot get its data says so plainly (no NBA access here)',msg.length>10,msg);
await p.fill('.vdCard[data-vk="agerace"] input[data-vdq="players"]','Nobody Atall');await p.press('.vdCard[data-vk="agerace"] input[data-vdq="players"]','Enter');await p.click('button[data-vdgo="agerace"]');await p.waitForTimeout(1500);
ok('V7 an unknown player name is explained',/no player named/.test(await p.locator('#vdErr-agerace').innerText()));
await p.click('button[data-vdgo="momentum"]');let mr=false;for(let i=0;i<30&&!mr;i++){await p.waitForTimeout(2000);mr=await p.locator('#vdBox-momentum video').count()>0}
ok('V9 momentum wave renders from stored play-by-play',mr);
await p.click('button[data-vdgo="horserace"]');let hr=false;for(let i=0;i<40&&!hr;i++){await p.waitForTimeout(2000);hr=await p.locator('#vdBox-horserace video').count()>0}
ok('V10 horse race renders from stored results',hr);
ok('V8 no script errors',errs.length===0,errs.slice(0,3).join(' | '));
await b.close();console.log(f?f+' FAILED':'ALL PASSED')})();
