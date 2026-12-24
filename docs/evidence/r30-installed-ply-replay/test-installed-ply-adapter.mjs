// Pure adapter controls only: no SDK, npm, WASM, compiler or renderer runs.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {test} from 'node:test';
import {adaptPlyTest, PIN, REPLACEMENTS, TYPE_SOURCE, typeConfig,
  RUNTIME_FILES, verifyRuntimeReceipt, verifyTypeResolution} from './installed-ply-adapter.mjs';

const sourcePath = new URL('./r30-splats-ply.test.mjs',import.meta.url);
const source = readFileSync(sourcePath);
const sha = bytes=>createHash('sha256').update(bytes).digest('hex');

test('pinned R30 replay changes exactly the two imports and one WASM path',()=>{
  assert.equal(sha(source),PIN.sha256);
  const adapted=adaptPlyTest(source);
  assert.equal(adapted.sourceSha256,PIN.sha256);
  assert.equal(adapted.adaptedSha256,sha(adapted.source));
  const before=source.toString('utf8').split('\n'),after=adapted.source.split('\n');
  assert.equal(before.length,after.length);
  const changes=before.flatMap((line,i)=>line===after[i]?[]:[[line,after[i]]]);
  assert.deepEqual(changes,REPLACEMENTS);
  assert.equal(changes.length,3);
  assert.match(after.join('\n'),/R30_SH_WITNESS/);
  const wrong=Buffer.from(source);wrong[20]^=1;
  assert.throws(()=>adaptPlyTest(wrong),/source SHA-256/);
  assert.throws(()=>adaptPlyTest(Buffer.from(adapted.source)),/source SHA-256/);
});

test('fixed TypeScript configs have no aliases, external types or emit',()=>{
  for(const mode of ['NodeNext','Bundler']){
    const config=typeConfig(mode);
    assert.deepEqual(config.files,['ply-types.mts']);
    assert.deepEqual(config.compilerOptions,{target:'ES2022',module:mode==='NodeNext'?'NodeNext':'ESNext',
      moduleResolution:mode,lib:['ES2022','DOM'],strict:true,skipLibCheck:false,noEmit:true,types:[]});
  }
  assert.throws(()=>typeConfig('Classic'),/resolution mode/);
  assert.match(TYPE_SOURCE,/from "@tria-rs\/web"/);
  assert.match(TYPE_SOURCE,/from "@tria-rs\/web\/gpu"/);
  assert.match(TYPE_SOURCE,/loadPly\(buffer\)/);
  assert.match(TYPE_SOURCE,/loadPly\(bytes, 1\)/);
  assert.match(TYPE_SOURCE,/@ts-expect-error/);
});

const consumer=resolve('/synthetic-clean-consumer'),pkg=join(consumer,'node_modules','@tria-rs','web');
const compiler=resolve('/synthetic-pinned-typescript/lib');
const smoke=join(consumer,'ply-types.mts');
const core=join(pkg,'dist','index.d.ts'),gpu=join(pkg,'dist','gpu.d.ts');
const engine=join(pkg,'dist','engine.d.ts'),types=join(pkg,'dist','types.d.ts');
const files=[smoke,core,gpu,engine,types,join(pkg,'wasm','tria_wasm.d.ts'),join(compiler,'lib.dom.d.ts')];
const trace=([
  "======== Module name '@tria-rs/web' was successfully resolved to '"+core+"' with Package ID '@tria-rs/web/dist/index.d.ts@1.0.0'. ========",
  "======== Module name '@tria-rs/web/gpu' was successfully resolved to '"+gpu+"'. ========",
]).join('\n');
const packageReceipt={archiveSha256:PIN.packageSha256,files:files.filter(p=>p.startsWith(pkg+'/')).map(p=>({path:p.slice(pkg.length+1)}))};
const base={consumer,compilerLib:compiler,trace,files:files.join('\n'),typecheckExit:0,listExit:0,packageReceipt,canonical:p=>p};

for(const mode of ['NodeNext','Bundler']) test(mode+' validates actual installed-declaration resolution and rejects escapes',()=>{
  assert.deepEqual(verifyTypeResolution({...base,mode}),{mode,entryDeclarations:['dist/index.d.ts','dist/gpu.d.ts'],files:files.length});
  assert.throws(()=>verifyTypeResolution({...base,mode,trace:trace.replace(core,'/checkout/packages/tria-web/src/index.ts')}),/entry declaration/);
  assert.throws(()=>verifyTypeResolution({...base,mode,trace:trace.split('\n')[0]}),/entry declaration/);
  assert.throws(()=>verifyTypeResolution({...base,mode,trace:trace+'\n'+trace.replace(gpu,'/checkout/fake-gpu.d.ts')}),/entry declaration/);
  assert.throws(()=>verifyTypeResolution({...base,mode,files:base.files+'\n'+join(pkg,'src','engine.ts')}),/unapproved type input/);
  assert.throws(()=>verifyTypeResolution({...base,mode,files:base.files+'\n'+join(consumer,'ambient.d.ts')}),/unapproved type input/);
  assert.throws(()=>verifyTypeResolution({...base,mode,files:base.files+'\n'+join(pkg,'dist','stub.d.ts')}),/unapproved type input/);
  assert.throws(()=>verifyTypeResolution({...base,mode,files:base.files.replace(types,'/checkout/stub.d.ts')}),/unapproved type input/);
  assert.throws(()=>verifyTypeResolution({...base,mode,files:base.files.replace(engine,'')}),/missing emitted declaration/);
  assert.throws(()=>verifyTypeResolution({...base,mode,canonical:p=>p===pkg?'/checkout/packages/tria-web':p}),/symlink/);
  assert.throws(()=>verifyTypeResolution({...base,mode,typecheckExit:1}),/compiler exit/);
});

test('runtime receipt demands both exact JS and WASM local resolutions/hashes',()=>{
  const receipt={archiveSha256:PIN.packageSha256,files:Object.values(RUNTIME_FILES).map(path=>({path,sha256:sha(Buffer.from(path))}))};
  const observed=Object.fromEntries(Object.entries(RUNTIME_FILES).map(([spec,path])=>[spec,{path,sha256:sha(Buffer.from(path))}]));
  assert.deepEqual(verifyRuntimeReceipt(observed,receipt),observed);
  assert.throws(()=>verifyRuntimeReceipt(observed,{...receipt,archiveSha256:'0'.repeat(64)}),/package archive identity/);
  const bad=structuredClone(observed);
  bad['@tria-rs/web'].path='../src/index.ts';
  assert.throws(()=>verifyRuntimeReceipt(bad,receipt),/local runtime resolution/);
  const stale=structuredClone(observed);
  stale['@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm'].sha256='0'.repeat(64);
  assert.throws(()=>verifyRuntimeReceipt(stale,receipt),/runtime digest/);
  const missing=structuredClone(observed);delete missing['@tria-rs/web/gpu'];
  assert.throws(()=>verifyRuntimeReceipt(missing,receipt),/runtime inventory/);
});
