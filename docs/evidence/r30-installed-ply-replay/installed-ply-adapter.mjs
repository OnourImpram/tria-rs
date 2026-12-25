// Test-only R30 independent consumer replay adapter. No npm, SDK or renderer
// execution here; exact final-source and actual fresh package identities.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {existsSync,readFileSync,realpathSync,writeFileSync} from 'node:fs';
import {dirname,join,resolve,isAbsolute,basename} from 'node:path';
import {fileURLToPath} from 'node:url';

export const PIN=Object.freeze({
  sourceCommit:'12480113842e2fc53a88d96aa76bfde30dd6ecb4',
  sourceBlob:'f865c9782ed12dbfd5df5f9ef917ebdf2de727d9',
  sha256:'d3c7b4d7e2c52e23a550e4f3fc1267793d55a7ab98393e07f1ecfab2bb7ecbad',
  packageSha256:'2e32296bc792fcb596745695353a5c5053920a909a2fcf22c54ddfffa44674a1',
  bindingInputSha256:'1b17f0ed6db8f717a5c82ec480d7b05dd6a6eef1175dbebe61adc01f081449a3',
});
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
export const REPLACEMENTS=Object.freeze([
  ['import * as cpu from "../src/index.ts";','import * as cpu from "@tria-rs/web";'],
  ['import * as gpu from "../src/gpu.ts";','import * as gpu from "@tria-rs/web/gpu";'],
  ['  mod.initTriaSync(readFileSync(new URL("../wasm/"+file,import.meta.url)));',
    '  mod.initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/"+file))));'],
]);
export function adaptPlyTest(bytes){
  assert.equal(sha(bytes),PIN.sha256,'Unexpected R30 source SHA-256');
  const lines=bytes.toString('utf8').split('\n');
  for(const [before,after] of REPLACEMENTS){
    assert.equal(lines.filter(line=>line===before).length,1,'Expected one exact import/WASM anchor');
    lines[lines.indexOf(before)]=after;
  }
  const source=lines.join('\n');
  return {source,sourceSha256:PIN.sha256,adaptedSha256:sha(source)};
}

export const TYPE_SOURCE=`// Compile only, do not execute; public declarations from installed npm.
import { TriaEngine as CpuEngine, type FileData as CpuFileData } from "@tria-rs/web";
import { TriaEngine as AssetEngine, type FileData as AssetFileData } from "@tria-rs/web/gpu";

declare const cpu: CpuEngine;
declare const asset: AssetEngine;
const buffer = new ArrayBuffer(4);
const bytes = new Uint8Array(4);
const cpuBytes: CpuFileData = bytes;
const assetBytes: AssetFileData = buffer;
const results: number[] = [
  cpu.splats.loadPly(buffer), cpu.splats.loadPly(bytes, 1),
  asset.splats.loadPly(assetBytes), asset.splats.loadPly(cpuBytes, 1),
  cpu.splats.shDegree(), asset.splats.shDegree(),
  cpu.splats.project(), asset.splats.project(), cpu.telemetry().splats,
];
// @ts-expect-error Count is a number, not a string.
cpu.splats.loadPly(bytes, "1");
// @ts-expect-error PLY file input is a byte view or ArrayBuffer.
asset.splats.loadPly("ply");
// @ts-expect-error Float32Array is not a PLY file byte view.
cpu.splats.loadPly(new Float32Array(4));
// @ts-expect-error DataView is not a PLY file byte view.
asset.splats.loadPly(new DataView(buffer));
void results;
`;
export function typeConfig(mode){
  assert.ok(['NodeNext','Bundler'].includes(mode),'Unexpected resolution mode');
  return {compilerOptions:{target:'ES2022',module:mode==='NodeNext'?'NodeNext':'ESNext',moduleResolution:mode,
    lib:['ES2022','DOM'],strict:true,skipLibCheck:false,noEmit:true,types:[]},files:['ply-types.mts']};
}

export const RUNTIME_FILES=Object.freeze({
  '@tria-rs/web':'dist/index.js',
  '@tria-rs/web/gpu':'dist/gpu.js',
  '@tria-rs/web/wasm/tria_wasm_bg.wasm':'wasm/tria_wasm_bg.wasm',
  '@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm':'wasm/tria_wasm_gpu_bg.wasm',
});
function receiptFiles(receipt){
  assert.equal(receipt.archiveSha256,PIN.packageSha256,'Unexpected audited package archive identity');
  const map=new Map();
  for(const file of receipt.files){
    assert.ok(!map.has(file.path),'Duplicate package receipt path');
    map.set(file.path,file);
  }
  return map;
}
// Actual probe in the consumer below resolves public package URLs and checks
// canonical paths *before reading*. Receipt verification alone uses no SDK.
export function verifyRuntimeReceipt(observed,receipt){
  const files=receiptFiles(receipt);
  assert.deepEqual(Object.keys(observed).sort(),Object.keys(RUNTIME_FILES).sort(),'Unexpected runtime inventory');
  for(const [spec,path] of Object.entries(RUNTIME_FILES)){
    assert.equal(observed[spec].path,path,'Unexpected local runtime resolution');
    const expected=files.get(path)?.sha256;
    assert.match(expected??'',/^[a-f0-9]{64}$/,'Missing runtime digest in package receipt');
    assert.equal(observed[spec].sha256,expected,'Unexpected runtime digest');
  }
  return observed;
}
export const RUNTIME_PROBE_SOURCE=`// Run in clean installed consumer; does not import/evaluate SDK or WASM.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync,realpathSync} from 'node:fs';
import {dirname,join} from 'node:path';
import {fileURLToPath} from 'node:url';
const root=join(dirname(fileURLToPath(import.meta.url)),'node_modules','@tria-rs','web');
assert.equal(realpathSync(root),root,'Unexpected local package symlink');
const observed={};
for(const [spec,path] of Object.entries(${JSON.stringify(RUNTIME_FILES)})){
  const url=new URL(import.meta.resolve(spec));
  const expected=join(root,path);
  assert.ok(url.protocol==='file:' && !url.search && !url.hash,'Unexpected module URL');
  assert.equal(fileURLToPath(url),expected,'Unexpected nonlocal module resolution: '+spec);
  assert.equal(realpathSync(expected),expected,'Unexpected module symlink: '+spec);
  observed[spec]={path,sha256:createHash('sha256').update(readFileSync(expected)).digest('hex')};
}
console.log(JSON.stringify(observed,null,2));
`;

// Validate actual traceResolution and listFilesOnly outputs in either pinned
// config. This never runs a compiler. A zero typecheck exit alone is not proof
// that declarations came from the archive rather than source aliases/stubs.
export function verifyTypeResolution({mode,consumer,compilerLib,trace,files,typecheckExit,listExit,
  packageReceipt,canonical=realpathSync}){
  typeConfig(mode);
  assert.ok(typecheckExit===0 && listExit===0,'Nonzero compiler exit');
  consumer=resolve(consumer); compilerLib=resolve(compilerLib);
  const pkg=join(consumer,'node_modules','@tria-rs','web'),smoke=join(consumer,'ply-types.mts');
  for(const path of [consumer,pkg,compilerLib]) assert.equal(canonical(path),path,'Unexpected source resolver symlink');
  const expected={'@tria-rs/web':join(pkg,'dist','index.d.ts'),'@tria-rs/web/gpu':join(pkg,'dist','gpu.d.ts')};
  const found=new Map(Object.keys(expected).map(spec=>[spec,[]]));
  for(const line of trace.split(/\r?\n/)){
    const m=line.match(/^======== Module name '([^']+)' was successfully resolved to '([^']+)'/);
    if(m && found.has(m[1])) found.get(m[1]).push(m[2]);
  }
  for(const [spec,paths] of found){
    assert.ok(paths.length>0 && paths.every(p=>resolve(p)===expected[spec] && canonical(p)===expected[spec]),
      'Unexpected or missing installed entry declaration: '+spec);
  }
  const permitted=receiptFiles(packageReceipt),seen=new Set();
  for(const raw of files.split(/\r?\n/).filter(Boolean)){
    assert.ok(isAbsolute(raw),'Unexpected relative compiler file');
    const path=resolve(raw);
    assert.equal(canonical(path),path,'Unexpected type input symlink');
    const packageRelative=path.startsWith(pkg+'/')?path.slice(pkg.length+1):null;
    const packageDecl=packageRelative!==null && /^(dist|wasm)\/[\w.-]+\.d\.ts$/.test(packageRelative) && permitted.has(packageRelative);
    const compilerDecl=dirname(path)===compilerLib && /^lib(?:\.[\w.-]+)?\.d\.ts$/.test(basename(path));
    assert.ok(path===smoke || packageDecl || compilerDecl,'Unexpected unapproved type input');
    assert.ok(!seen.has(path),'Unexpected duplicate type input');
    seen.add(path);
  }
  for(const path of [smoke,...Object.values(expected),join(pkg,'dist','engine.d.ts'),join(pkg,'dist','types.d.ts')]){
    assert.ok(seen.has(path),'Unexpected missing emitted declaration or smoke source');
  }
  return {mode,entryDeclarations:['dist/index.d.ts','dist/gpu.d.ts'],files:seen.size};
}

function prepare(sourcePath,consumer){
  const adapted=adaptPlyTest(readFileSync(sourcePath));
  consumer=resolve(consumer);
  assert.equal(realpathSync(consumer),consumer,'Expected real isolated consumer directory');
  const outputs={
    'installed-ply.test.mjs':adapted.source,'ply-types.mts':TYPE_SOURCE,
    'tsconfig.nodenext.json':JSON.stringify(typeConfig('NodeNext'),null,2)+'\n',
    'tsconfig.bundler.json':JSON.stringify(typeConfig('Bundler'),null,2)+'\n',
    'resolution-probe.mjs':RUNTIME_PROBE_SOURCE,
  };
  for(const name of Object.keys(outputs)) assert.ok(!existsSync(join(consumer,name)),'Replay target already exists');
  for(const [name,content] of Object.entries(outputs)) writeFileSync(join(consumer,name),content,{flag:'wx'});
  return {status:'PREPARED ONLY',sourceSha256:adapted.sourceSha256,adaptedSha256:adapted.adaptedSha256,
    outputSha256:Object.fromEntries(Object.entries(outputs).map(([name,content])=>[name,sha(content)]))};
}
if(process.argv[1] && resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const [source,consumer,...extra]=process.argv.slice(2);
  assert.ok(source && consumer && !extra.length,'Usage: node installed-ply-adapter.mjs /path/to/pinned/source-test.mjs /path/to/isolated-consumer');
  console.log(JSON.stringify(prepare(source,consumer),null,2));
}
