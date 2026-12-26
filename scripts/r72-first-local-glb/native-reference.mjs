// R72 test-only original analytic GLB and independent installed CPU oracle.
// No product preview, remote fetch, Three.js runtime, or external asset.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync, realpathSync, truncateSync } from 'node:fs';
import { dirname, join, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
const SHA=b=>createHash('sha256').update(b).digest('hex');
const pair=b=>({bytes:b.length,sha256:SHA(b)});
export const VIEW=[192,144];
export const CLEAR=[.02,.025,.03,1];
export const MAX=64*1024*1024;
const pos=[-1,-1,0,1,-1,0,1,1,0,-1,1,0],normal=Array.from({length:4},()=>[0,0,1]).flat(),indices=[0,1,2,0,2,3];
export const BOUNDS={min:[2,-3,0],max:[6,-1,0],center:[4,-2,0],size:[4,2,0]};
function jsonChunk(doc){const raw=Buffer.from(JSON.stringify(doc));return Buffer.concat([raw,Buffer.alloc((4-raw.length%4)%4,32)]);}
function container(doc,bin){
 const js=jsonChunk(doc),total=20+js.length+(bin?8+bin.length:0),out=Buffer.alloc(total);
 out.write('glTF',0,'ascii');out.writeUInt32LE(2,4);out.writeUInt32LE(total,8);out.writeUInt32LE(js.length,12);out.writeUInt32LE(0x4e4f534a,16);js.copy(out,20);
 if(bin){out.writeUInt32LE(bin.length,20+js.length);out.writeUInt32LE(0x004e4942,24+js.length);bin.copy(out,28+js.length);}
 return out;
}
export function ownGLB(kind='own'){
 const data=Buffer.alloc(108);[...pos,...normal].forEach((v,i)=>data.writeFloatLE(v,i*4));indices.forEach((v,i)=>data.writeUInt16LE(v,96+i*2));
 const doc={asset:{version:'2.0',generator:'Tria R72 independently authored analytic quad fixture'},extensionsUsed:['KHR_materials_unlit'],scene:0,
  scenes:[{nodes:[0]}],nodes:[{name:'OwnQuad',mesh:0,translation:[4,-2,0],scale:[2,1,1]}],
  meshes:[{primitives:[{attributes:{POSITION:0,NORMAL:1},indices:2,material:0,mode:4}]}],
  materials:[{name:'OwnRed',extensions:{KHR_materials_unlit:{}},pbrMetallicRoughness:{baseColorFactor:[1,0,0,1]}}],
  buffers:[{byteLength:data.length}],bufferViews:[{buffer:0,byteOffset:0,byteLength:48,target:34962},{buffer:0,byteOffset:48,byteLength:48,target:34962},{buffer:0,byteOffset:96,byteLength:12,target:34963}],
  accessors:[{bufferView:0,componentType:5126,count:4,type:'VEC3',min:[-1,-1,0],max:[1,1,0]},{bufferView:1,componentType:5126,count:4,type:'VEC3'},{bufferView:2,componentType:5123,count:6,type:'SCALAR'}]};
 if(kind==='external'){doc.buffers[0].uri='outside.bin';return container(doc,null);}
 if(kind==='empty')return container({asset:doc.asset,scene:0,scenes:[{nodes:[]}]},null);
 if(kind==='blank'){doc.materials[0].alphaMode='BLEND';doc.materials[0].pbrMetallicRoughness.baseColorFactor=[1,0,0,0];}
 else assert.equal(kind,'own');
 return container(doc,data);
}
function parseFixture(buf){
 assert.equal(buf.toString('ascii',0,4),'glTF');assert.equal(buf.readUInt32LE(4),2);assert.equal(buf.readUInt32LE(8),buf.length);
 const n=buf.readUInt32LE(12);assert.equal(n%4,0);assert.equal(buf.readUInt32LE(16),0x4e4f534a);
 return JSON.parse(buf.subarray(20,20+n).toString('utf8'));
}
export function pure(){
 const a=ownGLB(),b=ownGLB();assert.deepEqual(a,b);const d=parseFixture(a);assert.deepEqual(d.nodes[0].translation,[4,-2,0]);assert.deepEqual(d.nodes[0].scale,[2,1,1]);
 assert.deepEqual(d.accessors[0].min,[-1,-1,0]);assert.deepEqual(d.accessors[0].max,[1,1,0]);assert.equal(d.accessors[2].count,6);
 const n=a.readUInt32LE(12),offset=28+n;assert.equal(a.readUInt32LE(20+n),108);assert.equal(a.readUInt32LE(24+n),0x004e4942);
 assert.deepEqual(Array.from({length:12},(_,i)=>a.readFloatLE(offset+i*4)),pos);assert.deepEqual(Array.from({length:12},(_,i)=>a.readFloatLE(offset+48+i*4)),normal);assert.deepEqual(Array.from({length:6},(_,i)=>a.readUInt16LE(offset+96+i*2)),indices);
 assert.deepEqual(BOUNDS,{min:[2,-3,0],max:[6,-1,0],center:[4,-2,0],size:[4,2,0]});
 assert.equal(parseFixture(ownGLB('external')).buffers[0].uri,'outside.bin');assert.deepEqual(parseFixture(ownGLB('empty')).scenes[0].nodes,[]);assert.equal(parseFixture(ownGLB('blank')).materials[0].pbrMetallicRoughness.baseColorFactor[3],0);
 console.log(JSON.stringify({scope:'Pure test-only deterministic analytic local GLB fixtures; no actual engine claim',own:pair(a),external:pair(ownGLB('external')),empty:pair(ownGLB('empty')),blank:pair(ownGLB('blank')),bounds:BOUNDS}));
}
const write=(p,b)=>writeFileSync(p,b,{flag:'wx'});
async function actual(known,out){
 // Resolve from the clean consumer, not this repository or a global npm path.
 const here=realpathSync(dirname(fileURLToPath(import.meta.url))),prefix=join(here,'node_modules','@tria-rs','web')+sep;
 const modulePath=realpathSync(fileURLToPath(import.meta.resolve('@tria-rs/web/gpu'))),wasmPath=realpathSync(fileURLToPath(import.meta.resolve('@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm')));
 assert(modulePath.startsWith(prefix)&&wasmPath.startsWith(prefix));
 const {initTriaSync,TriaEngine,version}=await import('@tria-rs/web/gpu');const wasm=readFileSync(wasmPath);initTriaSync(wasm);
 const source=readFileSync(known);assert.equal(SHA(source),'61fe03bc0e2e1c2eb8ffba19ca88da71079175c234980015c7c779d80c0f1579');
 mkdirSync(out);const f=join(out,'fixtures');mkdirSync(f);
 for(const k of ['own','external','empty','blank'])write(join(f,k+'.glb'),ownGLB(k));
 write(join(f,'truncated.glb'),ownGLB().subarray(0,-1));write(join(f,'bad.glb'),Buffer.from('not glTF'));let large=join(f,'oversize.glb');write(large,Buffer.alloc(0));truncateSync(large,MAX+1);
 const rows=[];
 // Fixed prospective preview inputs, independently rendered using existing API.
 // Each fixture uses a fresh actual CPU engine, no previous scene/renderer reuse.
 function render(bytes,name,run){
  const e=new TriaEngine(...VIEW);try{
   e.setClearColor(CLEAR);e.postProcess.set({toneMap:'linear'});e.camera.lookAt({eye:[0,0,3],target:[0,0,0]});
   e.lights.setSun([.5,.8,.4],[3,3,3]);e.lights.enableStudioIbl(.6);
   const blank=Buffer.from(e.renderCpu());const model=e.models.loadGlb(bytes,{name:'Imported asset'});
   assert.deepEqual(model.warnings,[]);assert.deepEqual(model.clips,[]);
   const bounds=e.scene.worldBounds(model.root);assert(bounds&&e.camera.fit(model.root));
   const quad=name==='own';assert.deepEqual(bounds,quad?BOUNDS:{min:[-.5,-.75,0],max:[1.5,.75,0],center:[.5,0,0],size:[2,1.5,0]});
   const node=model.find(quad?'OwnQuad':'BridgeTriangle');assert(node!==undefined);
   const mat=model.material(quad?'OwnRed':'BridgeBlue');assert(mat!==undefined);assert.deepEqual(e.scene.getMaterials(node),[mat]);assert.deepEqual(e.materials.get(mat).baseColor,quad?[1,0,0,1]:[0,0,1,1]);assert.equal(e.materials.get(mat).unlit,true);
   const rgba=Buffer.from(e.renderCpu()),png=Buffer.from(e.exportPng());assert.equal(rgba.length,VIEW[0]*VIEW[1]*4);
   assert.equal(png.toString('hex',0,8),'89504e470d0a1a0a');assert.deepEqual([png.readUInt32BE(16),png.readUInt32BE(20)],VIEW);
   let changedPixels=0;for(let i=0;i<rgba.length;i+=4)if(!rgba.subarray(i,i+4).equals(blank.subarray(i,i+4)))changedPixels++;
   assert(changedPixels>100&&changedPixels<VIEW[0]*VIEW[1]);
   const pixel=[96,72],off=(pixel[1]*VIEW[0]+pixel[0])*4,center=[...rgba.subarray(off,off+4)];assert.deepEqual(center,quad?[255,0,0,255]:[0,0,255,255]);
   const hit=e.pickPixel(...pixel);assert.equal(hit?.nodeId,node);assert.equal(hit.primitive.kind,'triangle');assert(quad?[0,1].includes(hit.primitive.index):hit.primitive.index===0);
   write(join(out,`${name}-${run}.rgba`),rgba);write(join(out,`${name}-${run}.png`),png);
   return {name,run,input:pair(bytes),bounds,changedPixels,center,hit:{node:e.scene.getName(hit.nodeId),primitive:hit.primitive},rgba:pair(rgba),png:pair(png),warnings:model.warnings,clips:model.clips};
  }finally{e.dispose();}
 }
 for(const [n,b] of [['bridge',source],['own',ownGLB()]]){
  const first=render(b,n,1),second=render(b,n,2);assert.deepEqual({...first,run:2},second);rows.push(first,second);
 }
 // Inspect negative fixture capabilities separately; no guessed engine result
 // becomes an accepted product oracle. The full native diagnostics are saved.
 const denials=[];
 for(const kind of ['external','empty','blank']){
  const e=new TriaEngine(...VIEW);try{
   e.setClearColor(CLEAR);e.postProcess.set({toneMap:'linear'});e.camera.lookAt({eye:[0,0,3],target:[0,0,0]});e.lights.setSun([.5,.8,.4],[3,3,3]);e.lights.enableStudioIbl(.6);
   const empty=Buffer.from(e.renderCpu());
   try{
    const model=e.models.loadGlb(ownGLB(kind),{name:'Imported asset'});const bounds=e.scene.worldBounds(model.root);const fit=!!bounds&&e.camera.fit(model.root);const rgba=Buffer.from(e.renderCpu());
    let changed=0;for(let i=0;i<rgba.length;i+=4)if(!rgba.subarray(i,i+4).equals(empty.subarray(i,i+4)))changed++;
    denials.push({kind,loaded:true,bounds,fit,changedPixels:changed,warnings:model.warnings});
   }catch(err){denials.push({kind,loaded:false,error:String(err?.message??err)});}
  }finally{e.dispose();}
 }
 // Fail closed if the intentionally external/empty/blank fixtures do not
 // give the prospective exact denial boundary; do not assume support.
 const [external,empty,blank]=denials;assert(!external.loaded);assert(!empty.loaded||!empty.fit);assert(blank.loaded&&blank.fit&&blank.changedPixels===0);
 const report={scope:'Actual installed local CPU GLB reference, not public preview implementation or GPU claim',backend:'cpu',version:version(),wasm:pair(wasm),viewport:VIEW,clear:CLEAR,rows,denials};
 const json=JSON.stringify(report,null,2)+'\n';write(join(out,'reference.json'),json);console.log(json.trim());
}
const self=resolve(fileURLToPath(import.meta.url));if(process.argv[1]&&resolve(process.argv[1])===self){
 if(process.argv[2]==='--self-test'){assert.equal(process.argv.length,3);pure();}
 else{assert.equal(process.argv.length,4,'Usage: node native-reference.mjs ORIGINAL_BRIDGE_GLB NEW_OUTPUT_DIR');await actual(resolve(process.argv[2]),resolve(process.argv[3]));}
}
