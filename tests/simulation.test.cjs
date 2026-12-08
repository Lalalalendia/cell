const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const html=fs.readFileSync(path.join(__dirname,'..','index.html'),'utf8');
const source=html.match(/<script id="simulation">([\s\S]*?)<\/script>/)[1];
const sandbox={CellTypes:require('../cell-types.js')};vm.createContext(sandbox);vm.runInContext(source,sandbox);
const fresh=()=>sandbox.createSimulation({random:()=>0.5});
test('spawns 12 bacteria',()=>{assert.equal(fresh().state.bacteria.length,12)});
test('player moves right',()=>{const m=fresh(),x=m.state.player.x;m.step(.05,{x:1});assert.ok(m.state.player.x>x)});
test('phagocytosis requires proximity',()=>{const m=fresh();m.step(.05,{engulf:true});assert.equal(m.state.eaten,0)});
test('nearby bacterium is consumed once',()=>{const m=fresh(),p=m.state.player,b=m.state.bacteria[0];b.x=p.x;b.y=p.y;m.step(.01,{engulf:true});assert.equal(m.state.eaten,1);assert.equal(m.state.bacteria.length,11)});
test('cooldown prevents immediate second consumption',()=>{const m=fresh(),p=m.state.player;for(const b of m.state.bacteria){b.x=p.x;b.y=p.y}m.step(.01,{engulf:true});m.step(.01,{engulf:true});assert.equal(m.state.eaten,1)});
test('auto mode can finish scenario',()=>{const m=fresh();m.state.auto=true;for(let i=0;i<2400&&!m.state.done;i++)m.step(.05,{engulf:true});assert.equal(m.state.done,true);assert.equal(m.state.eaten,12)});
test('player stays inside field',()=>{const m=fresh();for(let i=0;i<600;i++)m.step(.05,{x:-1,y:-1});assert.ok(m.state.player.x>=m.state.player.r);assert.ok(m.state.player.y>=m.state.player.r)});
test('completed scenario does not advance simulation',()=>{const m=fresh();m.state.done=true;const t=m.state.elapsed;m.step(.05,{x:1,engulf:true});assert.equal(m.state.elapsed,t)});

test('other classes use preview behavior, not neutrophil scenario',()=>{for(const cellType of ['lymphocyte','monocyte']){const m=sandbox.createSimulation({cellType,random:()=>.5});assert.equal(m.state.cellType,cellType);assert.equal(m.state.behavior,'preview');assert.equal(m.state.targetCount,0);assert.equal(m.state.bacteria.length,0);m.state.auto=true;m.step(.05,{engulf:true});assert.equal(m.state.eaten,0);assert.equal(m.state.done,false)}});
test('class radius does not come from specimen crop pixels',()=>{const n=fresh(),m=sandbox.createSimulation({cellType:'monocyte'});assert.equal(n.state.player.r,24);assert.equal(m.state.player.r,37);assert.throws(()=>sandbox.createSimulation({cellType:'unknown'}),/Unknown cell class/)});

const eos=()=>sandbox.createSimulation({cellType:'eosinophil',random:()=>.5});
function closeToWorm(m){m.state.player.x=640-53;m.state.player.y=220;}
test('eosinophil has a single large target and no bacteria',()=>{const m=eos();assert.equal(m.state.behavior,'eosinophil');assert.equal(m.state.parasite.health,100);assert.equal(m.state.parasite.bursts,4);assert.equal(m.state.bacteria.length,0);assert.equal(m.state.eaten,0)});
test('degranulation out of range consumes nothing',()=>{const m=eos();m.step(.01,{degranulate:true});assert.equal(m.state.parasite.health,100);assert.equal(m.state.parasite.bursts,4);assert.equal(m.state.player.cooldown,0)});
test('contact release damages surface and cannot engulf',()=>{const m=eos();closeToWorm(m);assert.ok(m.inContact());m.step(.01,{engulf:true});assert.equal(m.state.parasite.health,100);m.step(.01,{degranulate:true});assert.equal(m.state.parasite.health,75);assert.equal(m.state.parasite.bursts,3);assert.equal(m.state.eaten,0);assert.ok(m.state.parasite.hit)});
test('cooldown blocks duplicate release',()=>{const m=eos();closeToWorm(m);m.step(.01,{degranulate:true});m.step(.05,{degranulate:true});assert.equal(m.state.parasite.bursts,3)});
test('four releases complete scenario and freeze progress',()=>{const m=eos();closeToWorm(m);for(let i=0;i<200;i++)m.step(.05,{degranulate:true});assert.equal(m.state.parasite.health,0);assert.equal(m.state.parasite.bursts,0);assert.equal(m.state.done,true);const t=m.state.elapsed;m.step(.05,{degranulate:true,x:1});assert.equal(m.state.elapsed,t);assert.equal(m.state.parasite.bursts,0)});
test('parasite contact stops penetration at first endpoint',()=>{const m=eos();m.state.player.x=550;m.state.player.y=220;for(let i=0;i<100;i++)m.step(.05,{x:1});assert.ok(m.state.player.x<=587.001);assert.ok(m.inContact())});
test('degranulation never affects neutrophil or previews',()=>{for(const cellType of ['neutrophil','monocyte','lymphocyte','basophil']){const m=sandbox.createSimulation({cellType});assert.equal(m.state.parasite,null);m.step(.05,{degranulate:true});assert.equal(m.state.eaten,0);assert.equal(m.state.done,false)}});

const baso=()=>sandbox.createSimulation({cellType:'basophil',random:()=>.5});
function closeToAllergen(m){m.state.player.x=560;m.state.player.y=270;}
test('basophil scenario starts at baseline, no bacteria or parasite',()=>{const m=baso();assert.equal(m.state.behavior,'basophil');assert.equal(m.state.bacteria.length,0);assert.equal(m.state.parasite,null);assert.equal(m.state.inflammation.released,false);assert.equal(m.state.inflammation.escaped,0);assert.equal(m.state.inflammation.tracers.length,8)});
test('baseline has no additional tracer escape or passive activation',()=>{const m=baso();closeToAllergen(m);for(let i=0;i<100;i++)m.step(.05);assert.equal(m.state.inflammation.released,false);assert.equal(m.state.inflammation.escaped,0)});
test('out-of-range release is ignored',()=>{const m=baso();m.step(.05,{histamine:true});assert.equal(m.state.inflammation.released,false);assert.equal(m.state.inflammation.escaped,0)});
test('activation requires its own action and nearby allergen',()=>{const m=baso();closeToAllergen(m);assert.ok(m.canReleaseHistamine());m.step(.05,{engulf:true,degranulate:true});assert.equal(m.state.inflammation.released,false);m.step(.05,{histamine:true});assert.equal(m.state.inflammation.released,true);assert.equal(m.state.inflammation.escaped,0);assert.equal(m.state.eaten,0)});
test('release occurs once, observation completes with all eight extra tracers',()=>{const m=baso();closeToAllergen(m);m.step(.05,{histamine:true});const origin=m.state.inflammation.origin;assert.equal(m.canReleaseHistamine(),false);for(let i=0;i<100;i++)m.step(.05,{histamine:true,x:-1});assert.equal(m.state.inflammation.origin,origin);assert.equal(m.state.inflammation.escaped,8);assert.ok(m.state.inflammation.tracers.every(t=>t.crossed));assert.equal(m.state.done,true);const time=m.state.elapsed;m.step(.05,{histamine:true});assert.equal(m.state.elapsed,time)});
test('basophil stays inside the vessel in this simplified scenario',()=>{const m=baso();for(let i=0;i<150;i++)m.step(.05,{y:-1});assert.equal(m.state.player.y,m.state.inflammation.top+m.state.player.r);for(let i=0;i<150;i++)m.step(.05,{y:1});assert.equal(m.state.player.y,m.state.inflammation.bottom-m.state.player.r)});
test('histamine action cannot activate other classes',()=>{for(const cellType of ['neutrophil','eosinophil','monocyte','lymphocyte']){const m=sandbox.createSimulation({cellType});assert.equal(m.state.inflammation,null);m.step(.05,{histamine:true});assert.equal(m.state.done,false);assert.equal(m.state.eaten,0)}});
