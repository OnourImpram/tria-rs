// R55: authoring subtree copy, not model, animation, skeleton or physics clone.
// Original manually authored references and actual WASM CPU pixels in both entries.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { deflateSync } from "node:zlib";
import { test } from "node:test";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
import { TriaEngine as BaseRaw } from "../wasm/tria_wasm.js";
import { TriaEngine as AssetRaw } from "../wasm/tria_wasm_gpu.js";

initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
const W=96,H=80,EYE=4,FOV=.9;
const RED=[255,0,0,255],GREEN=[0,255,0,255],BLUE=[0,0,255,255],BLACK=[0,0,0,255];
const TRI=[-.27,-.25,0,.27,-.25,0,0,.3,0];
const sha=b=>createHash("sha256").update(b).digest("hex");
const mark=row=>console.log("R55_SUBTREE_COPY "+JSON.stringify(row));
const close=(a,b)=>{assert.equal(a.length,b.length);a.forEach((v,i)=>assert.ok(Math.abs(v-b[i])<2e-6,`${a} vs ${b}`));};
const xy=(x,y)=>{
  const half=EYE*Math.tan(FOV/2);
  return [Math.floor(W/2+x/half*H/2),Math.floor(H/2-y/half*H/2)];
};
function engine(t,Engine) {
  const e=new Engine(W,H);t.after(()=>e.dispose());
  e.camera.lookAt({eye:[0,0,EYE],target:[0,0,0],up:[0,1,0],fovY:FOV});
  e.setClearColor(BLACK);e.postProcess.set({toneMap:"linear"});
  return e;
}
function draw(e,probes) {
  const rgba=Buffer.from(e.renderCpu());assert.equal(rgba.length,W*H*4);
  for(const [x,y,id,color] of probes){
    const [px,py]=xy(x,y),at=4*(py*W+px);
    assert.deepEqual([...rgba.subarray(at,at+4)],color);
    if(id===null)assert.equal(e.pickPixel(px,py),null);
    else{const hit=e.pickPixel(px,py);assert.equal(hit?.nodeId,id);assert.equal(hit?.primitive.kind,"triangle");}
  }
  assert.deepEqual([...rgba.subarray(0,4)],BLACK);assert.equal(e.pickPixel(0,0),null);
  return rgba;
}
function fixture(t,Engine,withCopy=false) {
  const e=engine(t,Engine),s=e.scene,g=e.geometries.create({positions:TRI});
  const red=e.materials.create({unlit:true,baseColor:[1,0,0]});
  const green=e.materials.create({unlit:true,baseColor:[0,1,0]});
  function prop(parent){
    const root=s.addGroup("prop",{parent,position:[-.65,0,0]});
    const upper=s.addMesh("upper",g,red,{parent:root,position:[0,.55,0]});
    const nested=s.addGroup("nested",{parent:root,position:[0,-.55,0]});
    const lower=s.addMesh("lower",g,green,{parent:nested});
    const hidden=s.addMesh("hidden",g,red,{parent:nested,position:[0,.55,0],visible:false,scale:[-1,0,1]});
    s.setShadows(upper,{cast:false});s.setShadows(nested,{receive:false});
    return {root,upper,nested,lower,hidden,ids:[root,upper,nested,lower,hidden]};
  }
  const source=prop(undefined),dest=s.addGroup("destination",{position:[1.3,0,0]});
  const copy=withCopy?prop(dest):null;
  const probes=(o,x,colors=[RED,GREEN])=>[[x,.55,o.upper,colors[0]],[x,-.55,o.lower,colors[1]],[x,0,null,BLACK]];
  return {e,s,g,red,green,source,dest,copy,probes};
}
const snapshot=e=>({scene:e.exportSceneJson(),telemetry:e.telemetry(),ids:e.scene.ids(),values:e.scene.ids().map(id=>e.scene.get(id))});
function requireCopy(e,Raw){
  assert.equal(typeof e.scene.duplicateSubtree,"function","R55 guarded missing public duplicateSubtree method");
  assert.equal(typeof Raw.prototype.duplicate_unskinned_subtree,"function","R55 missing raw duplicate_unskinned_subtree method");
}
for(const [entry,Engine,Raw] of [["CPU",Base,BaseRaw],["GPU-capable CPU",Asset,AssetRaw]]){
  test(entry+": R55 independent manual hierarchy and resource reference control",t=>{
    const f=fixture(t,Engine),r=fixture(t,Engine,true);
    const old=draw(f.e,[...f.probes(f.source,-.65),[.65,.55,null,BLACK],[.65,-.55,null,BLACK]]);
    const desired=draw(r.e,[...r.probes(r.source,-.65),...r.probes(r.copy,.65)]);
    assert.notDeepEqual(old,desired);
    assert.deepEqual(r.s.ids(r.copy.root),r.copy.ids);
    assert.throws(()=>r.e.geometries.remove(r.g),/still used/);
    assert.throws(()=>r.e.materials.remove(r.red),/still used/);
    mark({entry,case:"control",old:sha(old),desired:sha(desired),nodes:r.s.ids().length});
  });
  test(entry+": R55 copy stable hierarchy, independent transforms and shared resource ownership",t=>{
    const f=fixture(t,Engine),r=fixture(t,Engine,true);
    const old=draw(f.e,[...f.probes(f.source,-.65),[.65,.55,null,BLACK]]);
    const desired=draw(r.e,[...r.probes(r.source,-.65),...r.probes(r.copy,.65)]);
    assert.notDeepEqual(old,desired);
    // External node owners are deliberately not cloned. Unlit geometry keeps
    // this independent light/body control from changing the image oracle.
    const light=f.e.lights.addPoint({position:[0,0,0],node:f.source.upper,color:[1,1,1],intensity:1,range:2});
    const body=f.e.physics.addSphere(f.source.upper,.1,0);
    assert.deepEqual(f.e.lights.ids(),[light]);
    assert.equal(f.e.telemetry().physics_bodies,1);
    assert.equal(f.e.physics.raycast([-.65,.55,1],[0,0,-1],2)?.bodyId,body);
    assert.equal(f.e.physics.raycast([.65,.55,1],[0,0,-1],2),null);
    mark({entry,case:"copy-preflight",old:sha(old),desired:sha(desired)});
    requireCopy(f.e,Raw);
    const before=f.e.telemetry(),result=f.s.duplicateSubtree(f.source.root,f.dest);
    assert.ok(result.mapping instanceof Map);
    assert.deepEqual([...result.mapping.keys()],f.source.ids);
    const ids=[...result.mapping.values()];
    assert.equal(ids.length,5);assert.equal(new Set(ids).size,5);assert.ok(ids.every(id=>!f.source.ids.includes(id)&&id!==f.dest));
    assert.equal(result.root,ids[0]);assert.deepEqual(f.s.ids(result.root),ids);
    assert.deepEqual(f.s.children(f.dest),[result.root]);
    assert.equal(f.e.telemetry().frame_count,before.frame_count);
    assert.equal(f.e.telemetry().nodes,before.nodes+5);
    assert.deepEqual(f.e.lights.ids(),[light]);
    assert.equal(f.e.telemetry().physics_bodies,1);
    assert.equal(f.e.physics.raycast([.65,.55,1],[0,0,-1],2),null);
    const copy={root:ids[0],upper:ids[1],nested:ids[2],lower:ids[3],hidden:ids[4],ids};
    for(let i=0;i<ids.length;i++){
      const src=f.s.get(f.source.ids[i]),dst=f.s.get(ids[i]),expected=r.s.get(r.copy.ids[i]);
      assert.equal(dst.name,src.name);assert.deepEqual(dst.transform,src.transform);
      assert.equal(dst.visible,src.visible);assert.equal(dst.visibleInHierarchy,expected.visibleInHierarchy);
      assert.deepEqual(dst.shadows,src.shadows);assert.deepEqual(dst.geometries,src.geometries);assert.deepEqual(dst.materials,src.materials);
      assert.deepEqual(dst.worldMatrix,expected.worldMatrix);
      assert.deepEqual(dst.children,src.children.map(child=>result.mapping.get(child)));
      assert.equal(dst.parent,i===0?f.dest:result.mapping.get(src.parent));
    }
    close(f.s.worldPosition(copy.upper),[.65,.55,0]);
    assert.deepEqual(draw(f.e,[...f.probes(f.source,-.65),...f.probes(copy,.65)]),desired);
    const sourceBefore=f.s.get(f.source.upper);
    f.s.setPosition(copy.upper,0,.7,0).setName(copy.upper,"copy only");
    r.s.setPosition(r.copy.upper,0,.7,0).setName(r.copy.upper,"copy only");
    assert.deepEqual(f.s.get(f.source.upper),sourceBefore);
    const moved=f.probes(copy,.65);moved[0][1]=.7;
    const movedRef=r.probes(r.copy,.65);movedRef[0][1]=.7;
    assert.deepEqual(draw(f.e,[...f.probes(f.source,-.65),...moved]),draw(r.e,[...r.probes(r.source,-.65),...movedRef]));
    f.e.materials.update(f.red,{baseColor:[0,0,1]});
    const both=f.probes(f.source,-.65,[BLUE,GREEN]);moved[0][3]=BLUE;
    draw(f.e,[...both,...moved]);
    assert.equal(f.s.setMaterialAt(copy.lower,0,f.red),f.s);
    moved[1][3]=BLUE;assert.deepEqual(f.s.getMaterials(f.source.lower),[f.green]);
    const altered=draw(f.e,[...both,...moved]);
    // Returned JS map is caller data; even mutation cannot change engine IDs.
    result.mapping.clear();assert.deepEqual(f.s.ids(copy.root),ids);
    assert.throws(()=>f.e.geometries.remove(f.g),/still used/);
    assert.throws(()=>f.e.materials.remove(f.red),/still used/);
    assert.equal(f.s.remove(f.source.root),5);
    assert.deepEqual(f.e.lights.ids(),[]);
    assert.equal(f.e.telemetry().physics_bodies,0);
    assert.equal(f.e.physics.raycast([-.65,.55,1],[0,0,-1],2),null);
    assert.throws(()=>f.s.get(f.source.root),/nodeId/);
    const afterRemoval=draw(f.e,[[ -.65,.55,null,BLACK],[-.65,-.55,null,BLACK],...moved]);
    assert.throws(()=>f.e.geometries.remove(f.g),/still used/);
    assert.throws(()=>f.e.materials.remove(f.red),/still used/);
    assert.equal(f.s.remove(copy.root),5);assert.deepEqual(f.s.ids(),[f.dest]);
    f.e.geometries.remove(f.g);f.e.materials.remove(f.red);f.e.materials.remove(f.green);
    assert.throws(()=>f.e.geometries.info(f.g),/geometryId/);
    mark({entry,case:"copy",desired:sha(desired),altered:sha(altered),afterRemoval:sha(afterRemoval),pairs:ids.length,registered:true,shared:true,independent:true,retired:true,externalOwnersExcluded:true});
  });
  test(entry+": R55 invalid IDs, stale owner and descendant destination are bounded and atomic",t=>{
    const f=fixture(t,Engine),r=fixture(t,Engine,true);
    const old=draw(f.e,f.probes(f.source,-.65));
    const desired=draw(r.e,[...r.probes(r.source,-.65),...r.probes(r.copy,.65)]);
    assert.notDeepEqual(old,desired);mark({entry,case:"atomic-preflight",old:sha(old),desired:sha(desired)});
    requireCopy(f.e,Raw);
    const dead=f.s.addGroup("removed");f.s.remove(dead);
    const before=snapshot(f.e),original=Raw.prototype.duplicate_unskinned_subtree;
    const invalid=[-1,.5,NaN,Infinity,2**32,"0"];
    let rawCalls=0;
    Raw.prototype.duplicate_unskinned_subtree=()=>{rawCalls++;throw Error("R55 intercepted unsafe raw call");};
    try{
      for(const value of invalid){
        assert.throws(()=>f.s.duplicateSubtree(value),/source|nodeId/);
        assert.throws(()=>f.s.duplicateSubtree(f.source.root,value),/parent/);
      }
      const disposed=new Engine(8,8),disposedScene=disposed.scene;disposed.dispose();
      assert.throws(()=>disposedScene.duplicateSubtree(0),/disposed/);
      assert.equal(rawCalls,0);
    }finally{Raw.prototype.duplicate_unskinned_subtree=original;}
    for(const call of [()=>f.s.duplicateSubtree(dead),()=>f.s.duplicateSubtree(f.source.root,dead)]){
      assert.throws(call,/nodeId/);assert.deepEqual(snapshot(f.e),before);
    }
    assert.deepEqual(snapshot(f.e),before);
    assert.deepEqual(draw(f.e,f.probes(f.source,-.65)),old);
    const nested=f.s.addGroup("hidden old",{visible:false}),child=f.s.addGroup("nested old",{parent:nested});
    const leaf=f.s.addGroup("leaf old",{parent:child}),originalNodes=f.s.ids(nested);
    assert.deepEqual(originalNodes,[nested,child,leaf]);
    const out=f.s.duplicateSubtree(nested,child);
    assert.deepEqual([...out.mapping.keys()],originalNodes);
    const [newRoot,newChild,newLeaf]=[...out.mapping.values()];
    assert.equal(newRoot,out.root);assert.equal(f.s.getParent(newRoot),child);
    assert.deepEqual(f.s.children(child),[leaf,newRoot]);assert.deepEqual(f.s.children(newRoot),[newChild]);
    assert.deepEqual(f.s.children(newChild),[newLeaf]);assert.deepEqual(f.s.children(newLeaf),[]);
    assert.deepEqual(f.s.ids(nested),[nested,child,leaf,newRoot,newChild,newLeaf]);
    const top=f.s.duplicateSubtree(child,null);assert.equal(f.s.getParent(top.root),null);
    assert.equal(top.mapping.size,5);
    assert.deepEqual(draw(f.e,f.probes(f.source,-.65)),old);
    mark({entry,case:"atomic",rawCalls,malformed:invalid.length*2,stale:2,descendantPairs:out.mapping.size,rootPairs:top.mapping.size,unchanged:sha(old)});
  });
}
// Original tiny self-authored glTF multipart morph and real skinned controls.
function pngWhite(){
  const crc32=bytes=>{let c=0xffffffff;for(const v of bytes){c^=v;for(let i=0;i<8;i++)c=(c>>>1)^((c&1)?0xedb88320:0);}return (c^0xffffffff)>>>0;};
  const chunk=(name,data)=>{const n=Buffer.alloc(4),k=Buffer.from(name),c=Buffer.alloc(4);n.writeUInt32BE(data.length);c.writeUInt32BE(crc32(Buffer.concat([k,data])));return Buffer.concat([n,k,data,c]);};
  const head=Buffer.alloc(13);head.writeUInt32BE(1,0);head.writeUInt32BE(1,4);head[8]=8;head[9]=6;
  return Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk("IHDR",head),chunk("IDAT",deflateSync(Buffer.from([0,255,255,255,255]))),chunk("IEND",Buffer.alloc(0))]);
}
function gltf(skinned=false){
  const views=[],accessors=[],pieces=[];let offset=0;
  function add(values,type,width,component=5126,bounds=false){
    const data=Buffer.alloc(values.length*(component===5126?4:1));
    values.forEach((v,i)=>component===5126?data.writeFloatLE(v,i*4):data.writeUInt8(v,i));
    views.push({buffer:0,byteOffset:offset,byteLength:data.length});pieces.push(data);
    const pad=(4-data.length%4)%4;if(pad)pieces.push(Buffer.alloc(pad));offset+=data.length+pad;
    const a={bufferView:views.length-1,componentType:component,count:values.length/width,type};
    if(bounds){a.min=Array.from({length:width},(_,i)=>Math.min(...values.filter((_,j)=>j%width===i)));a.max=Array.from({length:width},(_,i)=>Math.max(...values.filter((_,j)=>j%width===i)));}
    accessors.push(a);return accessors.length-1;
  }
  const left=add(TRI.map((v,i)=>i%3===0?v-.5:v),"VEC3",3,5126,true);
  const right=add(TRI.map((v,i)=>i%3===0?v+.5:v),"VEC3",3,5126,true);
  const uv=add([0,1,1,1,.5,0],"VEC2",2);
  const morph=add([0,.4,0,0,.4,0,0,.4,0],"VEC3",3,5126,true);
  const time=add([0,1],"SCALAR",1,5126,true);
  const motion=skinned?add([0,0,0,0,.4,0],"VEC3",3):add([0,1],"SCALAR",1);
  const joints=skinned?add(Array(12).fill(0),"VEC4",4,5121):null;
  const weights=skinned?add([1,0,0,0,1,0,0,0,1,0,0,0],"VEC4",4):null;
  const bytes=Buffer.concat(pieces);
  const primitive=(position,material)=>({attributes:{POSITION:position,TEXCOORD_0:uv,...(skinned?{JOINTS_0:joints,WEIGHTS_0:weights}:{})},material,...(skinned?{}:{targets:[{POSITION:morph}]})});
  return JSON.stringify({asset:{version:"2.0"},extensionsUsed:["KHR_materials_unlit"],
    buffers:[{byteLength:bytes.length,uri:"data:application/octet-stream;base64,"+bytes.toString("base64")}],bufferViews:views,accessors,
    images:[{uri:"data:image/png;base64,"+pngWhite().toString("base64")}],
    samplers:[{magFilter:9728,minFilter:9728,wrapS:33071,wrapT:33071}],textures:[{source:0,sampler:0}],
    materials:[[1,0,0,1],[0,1,0,1]].map((color,i)=>({name:i?"Green":"Red",pbrMetallicRoughness:{baseColorFactor:color,baseColorTexture:{index:0}},extensions:{KHR_materials_unlit:{}}})),
    meshes:[{...(skinned?{}:{weights:[0]}),primitives:[primitive(left,0),primitive(right,1)]}],
    nodes:skinned?[{name:"Panel",mesh:0,skin:0},{name:"Joint"}]:[{name:"Panel",mesh:0}],
    ...(skinned?{skins:[{joints:[1]}]}:{}),scenes:[{nodes:skinned?[0,1]:[0]}],scene:0,
    animations:[{name:"Lift",samplers:[{input:time,output:motion,interpolation:"LINEAR"}],channels:[{sampler:0,target:{node:skinned?1:0,path:skinned?"translation":"weights"}}]}],
  });
}
async function imported(t,skinned=false){
  const e=engine(t,Asset),model=await e.models.loadGltf(gltf(skinned),uri=>{throw Error("unexpected dependency "+uri);},{position:[0,-.65,0],lights:false});
  const node=model.find("Panel"),red=model.material("Red"),green=model.material("Green");
  assert.ok(Number.isInteger(node)&&Number.isInteger(red)&&Number.isInteger(green));
  const geos=e.scene.getGeometries(node);assert.equal(geos.length,2);assert.notEqual(geos[0],geos[1]);
  assert.deepEqual(e.scene.getMaterials(node),[red,green]);assert.deepEqual(model.clips,[{name:"Lift",duration:1}]);
  const texture=e.materials.get(red).texture;assert.ok(Number.isInteger(texture));
  assert.equal(e.materials.get(green).texture,texture);
  model.play("Lift",{loop:"once",speed:0,time:.5});
  const probe=(id,y)=>[[-.5,y,id,RED],[.5,y,id,GREEN]];
  const pre=draw(e,probe(node,-.45));model.time=1;const after=draw(e,probe(node,-.25));
  assert.notDeepEqual(after,pre);model.time=.5;assert.deepEqual(draw(e,probe(node,-.45)),pre);
  return {e,model,node,red,green,geos,texture,probe,pre,after};
}
test("GPU-capable CPU: R55 original multipart morph snapshot retains shared texture and survives model removal",async t=>{
  const f=await imported(t),{e,model,node,geos,red,green,texture,probe}=f;
  const dest=e.scene.addGroup("copy destination",{position:[0,.65,0]});
  mark({entry:"GPU-capable CPU",case:"import-preflight",before:sha(f.pre),after:sha(f.after),parts:2,textureShared:true});
  requireCopy(e,AssetRaw);
  const result=e.scene.duplicateSubtree(node,dest),copy=result.root;
  assert.deepEqual([...result.mapping],[[node,copy]]);
  assert.deepEqual(e.scene.getGeometries(copy),geos);assert.deepEqual(e.scene.getMaterials(copy),[red,green]);
  const bounds=e.scene.worldBounds(copy),original=e.scene.worldBounds(node);
  close(bounds.min,[original.min[0],original.min[1]+1.3,original.min[2]]);
  close(bounds.max,[original.max[0],original.max[1]+1.3,original.max[2]]);
  const both=draw(e,[...probe(node,-.45),...probe(copy,.85)]);
  model.time=1;assert.deepEqual(e.scene.worldBounds(copy),bounds);
  const moved=draw(e,[...probe(node,-.25),...probe(copy,.85)]);assert.notDeepEqual(moved,both);
  assert.throws(()=>e.textures.remove(texture),/still used/);
  model.remove();assert.throws(()=>e.scene.get(node),/nodeId/);
  assert.deepEqual(e.scene.getGeometries(copy),geos);assert.deepEqual(e.scene.getMaterials(copy),[red,green]);
  assert.equal(e.materials.get(red).texture,texture);
  const surviving=draw(e,[[-.5,-.25,null,BLACK],[.5,-.25,null,BLACK],...probe(copy,.85)]);
  assert.throws(()=>e.geometries.remove(geos[0]),/still used/);
  assert.throws(()=>e.materials.remove(red),/still used/);
  assert.throws(()=>e.textures.remove(texture),/still used/);
  e.scene.remove(copy);for(const id of geos)e.geometries.remove(id);
  e.materials.remove(red);e.materials.remove(green);e.textures.remove(texture);
  mark({entry:"GPU-capable CPU",case:"import",both:sha(both),moved:sha(moved),surviving:sha(surviving),morphIndependent:true,parts:2,resourceLifetime:true});
});
test("GPU-capable CPU: R55 actual imported skin is rejected atomically even while hidden",async t=>{
  const f=await imported(t,true);
  const {e,model,node,probe}=f;
  const visible=draw(e,probe(node,-.45));
  e.scene.setVisible(node,false);const hidden=draw(e,[[-.5,-.45,null,BLACK],[.5,-.45,null,BLACK]]);
  assert.notDeepEqual(visible,hidden);
  mark({entry:"GPU-capable CPU",case:"skin-preflight",visible:sha(visible),hidden:sha(hidden),animated:true});
  requireCopy(e,AssetRaw);
  const before=snapshot(e),clock=model.time;
  assert.throws(()=>e.scene.duplicateSubtree(model.root),/skin/i);
  assert.deepEqual(snapshot(e),before);assert.equal(model.time,clock);
  assert.deepEqual(draw(e,[[-.5,-.45,null,BLACK],[.5,-.45,null,BLACK]]),hidden);
  e.scene.setVisible(node,true);assert.deepEqual(draw(e,probe(node,-.45)),visible);
  mark({entry:"GPU-capable CPU",case:"skin",rejected:true,priorUnchanged:true,visible:sha(visible),hidden:sha(hidden)});
});
