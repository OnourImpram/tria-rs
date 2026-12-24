// Provider-neutral self-authored standard 3DGS PLY, no downloaded model or data.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { test } from "node:test";
import { runInNewContext } from "node:vm";
import * as cpu from "@tria-rs/web";
import * as gpu from "@tria-rs/web/gpu";

export function fixture(degree, count = 1) {
  const n = (degree + 1)**2 - 1;
  const names = ["x","y","z","nx","ny","nz","f_dc_0","f_dc_1","f_dc_2",
    ...Array.from({length:3*n}, (_,i)=>"f_rest_"+i),
    "opacity","scale_0","scale_1","scale_2","rot_0","rot_1","rot_2","rot_3"];
  const header = Buffer.from(["ply","format binary_little_endian 1.0","element vertex "+count,
    ...names.map(name=>"property float "+name),"end_header",""].join("\n"));
  const rest = Array(3*n).fill(0);
  if (degree === 1 || degree === 3) rest[1] = .30;
  if (degree === 2) rest[3] = .30;
  if (degree === 3) rest[11] = .10;
  const vals = [0,0,0,0,0,0,0,0,0,...rest,Math.log(9),Math.log(.25),Math.log(.25),Math.log(.25),1,0,0,0];
  const row = Buffer.alloc(vals.length * 4);
  vals.forEach((v,i)=>row.writeFloatLE(v,i*4));
  return Buffer.concat([header, ...Array.from({length:count},()=>row)]);
}

for (const [name,mod,file] of [["cpu",cpu,"tria_wasm_bg.wasm"],["gpu-feature CPU",gpu,"tria_wasm_gpu_bg.wasm"]]) {
  mod.initTriaSync(readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/"+file))));
  const make = () => {
    const e = new mod.TriaEngine(64,64);
    e.setClearColor([0,0,0,1]);
    e.postProcess.set({toneMap:"linear"});
    return e;
  };
  const image=e=>Buffer.from(e.renderCpu());
  const eye=(e,z)=>e.camera.lookAt({eye:[0,0,z],target:[0,0,0]});
  const center=rgba=>rgba.subarray((32*64+32)*4,(32*64+32)*4+4);
  const digest=rgba=>createHash("sha256").update(rgba).digest("hex");
  const changed=(rgba,blank)=>{
    let n=0;
    for(let i=0;i<rgba.length;i+=4) if(!rgba.subarray(i,i+4).equals(blank.subarray(i,i+4))) n++;
    return n;
  };

  test(name+": PLY preserves spherical harmonics across explicit camera projection",()=>{
    const e=make();
    try {
      const blank=image(e);
      let firstOrderDelta=0;
      for (const degree of [0,1,3]) {
        const bytes=fixture(degree);
        assert.equal(typeof e.splats.loadPly,"function","SDK must expose bounded PLY ingestion");
        assert.equal(e.splats.loadPly(bytes,1),1);
        assert.equal(e.splats.shDegree(),degree);
        assert.deepEqual(image(e),blank,"successful load clears stale projected batch until explicit project");
        eye(e,3);
        assert.equal(e.splats.project(),1);
        const front=image(e);
        eye(e,-3);
        assert.equal(e.splats.project(),1);
        const back=image(e);
        assert.notDeepEqual(front,blank);
        console.log("R30_SH_WITNESS "+JSON.stringify({module:name,degree,front:[...center(front)],back:[...center(back)],frontSha256:digest(front),backSha256:digest(back),frontChanged:changed(front,blank),backChanged:changed(back,blank)}));
        if (degree===0) {
          assert.deepEqual(front,back);
          assert.equal(e.splats.loadPacked(new Float32Array([0,0,0,.25,.25,.25,0,0,0,1,.5,.5,.5,.9])),1);
          assert.equal(e.splats.project(),1);
          assert.deepEqual(image(e),back);
        } else {
          assert.ok(center(front)[0]<center(back)[0],"expected changing red SH lobe");
          const delta=center(back)[0]-center(front)[0];
          if(degree===1) firstOrderDelta=delta;
          else assert.ok(delta>firstOrderDelta,"degree-3-only term must change the measured lobe");
          assert.equal(center(front)[1],center(back)[1]);
          assert.equal(center(front)[2],center(back)[2]);
        }
      }
    } finally { e.dispose(); }
  });

  test(name+": degree-2 xy basis changes reflected view but not antipodal sign",()=>{
    const e=make();
    try {
      assert.equal(e.splats.loadPly(fixture(2),1),1);
      assert.equal(e.splats.shDegree(),2);
      const red=eyePosition=>{
        e.camera.lookAt({eye:eyePosition,target:[0,0,0]});
        assert.equal(e.splats.project(),1);
        return center(image(e))[0];
      };
      const positive=red([3,3,3]), reflected=red([-3,3,3]), antipodal=red([-3,-3,-3]);
      console.log("R30_SH_WITNESS "+JSON.stringify({module:name,degree:2,positive,reflected,antipodal}));
      assert.ok(positive>reflected);
      assert.ok(Math.abs(positive-antipodal)<=1);
    } finally { e.dispose(); }
  });

  test(name+": malformed PLY and invalid caps do not replace cloud or projected pixels",()=>{
    const e=make();
    try {
      const good=fixture(3);
      const blankScene=e.exportSceneJson(), blank=image(e);
      assert.equal(e.splats.loadPly(good,1),1);
      eye(e,3);
      assert.equal(e.splats.project(),1);
      const before=image(e);
      for(const cap of [-1,.5,NaN,Infinity,2_000_001,"1"]) {
        assert.throws(()=>e.splats.loadPly(good,cap));
        assert.deepEqual(image(e),before);
      }
      const overflow=Buffer.from(good);
      const bodyOffset=overflow.indexOf("end_header\n")+11;
      for(const index of [10,14,20]) overflow.writeFloatLE(3.4028234663852886e38,bodyOffset+index*4);
      const detached=good.buffer.slice(good.byteOffset,good.byteOffset+good.byteLength);
      const detachedView=new Uint8Array(detached);
      structuredClone(detached,{transfer:[detached]});
      for(const bad of [good.subarray(0,-1), fixture(4), overflow, new Float32Array(5), "ply",
        new Uint8Array(1), new Int8Array(good), new Uint8ClampedArray(good),
        new DataView(new ArrayBuffer(8)), { [Symbol.toStringTag]:"Uint8Array" }, detached, detachedView]) {
        assert.throws(()=>e.splats.loadPly(bad,1));
        assert.equal(e.splats.shDegree(),3);
        assert.equal(e.telemetry().splats,1);
        assert.deepEqual(image(e),before);
        assert.equal(e.splats.project(),1);
        assert.deepEqual(image(e),before);
      }
      // Offset, cross-realm view, and exact ArrayBuffer represent the same declared bytes.
      const padded=Buffer.concat([Buffer.alloc(5),good,Buffer.alloc(7)]).subarray(5,5+good.length);
      Object.defineProperties(padded,{
        length:{value:good.length+7},byteLength:{value:good.length+7},byteOffset:{value:0},
      });
      const foreign=runInNewContext("new Uint8Array(bytes)",{bytes:[...good]});
      const foreignBuffer=runInNewContext("new Uint8Array(bytes).buffer",{bytes:[...good]});
      for(const data of [padded,foreign,foreignBuffer,good.buffer.slice(good.byteOffset,good.byteOffset+good.byteLength)]) {
        assert.equal(e.splats.loadPly(data,1),1);
        assert.equal(e.splats.project(),1);
        assert.deepEqual(image(e),before);
      }
      assert.throws(()=>e.importSceneJson("{ broken json"));
      assert.equal(e.splats.shDegree(),3);
      assert.equal(e.telemetry().splats,1);
      assert.deepEqual(image(e),before);
      assert.equal(e.splats.loadPacked(new Float32Array([0,0,0,.25,.25,.25,0,0,0,1,.5,.5,.5,.9])),1);
      assert.equal(e.splats.shDegree(),0);
      assert.equal(e.splats.project(),1);
      const packed=image(e);
      assert.equal(e.splats.loadPly(fixture(0),1),1);
      assert.equal(e.splats.project(),1);
      assert.deepEqual(image(e),packed);
      assert.equal(e.splats.loadPly(fixture(3),1),1);
      assert.equal(e.splats.project(),1);
      assert.deepEqual(image(e),before);
      e.importSceneJson(blankScene);
      assert.equal(e.splats.shDegree(),0);
      assert.equal(e.telemetry().splats,0);
      assert.equal(e.splats.project(),0);
      assert.deepEqual(image(e),blank);
      const empty=fixture(3,0);
      assert.equal(e.splats.loadPly(empty,0),0);
      assert.equal(e.telemetry().splats,0);
      assert.equal(e.splats.project(),0);
      // Empty but valid loaded schema retains its degree metadata.
      assert.equal(e.splats.shDegree(),3);
      e.importSceneJson(blankScene);
      assert.equal(e.splats.shDegree(),0);
    } finally { e.dispose(); }
  });
}
