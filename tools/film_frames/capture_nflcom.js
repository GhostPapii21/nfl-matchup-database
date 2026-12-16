// Capture still frames from an official NFL.com highlight page (the page plays in a normal headless browser; no sign-in, no bot-check bypass).
// usage: node tools/film_frames/capture_nflcom.js <nfl.com url> <outdir> [step_s=1.5]
// Frames are NOT committed (video is NFL copyright); only the derived play index and notes are.
const {chromium}=require('playwright');const fs=require('fs');
const [url,out,step]=[process.argv[2],process.argv[3],parseFloat(process.argv[4]||'1.5')];
fs.mkdirSync(out,{recursive:true});
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1280,height:800}});
await p.goto(url,{timeout:60000});await p.waitForTimeout(8000);
try{await p.click('[aria-label*="Play" i]',{timeout:3000})}catch(e){}
await p.waitForFunction(()=>[...document.querySelectorAll('video')].some(v=>v.readyState>=3&&v.duration>30),null,{timeout:60000});
const h=await p.evaluateHandle(()=>[...document.querySelectorAll('video')].find(v=>v.duration>30));
await h.evaluate(v=>{v.muted=true;v.pause()});
const dur=await h.evaluate(v=>v.duration);
const t0=Date.now();let n=0;
for(let t=1;t<dur-0.5;t+=step){
  await h.evaluate((v,t)=>new Promise(r=>{const f=()=>{v.removeEventListener('seeked',f);r()};v.addEventListener('seeked',f);v.currentTime=t;setTimeout(r,8000)}),t);
  await p.waitForTimeout(150);
  const data=await h.evaluate(v=>{const c=document.createElement('canvas');c.width=v.videoWidth;c.height=v.videoHeight;c.getContext('2d').drawImage(v,0,0);return c.toDataURL('image/jpeg',0.85)});
  fs.writeFileSync(`${out}/f_${String(Math.round(t*10)).padStart(5,'0')}.jpg`,Buffer.from(data.split(',')[1],'base64'));n++;
}
console.log(JSON.stringify({url,dur,frames:n,secs:(Date.now()-t0)/1000}));await b.close()})().catch(e=>{console.error(e.message);process.exit(1)});
