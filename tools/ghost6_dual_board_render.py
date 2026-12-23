"""Deterministic, self-contained GHOST6 canonical dual-board renderer.

Reconstruction from owner-approved screenshots (not recovered original source).
The payload is the only source of matchup evidence. Labels and estimates are
not evidence certification; this module neither simulates nor promotes weights.
"""
import hashlib
import html
import json

COMPONENTS = {
    "tactical": "ghost6_tactical_intelligence_v5",
    "rushing": "ghost6_rushing_intelligence_v4",
}
TITLES = {"tactical": "TACTICAL INTELLIGENCE V5", "rushing": "RUSHING INTELLIGENCE V4"}

def payload_bytes(payload):
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")

def render(payload, kind):
    if kind not in COMPONENTS:
        raise ValueError("unsupported canonical component")
    raw = payload_bytes(payload)
    digest = hashlib.sha256(raw).hexdigest()
    safe = raw.decode().replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    header = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="ghost6-component" content="' + COMPONENTS[kind] + '">'
        '<meta name="ghost6-payload-sha256" content="' + digest + '">'
        '<meta name="ghost6-game-id" content="' + html.escape(str(payload["game_id"]), quote=True) + '">'
        '<title>GHOST6 ' + TITLES[kind] + '</title><style>' + CSS + '</style></head>'
        '<body><main class="board" id="board" data-kind="' + kind + '"></main>'
        '<script type="application/json" id="ghost6-payload">' + safe + '</script>'
        '<script>' + JS + '</script></body></html>'
    )
    return header

CSS = """
*{box-sizing:border-box}body{margin:0;background:#000;color:#e7efef;font:14px/1.38 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;padding:18px 20px}
.board{max-width:640px;margin:auto;background:#0c191f;border:1px solid #26343a;border-radius:15px;padding:13px 13px 19px;overflow:hidden}
header{display:flex;align-items:center;justify-content:space-between}.brand{font-size:25px;font-weight:700;color:#83dcb2;letter-spacing:-.5px}.week,.title,.muted,small{color:#a2afb3}.week,.title{font-size:12px}.title{margin:12px 0 13px}
hr{border:0;border-top:1px solid #43585c;margin:16px 0}
.match{display:flex;align-items:center;justify-content:center;gap:12px;text-align:center}.match h1{font-size:24px;margin:0;letter-spacing:-.5px}.match p{margin:12px 0 0;color:#a2afb3}.logo{width:43px;height:43px;background:#fff;border-radius:12px;object-fit:contain}.team-mark{display:grid;place-items:center;width:43px;height:43px;background:#fff;color:#142226;border-radius:12px;font-weight:700}
.row,.tabs{display:flex;gap:5px;margin:9px 0;align-items:center;min-width:0}.row>button,.tabs>button{min-width:0;flex:1;border:0;background:transparent;border-radius:20px;color:#9ba9ac;font:inherit;padding:6px 5px;text-align:center;cursor:pointer}
button[aria-selected=true]{color:#fff!important;background:#2a2d2d!important}button:focus-visible,select:focus-visible,summary:focus-visible{outline:2px solid #82dab3}
.tabs>button{font-size:13px;padding:6px 4px}.row>button{font-size:15px}
select{display:block;width:100%;background:#0c191f;border:1px solid #53646a;border-radius:24px;color:white;font:inherit;font-size:14px;padding:10px 15px;margin:12px 0}
h2,h3,p{margin:9px 0}h2{font-size:14px;font-weight:500}h3{font-size:13px;font-weight:500;text-transform:uppercase}.stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;margin:10px 0 14px}.stats div{min-width:0}.stats span{display:block;color:#a2afb3;font-size:11px}.stats b{display:block;font-size:18px;margin-top:7px;color:#fff}
.field{position:relative;background:#1c503e;border:1px solid #84b9a4;border-radius:8px;padding:6px;min-height:220px;display:grid;gap:5px;overflow:hidden;background-image:repeating-linear-gradient(0deg,transparent 0 22px,#5e9c7d80 22px 23px,transparent 23px 24px)}
.def-field{grid-template-rows:repeat(3,1fr) .68fr;min-height:224px;align-items:center}.field-row{display:flex;gap:6px;justify-content:space-around;align-items:center;min-width:0}.person{background:#0b2923;border:1px solid #87b7a8;border-radius:7px;text-align:center;min-width:0;flex:1;padding:4px 2px;line-height:1.2}.person b,.person small{display:block;overflow-wrap:anywhere;font-size:11px}.person small{color:#bad8ce;font-size:9px}.person .stat{font-size:10px}.person.warn{border-color:#d6b96e}.person.bad{border:2px solid #ff8c7b}.person.bad .stat{color:#ffa996}.person.unknown{border-color:#778f86}.line-row .person{background:#13382f;padding:6px 2px}.def-field .field-row:first-child .person,.def-field .field-row:nth-child(3) .person{max-width:30%}
.cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px}.card{border:1px solid #70d3a9;border-radius:9px;padding:8px;overflow-wrap:anywhere;min-width:0}.card:nth-child(2){border-color:#d6b96e}.card:nth-child(3){border-color:#ff8c7b}.card label{display:block;font-size:11px;color:#85dcb5;margin-bottom:5px}.card:nth-child(2) label{color:#e2c67c}.card:nth-child(3) label{color:#ffac9e}
.rush-field{min-height:258px;background:#154836;border-color:#265f49;padding:7px 4px;grid-template-rows:25px 32px 32px 1px 37px 39px 26px 14px;gap:4px;isolation:isolate}
.lanes{position:absolute;inset:6px 3px 48px;display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:2px;z-index:-1}.lane{border:1px solid #66948677;border-radius:3px;background:#244c3b99}.lane.warm{background:#9b855680}.lane.hot{background:#b9604f99}
.lane-head{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:2px;text-align:center;font-size:9px;align-items:center}.rush-field .person{background:#673632;border-color:#b78277;color:white}.rush-field .ol .person{background:#183b52;border-color:#80bfd9}.rush-field .ol .person small{color:#a4cfdf}.los{background:#8bd7e5}.rush-field svg{width:100%;height:100%;overflow:visible}.back{justify-self:center;min-width:42%;text-align:center;padding:3px 8px;border:1px solid #85dcb4;border-radius:5px;background:#092b22;font-weight:600}.field-caption{text-align:center;font-size:9px;color:#a8d2bd;margin:0}
.heatmap{display:grid;grid-template-columns:minmax(70px,1.7fr) repeat(7,minmax(0,1fr));gap:2px;font-size:10px;align-items:stretch}.heatmap>*{min-width:0;text-align:center;padding:6px 0;overflow-wrap:anywhere}.heatmap .head{color:#a2afb3}.heatmap .metric{text-align:left;color:#b9c4c3;font-size:10px}.heatmap .cell{border-radius:3px;background:#285647;color:white}.heatmap .cell.na{background:#27383c;color:#b0bbbf}.heatmap .warm{background:#66583d}.heatmap .hot{background:#805149}
.zone-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:5px}.zone{border:1px solid #456d60;background:#193d32;border-radius:6px;padding:6px;font-size:11px}.zone b{display:block}.zone.na{background:#233135}
details{border-top:1px solid #42555c;padding:10px 0}summary{cursor:pointer;font-weight:600}.metric-list{display:grid;grid-template-columns:1fr 1fr;gap:5px}.metric-list div{background:#14272b;padding:6px;border-radius:4px;overflow-wrap:anywhere;min-width:0}.metric-list b{display:block;font-size:11px;color:#9eb4b6}.list{display:grid;gap:5px}.list-row{padding:7px 5px;border-bottom:1px solid #2f4144;overflow-wrap:anywhere}.tag{font-size:10px;text-transform:uppercase;color:#c2aa70}.missing{color:#aeb7b8;font-style:italic;font-size:12px}.note{color:#a2afb3;font-size:12px}.notice{border-left:2px solid #d6b96e;padding:6px;font-size:12px;color:#d7c18a}.unavailable{color:#a2afb3}
@media(max-width:360px){body{padding:12px 10px}.board{padding:10px}.match h1{font-size:21px}.tabs>button{font-size:11px}.row>button{font-size:13px}.person b{font-size:10px}}
"""

JS = r"""
'use strict';
const data=JSON.parse(document.querySelector('#ghost6-payload').textContent);
const root=document.querySelector('#board'), kind=root.dataset.kind;
const codes=[data.away,data.home];
let team=kind==='tactical'?data.home:data.away, tab=kind==='tactical'?'Field':'Combined', player=null;
const arr=x=>Array.isArray(x)?x:[];
const obj=x=>x&&typeof x==='object'&&!Array.isArray(x)?x:{};
const present=x=>x!==null&&x!==undefined&&x!=='';
const esc=x=>String(present(x)?x:'Unknown').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=(n,places=1)=>typeof n==='number'&&Number.isFinite(n)?Number(n.toFixed(places)).toString():'—';
const pct=n=>typeof n==='number'&&Number.isFinite(n)?Math.round(n*100)+'%':'—';
const missing=x=>'<p class="missing">'+esc(x||'Not available in source evidence')+'</p>';
const opp=t=>codes.find(c=>c!==t);
const selected=()=>obj(data.teams[team]);
const off=()=>obj(selected().offense);
const against=()=>obj(selected().defense);
const roster=t=>obj(obj(data.teams[t]).roster);
const starters=t=>{let a=arr(obj(roster(t).depth_chart).starters);return Object.fromEntries(a.map(x=>[x.slot,x.player]));};
const name=x=>String(x||'Unknown').replace(/ (Jr\.?|Sr\.?|II|III|IV)$/,'').split(' ').pop();
const time=()=>{try{return new Date(data.kickoff_utc).toLocaleString('en-US',{timeZone:'America/New_York',month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})+' ET'}catch{return data.kickoff_utc}};
const title=kind==='tactical'?'TACTICAL INTELLIGENCE V5':'RUSHING INTELLIGENCE V4';
function header(){return '<header><span class="brand">GHOST6</span><span class="week">WEEK '+esc(data.week)+'</span></header><div class="title">'+title+'</div>'}
function control(choices,current,attr,labels){return '<div role="tablist" class="'+(attr==='team'?'row':'tabs')+'">'+choices.map((v,i)=>'<button type="button" role="tab" aria-selected="'+(v===current)+'" data-'+attr+'="'+esc(v)+'">'+esc(labels?labels[i]:v)+'</button>').join('')+'</div>'}
function emblem(t){const url=obj(roster(t)).logo_url??obj(roster(t)).logo;return typeof url==='string'&&(/^https:\/\//.test(url)||/^data:image\/(?:webp|png|jpeg);base64,[A-Za-z0-9+/=]+$/.test(url))?'<img class="logo" src="'+esc(url)+'" alt="'+esc(t)+' logo">':'<span class="team-mark">'+esc(t)+'</span>'}
function match(){return '<hr><div class="match">'+emblem(data.away)+'<div><h1>'+esc(data.away)+' @ '+esc(data.home)+'</h1><p>'+esc(time())+'</p></div>'+emblem(data.home)+'</div>'}
function metrics(entries){return '<div class="metric-list">'+entries.map(([k,v])=>'<div><b>'+esc(k)+'</b>'+esc(present(v)?v:'—')+'</div>').join('')+'</div>'}
function details(label,contents){return '<details><summary>'+esc(label)+'</summary>'+contents+'</details>'}
function list(items,fmt){return items.length?'<div class="list">'+items.map(x=>'<div class="list-row">'+fmt(x)+'</div>').join('')+'</div>':missing()}
function evidence(){return '<hr>'+details('Full Intelligence & Evidence','<p class="tag">RESEARCH ONLY · Source and coverage limitations</p>'+metrics([['Game',data.game_id],['Cutoff',data.evidence_cutoff_utc],['Board source',obj(data.source).path],['Source SHA256',obj(data.source).sha256]])+list(arr(data.missing_data),x=>esc(typeof x==='string'?x:JSON.stringify(x)))+list(arr(data.source?.evidence),x=>esc(typeof x==='string'?x:JSON.stringify(x))))}
function coveragePerson(slot,p,stats){const s=stats.find(x=>x.player===p),grade=s?.grade==='target'?'bad':s?.grade==='neutral'?'warn':s?.grade==='avoid'?'':'unknown';const yd=s&&s.games>0?num(s.yards/s.games)+' yd/g':'—';return '<div class="person '+grade+'"><small>'+esc(slot)+'</small><b title="'+esc(p)+'">'+esc(name(p))+'</b><span class="stat">'+esc(yd)+'</span></div>'}
function defenseShell(){const s=starters(team);const stats=arr(obj(against().defenders).coverage);const line=[s.LDE,s.LDT||s.NT,s.RDT,s.RDE].filter(Boolean);if(line.length<4&&s.WLB)line.unshift(s.WLB);const lb=[s.LILB||s.WLB,s.RILB||s.MLB||s.SLB];const rows=[[['FS',s.FS],['SS',s.SS]],[['CB',s.LCB],['NB',s.NB],['CB',s.RCB]],[['LB',lb[0]],['LB',lb[1]]]];return '<h2>'+esc(team)+' defense vs '+esc(opp(team))+'</h2><div class="field def-field" aria-label="Illustrative defensive field">'+rows.map(r=>'<div class="field-row">'+r.map(([s,p])=>coveragePerson(s,p,stats)).join('')+'</div>').join('')+'<div class="field-row line-row">'+line.map(p=>'<div class="person"><b title="'+esc(p)+'">'+esc(name(p))+'</b></div>').join('')+'</div></div><p class="note">Illustrative nickel alignment · recent individual coverage yards/game, not verified assignments.</p>'+details('Individual coverage statistics',list(stats,x=>'<b>'+esc(x.player)+'</b> · '+num(x.yards,0)+' yd / '+num(x.games,0)+' games · '+num(x.targets,0)+' targets · '+num(x.completions,0)+' catches · '+num(x.yards_per_target,2)+' Y/T · '+num(x.td_allowed,0)+' TD'))}
const DEPTHS=['deep','intermediate','short','behind'], LANES=['left','middle','right'];
function zoneGrid(cells){return '<div class="zone-grid">'+DEPTHS.flatMap(d=>LANES.map(l=>{let x=arr(cells).find(r=>r.depth===d&&r.lane===l);return '<div class="zone '+(!x?'na':'')+'"><b>'+esc(d+' '+l)+'</b>'+(x?num(x.targets??x.attempts,0)+' tgt/att · '+num(x.catches??x.completions,0)+' rec/comp<br>'+num(x.yards,0)+' yd · '+num(x.yards_per_target??x.yards_per_attempt,2)+' Y/T<br>'+num(x.td,0)+' TD':'Unavailable')+'</div>'})).join('')+'</div>'}
function zones(){let v=obj(selected().spatial).defense_zones??obj(selected().defense_zones);let cells=v.cells??(Array.isArray(v)?v:[]);return '<h2>12-zone passing vulnerability · '+esc(team)+'</h2>'+zoneGrid(cells)+missing(v.status??'Independent source reconciliation pending')+missing('Unknown or unreconciled zones remain unavailable. Legacy short/deep team totals are not measured air-yard bands.')+details('Legacy directional summary (separate)',list(arr(obj(against().pass_zones).defense_allowed),r=>esc(r.zone)+' · '+num(r.attempts,0)+' attempts · '+num(r.yards_per_attempt,2)+' Y/A'))}
function qb(){let side=against(), q=obj(side.qb),decision=obj(obj(data.qb_decisions)[opp(team)]);let current=obj(q.this_season),qbZones=obj(q.zones);return '<h2>Quarterback · '+esc(opp(team))+'</h2>'+metrics([['Listed QB',q.player],['Decision',decision.status??'Unresolved'],['Reported candidate',decision.candidate_name??decision.likely??decision.reported_likely],['Map status',qbZones.status],['History',q.this_season?'Source window':'Unavailable']])+zoneGrid(qbZones.cells)+details('QB situational evidence',metrics(Object.entries(current).filter(([k,v])=>typeof v!=='object'))+list(Object.entries(current).filter(([k,v])=>v&&typeof v==='object'),([k,v])=>'<b>'+esc(k)+'</b>'+metrics(Object.entries(v))))+missing('QB zone splits and pressure evidence require a matching verified QB identity.') }
function routes(){let s=against(), rr=arr(obj(s.roles).receivers), vv=obj(obj(s.visual).receivers);return '<h2>Receiver route intelligence · '+esc(opp(team))+'</h2>'+list(rr,x=>'<b>'+esc(x.full_name??x.player)+'</b><p>'+num(x.targets_pg)+' targets/game · '+pct(x.target_share)+' share · '+pct(x.catch_rate)+' catch · aDOT '+num(x.avg_depth_of_target)+'</p>'+details('Target zones (not routes)',zoneGrid(obj(obj(obj(data.teams[opp(team)]).players)[x.player_id]).receiving_zones?.cells))+details('Route participation and measured separation',obj(vv[x.player_id]).routes?'<p class="note">Source route evidence, scope as supplied</p>'+list(arr(obj(vv[x.player_id]).routes.rows),y=>esc(JSON.stringify(y))):missing('No verified current full-route charting available.'))) }
function packages(){let s=against(), p=s.packages??obj(s.visual).personnel;return '<h2>Personnel packages</h2>'+missing('Package participation and verified defensive assignments are unavailable unless supplied by the source.')+list(Array.isArray(p)?p:Object.entries(obj(p)),x=>esc(JSON.stringify(x)))}
function quick(){let s=against(), edge=arr(s.edges).find(x=>String(x.edge).includes('OFFENCE ADVANTAGE')),watch=arr(obj(s.watch).receivers),oppRows=arr(obj(s.opportunity).receivers),byId=new Map(oppRows.map(x=>[x.player_id,x]));let candidates=watch.filter(x=>byId.has(x.player_id)&&typeof byId.get(x.player_id).targets_mean==='number'&&x.stars_model>0).sort((a,b)=>b.stars_model-a.stars_model||b.p80-a.p80);let first=candidates[0];let leak=arr(obj(s.defenders).coverage).filter(x=>x.grade==='target').sort((a,b)=>b.yards_per_target-a.yards_per_target)[0];return '<hr><h3>QUICK VIEW · MATCHUP INTELLIGENCE</h3><div class="cards"><div class="card"><label>SPATIAL EDGE</label>'+esc(edge?.area??'Undetermined')+'</div><div class="card"><label>BREAKOUT</label>'+esc(first?.player??'Undetermined')+'</div><div class="card"><label>MAIN LEAK</label>'+esc(leak?.player??'Undetermined')+'</div></div>'+details('Opportunity Intelligence · research-only',list(oppRows,x=>'<b>'+esc(x.player)+'</b> · model target mean '+num(x.targets_mean)+' · projected rec '+num(x.receptions_mean)+' · projected yards '+num(x.yards_mean)+'<br>target share '+pct(obj(x.inputs).target_share_used)+' · catch rate '+pct(obj(x.inputs).catch_rate))+missing('Neutral / 14-point lead / deficit, pressure splits and calibrated classification are not inferred from pooled means.'))}
const labels=['LE','LT','LG','MID','RG','RT','RE'],dirs=['left end','left tackle','left guard','middle','right guard','right tackle','right end'];
function rushers(){return arr(obj(off().roles).rushers).filter(x=>x.pos==='RB')}
function currentRB(){let rr=rushers();return rr.find(x=>x.player_id===player)??rr[0]}
function laneRows(rb){let p=obj(obj(selected().players)[rb?.player_id]);return arr(p.rushing_lanes?.status==='reviewed'?p.rushing_lanes.cells:p.research_rushing_lanes?.cells??p.rushing_lanes?.cells)}
function fieldRush(rb){let s=starters(opp(team)),o=starters(team);let dl=[s.LDE,s.LDT||s.NT,s.RDT,s.RDE].filter(Boolean);if(dl.length<4&&s.WLB)dl.unshift(s.WLB);let lb=[s.LILB||s.WLB,s.RILB||s.MLB,s.SLB];const def=arr(off().run_defense_by_direction),own=laneRows(rb),teamL=arr(off().run_game_by_direction);const c=dirs.map(d=>{const a=def.find(x=>x.direction===d),b=teamL.find(x=>x.direction===d);let z=tab==='Team usage'?b:tab==='DEF weakness'?a:a&&b?{ypc:a.ypc,carries:b.carries}:null;return !z?'':z.ypc>=5?'warm':''});let row=(names,cls='')=>'<div class="field-row '+cls+'">'+names.map(([slot,p])=>'<div class="person">'+(slot?'<small>'+esc(slot)+'</small>':'')+'<b title="'+esc(p)+'">'+esc(name(p))+'</b></div>').join('')+'</div>';let arrows=dirs.map((d,i)=>{let x=25+i*50;return '<path d="M175 42 Q'+(x+175)/2+' 25 '+x+' 1" fill="none" stroke="'+(c[i]?'#dec681':'#b1d8c3')+'" stroke-width="1.8" marker-end="url(#arr)"/>'}).join('');return '<div class="field rush-field" aria-label="Illustrative seven lane rushing field"><div class="lanes">'+c.map(k=>'<span class="lane '+k+'"></span>').join('')+'</div><div class="lane-head">'+labels.map(x=>'<span>'+x+'</span>').join('')+'</div>'+row(lb.map(p=>['',p]))+row(dl.map(p=>['',p]))+'<div class="los"></div>'+row(['LT','LG','C','RG','RT'].map(k=>[k,o[k]]),'ol')+'<svg viewBox="0 0 350 44" aria-label="Schematic lane arrows"><defs><marker id="arr" markerWidth="5" markerHeight="6" refX="4" refY="3" orient="auto"><path d="M0 0 L5 3 L0 6" fill="none" stroke="#a8d7ba"/></marker></defs>'+arrows+'</svg><div class="back">'+esc(rb?.full_name??rb?.player)+'</div><p class="field-caption">Schematic paths · '+(own.length?'individual lane data below':'individual lane data pending')+'</p></div><p class="note">Illustrative personnel alignment, not confirmed starting lineup. Carry share includes team rushing attempts.</p>'}
function heat(rb){let own=laneRows(rb),def=arr(off().run_defense_by_direction),tm=arr(off().run_game_by_direction);function row(title,src,key){return '<div class="metric">'+esc(title)+'</div>'+dirs.map(d=>{let x=src.find(r=>r.direction===d),v=x?.[key];return '<div class="cell '+(!present(v)?'na':key==='ypc'&&v>=5?'warm':'')+'">'+num(v,key==='ypc'?2:0)+'</div>'}).join('')}return '<h3>SEVEN-LANE DUAL HEATMAP</h3><div class="heatmap"><div></div>'+labels.map(x=>'<div class="head">'+x+'</div>').join('')+row('RB carries',own,'carries')+row('RB YPC',own,'ypc')+row('Team carries',tm,'carries')+row('DEF carries',def,'carries')+row('DEF YPC',def,'ypc')+'</div><p class="note">Source-window lanes; unknowns are not zero. Team tendencies never substitute for individual lanes.</p>'}
function rushOpportunity(rb){let log=arr(rb?.log).slice(-7),cc=log.map(x=>x.carries).filter(Number.isFinite),y=rb?.yards_per_carry,ro=arr(obj(off().opportunity).rushers).find(x=>x.player_id===rb?.player_id);return '<hr><h3>COMPARABLE RUNNING BACKS</h3>'+list(arr(selected().comparable_rbs),x=>esc(JSON.stringify(x)))+missing('No comparison classification is inferred from name or yardage alone.')+'<hr><h3>OPPORTUNITY & BREAKOUT</h3>'+metrics([['Recent average carries',num(rb?.carries_pg)],['Carry min',cc.length?Math.min(...cc):'—'],['Carry max',cc.length?Math.max(...cc):'—'],['Snap share',pct(rb?.snap_share)],['Backfield carry share',pct(rb?.carry_share)],['Goal-line proxy: red-zone carries',num(rb?.red_zone_carries,0)],['Model carry mean',num(ro?.carries_mean)],['Model rush mean',num(ro?.yards_mean)]])+list(log,x=>'W'+esc(x.week)+' · '+num(x.carries,0)+' carries · '+num(x.yards,0)+' yd')+details('Workload thresholds (deterministic, not probability)',metrics([40,60,80,100,120].map(n=>[n+' rush yards',typeof y==='number'&&y>0?Math.ceil(n/y)+' carries at '+num(y,2)+' YPC':'Unavailable'])))+missing('Scenario-conditioned opportunity, measured route share, contact and calibrated breakout probabilities unavailable unless specifically attested.')}
function tactical(){const panels={Field:defenseShell,Zones:zones,QB:qb,Routes:routes,Packages:packages};return header()+match()+control([data.home,data.away],team,'team',[data.home+' defense',data.away+' defense'])+control(Object.keys(panels),tab,'tab')+'<section id="active-panel">'+panels[tab]()+'</section>'+quick()+evidence()}
function rushing(){let rb=currentRB();player=rb?.player_id??null;return header()+control(codes,team,'team',codes.map(x=>x+' rushing'))+'<label><select id="rb-select" aria-label="Running back">'+rushers().map(x=>'<option value="'+esc(x.player_id)+'" '+(x.player_id===player?'selected':'')+'>'+esc(x.full_name??x.player)+'</option>').join('')+'</select></label><div class="stats">'+[['Carries/g',num(rb?.carries_pg)],['Rush yd/g',num(rb?.yards_pg)],['YPC',num(rb?.yards_per_carry,2)],['Carry share*',pct(rb?.carry_share)]].map(([k,v])=>'<div><span>'+esc(k)+'</span><b>'+esc(v)+'</b></div>').join('')+'</div>'+control(['Team usage','DEF weakness','Combined'],tab,'tab')+'<section id="active-panel">'+fieldRush(rb)+heat(rb)+'</section>'+rushOpportunity(rb)+evidence()}
function redraw(){root.innerHTML=kind==='tactical'?tactical():rushing()}
root.addEventListener('click',e=>{let b=e.target.closest('button');if(!b)return;if(b.dataset.team){team=b.dataset.team;player=null;redraw()}else if(b.dataset.tab){tab=b.dataset.tab;redraw()}});
root.addEventListener('change',e=>{if(e.target.id==='rb-select'){player=e.target.value;redraw()}});
redraw();
"""

