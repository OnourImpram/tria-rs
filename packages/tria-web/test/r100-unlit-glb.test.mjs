// R100 test-first: actual public whole/branch GLB writers on both shipped entries.
// The Khronos KHR_materials_unlit extension is mutually exclusive with physical
// material extensions. Preserve active base color/coverage, do not remove live
// source properties, and fail explicitly when a visible authored effect cannot
// be represented by this combination. No mock writer or source grep.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { initTriaSync as initBase, TriaEngine as Base } from "../src/index.ts";
import { initTriaSync as initAsset, TriaEngine as Asset } from "../src/gpu.ts";
initBase(readFileSync(new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)));
initAsset(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));

const CAP = 64 * 1024 * 1024, SIZE = 65;
const U = "KHR_materials_unlit", E = "KHR_materials_emissive_strength", T = "KHR_texture_transform";
const physical = {
  emissive: [.25, 0, 0], emissiveStrength: 2,
  clearcoat: .5, clearcoatRoughness: .25,
  sheenColor: [.25, .5, .75], sheenRoughness: .5,
  iridescence: .5, iridescenceIor: 1.4, iridescenceThickness: 300,
  ior: 1.75, specular: .5, specularColor: [.5, .75, 1],
  anisotropy: .5, anisotropyRotation: .25,
};
const X = [E, "KHR_materials_clearcoat", "KHR_materials_sheen",
  "KHR_materials_iridescence", "KHR_materials_specular", "KHR_materials_anisotropy",
  "KHR_materials_ior"].sort();
const geomOptions = { positions: [-.7,-.7,0,.7,-.7,0,0,.7,0], indices: [0,1,2],
  normals: [0,0,1,0,0,1,0,0,1], uvs: [0,0,1,0,.5,1] };
const sha = b => createHash("sha256").update(b).digest("hex");
const mark = (entry, control, evidence) => console.log("R100_UNLIT_GLB " + JSON.stringify({entry,control,...evidence}));
const whole = e => Buffer.from(e.exportGlb({ camera: false }));
const branch = (e,n) => Buffer.from(e.exportGlbBranch(n,CAP));
const rgba = e => Buffer.from(e.renderCpu());
function make(t, Engine) {
  const e = new Engine(SIZE,SIZE); t.after(()=>e.dispose());
  e.camera.setOrthographic({eye:[0,0,5],target:[0,0,0],up:[0,1,0],xMag:1,yMag:1,near:.1,far:20});
  e.lights.clearSun();
  e.setClearColor([.01,.02,.03,1]);
  e.postProcess.set({toneMap:"linear"});
  return e;
}
function doc(b) {
  assert.equal(b.toString("ascii",0,4),"glTF");
  assert.equal(b.readUInt32LE(4),2);
  assert.equal(b.readUInt32LE(8),b.length);
  const n=b.readUInt32LE(12);
  assert.equal(b.toString("ascii",16,20),"JSON");
  assert.equal(b.toString("ascii",24+n,28+n),"BIN\0");
  assert.equal(b.readUInt32LE(20+n),b.length-28-n);
  return JSON.parse(b.toString("utf8",20,20+n));
}
const mat = (d,name) => d.materials[d.meshes[d.nodes.find(n=>n.name===name).mesh].primitives[0].material];
const keys = m => Object.keys(m.extensions ?? {}).sort();
const used = d => (d.extensionsUsed??[]).slice().sort();
function stamp(e,mid) { const ids=e.scene.ids(); return {ids,roots:e.scene.children(),nodes:ids.map(n=>e.scene.get(n)),parts:ids.map(n=>e.scene.partBindings(n,4,16)),layer:e.scene.getActiveDrawLayerMask(),material:e.materials.get(mid),pixels:sha(rgba(e))}; }
function assertUnlitOnly(d, name) {
  const m=mat(d,name);
  assert.deepEqual(keys(m),[U],"incompatible dormant physical extensions must not coexist with unlit");
  assert.deepEqual(m.extensions[U],{});
  assert.equal((d.extensionsUsed??[]).filter(x=>x===U).length,1);
}
function shape(e, g, m, name="shape", parent=undefined, position=[0,0,0]) {
  return e.scene.addMesh(name,g,m,{parent,position});
}

for (const [entry,Engine] of [["base",Base],["asset",Asset]]) {
  for(const options of [{unlit:true,shadingModel:"physical"},{shadingModel:"unlit"}]) test(entry+": R100 dormant extension conflict ("+options.shadingModel+")",t=>{
      const e=make(t,Engine);
      const g=e.geometries.create(geomOptions);
      const m=e.materials.create({...physical,...options,baseColor:[.125,.25,.5,1],doubleSided:true});
      assert.equal(e.materials.get(m).clearcoat,.5,"actual authored controls are not coerced away");
      assert.equal(e.materials.get(m).emissiveStrength,2);
      const n=shape(e,g,m);
      const before=stamp(e,m);
      const bw=whole(e),bb=branch(e,n);
      assert.deepEqual(bw,bb);
      // Render and normalize only the dormant scalar settings in an independent engine.
      const ref=make(t,Engine),rg=ref.geometries.create(geomOptions);
      const rm=ref.materials.create({...options,emissive:[.25,0,0],baseColor:[.125,.25,.5,1],doubleSided:true});
      shape(ref,rg,rm);
      assert.deepEqual(rgba(e),rgba(ref),"dormant PBR fields do not affect unlit triangle pixels");
      assert.notEqual(sha(rgba(e)),sha(Buffer.alloc(SIZE*SIZE*4)));
      const d=doc(bw);
      mark(entry,"dormantConflict",{model:options.shadingModel,glb:sha(bw),extensions:keys(mat(d,"shape")),pixels:before.pixels,referencePixels:sha(rgba(ref)),unchanged:JSON.stringify(stamp(e,m))===JSON.stringify(before)});
      assert.deepEqual(stamp(e,m),before,"whole/branch writer must not mutate authored state");
      assertUnlitOnly(d,"shape");
      assert.deepEqual(used(d),[U]);
      const written=mat(d,"shape");
      assert.deepEqual(written.pbrMetallicRoughness.baseColorFactor,[.125,.25,.5,1]);
      assert.equal(written.doubleSided,true);
      const imported=make(t,Asset);
      imported.models.loadGlb(bw,{lights:false});
      assert.deepEqual(rgba(imported),rgba(e),"actual importer round-trip maintains unlit triangle pixels");
  });

  test(entry+": R100 healthy controls for lit extension union and plain unlit raw topology",t=>{
    const e=make(t,Engine);const g=e.geometries.create(geomOptions);
    const m=e.materials.create({...physical,shadingModel:"physical",baseColor:[.125,.25,.5,1],doubleSided:true});
    const n=shape(e,g,m);const bw=whole(e),bb=branch(e,n);
    assert.deepEqual(bw,bb);const d=doc(bw);
    assert.deepEqual(keys(mat(d,"shape")),X); assert.deepEqual(used(d),X);
    assert.equal(mat(d,"shape").extensions[E].emissiveStrength,2);
    const before=stamp(e,m);whole(e);assert.deepEqual(stamp(e,m),before);
    for (const [topology,positions,indices,mode] of [["lines",[-.75,0,0,.75,0,0],[0,1],1],["points",[0,0,0],[0],0]]) {
      const f=make(t,Engine);const h=f.geometries.create({topology,positions,indices});
      const fm=f.materials.create({unlit:true,baseColor:[.125,.25,.5,1],emissive:[.25,0,0],emissiveStrength:1});
      const id=shape(f,h,fm);const p=doc(whole(f));assertUnlitOnly(p,"shape");
      assert.equal(p.meshes[p.nodes.find(x=>x.name==="shape").mesh].primitives[0].mode,mode);
      assert.throws(()=>branch(f,id),/topology/i,"the bounded API already denies nontriangles");
      assert.deepEqual(used(p),[U]);
      mark(entry,"healthyRaw",{topology,glb:sha(whole(f)),pixels:sha(rgba(f))});
    }
    mark(entry,"healthyPhysical",{extensions:X,glb:sha(bw),pixels:before.pixels});
  });

  test(entry+": R100 mixed texture MASK / BLEND branch union and ownership",t=>{
    const e=make(t,Engine);
    const g=e.geometries.create(geomOptions);
    const tx=e.textures.create({width:2,height:1,data:Uint8Array.from([255,80,40,255,40,180,255,0])},{filter:"nearest",wrapU:"clamp",wrapV:"clamp"});
    const common={texture:tx,baseColorUv:{offset:[.25,.125],scale:[.5,.75],rotation:.25},doubleSided:true,baseColor:[1,1,1,1]};
    const u=e.materials.create({...common,unlit:true,shadingModel:"physical",alphaCutoff:.5,emissive:[.25,0,0],emissiveStrength:2,clearcoat:.5,ior:1.75});
    const lit=e.materials.create({...common,shadingModel:"physical",blend:true,clearcoat:.5,ior:1.75});
    const root=e.scene.addGroup("root");
    const left=shape(e,g,u,"left",root,[-.45,0,0]),right=shape(e,g,lit,"right",root,[.45,0,0]);
    const before=stamp(e,u);
    const a=whole(e),b=branch(e,root),l=branch(e,left),r=branch(e,right);
    assert.deepEqual(a,b); const all=doc(a),ld=doc(l),rd=doc(r);
    assert.equal(all.images.length,1);assert.equal(all.textures.length,1);
    assert.equal(mat(all,"left").alphaMode,"MASK");assert.equal(mat(all,"left").alphaCutoff,.5);
    assert.equal(mat(all,"right").alphaMode,"BLEND");assert.equal(mat(all,"right").doubleSided,true);
    for (const [d,n] of [[all,"left"],[all,"right"],[ld,"left"],[rd,"right"]]) {
      const p=mat(d,n).pbrMetallicRoughness.baseColorTexture;
      assert.deepEqual(p.extensions[T],common.baseColorUv);
      assert.equal(d.samplers[d.textures[p.index].sampler].magFilter,9728);
    }
    assert.deepEqual(stamp(e,u),before);
    mark(entry,"mixed",{whole:sha(a),left:sha(l),right:sha(r),pixels:before.pixels,wholeExtensions:used(all),leftExtensions:used(ld),rightExtensions:used(rd)});
    assertUnlitOnly(all,"left");
    assertUnlitOnly(ld,"left");
    assert.deepEqual(used(ld),[U,T].sort());
    assert.deepEqual(used(rd),["KHR_materials_clearcoat","KHR_materials_ior",T].sort());
    assert.deepEqual(used(all),[U,"KHR_materials_clearcoat","KHR_materials_ior",T].sort());
    assert.deepEqual(mat(all,"right"),mat(rd,"right"),"physical sibling retains its exact extension and texture metadata");
    const imported=make(t,Asset);
    imported.models.loadGlb(a,{lights:false});assert.deepEqual(rgba(imported),rgba(e));
    e.materials.update(u,{emissiveStrength:1,clearcoat:0,ior:1.5});
    assert.equal(sha(rgba(e)),before.pixels);
    assert.deepEqual(branch(e,right),r,"unlit normalization never contaminates shared physical sibling/texture cache");
    assert.deepEqual(whole(e),a,"only dormant extensions were normalized");
  });

  for(const mask of [false,true]) test(entry+": R100 active optical transmission only exported draws (mask="+mask+")",t=>{
      const e=make(t,Engine),g=e.geometries.create(geomOptions);
      e.scene.setActiveDrawLayerMask(1);
      const good=e.materials.create({unlit:true,baseColor:[.125,.25,.5,1]});
      const bad=e.materials.create({unlit:true,baseColor:[.125,.25,.5,1],transmission:.75,...(mask?{alphaCutoff:.5}:{})});
      const root=e.scene.addGroup("root");
      const a=shape(e,g,good,"good",root,[-.4,0,0]),b=shape(e,g,bad,"optical",root,[.4,0,0]);
      const before=stamp(e,bad),safe=branch(e,a);
      assertUnlitOnly(doc(safe),"good");
      mark(entry,"opticalBefore",{mask,pixels:before.pixels,good:sha(safe)});
      for(const fn of [()=>whole(e),()=>branch(e,b),()=>branch(e,root)])assert.throws(fn,/transmission/i);
      assert.deepEqual(stamp(e,bad),before,"failed export cannot modify authored state");
      e.scene.setVisible(b,false);assert.deepEqual(branch(e,a),safe);
      assertUnlitOnly(doc(whole(e)),"good");assertUnlitOnly(doc(branch(e,root)),"good");
      e.scene.setVisible(b,true);e.scene.setDrawLayerMask(b,2);
      assert.deepEqual(branch(e,a),safe);assertUnlitOnly(doc(whole(e)),"good");
      e.scene.setDrawLayerMask(b,0xffffffff);assert.throws(()=>whole(e),/transmission/i);
      assert.deepEqual(stamp(e,bad),before);
  });

  for(const [topology,positions,indices] of [["lines",[-.75,0,0,.75,0,0],[0,1]],["points",[0,0,0],[0]]]) for(const styled of [false,true]) test(entry+": R100 visible "+topology+" emissive strength incompatible, cache atomic (styled="+styled+")",t=>{
        const e=make(t,Engine); e.scene.setActiveDrawLayerMask(1);
        const g=e.geometries.create({topology,positions,indices});
        const tri=e.geometries.create(geomOptions);
        const style=styled?(topology==="lines"?{line:{width:6,units:"pixels"}}:{point:{size:[8,8],units:"pixels"}}):{};
        const m=e.materials.create({unlit:true,baseColor:[.125,.25,.5,1],emissive:[.25,0,0],emissiveStrength:2,...style});
        const a=shape(e,tri,m,"triangle",undefined,[0,.5,0]);
        const b=shape(e,g,m,"flat",undefined,[0,0,0]);
        const safe=branch(e,a);
        e.scene.setVisible(a,false);const active=sha(rgba(e));
        e.materials.update(m,{emissiveStrength:1});const normalized=sha(rgba(e));
        assert.notEqual(active,normalized,"active raw/styled line-point emissive strength changes actual pixels");
        const healthy=whole(e);assertUnlitOnly(doc(healthy),"flat");
        e.materials.update(m,{emissiveStrength:2});e.scene.setVisible(a,true);
        const before=stamp(e,m);
        mark(entry,"activeFlat",{topology,styled,pixels:active,normalizedPixels:normalized,safeTriangle:sha(safe),healthyGLB:sha(healthy)});
        assert.throws(()=>whole(e),/emissive/i,"a previously observed triangle/material cache must not bypass denial");
        assert.deepEqual(stamp(e,m),before);
        assert.deepEqual(branch(e,a),safe);
        e.scene.setDrawLayerMask(b,2);assertUnlitOnly(doc(whole(e)),"triangle");
        e.scene.setDrawLayerMask(b,0xffffffff);assert.throws(()=>whole(e),/emissive/i);
        assert.deepEqual(stamp(e,m),before);
  });
}
