"""Render the separately labeled NE–KC descriptive replay as a standalone field viewer."""
import json,sys
from pathlib import Path
src,out=map(Path,sys.argv[1:])
p=json.loads(src.read_text())
assert p['research_only'] and not p['projection_ready']
data=json.dumps(p['sides'], separators=(',',':'),allow_nan=False).replace('<',r'\u003c')
out.write_text("""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>GHOST6 | Patriots–Chiefs spatial replay</title><style>
body{font:16px system-ui;margin:auto;max-width:1100px;padding:1.2rem;color:#14241c;background:#f6f8f7}
h1{font-size:clamp(1.55rem,4vw,2.6rem);margin:0 0 .5rem}p{line-height:1.5}
.banner{background:#f9edcd;padding:.9rem;border-radius:.6rem;border-left:5px solid #786021}
.controls{display:flex;gap:.75rem;flex-wrap:wrap;margin:1.2rem 0}label{display:grid;gap:.3rem;font-weight:650}select{padding:.4rem;font:inherit;max-width:16rem}
#pass{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.35rem;background:#18372a;padding:.55rem;border-radius:.55rem}.cell{padding:.55rem;border-radius:.3rem;min-height:6.1rem;color:#163122}.cell strong{display:block}.def{display:block;color:#123034;margin-top:.4rem;border-top:1px dashed currentColor;padding-top:.25rem;font-size:.79rem}
table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:.4rem;border-bottom:1px solid #abbab1}caption{text-align:left}.scroll{overflow:auto}.small{font-size:.82rem}
</style><body><main><h1>Patriots at Chiefs | Spatial replay</h1>
<p class=banner><b>Research only • Not a live game-day projection.</b> Historical play-by-play through Week 14. Defender placements are schematic illustrations of nominal depth-chart roles, not assigned defenders, measured tracking, or a forecast of who will play. Incompleteness is not a zero.</p>
<div class=controls><label>Offense<select id=team><option>NE</option><option>KC</option></select></label>
<label>Window<select id=window><option value=w01_w14>Weeks 1–14</option><option value=last10_team_games>Last 10 team games</option><option value=last5_team_games>Last 5 team games</option></select></label>
<label>Receiver<select id=receiver></select></label>
<label>Defensive filter<select id=pos><option>All</option><option>WR</option><option>TE</option><option>RB</option></select></label>
<label>Illustration only<select id=shell><option>Off</option><option>Cover 1</option><option>Cover 2</option><option>Cover 3</option><option>Cover 4</option></select></label>
<label>Rushing player<select id=rusher></select></label></div>
<h2 id=direction></h2><p id=context></p><div id=pass></div><p id=unknown></p>
<h2>Seven rushing lanes</h2><div class=scroll id=rush></div><h2>Positional allowance</h2><div class=scroll id=positional></div>
<p class=small>Field is offense-relative. Red shading denotes higher descriptive, league-relative yards per attempt after 20-throw shrinkage; orange elevated, yellow near average, green lower, gray insufficient. This is not an opponent-adjusted defensive rating. See the JSON for counts, EPA and provenance.</p></main>
<script type=application/json id=data>""" + data + """</script><script>
'use strict';
const sides=JSON.parse(document.getElementById('data').textContent);
const e=id=>document.getElementById(id);
const depths=['Behind LOS','0–9 air yards','10–19 air yards','20+ air yards'];
const lanes={L:'Offense left',M:'Middle',R:'Offense right'};
const passKeys=Array.from({length:4},(_,i)=>3-i).flatMap(i=>['L','M','R'].map(k=>k+i));
const rushKeys=['L_end','L_tackle','L_guard','M','R_guard','R_tackle','R_end','UNK'];
const rushNames=['Left end','Left tackle','Left guard','Middle','Right guard','Right tackle','Right end','Unknown'];
const pct=n=>n==null?'unknown':(n*100).toFixed(1)+'%';
const fmt=n=>n==null?'unknown':Number(n).toLocaleString('en-US',{maximumFractionDigits:2});
const schematics={
 'Cover 1':{M3:['FS'],L2:['RCB'],R2:['LCB'],M1:['NB','SS','MLB','LILB','RILB']},
 'Cover 2':{L3:['FS'],R3:['SS'],L1:['RCB'],R1:['LCB'],M2:['MLB','LILB','RILB'],M1:['NB','WLB','SLB']},
 'Cover 3':{L3:['RCB'],M3:['FS'],R3:['LCB'],L1:['NB'],M1:['MLB','LILB','RILB'],R1:['SS']},
 'Cover 4':{L3:['RCB','FS'],R3:['SS','LCB'],L1:['NB'],M1:['MLB','LILB','RILB'],R1:['WLB','SLB']}
};
function add(parent,tag,content,cls){
 const x=document.createElement(tag); if(content!==undefined)x.textContent=content;
 if(cls)x.className=cls; parent.appendChild(x); return x;
}
function options(select,recs,prompt){
 const prev=select.value;
 select.replaceChildren(); const empty=add(select,'option',prompt);empty.value='';
 for(const [id,row] of Object.entries(recs)) {const opt=add(select,'option',row.name??id);opt.value=id;}
 if(Object.hasOwn(recs,prev))select.value=prev;
}
function table(parent,headers,rows){
 const t=add(parent,'table');const tr=add(add(t,'thead'),'tr');
 headers.forEach(x=>add(tr,'th',x)); const body=add(t,'tbody');
 for(const row of rows){const tr=add(body,'tr');row.forEach(x=>add(tr,'td',String(x)));}
}
function draw(reset=false){
 const side=sides[e('team').value], w=side.windows[e('window').value], key=e('receiver').value, p=e('pos').value;
 if(reset){options(e('receiver'),w.receivers,'All receivers');options(e('rusher'),w.rushers,'Team-defense lanes only');}
 const player=w.receivers[e('receiver').value], runner=w.rushers[e('rusher').value];
 e('direction').textContent=side.offense+' offense vs '+side.defense+' defense';
 e('context').textContent='Listed QB: '+side.starting_qb.name+' • '+w.starting_qb.total.attempts+' historical attempts • Defense sample: '+w.defense_pass.total.attempts+' attempts';
 const grid=e('pass');grid.replaceChildren();
 const defense=p==='All'?w.defense_pass:w.position_allowed[p];
 for(const k of passKeys){
  const x=defense.cells[k], a=w.starting_qb.cells[k], delta=(p==='All')?w.compatibility[k].defense_shrunk_yd_per_attempt_diff:null;
  const cell=add(grid,'div',undefined,'cell');
  cell.style.background=delta==null?'#d5ded9':delta>1?'#f0b2aa':delta>.35?'#ffd2a5':delta>-.35?'#f5ecad':'#bde0c5';
  add(cell,'strong',lanes[k[0]]+' | '+depths[Number(k[1])]);
  add(cell,'div','QB: '+a.attempts+' throws ('+pct(a.share)+')');
  add(cell,'div','Defense: '+x.attempts+' attempts · '+fmt(x.yards_per_attempt)+' yd/att');
  if(player){
   const r=player.profile.cells[k];add(cell,'div',player.name+': '+r.targets+' targets · '+pct(r.share_of_qb_targets_in_zone)+' of listed QB targets in zone');
  }
  for(const role of (schematics[e('shell').value]?.[k]??[])){
   const d=side.defender_depth_chart[role];if(d)add(cell,'span',d.name+' · '+role+' (schematic)','def');
  }
 }
 e('unknown').textContent='Unknown pass zones: QB '+w.starting_qb.cells.UNK.attempts+'; defense '+defense.cells.UNK.attempts+(player?'; '+player.name+' '+player.profile.cells.UNK.targets+' targets':'')+'.';
 e('rush').replaceChildren();
 table(e('rush'),['Lane','Def. carries','Def. yards','Def. YPC',runner?runner.name+' carries':'Player carries','Player yards','Player YPC'],
 rushKeys.map((k,i)=>{const a=w.defense_rush.cells[k], r=runner?.profile.cells[k];return [rushNames[i],a.carries,fmt(a.rushing_yards),fmt(a.ypc),r?.carries??'—',fmt(r?.rushing_yards),fmt(r?.ypc)];}));
 e('positional').replaceChildren();
 table(e('positional'),['Position','Games','Targets','Catches','Rec. yards','Air yards','YAC','TD'],['WR','TE','RB'].map(k=>{const q=w.position_allowed[k];return [k,q.games.length,q.total.targets,q.total.receptions,fmt(q.total.receiving_yards),fmt(q.total.air_yards),fmt(q.total.yac),q.total.td];}));
}
for(const id of ['team','window','receiver','rusher','pos','shell'])e(id).addEventListener('change',()=>draw(id==='team'||id==='window'));
draw(true);
</script></body></html>""")
