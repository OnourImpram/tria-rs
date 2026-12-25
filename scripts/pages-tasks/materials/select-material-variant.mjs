// Original self-contained authored material choice lesson, Node CPU.
// No external model, textures, network, output files, or runtime variant switching.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { initTriaSync, TriaEngine } from "@tria-rs/web/gpu";

const sha = data => createHash("sha256").update(data).digest("hex");
const wasm = readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm")));
initTriaSync(wasm);

const EXT = "KHR_materials_variants", UNLIT = "KHR_materials_unlit";
const names = ["Finish","Finish",""];
const palette = [[1,0,0,1],[0,1,0,1],[0,0,1,1],[1,1,0,1]];
const colorNames = ["Core red","Alternate green","Alternate blue","Unmapped yellow"];
const positions = [-.26,-.25,0, .26,-.25,0, 0,.25,0];
const normals = [0,0,1, 0,0,1, 0,0,1];
const binary = Buffer.alloc(72);
[...positions,...normals].forEach((x,i) => binary.writeFloatLE(x,i*4));

// Pack the authored geometry and metadata into a standards-conforming GLB.
function encodeGlb(doc) {
  const text = Buffer.from(JSON.stringify(doc));
  const json = Buffer.alloc(Math.ceil(text.length/4)*4,32);
  text.copy(json);
  const out = Buffer.alloc(28+json.length+binary.length);
  out.write("glTF"); out.writeUInt32LE(2,4); out.writeUInt32LE(out.length,8);
  out.writeUInt32LE(json.length,12); out.write("JSON",16); json.copy(out,20);
  const at = 20+json.length;
  out.writeUInt32LE(binary.length,at); out.write("BIN\0",at+4); binary.copy(out,at+8);
  return out;
}
function document() {
  return {
    asset:{version:"2.0",generator:"Tria.rs original material choice lesson"},
    extensionsUsed:[UNLIT],
    buffers:[{byteLength:binary.length}],
    bufferViews:[{buffer:0,byteOffset:0,byteLength:36},{buffer:0,byteOffset:36,byteLength:36}],
    accessors:[
      {bufferView:0,componentType:5126,count:3,type:"VEC3",min:[-.26,-.25,0],max:[.26,.25,0]},
      {bufferView:1,componentType:5126,count:3,type:"VEC3"}
    ],
    materials:palette.map((baseColorFactor,i)=>({
      name:colorNames[i],pbrMetallicRoughness:{baseColorFactor},extensions:{[UNLIT]:{}}
    })),
    meshes:[
      {primitives:[{attributes:{POSITION:0,NORMAL:1},material:0}]},
      {primitives:[{attributes:{POSITION:0,NORMAL:1},material:3}]}
    ],
    nodes:[{name:"Selectable",mesh:0,translation:[-.75,0,0]},
           {name:"Unmapped",mesh:1,translation:[.75,0,0]}],
    scenes:[{nodes:[0,1]}],scene:0
  };
}
function authoredGlb() {
  const doc = document();
  doc.extensionsUsed.push(EXT); doc.extensionsRequired = [EXT];
  doc.extensions = {[EXT]:{variants:names.map(name=>({name}))}};
  doc.meshes[0].primitives[0].extensions = {[EXT]:{
    mappings:[{material:1,variants:[0]},{material:2,variants:[1]}]
  }};
  return encodeGlb(doc);
}
function bakedGlb(material) {
  // Ordinary reference authored with a direct material index, no variant table.
  const doc = document();
  doc.meshes[0].primitives[0].material = material;
  return encodeGlb(doc);
}

const input = authoredGlb(), width=96, height=72, eye=[0,0,4], fovY=.9;
function engine() {
  const e = new TriaEngine(width,height);
  e.camera.lookAt({eye,target:[0,0,0],up:[0,1,0],fovY});
  e.setClearColor([0,0,0,255]); e.postProcess.set({toneMap:"linear"});
  return e;
}
const pixel = (x,y)=>[Math.floor(width/2+x*height/(2*eye[2]*Math.tan(fovY/2))),
                      Math.floor(height/2-y*height/(2*eye[2]*Math.tan(fovY/2)))];
const probes = [pixel(-.75,-.08),pixel(.75,-.08),[0,0]];
function capture(e, model, colorIndex) {
  const rgba = Buffer.from(e.renderCpu());
  assert.equal(rgba.length,width*height*4);
  const selected = model.find("Selectable"), peer = model.find("Unmapped");
  assert(Number.isInteger(selected)&&Number.isInteger(peer)&&selected!==peer);
  const points = probes.map(([x,y])=>{
    const at=4*(y*width+x),hit=e.pickPixel(x,y);
    return {at:[x,y],rgba:[...rgba.subarray(at,at+4)],node:hit?e.scene.getName(hit.nodeId):null,
            triangle:hit?hit.primitive.kind==="triangle":null};
  });
  assert.deepEqual(points,[
    {at:probes[0],rgba:palette[colorIndex].map(x=>x*255),node:"Selectable",triangle:true},
    {at:probes[1],rgba:[255,255,0,255],node:"Unmapped",triangle:true},
    {at:probes[2],rgba:[0,0,0,255],node:null,triangle:null}
  ]);
  return {rgba,points};
}
const settings = [
  ["core",undefined,0],["ordinal0",0,1],["ordinal1",1,2],["ordinal2",2,0]
];
const captures = [], frames = new Map(), baked = new Map();
for (const [label,ordinal,material] of settings) {
  const current=engine(), reference=engine();
  try {
    const rawState=()=>({scene:current.exportSceneJson(),ids:current.scene.ids(),telemetry:current.telemetry()});
    const before=rawState();
    assert.deepEqual(current.models.inspectMaterialVariants(input),names);
    assert.deepEqual(rawState(),before);
    const options=ordinal===undefined?{lights:false}:{lights:false,materialVariant:ordinal};
    const model=current.models.loadGlb(input,options);
    const actual=capture(current,model,material);
    const plain=bakedGlb(material);
    assert.deepEqual(reference.models.inspectMaterialVariants(plain),[]);
    const expected=capture(reference,reference.models.loadGlb(plain,{lights:false}),material);
    assert.deepEqual(actual.rgba,expected.rgba);
    assert.deepEqual(actual.points,expected.points);
    frames.set(label,actual.rgba);baked.set(label,plain);
    captures.push({choice:label,ordinal:ordinal??null,material:colorNames[material],colors:actual.points,
                   rgbaSha256:sha(actual.rgba),bakedSha256:sha(expected.rgba),
                   bakedGlbSha256:sha(plain),exactBakedRGBA:true});
  } finally {current.dispose();reference.dispose();}
}
assert.deepEqual(frames.get("core"),frames.get("ordinal2"));
assert.notDeepEqual(frames.get("core"),frames.get("ordinal0"));
assert.notDeepEqual(frames.get("core"),frames.get("ordinal1"));
assert.notDeepEqual(frames.get("ordinal0"),frames.get("ordinal1"));

// Failed selections cannot adopt a new model or change the existing one.
const control = engine(), denials=[];
try {
  const prior=control.models.loadGlb(input,{lights:false});
  const before=capture(control,prior,0);
  const state=()=>({scene:control.exportSceneJson(),ids:control.scene.ids(),telemetry:control.telemetry()});
  for(const ordinal of [3,.5]) {
    const stable=state(); // compare each denied call before our next explicit render
    let message;
    assert.throws(()=>control.models.loadGlb(input,{lights:false,materialVariant:ordinal}),e=>{
      message=e.message;return /variant|ordinal/i.test(message);
    });
    assert.deepEqual(state(),stable);
    assert.deepEqual(capture(control,prior,0).rgba,before.rgba);
    denials.push({ordinal,message,sceneUnchanged:true,rgbaUnchanged:true});
  }
} finally {control.dispose();}

console.log(JSON.stringify({
  scope:"Original authored GLB, Node CPU load-time material variant choices",
  wasmSha256:sha(wasm),sourceBytes:input.length,sourceSha256:sha(input),
  names,metadataOnly:true,viewport:[width,height],captures,
  defaultEqualsUnmappedOrdinal:true,distinctMappedColors:true,unmappedPeerUnchanged:true,
  denials,loadTimeOnly:true,noVariantExportClaim:true
},null,2));
