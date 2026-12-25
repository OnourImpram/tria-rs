import {test} from 'node:test';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {mkdtempSync,writeFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
const runner=fileURLToPath(new URL('./benchmark-render-paths.mjs',import.meta.url));
const cli=(...args)=>spawnSync(process.execPath,[runner,...args],{encoding:'utf8'});
const digest=body=>createHash('sha256').update(body).digest('hex');

test('explicit official release and historical archive cannot be selected together',()=>{
  const r=cli('--three-release-archive','official.tgz','--three-archive','historical.zip');
  assert.equal(r.status,1);assert.match(r.stderr,/mutually exclusive/);
});
test('official release archive is validated before renderer setup',()=>{
  const d=mkdtempSync(join(tmpdir(),'tria-r188-reject-'));
  try{const p=join(d,'bad.tgz');writeFileSync(p,'not an archive');
    const r=cli('--three-release-archive',p,'--cpu-only','--out',join(d,'out'));
    assert.equal(r.status,1);assert.match(r.stderr,/official archive byte count/i);
  }finally{rmSync(d,{recursive:true,force:true});}
});
test('official import needs actual matching entrypoint and browser response bytes, not just the catalog',async()=>{
  const {verifyOfficialImport}=await import('./same-scene-reference-release.mjs');
  const entry=Buffer.from('synthetic entry'),core=Buffer.from('synthetic core');
  const catalog={'three.webgpu.js':{bytes:entry.length,sha256:digest(entry)},'three.core.js':{bytes:core.length,sha256:digest(core)}};
  const server=Object.entries(catalog).map(([name,stat])=>({path:'/reference-release/'+name,status:200,...stat}));
  const browser=server.map(row=>({...row}));
  assert.deepEqual(verifyOfficialImport(catalog,server,browser,'188'),catalog);
  assert.throws(()=>verifyOfficialImport(catalog,server,browser,'188dev'),/revision/);
  assert.throws(()=>verifyOfficialImport(catalog,server.slice(1),browser.slice(1),'188'),/entrypoint/);
  assert.throws(()=>verifyOfficialImport(catalog,server,browser.slice(1),'188'),/response/);
  assert.throws(()=>verifyOfficialImport(catalog,server,[{...browser[0],sha256:'0'.repeat(64)},browser[1]],'188'),/response/);
  assert.throws(()=>verifyOfficialImport(catalog,[...server,{path:'/reference-release/unknown.js',status:404}],browser,'188'),/served/);
  assert.throws(()=>verifyOfficialImport(catalog,[{...server[0],path:'/reference/three.webgpu.js'},server[1]],browser,'188'),/served/);
});

test('official r188 accounts for actual authored scene and one required output triangle per render, not cumulative calls',async()=>{
  const {workload,officialReferenceStats}=await import('../packages/tria-web/examples/same-scene.mjs');
  assert.equal(typeof officialReferenceStats,'function');
  for(const side of [16,32]){
    const spec=workload(side),n=side*side,geometry={vertices:8,indices:36},before={calls:37,frameCalls:6,drawCalls:6,triangles:100,points:0,lines:0};
    const after={calls:39,frameCalls:8,drawCalls:8,triangles:100+12*n+1,points:0,lines:0};
    const actual=officialReferenceStats(spec,geometry,n,true,before,after);
    assert.equal(actual.instances,n);assert.equal(actual.triangles,12*n);assert.equal(actual.outputTriangles,1);assert.equal(actual.totalTriangles,12*n+1);
    assert.equal(actual.drawCalls,2);assert.equal(actual.sceneDrawCalls,1);assert.equal(actual.outputDrawCalls,1);
    assert.deepEqual(actual.referenceCounters.delta,{calls:2,frameCalls:2,drawCalls:2,triangles:12*n+1,points:0,lines:0});
    for(const bad of [{...after,triangles:after.triangles-1},{...after,triangles:after.triangles+1},{...after,calls:38},{...after,drawCalls:9},{...after,frameCalls:7},{...after,points:1},{...after,lines:1},{...after,drawCalls:undefined}])
      assert.throws(()=>officialReferenceStats(spec,geometry,n,true,before,bad),/official reference counters/);
    assert.throws(()=>officialReferenceStats(spec,{vertices:8,indices:33},n,true,before,after),/official reference geometry/);
    assert.throws(()=>officialReferenceStats(spec,geometry,n-1,true,before,after),/official reference geometry/);
    assert.throws(()=>officialReferenceStats(spec,geometry,n,false,before,after),/official reference geometry/);
  }
});

test('official r188 untimed native evidence requires the actual indexed scene draw and exact nonindexed output draw',async()=>{
  const {workload,officialReferenceStats,inspectOfficialReferenceDraws}=await import('../packages/tria-web/examples/same-scene.mjs');
  assert.equal(typeof inspectOfficialReferenceDraws,'function');
  const spec=workload(16),before={calls:0,frameCalls:0,drawCalls:0,triangles:0,points:0,lines:0};
  const stats=officialReferenceStats(spec,{vertices:8,indices:36},256,true,before,{...before,calls:2,frameCalls:2,drawCalls:2,triangles:3073});
  const scene={method:'drawIndexed',count:36,instances:256,first:0,baseVertex:0,firstInstance:0,topology:'triangle-list',samples:1,deviceId:3};
  const output={method:'draw',count:3,instances:1,first:0,firstInstance:0,topology:'triangle-list',samples:1,deviceId:3};
  const evidence={counts:[1],calls:2,unknown:0,draws:[scene,output]};
  assert.deepEqual(inspectOfficialReferenceDraws(spec,stats,evidence,3),{sceneTriangles:3072,outputTriangles:1,totalTriangles:3073,sceneDrawCalls:1,outputDrawCalls:1});
  for(const draws of [[scene],[output,scene],[scene,output,output],[{...scene,count:33},output],[{...scene,instances:255},output],[scene,{...output,count:6}],[scene,{...output,method:'drawIndirect'}],[scene,{...output,topology:'triangle-strip'}],[scene,{...output,deviceId:4}],[scene,{...output,samples:4}]])
    assert.throws(()=>inspectOfficialReferenceDraws(spec,stats,{...evidence,draws},3),/official reference native draws/);
  assert.throws(()=>inspectOfficialReferenceDraws(spec,stats,{...evidence,unknown:1},3),/official reference native draws/);
  assert.throws(()=>inspectOfficialReferenceDraws(spec,{...stats,triangles:3071},evidence,3),/official reference native draws/);
});
