// OLD-first: PCL PointXYZRGBA explicit unsigned packed rgba. No new Web API.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {test} from "node:test";
import {TriaEngine as Base,initTriaSync as initBase} from "../src/index.ts";
import {TriaEngine as Asset,initTriaSync as initAsset} from "../src/gpu.ts";
import {TriaEngine as BaseRaw} from "../wasm/tria_wasm.js";
import {TriaEngine as AssetRaw} from "../wasm/tria_wasm_gpu.js";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)));
const CAP=8*1024*1024,OLD="PCD unsupported FIELDS entry",OPAQUE="PCD export requires opaque exactly representable sRGB8 colors";
const DIM="PCD requires an unorganized cloud of 1 to 250000 points with WIDTH equal to POINTS";
const POS=[[-1,0,.5],[1,-0,.25],[-1,0,.5],[.25,.75,-.5],[.5,-.5,.125],[-.25,.625,-.25],[.125,0,.5],[.5,.25,0]];
const N=[[0,0,1],[0,1,0],[1,0,0],[-1,0,0],[0,-1,0],[0,0,-1],[0,-0,1],[0,1,0]];
const WORDS=[0xffffffff,0xff800000,0x7fc01234,0x80000000,0x00010203,0x010080ff,0x00ff1234,0x807f80ff];
const opaque=WORDS.map(w=>(w|0xff000000)>>>0),low=WORDS.map(w=>w&0xffffff);
const encs=["ascii","binary","binary_compressed"],idx=[0,1,2,3,4,5,6,7];
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=row=>console.log("R102_PCD_RGBA_WEB "+JSON.stringify(row));
const pair=b=>({bytes:b.length,sha256:sha(b)});
const u32=n=>{const b=Buffer.alloc(4);b.writeUInt32LE(n>>>0);return b;};
const bits=n=>{const b=Buffer.alloc(4);b.writeFloatLE(n);return b.readUInt32LE();};
const float=n=>u32(n).readFloatLE();
const word=n=>Object.is(n,-0)?"-0":String(n);
function fields(reverse,normals,color){
 const f=["x","y","z",...(normals?["normal_x","normal_y","normal_z"]:[]),...(color?[color]:[])];
 return reverse?f.reverse():f;
}
function header(enc,f,kind,reverse,points=8,width=reverse?2:4){
 return Buffer.from("VERSION .7\nFIELDS "+f.join(" ")+"\nSIZE "+f.map(()=>4).join(" ")+"\nTYPE "+f.map(n=>n==="rgb"||n==="rgba"?kind:"F").join(" ")+"\n"+
 (reverse?"":"COUNT "+f.map(()=>1).join(" ")+"\n")+
 "WIDTH "+width+"\nHEIGHT "+(points/width)+"\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS "+points+"\nDATA "+enc+"\n");
}
function field(n,i,words){
 if(n==="rgb"||n==="rgba")return words[i];
 const xyz="xyz".indexOf(n.at(-1));return bits((n.startsWith("normal_")?N:POS)[i][xyz]);
}
const lzf=b=>{
 const chunks=[];for(let i=0;i<b.length;i+=32){const c=b.subarray(i,i+32);chunks.push(Buffer.from([c.length-1]),c);}
 const payload=Buffer.concat(chunks);return Buffer.concat([u32(payload.length),u32(b.length),payload]);
};
function wire(enc,reverse,normals,color,kind,words){
 const f=fields(reverse,normals,color),h=header(enc,f,kind,reverse);
 if(enc==="ascii")return Buffer.concat([h,Buffer.from(idx.map(i=>f.map(n=>n===color&&kind==="U"?String(field(n,i,words)):word(float(field(n,i,words)))).join(" ")).join("\n")+"\n")]);
 const rows=enc==="binary"?idx.flatMap(i=>f.map(n=>u32(field(n,i,words)))):f.flatMap(n=>idx.map(i=>u32(field(n,i,words))));
 const raw=Buffer.concat(rows);return Buffer.concat([h,enc==="binary_compressed"?lzf(raw):raw]);
}
function ply(normals,colors,words){
 const h="ply\nformat ascii 1.0\nelement vertex 8\nproperty float x\nproperty float y\nproperty float z\n"+(normals?"property float nx\nproperty float ny\nproperty float nz\n":"")+
 (colors?"property uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\n":"")+"end_header\n";
 return Buffer.from(h+idx.map(i=>[...POS[i],...(normals?N[i]:[]),...(colors?[words[i]>>>16&255,words[i]>>>8&255,words[i]&255,words[i]>>>24]:[])].map(word).join(" ")).join("\n")+"\n");
}
function own(t,Engine){const e=new Engine(64,48);t.after(()=>e.dispose());return e;}
function rawOwn(t,Raw){const r=new Raw(64,48);t.after(()=>r.free());return r;}
const state=e=>({ids:e.scene.ids(),scene:e.exportSceneJson(),glb:Buffer.from(e.exportGlb({camera:false})),telemetry:e.telemetry()});
const rawState=r=>({scene:r.export_scene_json(),glb:Buffer.from(r.export_scene_glb(false)),telemetry:r.telemetry_json()});
function error(fn){
 try{fn();assert.fail("expected PCD Format error");}catch(err){
  assert.ok(err instanceof Error);assert.match(err.message,/^PCD /);return err.message;
 }
}
function probe(fn){try{return {id:fn(),error:null};}catch(err){assert.ok(err instanceof Error);return {id:null,error:err.message};}}
function attrs(e,id,normals,words){
 const a=e.geometries.readAttributes(id);
 assert.equal(a.topology,"points");assert.deepEqual([...a.indices],idx);
 assert.deepEqual([...a.positions],POS.flat());assert.deepEqual([...a.normals],normals?N.flat():Array(24).fill(0));
 assert.deepEqual([...a.uvs],Array(16).fill(0));assert.equal(a.uvs1,null);assert.equal(a.sourceUv0,null);assert.equal(a.tangents,null);
 if(words===null){assert.equal(a.colors,null);return a;}
 assert.equal(a.colors.length,32);
 for(let i=0;i<8;i++){
  for(let j=0;j<3;j++){
   const s=(words[i]>>>[16,8,0][j]&255)/255,lin=s<=.04045?s/12.92:((s+.055)/1.055)**2.4;
   assert.ok(Math.abs(a.colors[4*i+j]-lin)<1e-6);
  }
  assert.equal(bits(a.colors[4*i+3]),bits((words[i]>>>24)/255));
 }
 return a;
}
const packet=(r,id)=>Buffer.from(r.geometry_attributes_snapshot(id,4096));
function attach(e,id){e.scene.addMesh("PointXYZRGBA",id,e.materials.create({unlit:true}));return Buffer.from(e.exportGlb({camera:false}));}
function colorAccessor(b,colors){
 assert.equal(b.toString("ascii",0,4),"glTF");assert.equal(b.readUInt32LE(4),2);assert.equal(b.readUInt32LE(8),b.length);
 const size=b.readUInt32LE(12);assert.equal(b.readUInt32LE(16),0x4e4f534a);
 const j=JSON.parse(b.toString("utf8",20,20+size)),binStart=20+size+8,binLen=b.readUInt32LE(binStart-8);
 assert.equal(b.readUInt32LE(binStart-4),0x004e4942);assert.equal(binStart+binLen,b.length);
 assert.equal(j.meshes.length,1);const p=j.meshes[0].primitives[0];assert.equal(p.mode,0);
 const a=j.accessors[p.attributes.COLOR_0],v=j.bufferViews[a.bufferView];
 assert.equal(a.type,"VEC4");assert.equal(a.componentType,5126);assert.equal(a.count,8);assert.notEqual(a.normalized,true);assert.equal(v.buffer,0);
 const base=(v.byteOffset??0)+(a.byteOffset??0),stride=v.byteStride??16;
 assert.ok(stride>=16&&base>=0&&base+7*stride+16<=binLen);
 const bytes=Buffer.concat(idx.map(i=>b.subarray(binStart+base+i*stride,binStart+base+i*stride+16)));
 const wanted=Buffer.concat([...colors].map(v=>u32(bits(v))));assert.deepEqual(bytes,wanted);
 return pair(bytes);
}
function byteGold(e,r,normals,words){
 const source=ply(normals,words!==null,words??opaque),id=e.geometries.fromPly(source),rid=r.import_ply(source);
 return {id,rid,attr:attrs(e,id,normals,words),packet:packet(r,rid)};
}
function replace(b,a,n){const s=b.toString();assert.equal(s.split(a).length,2);return Buffer.from(s.replace(a,n));}
function badCases(){
 const a=wire("ascii",false,false,"rgba","U",WORDS),b=wire("binary",false,false,"rgba","U",WORDS);
 const h=f=>header("ascii",f,"U",false,1,1);
 const size="PCD requires scalar SIZE 4 fields and COUNT 1 (or omitted COUNT)",unsigned="PCD invalid unsigned rgba word";
 const cases=[
 ["mixed-rgb-first",h(["x","y","z","rgb","rgba"]),"PCD rgb and rgba fields are mutually exclusive"],
 ["mixed-rgba-first",h(["rgba","x","y","z","rgb"]),"PCD rgb and rgba fields are mutually exclusive"],
 ["mixed-normals-rgb-first",h(["x","y","z","normal_x","normal_y","normal_z","rgb","rgba"]),"PCD rgb and rgba fields are mutually exclusive"],
 ["mixed-normals-rgba-first",h(["rgba","x","y","z","normal_x","normal_y","normal_z","rgb"]),"PCD rgb and rgba fields are mutually exclusive"],
 ["duplicate-rgba",h(["x","y","z","rgba","rgba"]),"PCD duplicate or excessive fields"],
 ["rgba-f",replace(a,"TYPE F F F U","TYPE F F F F"),"PCD rgba requires scalar U TYPE"],
 ["rgba-i",replace(a,"TYPE F F F U","TYPE F F F I"),"PCD rgba requires scalar U TYPE"],
 ["size8",replace(a,"SIZE 4 4 4 4","SIZE 4 4 4 8"),size],
 ["count2",replace(a,"COUNT 1 1 1 1","COUNT 1 1 1 2"),size],
 ["negative",replace(a,"4294967295","-1"),unsigned],
 ["overflow",replace(a,"4294967295","4294967296"),unsigned],
 ["fraction",replace(a,"4294967295","1.5"),unsigned],
 ["nonfinite-color",replace(a,"4294967295","NaN"),unsigned],
 ["nonfinite-xyz",replace(a,"-1 0 0.5 4294967295","NaN 0 0.5 4294967295"),"PCD nonfinite float field"],
 ["binary-short",b.subarray(0,-1),"PCD binary body size mismatch"]
 ];
 const normal=wire("binary",false,true,"rgba","U",WORDS),ns=normal.indexOf("DATA binary\n")+12;normal.writeFloatLE(Infinity,ns+12);
 cases.push(["nonfinite-normal",normal,"PCD nonfinite position or normal"]);
 const l=wire("binary_compressed",false,false,"rgba","U",WORDS),s=l.indexOf("DATA binary_compressed\n")+23;
 cases.push(["lzf-prefix",l.subarray(0,s+7),"PCD compressed size prefix is truncated"]);
 const wrong=Buffer.from(l);wrong.writeUInt32LE(129,s+4);cases.push(["lzf-decoded",wrong,"PCD compressed decoded size mismatch"]);
 cases.push(["lzf-history",Buffer.concat([l.subarray(0,s),u32(2),u32(128),Buffer.from([32,0])]),"PCD compressed backreference exceeds available history"]);
 cases.push(["lzf-literal",Buffer.concat([l.subarray(0,s),u32(2),u32(128),Buffer.from([31,0])]),"PCD compressed literal is truncated"]);
 assert.equal(cases.length,20);return cases;
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
 test(entry+": R102 prior ordinary RGB U/F and plain unchanged",t=>{
  const e=own(t,Engine),r=rawOwn(t,Raw),rows=[];
  for(const enc of encs){
   for(const [color,kind] of [["","F"],["rgb","U"],["rgb","F"]]){
    const words=color?opaque:null,g=byteGold(e,r,true,words),w=wire(enc,false,true,color,kind,low),id=e.geometries.fromPcd(w),rid=r.import_pcd(w);
    assert.deepEqual(attrs(e,id,true,words),g.attr);assert.deepEqual(packet(r,rid),g.packet);
    const exp=Buffer.from(e.geometries.exportPcd(id,CAP));assert.deepEqual(exp,Buffer.from(r.export_geometry_pcd(rid,CAP)));
    assert.deepEqual(attrs(e,e.geometries.fromPcd(exp),true,words),g.attr);
    rows.push({enc,color,kind,wire:pair(w),packet:pair(g.packet),export:pair(exp)});
   }
   for(const [kind,words] of [["U",WORDS],["F",WORDS.map(()=>0x80000000)]]){
    const w=wire(enc,false,true,"rgb",kind,words),want="PCD rgb must contain only the low 24 packed RGB bits";
    assert.equal(error(()=>e.geometries.fromPcd(w)),want);assert.equal(error(()=>r.import_pcd(w)),want);
   }
  }
  mark({entry,case:"prior",rows,highByteDenials:6});
 });
 for(const enc of encs)for(const reverse of [false,true])for(const normals of [false,true])for(const isOpaque of [false,true]){
  test(entry+": R102 rgba "+enc+" reverse="+reverse+" normals="+normals+" opaque="+isOpaque,t=>{
   const words=isOpaque?opaque:WORDS,e=own(t,Engine),r=rawOwn(t,Raw),g=byteGold(e,r,normals,words);
   const control=own(t,Engine),gid=control.geometries.fromPly(ply(normals,true,words));
   const gold=attach(control,gid),oracleAccessor=colorAccessor(gold,g.attr.colors),oracleGlb=pair(gold);
   const goldPly=Buffer.from(e.geometries.exportPly(g.id,CAP));assert.deepEqual(goldPly,Buffer.from(r.export_geometry_ply(g.rid,CAP)));
   const oraclePly=pair(goldPly);
   const w=wire(enc,reverse,normals,"rgba","U",words),before=state(e),rb=rawState(r),source=pair(w);
   const a=probe(()=>e.geometries.fromPcd(w)),b=probe(()=>r.import_pcd(w));
   const old=a.error===OLD&&b.error===OLD;
   if(old){
    assert.deepEqual(state(e),before);assert.deepEqual(rawState(r),rb);
    assert.equal(e.geometries.fromPly(ply(normals,true,words)),g.id+1);assert.equal(r.import_ply(ply(normals,true,words)),g.rid+1);
    mark({entry,case:"rgba",enc,reverse,normals,opaque:isOpaque,wire:source,oraclePacket:pair(g.packet),oracleGlb,oracleAccessor,oraclePly,old:true,desired:false,error:OLD,atomic:true});
    assert.fail("R102_PCD_RGBA_REQUIRED valid");
   }
   assert.equal(a.error,null);assert.equal(b.error,null);
   assert.equal(a.id,g.id+1);assert.equal(b.id,g.rid+1);
   w.fill(0);
   const got=attrs(e,a.id,normals,words);assert.deepEqual(got,g.attr);assert.deepEqual(packet(r,b.id),g.packet);
   const out=Buffer.from(e.geometries.exportPly(a.id,CAP));assert.deepEqual(out,goldPly);assert.deepEqual(out,Buffer.from(r.export_geometry_ply(b.id,CAP)));
   const glb=attach(e,a.id);
   assert.deepEqual(glb,gold);const accessor=colorAccessor(glb,got.colors);
   if(isOpaque){
    const reference=wire(enc,reverse,normals,"rgb","U",low),id=e.geometries.fromPcd(reference);
    assert.deepEqual(Buffer.from(e.geometries.exportPcd(a.id,CAP)),Buffer.from(e.geometries.exportPcd(id,CAP)));
    assert.deepEqual(Buffer.from(e.geometries.exportPcd(a.id,CAP)),Buffer.from(r.export_geometry_pcd(b.id,CAP)));
   }else{
    assert.equal(error(()=>e.geometries.exportPcd(a.id,CAP)),OPAQUE);assert.equal(error(()=>r.export_geometry_pcd(b.id,CAP)),OPAQUE);
   }
   assert.deepEqual(attrs(e,a.id,normals,words),g.attr);assert.deepEqual(Buffer.from(e.exportGlb({camera:false})),glb);
   mark({entry,case:"rgba",enc,reverse,normals,opaque:isOpaque,wire:source,oraclePacket:pair(g.packet),oracleGlb,oracleAccessor,oraclePly,old:false,desired:true,error:null,atomic:true,glb:pair(glb),colorAccessor:accessor,ply:pair(out),opaqueExport:isOpaque});
  });
 }
 test(entry+": R102 rgba typed malformed domains and preserved limits",t=>{
  const e=own(t,Engine),r=rawOwn(t,Raw),a=wire("ascii",false,false,"rgba","U",WORDS),g=byteGold(e,r,false,WORDS);
  const before=state(e),rb=rawState(r),rows=[];
  for(const [name,w,want] of badCases()){
   const err=error(()=>e.geometries.fromPcd(w));assert.equal(error(()=>r.import_pcd(w)),err);
   const old=err===OLD;if(!old)assert.equal(err,want);
   assert.deepEqual(state(e),before);assert.deepEqual(rawState(r),rb);
   rows.push({name,wire:pair(w),old,desired:!old,error:err});
  }
  const wide=header("ascii",["x","y","z","rgba"],"U",true,250001,250001),badView=replace(a,"VIEWPOINT 0 0 0 1 0 0 0","VIEWPOINT 1 0 0 1 0 0 0");
  for(const [w,want] of [[wide,DIM],[badView,"PCD only omitted or identity VIEWPOINT is supported"]]){
   assert.equal(error(()=>e.geometries.fromPcd(w)),want);assert.equal(error(()=>r.import_pcd(w)),want);
  }
  assert.deepEqual(state(e),before);assert.deepEqual(rawState(r),rb);
  assert.equal(e.geometries.fromPly(ply(false,true,WORDS)),g.id+1);assert.equal(r.import_ply(ply(false,true,WORDS)),g.rid+1);
  mark({entry,case:"domain",rows,atomic:true,unchangedCaps:2});
  assert.ok(rows.every(x=>x.desired),"R102_PCD_RGBA_REQUIRED malformed");
 });
}
