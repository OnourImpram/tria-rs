// R105 authored Khronos KHR_mesh_quantization semantic fixtures.
// Shared wire corpus remains literal for both source and installed consumers.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {TriaEngine as Asset, initTriaSync as initAsset} from "../src/gpu.ts";
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));
const CORPUS=readFileSync(new URL("../../../crates/tria-assets/fixtures/r105-morph-quantization.json",import.meta.url));
const sha=b=>createHash("sha256").update(b).digest("hex");
assert.equal(sha(CORPUS),"70918259bbf91686b6fae9076459009d84fa40d9d9e07e11d2c53793c9bf0f98");
const data=JSON.parse(CORPUS);
assert.equal(data.khronosCommit,"70b5e4101725950fb8f3f94dd72c37e758ce5daf");
const cases=data.cases.filter(c=>!c.caps);
assert.equal(cases.length,90);
const mark=o=>console.log("R105_MORPH_QUANT_WEB "+JSON.stringify(o));
const options={name:"actual",lights:false};
function padded(bytes,fill=0){return Buffer.concat([bytes,Buffer.alloc((4-bytes.length%4)%4,fill)]);}
function glb(doc,bytes){
 doc=structuredClone(doc);delete doc.buffers[0].uri;
 const j=padded(Buffer.from(JSON.stringify(doc)),32),b=padded(bytes);
 const h=Buffer.alloc(20),bh=Buffer.alloc(8);h.write("glTF");h.writeUInt32LE(2,4);h.writeUInt32LE(28+j.length+b.length,8);h.writeUInt32LE(j.length,12);h.write("JSON",16);bh.writeUInt32LE(b.length,0);bh.write("BIN\0",4);return Buffer.concat([h,j,bh,b]);
}
function inspect(e,m,c){
 const id=m.find("MorphNode");assert.ok(Number.isInteger(id));assert.deepEqual([...m.getMorphWeights(id)],[.5]);
 const bytes=Buffer.from(e.exportGlb({camera:false,animations:true}));
 assert.equal(bytes.toString("ascii",0,4),"glTF");assert.equal(bytes.readUInt32LE(8),bytes.length);
 const len=bytes.readUInt32LE(12),doc=JSON.parse(bytes.toString("utf8",20,20+len)),bin=bytes.subarray(28+len);
 const node=doc.nodes.find(n=>n.name==="MorphNode");assert.deepEqual(node.weights,[.5]);
 const p=doc.meshes[node.mesh].primitives[0];assert.deepEqual(Object.keys(p.targets[0]),[c.semantic]);
 function bits(i){const a=doc.accessors[i],v=doc.bufferViews[a.bufferView];
  assert.equal(a.componentType,5126);assert.equal(a.type,"VEC3");assert.equal(a.count,3);assert.ok(!a.normalized);
  return Array.from({length:9},(_,j)=>bin.readUInt32LE((v.byteOffset??0)+(a.byteOffset??0)+Math.floor(j/3)*(v.byteStride??12)+4*(j%3)));
 }
 const baseBits=bits(p.attributes.POSITION),deltaBits=bits(p.targets[0][c.semantic]);
 assert.deepEqual(baseBits,c.baseBits);assert.deepEqual(deltaBits,c.deltaBits);
 return {baseBits,deltaBits,sha256:sha(bytes),bytes:bytes.length};
}
function reference(c,bytes){
 const doc=structuredClone(c.doc),at=padded(bytes).length,v=Buffer.alloc(36);
 c.deltaBits.forEach((x,i)=>v.writeUInt32LE(x,4*i));
 bytes=Buffer.concat([padded(bytes),v]);
 const ai=doc.bufferViews.length;doc.bufferViews.push({buffer:0,byteOffset:at,byteLength:36,target:34962});
 doc.buffers[0].byteLength=bytes.length;
 const a={bufferView:ai,componentType:5126,count:3,type:"VEC3",normalized:false};
 if(c.semantic==="POSITION"){
  const f=Array.from({length:9},(_,i)=>v.readFloatLE(4*i));
  a.min=[0,1,2].map(i=>Math.min(f[i],f[i+3],f[i+6]));a.max=[0,1,2].map(i=>Math.max(f[i],f[i+3],f[i+6]));
 }
 doc.accessors[c.targetAccessor]=a;return {doc,bytes};
}
async function load(e,doc,bytes,binary){
 if(binary)return await e.models.loadGlb(new Uint8Array(glb(doc,bytes)),options);
 let reads=0;
 try{return await e.models.loadGltf(JSON.stringify(doc),uri=>{reads++;assert.equal(uri,"morph.bin");return new Uint8Array(bytes);},options);}
 finally{assert.equal(reads,1);}
}
const healthy=cases.find(c=>c.case==="core-position-f32-raw-dense-noext");
function state(e){return {ids:e.scene.ids(),stats:e.telemetry(),glb:Buffer.from(e.exportGlb({camera:false,animations:true}))};}
async function row(c){
 const bytes=Buffer.from(c.bin,"hex"),results=[];
 for(const binary of [false,true]){
  const e=new Asset(24,24),ref=new Asset(24,24);
  try{
   if(c.status!=="legal")await load(e,healthy.doc,Buffer.from(healthy.bin,"hex"),binary);
   const before=c.status==="legal"?null:state(e);
   let m,err;try{m=await load(e,c.doc,bytes,binary);}catch(ex){err=ex;}
   if(err){
    assert.notEqual(c.status,"legal");assert.equal(String(err),"Error: "+c.expectedError);
    assert.deepEqual(state(e),before);
    results.push({accepted:false,error:String(err),unchanged:true});
   }else{
    assert.notEqual(c.status,"retained-denial");
    // Reuse the same healthy sentinel in the literal FLOAT reference engine.
    if(c.status!=="legal")await load(ref,healthy.doc,Buffer.from(healthy.bin,"hex"),binary);
    const r=reference(c,bytes),mr=await load(ref,r.doc,r.bytes,binary);
    // For isolated exact delta bits use the model's actual source geometry and
    // select its own duplicate-name node by fresh exported scene order.
    let observed;
    if(c.status==="legal"){
     observed=inspect(e,m,c);assert.deepEqual(observed,inspect(ref,mr,c));
    }else{
     // Sentinel has the same named node, so use two clean engines for exact
     // exported accessor identity; the first two engines prove admission.
     const x=new Asset(24,24),y=new Asset(24,24);
     try{const xm=await load(x,c.doc,bytes,binary),ym=await load(y,r.doc,r.bytes,binary);
      observed=inspect(x,xm,c);assert.deepEqual(observed,inspect(y,ym,c));
     }finally{x.dispose();y.dispose();}
     assert.deepEqual(state(e),state(ref));assert.notDeepEqual(state(e),before);
    }
    results.push({accepted:true,...observed,floatReferenceExact:true});
   }
  }finally{e.dispose();ref.dispose();}
 }
 assert.deepEqual(results[0],results[1]);
 mark({case:c.case,semantic:c.semantic,status:c.status,wireSha256:sha(bytes),wireBytes:bytes.length,result:results[0]});
 return results[0].accepted;
}
test("R105 quantized morph legal signed/FLOAT, sparse, Draco and unsigned base controls",async()=>{
 const rows=cases.filter(c=>c.status==="legal");assert.equal(rows.length,35);
 for(const c of rows)assert.equal(await row(c),true,c.case);
});
test("R105 retains existing malformed/extension/shape/stride and sparse denials",async()=>{
 const rows=cases.filter(c=>c.status==="retained-denial");assert.equal(rows.length,20);
 for(const c of rows)assert.equal(await row(c),false,c.case);
});
test("R105 rejects incompatible signedness/normalization on morph targets",async()=>{
 const rows=cases.filter(c=>c.status==="old-accept");assert.equal(rows.length,35);
 let admitted=0;for(const c of rows)admitted+=Number(await row(c));
 assert.equal(admitted,0,"R105_MORPH_SEMANTIC_REQUIRED");
});
