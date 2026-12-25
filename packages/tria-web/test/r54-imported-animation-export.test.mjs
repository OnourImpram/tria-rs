// Independently authored tiny ordinary glTF animations, no external assets.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { test } from "node:test";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";

initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
const sha = bytes => createHash("sha256").update(bytes).digest("hex");
const mark = row => console.log("R54_ANIMATION " + JSON.stringify(row));
const float = values => values.map(Math.fround);
const close = (actual, expected) => {
  assert.equal(actual.length, expected.length);
  actual.forEach((value, i) => assert.ok(Math.abs(value - expected[i]) < 2e-5, `${actual} vs ${expected}`));
};
const W = 65, H = 65;
function engine(t, Engine = Asset) {
  const e = new Engine(W, H);
  t.after(() => e.dispose());
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0],fovY:.9,near:.1,far:100});
  e.setClearColor([0,0,0,1]);
  e.postProcess.set({toneMap:"linear"});
  return e;
}
function fixture(move = .5, instanced = false) {
  const chunks = [], views = [], accessors = [];
  let offset = 0;
  function add(values, type, width, bounds = false) {
    assert.equal(values.length % width, 0);
    const bytes = Buffer.alloc(values.length * 4);
    values.forEach((value, i) => bytes.writeFloatLE(value, 4*i));
    chunks.push(bytes);
    views.push({buffer:0,byteOffset:offset,byteLength:bytes.length});
    offset += bytes.length;
    const accessor = {bufferView:views.length-1,componentType:5126,count:values.length/width,type};
    if (bounds) {
      accessor.min = Array.from({length:width}, (_, i) => Math.min(...values.filter((_, j) => j%width===i)));
      accessor.max = Array.from({length:width}, (_, i) => Math.max(...values.filter((_, j) => j%width===i)));
    }
    accessors.push(accessor);
    return accessors.length-1;
  }
  const position = add([-.35,-.35,0,.35,-.35,0,0,.35,0],"VEC3",3,true);
  const normal = add([0,0,1,0,0,1,0,0,1],"VEC3",3);
  const morphX = add([.25,0,0,.25,0,0,.25,0,0],"VEC3",3,true);
  const morphY = add([0,.25,0,0,.25,0,0,.25,0],"VEC3",3,true);
  const transTime = add([0,.5,2],"SCALAR",1,true);
  const trans = add([0,0,0,move/2,0,0,move,0,0],"VEC3",3);
  const rotTime = add([0,2],"SCALAR",1,true);
  const rot = add([0,0,0,1,0,0,1,0],"VEC4",4);
  const weightsTime = add([0,1],"SCALAR",1,true);
  // Cubic two-target layout: incoming tangent, value, outgoing tangent per key.
  const weights = add([0,0,0,0,.4,.2,.2,.4,.5,.25,.3,.1],"SCALAR",1);
  const longTime = add([0,3],"SCALAR",1,true);
  const longTrans = add([0,0,-8,0,1,-8],"VEC3",3);
  const instance = instanced ? add([-1,0,0,1,0,0],"VEC3",3) : null;
  const bytes = Buffer.concat(chunks);
  const nodes = [
    {name:"Panel",mesh:0,...(instanced?{extensions:{EXT_mesh_gpu_instancing:{attributes:{TRANSLATION:instance}}}}:{})},
    {name:"Hidden group",children:[2]},
    {name:"Hidden panel",mesh:0,translation:[0,0,-8]},
    {name:"Retired panel",mesh:0,translation:[0,0,-8]},
  ];
  const doc = {
    asset:{version:"2.0"},
    extensionsUsed:["KHR_materials_unlit",...(instanced?["EXT_mesh_gpu_instancing"]:[])],
    ...(instanced?{extensionsRequired:["EXT_mesh_gpu_instancing"]}:{}),
    buffers:[{byteLength:bytes.length,uri:"data:application/octet-stream;base64,"+bytes.toString("base64")}],
    bufferViews:views,accessors,
    materials:[{name:"Red",pbrMetallicRoughness:{baseColorFactor:[1,0,0,1]},extensions:{KHR_materials_unlit:{}}}],
    meshes:[{name:"Morph",weights:[0,0],extras:{targetNames:["move x","move y"]},
      primitives:[{attributes:{POSITION:position,NORMAL:normal},material:0,targets:[{POSITION:morphX},{POSITION:morphY}]}]}],
    nodes,scenes:[{nodes:[0,1,3]}],scene:0,
    animations:[{name:"Move",samplers:[
      {input:transTime,output:trans,interpolation:"LINEAR"},
      {input:rotTime,output:rot,interpolation:"STEP"},
      {input:weightsTime,output:weights,interpolation:"CUBICSPLINE"},
      {input:longTime,output:longTrans,interpolation:"LINEAR"},
    ],channels:[
      {sampler:0,target:{node:0,path:"translation"}},
      {sampler:1,target:{node:0,path:"rotation"}},
      {sampler:2,target:{node:0,path:"weights"}},
      {sampler:3,target:{node:2,path:"translation"}},
      {sampler:3,target:{node:3,path:"translation"}},
    ]}],
  };
  return JSON.stringify(doc);
}
function parse(glb) {
  const b = Buffer.from(glb);
  assert.equal(b.toString("ascii", 0, 4), "glTF");
  assert.equal(b.readUInt32LE(4),2);
  assert.equal(b.readUInt32LE(8),b.length);
  const n=b.readUInt32LE(12);
  assert.equal(b.toString("ascii",16,20),"JSON");
  const doc = JSON.parse(b.toString("utf8",20,20+n));
  const bin = b.subarray(20+n);
  assert.equal(bin.toString("ascii",4,8),"BIN\0");
  assert.equal(bin.readUInt32LE(0)+8,bin.length);
  function read(index) {
    const a=doc.accessors[index],v=doc.bufferViews[a.bufferView];
    assert.equal(a.componentType,5126);
    assert.equal(v.buffer,0);
    assert.equal(v.byteStride,undefined);
    const width={SCALAR:1,VEC3:3,VEC4:4}[a.type];
    assert.ok(width);
    return Array.from({length:a.count*width},(_,i)=>bin.readFloatLE(8+(v.byteOffset??0)+(a.byteOffset??0)+i*4));
  }
  return {doc,read};
}
function sample(e, model, node, time, offset, move=.5) {
  model.play(0,{loop:"once",speed:0,time});
  const position = time<=.5 ? move*time : time<=2 ? move/2 + (move/2)*(time-.5)/1.5 : move;
  close(e.scene.getTransform(node).position,[position,0,0]);
  const bounds=e.scene.worldBounds(node);
  assert.ok(bounds);
  if(time===.5) {
    // Independent Hermite at u=.5: weights (.275,.1), uniform morph offsets.
    close(bounds.min,[offset+position+.25*.275-.35,.25*.1-.35,0]);
    close(bounds.max,[offset+position+.25*.275+.35,.25*.1+.35,0]);
  }
  const rgba=Buffer.from(e.renderCpu());
  assert.equal(rgba.length,W*H*4);
  assert.ok(rgba.some((v,i)=>i%4===0&&v===255));
  return {bounds,rgba,position:e.scene.getTransform(node).position,time:model.time};
}
async function load(e, name, move=.5, offset=0, instanced=false) {
  const m=await e.models.loadGltf(fixture(move,instanced),uri=>{throw Error("unexpected dependency "+uri);},
    {name,position:[offset,0,0],lights:false});
  assert.deepEqual(m.clips,[{name:"Move",duration:3}]);
  assert.ok(Number.isInteger(m.find("Panel")));
  return m;
}
function channel(p, clip, target, path, interpolation, times, values) {
  const row=clip.channels.find(c=>c.target.node===target&&c.target.path===path);
  assert.ok(row,`missing ${path} for node ${target}`);
  const s=clip.samplers[row.sampler];
  assert.equal(s.interpolation,interpolation);
  assert.deepEqual(p.read(s.input),float(times));
  assert.deepEqual(p.read(s.output),float(values));
}
const owner = (doc,index) => {
  let current=index;
  for (;;) {
    const parent=doc.nodes.findIndex(n=>n.children?.includes(current));
    if(parent<0) return doc.nodes[current].name;
    current=parent;
  }
};

test("R54 original imported animation plays and legacy static snapshot omits clips",async t=>{
  const e=engine(t),m=await load(e,"A"),id=m.find("Panel");
  const rest=sample(e,m,id,0,0), half=sample(e,m,id,.5,0);
  assert.notDeepEqual(half.rgba,rest.rgba);
  const bytes=e.exportGlb({camera:false}),p=parse(bytes);
  assert.equal(p.doc.animations,undefined);
  assert.deepEqual(e.exportGlb({camera:false}),bytes);
  const back=engine(t),snapshot=back.models.loadGlb(bytes,{lights:false});
  assert.deepEqual(snapshot.clips,[]);
  assert.deepEqual(Buffer.from(back.renderCpu()),half.rgba);
  mark({case:"prior",coverage:half.rgba.filter((x,i)=>i%4===0&&x===255).length,rgba:sha(half.rgba),snapshot:sha(bytes)});
});

test("R54 explicit imported clips retain original keys, target identities and CPU roundtrip",async t=>{
  const e=engine(t),a=await load(e,"A",.5,-.9),b=await load(e,"B",.75,.9);
  const aNode=a.find("Panel"),bNode=b.find("Panel");
  assert.notEqual(aNode,bNode);
  e.scene.setVisible(a.find("Hidden group"),false);
  const retired=a.find("Retired panel");
  e.scene.remove(retired);
  const replacement=e.scene.addGroup("Retired panel",{parent:a.root});
  assert.notEqual(retired,replacement);
  const old=sample(e,a,aNode,.5,-.9);
  assert.deepEqual(e.scene.getTransform(bNode).position,[0,0,0]);
  const staticBytes=e.exportGlb({camera:false});
  const before={scene:e.exportSceneJson(),telemetry:e.telemetry(),clock:a.time,playing:a.playing};
  mark({case:"desired-preflight",clip:a.clips[0],rgba:sha(old.rgba),static:sha(staticBytes),retired:true});
  const bytes=e.exportGlb({camera:false,animations:true});
  assert.deepEqual(e.exportGlb({camera:false,animations:false}),staticBytes);
  assert.deepEqual(e.exportGlb({camera:false,animations:true}),bytes);
  assert.deepEqual({scene:e.exportSceneJson(),telemetry:e.telemetry(),clock:a.time,playing:a.playing},before);
  const p=parse(bytes),doc=p.doc;
  assert.equal(doc.animations.length,2);
  assert.deepEqual(doc.animations.map(c=>c.name),["Move","Move"]);
  const ids=doc.nodes.map((n,i)=>[n,i]).filter(([n])=>n.name==="Panel").map(([,i])=>i);
  const aTarget=ids.find(i=>owner(doc,i)==="A"),bTarget=ids.find(i=>owner(doc,i)==="B");
  assert.ok(Number.isInteger(aTarget)&&Number.isInteger(bTarget)&&aTarget!==bTarget);
  assert.equal(doc.animations[0].channels.length,3);
  assert.equal(doc.animations[1].channels.length,5);
  assert.ok(doc.animations[0].channels.every(c=>c.target.node===aTarget));
  assert.ok(doc.animations[1].channels.every(c=>owner(doc,c.target.node)==="B"));
  assert.equal(doc.nodes.some(n=>n.name==="Hidden group"&&owner(doc,doc.nodes.indexOf(n))==="A"),false);
  channel(p,doc.animations[0],aTarget,"translation","LINEAR",[0,.5,2,3],[0,0,0,.25,0,0,.5,0,0,.5,0,0]);
  channel(p,doc.animations[0],aTarget,"rotation","STEP",[0,2,3],[0,0,0,1,0,0,1,0,0,0,1,0]);
  channel(p,doc.animations[0],aTarget,"weights","CUBICSPLINE",[0,1,3],
    [0,0,0,0,.4,.2,.2,.4,.5,.25,0,0,0,0,.5,.25,0,0]);
  channel(p,doc.animations[1],bTarget,"translation","LINEAR",[0,.5,2,3],[0,0,0,.375,0,0,.75,0,0,.75,0,0]);
  const back=engine(t),model=back.models.loadGlb(bytes,{name:"roundtrip",lights:false});
  assert.deepEqual(model.clips,[{name:"Move",duration:3},{name:"Move",duration:3}]);
  const ar=back.scene.find("Panel",back.scene.find("A",model.root));
  const br=back.scene.find("Panel",back.scene.find("B",model.root));
  assert.ok(Number.isInteger(ar)&&Number.isInteger(br)&&ar!==br);
  const hashes=[];
  for(const time of [0,.25,.5,.75,1,1.5,2,3]){
    const expected=sample(e,a,aNode,time,-.9);
    const actual=sample(back,model,ar,time,-.9);
    close(actual.bounds.min,expected.bounds.min);
    close(actual.bounds.max,expected.bounds.max);
    assert.deepEqual(actual.rgba,expected.rgba);
    assert.deepEqual(back.scene.getTransform(br).position,[0,0,0]);
    hashes.push(sha(actual.rgba));
  }
  // The exact exported skin/shape snapshot remains owned by caller.
  const digest=sha(bytes);
  if(process.env.TRIA_R54_WITNESS_FILE) writeFileSync(process.env.TRIA_R54_WITNESS_FILE,bytes);
  mark({case:"roundtrip",bytes:bytes.length,glb:digest,frames:hashes,channels:[3,5],ordered:true});
});

test("R54 explicit mesh replacement retires only the imported morph driver",async t=>{
  const e=engine(t),m=await load(e,"A"),id=m.find("Panel");
  const g=e.geometries.create({positions:[-.25,-.25,0,.25,-.25,0,0,.25,0]});
  const material=e.materials.create({unlit:true,baseColor:[0,1,0,1]});
  e.scene.setMesh(id,g,material);
  e.scene.setVisible(m.find("Hidden group"),false);
  e.scene.remove(m.find("Retired panel"));
  m.play(0,{loop:"once",speed:0,time:.5});
  close(e.scene.getTransform(id).position,[.25,0,0]);
  close(e.scene.worldBounds(id).min,[0,-.25,0]);
  const old=e.exportGlb({camera:false});
  mark({case:"replacement-preflight",static:sha(old),translation:.25,morphRetired:true});
  const p=parse(e.exportGlb({camera:false,animations:true}));
  assert.equal(p.doc.animations.length,1);
  const clip=p.doc.animations[0];
  assert.deepEqual(clip.channels.map(c=>c.target.path),["translation","rotation"]);
  const target=clip.channels[0].target.node;
  assert.equal(p.doc.nodes[target].name,"Panel");
  channel(p,clip,target,"translation","LINEAR",[0,.5,2,3],[0,0,0,.25,0,0,.5,0,0,.5,0,0]);
  assert.deepEqual(e.exportGlb({camera:false}),old);
  mark({case:"replacement",morphRetired:true,duration:3,channels:2});
});

test("R54 shared instanced morph remains playable but explicit clip export is unsupported",async t=>{
  const e=engine(t),m=await load(e,"Instanced",.5,0,true);
  const rest=Buffer.from(e.renderCpu());
  m.play(0,{loop:"once",speed:0,time:1});
  const posed=Buffer.from(e.renderCpu());
  assert.notDeepEqual(posed,rest);
  const old=e.exportGlb({camera:false});
  const before=e.exportSceneJson();
  mark({case:"instanced-preflight",rgba:sha(posed),static:sha(old)});
  assert.throws(()=>e.exportGlb({camera:false,animations:true}),/instanced morph/i);
  assert.equal(e.exportSceneJson(),before);
  assert.deepEqual(e.exportGlb({camera:false}),old);
  mark({case:"instanced-rejected",priorUnchanged:true});
});

test("R54 base module static compatibility, strict options and owner lifetime",t=>{
  const e=engine(t,Base);
  const g=e.geometries.create({positions:[-.35,-.35,0,.35,-.35,0,0,.35,0]});
  const mat=e.materials.create({unlit:true,baseColor:[1,0,0,1]});
  e.scene.addMesh("ordinary",g,mat);
  const old=e.exportGlb({camera:false});
  assert.equal(parse(old).doc.animations,undefined);
  mark({case:"base-preflight",static:sha(old)});
  assert.deepEqual(e.exportGlb({camera:false,animations:false}),old);
  assert.throws(()=>e.exportGlb({camera:false,animations:true}),/asset.*module/i);
  assert.throws(()=>e.exportGlb({animations:"true"}),/animations.*boolean/);
  assert.throws(()=>e.exportGlb({animation:true}),/unknown.*option/);
  assert.equal(typeof BaseRaw.prototype.export_scene_glb,"function");
  assert.equal(typeof AssetRaw.prototype.export_scene_glb,"function");
  assert.equal(typeof BaseRaw.prototype.export_scene_glb_with_animations,"function");
  assert.equal(typeof AssetRaw.prototype.export_scene_glb_with_animations,"function");
  const original=BaseRaw.prototype.export_scene_glb_with_animations;
  let calls=0,reads=0;
  BaseRaw.prototype.export_scene_glb_with_animations=function(){calls++;throw Error("stale raw");};
  try{
    const dead=new Base(8,8);dead.dispose();
    assert.throws(()=>dead.exportGlb({get animations(){reads++;return true;}}),/disposed/);
    const reentrant=new Base(8,8);t.after(()=>reentrant.dispose());
    assert.throws(()=>reentrant.exportGlb({get animations(){reads++;reentrant.dispose();return true;}}),/disposed/);
    assert.equal(calls,0);assert.equal(reads,1);
  }finally{BaseRaw.prototype.export_scene_glb_with_animations=original;}
  assert.deepEqual(e.exportGlb({camera:false}),old);
  mark({case:"base-rejected",priorUnchanged:true,staleCalls:calls,getterReads:reads});
});
