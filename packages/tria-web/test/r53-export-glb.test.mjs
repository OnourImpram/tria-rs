// Genuine CPU/WASM, both entries. The old package must first pass independent
// authored-scene controls; only then can absent GLB API count as the target red.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";

initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
const sha = bytes => createHash("sha256").update(bytes).digest("hex");
const mark = row => console.log("R53_GLB_EXPORT " + JSON.stringify(row));
const config = e => {
  e.camera.lookAt({eye:[0,0,4],target:[0,0,0],fovY:.9,near:.1,far:100});
  e.setClearColor([0,0,0,1]);
  e.postProcess.set({toneMap:"linear"});
  return e;
};
const pixel = (pixels,x,y) => [...pixels.slice((y*65+x)*4,(y*65+x+1)*4)];
function renderWitness(e,left,right) {
  const rgba=Buffer.from(e.renderCpu());
  assert.equal(rgba.length,65*65*4);
  assert.deepEqual(pixel(rgba,22,32),[255,0,0,255]);
  assert.deepEqual(pixel(rgba,43,32),[255,0,0,255]);
  assert.deepEqual(pixel(rgba,32,32),[0,0,0,255]);
  assert.equal(e.pickPixel(22,32)?.nodeId,left);
  assert.equal(e.pickPixel(43,32)?.nodeId,right);
  assert.equal(e.pickPixel(32,32),null);
  return rgba;
}
function setup(t,Engine) {
  const e=config(new Engine(65,65));
  t.after(()=>e.dispose());
  const texture=e.textures.create({width:1,height:1,data:new Uint8Array([255,0,0,255])},
    {filter:"nearest",wrapU:"clamp",wrapV:"clamp"});
  const material=e.materials.create({unlit:true,texture});
  const geometry=e.geometries.create({positions:[-.36,-.36,0,.36,-.36,0,.36,.36,0,-.36,.36,0],
    indices:[0,1,2,0,2,3],uvs:[0,1,1,1,1,0,0,0]});
  const group=e.scene.addGroup("group");
  const left=e.scene.addMesh("left",geometry,material,{parent:group,position:[-.65,0,0]});
  const right=e.scene.addMesh("right",geometry,material,{parent:group,position:[.65,0,0]});
  const hidden=e.scene.addGroup("hidden",{visible:false});
  e.scene.addMesh("hidden mesh",geometry,material,{parent:hidden});
  const lamp=e.scene.addGroup("lamp",{position:[1,1,0]});
  const light=e.lights.addPoint({position:[0,0,0],range:6,color:[1,.5,.25],intensity:2,node:lamp});
  const rgba=renderWitness(e,left,right);
  e.scene.setTransform(lamp,[3,1,0]);
  assert.deepEqual(e.lights.get(light).position,[3,1,0]);
  assert.deepEqual(e.scene.getMaterials(left),[material]);
  assert.deepEqual(e.scene.getMaterials(right),[material]);
  return {e,left,right,rgba,scene:e.exportSceneJson(),telemetry:e.telemetry()};
}
function parse(bytes) {
  assert.ok(bytes instanceof Uint8Array);
  const b=Buffer.from(bytes);
  assert.equal(b.toString("ascii",0,4),"glTF");
  assert.equal(b.readUInt32LE(4),2);
  assert.equal(b.readUInt32LE(8),b.length);
  const jsonSize=b.readUInt32LE(12);
  assert.equal(jsonSize%4,0);
  assert.equal(b.toString("ascii",16,20),"JSON");
  const bin=b.subarray(20+jsonSize);
  assert.equal(bin.readUInt32LE(0)+8,bin.length);
  assert.equal(bin.toString("ascii",4,8),"BIN\0");
  const doc=JSON.parse(b.toString("utf8",20,20+jsonSize));
  assert.equal(doc.asset.version,"2.0");
  assert.equal(doc.buffers.length,1);
  assert.equal(doc.buffers[0].uri,undefined);
  assert.ok(doc.buffers[0].byteLength<=bin.length-8);
  assert.equal(doc.images.length,1);
  const image=doc.images[0], view=doc.bufferViews[image.bufferView];
  assert.equal(image.mimeType,"image/png");
  assert.equal(image.uri,undefined);
  assert.equal(view.buffer,0);
  assert.equal(bin.subarray(8+(view.byteOffset??0),16+(view.byteOffset??0)).toString("hex"),"89504e470d0a1a0a");
  return doc;
}
function assertApi(e,Raw) {
  assert.equal(typeof e.exportGlb,"function","R53 guarded missing public GLB snapshot method");
  assert.equal(typeof Raw.prototype.export_scene_glb,"function","R53 missing native GLB seam");
}
function unchanged(f) {
  assert.equal(f.e.exportSceneJson(),f.scene);
  assert.deepEqual(f.e.telemetry(),f.telemetry);
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]) {
  test(entry+": R53 authored geometry, texture, pick and current light control",t=>{
    const f=setup(t,Engine);
    mark({entry,kind:"control",rgba:sha(f.rgba),scene:sha(f.scene),light:[3,1,0],nodes:f.e.scene.ids().length});
  });

  test(entry+": R53 embedded GLB snapshot and actual asset-entry roundtrip",t=>{
    const f=setup(t,Engine);
    mark({entry,kind:"snapshotPreflight",rgba:sha(f.rgba),scene:sha(f.scene)});
    assertApi(f.e,Raw);
    const glb=f.e.exportGlb(),doc=parse(glb);
    assert.deepEqual(f.e.exportGlb(),glb);
    const names=doc.nodes.map(node=>node.name);
    assert.ok(names.includes("group")&&names.includes("left")&&names.includes("right"));
    assert.ok(!names.some(name=>name.startsWith("hidden")));
    const shape=name=>doc.meshes[doc.nodes.find(n=>n.name===name).mesh].primitives[0];
    assert.equal(shape("left").material,shape("right").material);
    const mat=doc.materials[shape("left").material];
    assert.ok("KHR_materials_unlit" in mat.extensions);
    assert.equal(doc.textures.length,1);
    const sampler=doc.samplers[doc.textures[mat.pbrMetallicRoughness.baseColorTexture.index].sampler];
    assert.deepEqual([sampler.magFilter,sampler.minFilter,sampler.wrapS,sampler.wrapT],[9728,9728,33071,33071]);
    const lights=doc.extensions.KHR_lights_punctual.lights;
    const point=doc.nodes.find(n=>lights[n.extensions?.KHR_lights_punctual?.light]?.type==="point");
    assert.deepEqual(point.translation,[3,1,0]);
    assert.deepEqual(lights[point.extensions.KHR_lights_punctual.light],{type:"point",range:6,color:[1,.5,.25],intensity:2});
    assert.equal(doc.cameras.length,1);
    const camera=doc.cameras[0];
    assert.equal(camera.type,"perspective");
    assert.deepEqual(camera.perspective,{aspectRatio:1,yfov:.9,znear:.1,zfar:100});
    assert.deepEqual(doc.nodes.find(n=>n.camera===0).translation,[0,0,4]);
    const without=f.e.exportGlb({camera:false});
    assert.equal(parse(without).cameras,undefined);
    assert.ok(!parse(without).nodes.some(n=>"camera" in n));
    unchanged(f);
    // Import a different engine via the real asset-capable module, not the JSON writer.
    const imported=config(new Asset(65,65));
    t.after(()=>imported.dispose());
    const model=imported.models.loadGlb(glb,{name:"roundtrip",lights:false});
    const left=imported.scene.find("left",model.root),right=imported.scene.find("right",model.root);
    assert.ok(left!==undefined&&right!==undefined&&left!==right);
    const roundtrip=renderWitness(imported,left,right);
    assert.deepEqual(roundtrip,f.rgba);
    const digest=sha(glb);
    glb[0]=0; // copy belongs to the caller, not the live engine
    assert.equal(sha(f.e.exportGlb()),digest);
    unchanged(f);
    mark({entry,kind:"snapshot",glb:digest,bytes:glb.length,withoutCamera:sha(without),rgba:sha(roundtrip),scene:sha(f.scene),camera:true,returnedCopy:true});
  });

  test(entry+": R53 malformed GLB export and owner boundary are atomic",t=>{
    const f=setup(t,Engine);
    mark({entry,kind:"failurePreflight",rgba:sha(f.rgba),scene:sha(f.scene)});
    assertApi(f.e,Raw);
    assert.throws(()=>f.e.exportGlb({camera:"false"}),/camera.*boolean/);
    assert.throws(()=>f.e.exportGlb({unknown:true}),/unknown.*option/);
    unchanged(f);
    const spot=f.e.lights.addSpot({position:[0,0,3],direction:[0,0,-1],range:8,color:[1,1,1],intensity:1,innerAngle:.4,outerAngle:2});
    const scene=f.e.exportSceneJson(),telemetry=f.e.telemetry();
    assert.throws(()=>f.e.exportGlb(),/lights\.spots\[0\].*outer_angle/);
    assert.equal(f.e.exportSceneJson(),scene);
    assert.deepEqual(f.e.telemetry(),telemetry);
    assert.deepEqual(renderWitness(f.e,f.left,f.right),f.rgba);
    f.e.lights.remove(spot);
    assert.ok(f.e.exportGlb().length>0);
    // Safely intercept stale raw entry before it can ever touch a freed pointer.
    const original=Raw.prototype.export_scene_glb;
    let calls=0,reads=0;
    Raw.prototype.export_scene_glb=function(){calls++;throw Error("R53 stale native call");};
    try {
      const disposed=new Engine(8,8);
      disposed.dispose();
      assert.throws(()=>disposed.exportGlb({get camera(){reads++;return true;}}),/disposed/);
      const reentrant=new Engine(8,8);
      t.after(()=>reentrant.dispose());
      assert.throws(()=>reentrant.exportGlb({get camera(){reads++;reentrant.dispose();return false;}}),/disposed/);
      assert.equal(calls,0);
      assert.equal(reads,1);
    } finally { Raw.prototype.export_scene_glb=original; }
    assert.ok(f.e.exportGlb().length>0,"independent live engine unaffected");
    mark({entry,kind:"failure",rgba:sha(f.rgba),spotRejected:true,invalidOptions:true,staleRawCalls:calls,getterReads:reads});
  });
}
