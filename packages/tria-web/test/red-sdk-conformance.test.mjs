// Contract regressions, tested via compiled dist and shipped WASM. No browser/GPU device needed.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import * as cpu from '../src/index.ts';
import * as assets from '../src/gpu.ts';
const bytes = path => readFileSync(new URL(path, import.meta.url));
cpu.initTriaSync(bytes('../wasm/tria_wasm_bg.wasm'));
assets.initTriaSync(bytes('../wasm/tria_wasm_gpu_bg.wasm'));
const ribbon = bytes('../../../crates/tria-assets/fixtures/ribbon.glb');
const make = (t, mod=cpu) => { const e = new mod.TriaEngine(64,64); t.after(()=>e.dispose()); return e; };
const empty = '{"nodes":[]}';
const ext = 'KHR_lights_punctual';
const sunModel = {asset:{version:'2.0'},extensionsUsed:[ext],
  extensions:{[ext]:{lights:[{type:'directional',color:[.4,.3,.2],intensity:2}]}},
  nodes:[{name:'sun',extensions:{[ext]:{light:0}}}],scenes:[{nodes:[0]}],scene:0};
const sun = e => JSON.parse(e.exportSceneJson()).sun;

for(const [entry, module] of [['CPU',cpu],['GPU-module CPU backend',assets]]) {
 test(entry+': older shader ID stays invalid after compiling a shader in replacement scene', t=>{
  const e=make(t,module); const old=e.shaderGraph.compilePreset('toon');
  e.importSceneJson(empty);
  assert.throws(()=>e.materials.fromShader(old));
  const fresh=e.shaderGraph.compilePreset('water');
  assert.notEqual(old,fresh);
  assert.equal(e.shaderGraph.getWgsl(old),undefined);
  assert.throws(()=>e.shaderGraph.getWgsl(0.5),/shaderId/);
  assert.ok(e.shaderGraph.getWgsl(fresh));
  const mat=e.materials.fromShader(fresh);
  assert.deepEqual(e.materials.get(mat).shadingModel,{shader:fresh});
  assert.throws(()=>e.materials.fromShader(old), 'stale shader ID resolved to replacement shader');
 });
 test(entry+': syncing a static child uses the new pose of its dynamic ancestor', t=>{
  const run=(childFirst)=>{
   const e=make(t,module),s=e.scene,p=e.physics;
   const parent=s.addGroup('parent',{position:[0,6,0]});
   const middle=s.addGroup('unbound intermediary',{parent});
   const child=s.addGroup('child',{parent:middle,position:[5,0,0]});
   let id; const linkChild=()=>id=p.addCapsule(child,.5,.5,0);
   if(childFirst) linkChild(); p.addSphere(parent,.5,1); if(!childFirst) linkChild();
   p.step(.1);
   const hit=p.raycast([5,10,0],[0,-1,0],10);
   assert.equal(hit.bodyId,id);
   assert.ok(s.worldPosition(parent)[1] < 6);
   return {node:s.worldPosition(child)[1], collider:hit.point[1]-1};
  };
  const control=run(false); assert.equal(control.node,control.collider);
  const variant=run(true); assert.ok(Math.abs(variant.node-variant.collider)<1e-5,JSON.stringify(variant));
 });
 test(entry+': capsule queries do not report an internal hemisphere seam or miss from inside', t=>{
  const e=make(t,module),p=e.physics; const n=e.scene.addGroup('capsule');
  const id=p.addCapsule(n,.5,2,0); const query=dir=>p.raycast([0,0,0],dir,10);
  const axial=query([0,1,0]), radial=query([1,0,0]);
  // Starting within a solid gives distance 0 for a sphere and a box in the same SDK.
  assert.deepEqual([axial?.bodyId,axial?.distance,radial?.bodyId,radial?.distance],[id,0,id,0]);
 });
 test(entry+': long ray parallel to but outside a sphere misses in representable coordinates', t=>{
  const e=make(t,module),p=e.physics; const n=e.scene.addGroup('sphere',{position:[100000,0,0]});
  p.addSphere(n,1,0); assert.equal(p.raycast([0,2,0],[1,0,0],100005),null);
 });
 test(entry+': rejected light edit leaves shadow state unchanged',t=>{
  const e=make(t,module),l=e.lights.addPoint({position:[0,0,0],color:[1,1,1],intensity:1,range:5});
  const stale=e.scene.addGroup('deleted');e.scene.remove(stale);
  const before=JSON.parse(e.exportSceneJson()).points;
  assert.throws(()=>e.lights.updatePoint(l,{castShadow:true,node:stale}),/nodeId/);
  assert.deepEqual(JSON.parse(e.exportSceneJson()).points,before);
  assert.throws(()=>e.lights.updatePoint(l,{castShadow:'false'}),/castShadow/);
  assert.deepEqual(JSON.parse(e.exportSceneJson()).points,before);
  e.lights.updatePoint(l,{castShadow:true});
  assert.ok(JSON.parse(e.exportSceneJson()).points[0].cast_shadow);
 });
}
test('rejected model placement preserves the incoming engine sun',async t=>{
 const e=make(t,assets);e.lights.clearSun();
 const stale=e.scene.addGroup('deleted');e.scene.remove(stale);
 await assert.rejects(e.models.loadGltf(sunModel,undefined,{parent:stale}),/nodeId/);
 await assert.rejects(e.models.loadGltf(sunModel,undefined,{scale:[NaN,1,1]}),/scale/);
 await assert.rejects(e.models.loadGltf(sunModel,undefined,{rotation:[0,0,0,0]}),/rotation/);
 assert.deepEqual(e.scene.ids(),[]);assert.equal(sun(e),null);
});
test('second model does not move the skinned mesh detached from a removed first model',t=>{
 const e=make(t,assets),s=e.scene;
 e.camera.lookAt({eye:[0,0,4],target:[0,0,0]});
 const a=e.models.loadGlb(ribbon),orphan=a.find('Ribbon');
 s.setParent(orphan,null,true);a.remove();assert.equal(s.getName(orphan),'Ribbon');
 const b=e.models.loadGlb(ribbon,{position:[10,0,0]});
 const before=s.worldBounds(orphan),pic=e.renderCpu();
 b.play(0,{loop:'once',time:1});
 const after=s.worldBounds(orphan),pic2=e.renderCpu();
 const changed=pic.reduce((n,v,i)=>n+(v!==pic2[i]),0);
 assert.deepEqual({maxY:after.max[1],changed},{maxY:before.max[1],changed:0});
});
test('positive controls: terrain snapshot stays live after geometry removal; import invalidates bodies', t=>{
 const e=make(t),p=e.physics; const g=e.geometries.create({positions:[-4,0,-4,0,0,4,4,0,-4]});
 const old=p.addStaticMesh(g);e.geometries.remove(g);
 const cast=()=>p.raycast([0,3,0],[0,-1,0],4);
 assert.equal(cast()?.bodyId,old);e.importSceneJson(empty);assert.equal(cast(),null);
 const next=p.addGround(1);assert.notEqual(next,old);assert.equal(cast()?.bodyId,next);
 assert.throws(()=>p.joinBall(old,next,[0,1,0]),/bodyId/);
});

test('model suns follow their nodes, restore the previous live owner, and respect user overrides',async t=>{
 const e=make(t,assets); e.lights.clearSun();
 const first=await e.models.loadGltf(sunModel);
 assert.deepEqual(sun(e).direction,[0,0,1]);
 const second=await e.models.loadGltf(sunModel,undefined,{euler:[0,Math.PI,0]});
 assert.ok(sun(e).direction[2]<-.99999); e.renderCpu();
 second.remove(); assert.deepEqual(sun(e).direction,[0,0,1]);
 const third=await e.models.loadGltf(sunModel);
 first.remove(); assert.deepEqual(sun(e).direction,[0,0,1]);
 // A light moved outside the model remains alive until its own node goes.
 const light=third.find('sun');e.scene.setParent(light,null);third.remove();
 assert.ok(sun(e));e.scene.remove(light);assert.equal(sun(e),null);
 const fourth=await e.models.loadGltf(sunModel);
 e.lights.setSun([1,0,0],[2,2,2]); fourth.remove();
 assert.deepEqual(sun(e),{direction:[1,0,0],color:[2,2,2]});
 const fifth=await e.models.loadGltf(sunModel);e.lights.clearSun();fifth.remove();
 assert.equal(sun(e),null);
});
