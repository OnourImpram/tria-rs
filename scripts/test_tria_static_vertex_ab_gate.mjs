import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {assertStaticVertexDraws,assertStaticVertexStable,assertStaticVertexPair,assertStaticVertexSourceScope} from './tria-static-vertex-ab-gate.mjs';

const stats=n=>({instances:n,triangles:12*n,drawCalls:1,shadowDrawCalls:0,residentMeshes:1,residentTextures:0});
const d=format=>({deviceId:7,format});
function trace(variant,n=256,format='rgba8unorm',sceneFormat='rgba16float'){
  const common={topology:'triangle-list',samples:1,deviceId:7,first:0,firstInstance:0};
  const selected=variant==='candidate';
  return {calls:2,counts:[1],unknown:0,draws:[
    {method:'drawIndexed',count:36,instances:n,baseVertex:0,...common,vertexEntry:selected?'vs_unlit_opaque_untextured_static':'vs_main',fragmentEntry:selected?'fs_unlit_opaque_untextured_static':'fs_unlit_opaque_untextured',pipelineLabel:selected?'Tria static untextured opaque unlit cull':'Tria untextured opaque unlit cull',colorTargets:[sceneFormat]},
    {method:'draw',count:3,instances:1,...common,vertexEntry:'vs_fullscreen',fragmentEntry:format.endsWith('-srgb')?'fs_post_linear_plain':'fs_post_linear_plain_encode',pipelineLabel:'Tria Post plain linear -> target',colorTargets:[format]},
  ]};
}
test('exact static VS/FS treatment and unchanged actual specialized post across both sizes and target encodings',()=>{
  for(const n of [256,1024])for(const scene of ['rgba16float','rgba8unorm'])for(const format of ['rgba8unorm','bgra8unorm','rgba8unorm-srgb','bgra8unorm-srgb']){
    const a=assertStaticVertexDraws('baseline',n,stats(n),trace('baseline',n,format,scene),d(format));
    const b=assertStaticVertexDraws('candidate',n,stats(n),trace('candidate',n,format,scene),d(format));
    assert.equal(a.postEntry,b.postEntry);assert.equal(a.sceneVertexEntry,'vs_main');
    assert.equal(b.sceneVertexEntry,'vs_unlit_opaque_untextured_static');assert.equal(b.sceneEntry,'fs_unlit_opaque_untextured_static');
    assert.doesNotThrow(()=>assertStaticVertexPair(a,b));assert.doesNotThrow(()=>assertStaticVertexStable(b,structuredClone(b)));
    assert.throws(()=>assertStaticVertexPair(b,a));assert.throws(()=>assertStaticVertexStable(a,b));
  }
});
test('reject missing/half-applied scene treatment, generic post, wrong targets, hidden draws, foreign device and bad native stats',()=>{
  for(const change of [
    e=>e.draws[0].vertexEntry='vs_main',e=>e.draws[0].fragmentEntry='fs_unlit_opaque_untextured',
    e=>e.draws[0].vertexEntry=null,e=>e.draws[0].fragmentEntry='fs_main',
    e=>e.draws[0].pipelineLabel='Tria untextured opaque unlit cull',
    e=>e.draws[1].fragmentEntry='fs_main',e=>e.draws[1].fragmentEntry='fs_post_linear_plain',
    e=>e.draws[1].vertexEntry='vs_main',e=>e.draws[1].pipelineLabel='Tria Post -> target',
    e=>e.draws[0].colorTargets=['r32float'],e=>e.draws[1].colorTargets=['rgba8unorm-srgb'],
    e=>e.draws[1].colorTargets=['rgba8unorm','rgba8unorm'],e=>delete e.draws[1].colorTargets,
    e=>e.draws[0].count=35,e=>e.draws[0].instances=255,e=>e.draws[1].count=4,e=>e.draws[1].deviceId=6,
    e=>e.draws[0].samples=4,e=>e.counts=[1,4],e=>e.draws.push(e.draws[1]),e=>e.calls=3,e=>e.unknown=1,
  ]){const e=trace('candidate');change(e);assert.throws(()=>assertStaticVertexDraws('candidate',256,stats(256),e,d('rgba8unorm')));}
  assert.throws(()=>assertStaticVertexDraws('baseline',256,stats(256),trace('candidate'),d('rgba8unorm')));
  assert.throws(()=>assertStaticVertexDraws('candidate',256,{...stats(256),drawCalls:2},trace('candidate'),d('rgba8unorm')));
  const a=assertStaticVertexDraws('baseline',256,stats(256),trace('baseline'),d('rgba8unorm'));
  const b=assertStaticVertexDraws('candidate',256,stats(256),trace('candidate',256,'rgba8unorm','rgba8unorm'),d('rgba8unorm'));
  assert.throws(()=>assertStaticVertexPair(a,b));
  for(const k of ['postEntry','outputFormat','sceneTriangles','outputDrawCalls'])assert.throws(()=>assertStaticVertexPair(a,{...b,[k]:null}));
});
test('causal scope pins all eight product paths and rejects missing, extra, duplicate, wrong-content/source-mode rows',()=>{
  const raw=readFileSync(new URL('./tria-static-vertex-ab-scope.json',import.meta.url));
  assert.equal(createHash('sha256').update(raw).digest('hex'),'8eb0ad819d2a45f84aed5f4c667b7b40322467c8796bf5b4fedac924e9b8c9b6');
  const scope=JSON.parse(raw);
  const hash=(v,p)=>{const item=scope.product.find(x=>x.path===p);return v==='baseline'?item.old:item.new;};
  const rows=[
    ...scope.product.map(p=>(p.old===null?'A':'M')+'\t'+p.path),...scope.harness.map(p=>'A\t'+p),
    ...[...scope.requiredGenerated,...scope.metadata].map(p=>'M\t'+p),
  ].sort();
  const expected={ownerCommit:'e31c50643a8fc47aae5f5223e3fcc98d9617438b',ownerTree:'7460db2c490fcb1aef841423088e58e9b9e65cdc',paths:rows.length};
  assert.equal(scope.product.length,8);
  assert.deepEqual(assertStaticVertexSourceScope(rows,scope,hash),expected);
  const other=[...rows,'M\t'+scope.optionalGenerated[0]];
  assert.equal(assertStaticVertexSourceScope(other,scope,hash).paths,rows.length+1);
  for(const invalid of [
    rows.slice(1),[...rows,rows[0]],[...rows,'M\tcrates/tria-wgpu/shaders/post_v4.wgsl'],
    [...rows,'M\tpackages/tria-web/src/engine.ts'],[...rows,'A\tdocs/unrelated.md'],
    rows.map((x,i)=>i===0?'D'+x.slice(1):x),[...rows,'M\tpath\textra'],[...rows,'A\t'+scope.optionalGenerated[0]],
  ])assert.throws(()=>assertStaticVertexSourceScope(invalid,scope,hash));
  for(const wrong of ['baseline','candidate'])
    assert.throws(()=>assertStaticVertexSourceScope(rows,scope,(v,p)=>v===wrong&&p===scope.product[0].path?'wrong':hash(v,p)));
});
