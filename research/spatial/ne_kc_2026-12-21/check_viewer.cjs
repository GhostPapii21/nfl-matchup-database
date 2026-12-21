const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const html=fs.readFileSync(process.argv[2],'utf8');
class El {
  constructor(tag){this.tag=tag;this.children=[];this.style={};this.value='';this.textContent='';this.listeners={};}
  appendChild(el){this.children.push(el);}
  replaceChildren(){this.children=[];}
  addEventListener(name,callback){this.listeners[name]=callback;}
}
const ids=Object.fromEntries(['data','team','window','receiver','pos','shell','rusher','direction','context','pass','unknown','rush','positional'].map(id=>[id,new El(id)]));
Object.assign(ids.data,{textContent:html.match(/id=data>(.*?)<\/script>/s)[1]});
Object.assign(ids.team,{value:'NE'});
Object.assign(ids.window,{value:'w01_w14'});
Object.assign(ids.pos,{value:'All'});
Object.assign(ids.shell,{value:'Off'});
vm.runInNewContext(html.match(/<script>(.*?)<\/script>/s)[1],{document:{getElementById:id=>ids[id],createElement:tag=>new El(tag)}});
assert.equal(ids.pass.children.length,12); assert.match(ids.context.textContent,/Tommy DeVito/);
assert.match(ids.unknown.textContent,/unknown pass zones/i); assert.equal(ids.receiver.children.length,10);
ids.team.value='KC';ids.team.listeners.change();
assert.equal(ids.pass.children.length,12);assert.match(ids.context.textContent,/Patrick Mahomes/);
assert.equal(ids.receiver.children.length,9);assert.equal(ids.rush.children[0].children[1].children.length,8);
ids.shell.value='Cover 3';ids.shell.listeners.change();
const tags=ids.pass.children.flatMap(x=>x.children).filter(x=>x.className==='def');
assert.ok(tags.length>=3&&tags.every(x=>x.textContent.includes('(schematic)')));
ids.window.value='last5_team_games';ids.window.listeners.change();assert.equal(ids.pass.children.length,12);
ids.pos.value='RB';ids.pos.listeners.change();assert.ok(ids.pass.children.every(x=>x.style.background==='#d5ded9'));
console.log('PASS: 12 passing cells and explicit unknown; 8 rushing rows; both teams, last-five, position and schematic-shell controls execute.');
