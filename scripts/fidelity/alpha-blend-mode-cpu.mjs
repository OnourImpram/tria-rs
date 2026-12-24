// Local test-only visual diagnostic for one pinned Khronos CC-BY-4.0 GLB.
// No asset bytes, network fetch, npm installation or GPU are part of this file.
// --self-test needs Node only; --inspect-only needs the locally supplied pinned GLB.
// Rendering requires the verified R29/R30-or-later installed Tria tarball.
// Output is a Tria studio-light CPU diagnostic, never a Khronos fidelity golden.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { deflateSync, inflateSync } from "node:zlib";

const PIN = {
  generatorCommit: "21b24a12c7299790993a1afe1ec1a069b91faa61",
  sampleCommit: "e124e8d8d7330a5372bc2b4d00d39a4a9d7997ea",
  path: "Models/AlphaBlendModeTest/glTF-Binary/AlphaBlendModeTest.glb",
  bytes: 2_978_812,
  sha256: "37c3577d143071b42dd46e9d942b157837eb25c6340112171d7faecaa987b14e",
  gitBlob: "f2483d76fa9c97af61a1c2c5b4f7ce548afcf60b",
  attribution: "Alpha Blend Mode Test, Ed Mackey, © 2018 Analytical Graphics, Inc.",
  license: "CC-BY-4.0", licenseUrl: "https://creativecommons.org/licenses/by/4.0/legalcode",
};
const SCENARIO = {
  name: "khronos-AlphaBlendModeTest", css: [1024,512], dpr: 2, physical: [2048,1024],
  target: [0,1.1,0], eye: [0,1.1,6], theta: 0, phi: 90, radius: 6, verticalFoVDeg: 45,
  // Near/far mirror the pinned Three.js adapter's radius-based heuristic for this fixture.
  near: .012, far: 12, skybox: false,
  upstreamLighting: "environments/lightroom_14b.hdr",
  // Deliberate mismatch: Web exposes only procedural studio IBL at this pin.
  renderLighting: "Tria procedural studio IBL intensity 1", toneMap: "aces", exposure: 1,
};
const NODES = ["Bed","DecalBlend","DecalOpaque","GreenArrows","TestBlend",
  "TestCutoff25","TestCutoff75","TestCutoffDefault","TestOpaque"];
const CARDS = [
  {name:"TestOpaque", material:"MatOpaque", x:-3, mode:"OPAQUE", cutoff:null},
  {name:"TestBlend", material:"MatBlend", x:-1.5, mode:"BLEND", cutoff:null},
  {name:"TestCutoff25", material:"MatCutoff25", x:0, mode:"MASK", cutoff:.25},
  {name:"TestCutoffDefault", material:"MatCutoffDefault", x:1.5, mode:"MASK", cutoff:.5},
  {name:"TestCutoff75", material:"MatCutoff75", x:3, mode:"MASK", cutoff:.75},
];
const PROBES = [
  {u:.4,v:.2,alpha:29}, {u:.4,v:.4,alpha:95},
  {u:.4,v:.6,alpha:161}, {u:.4,v:.8,alpha:227},
];
const MAX_INPUT = 4*1024*1024;
const PNG_SIG = "89504e470d0a1a0a";
const sha = b => createHash("sha256").update(b).digest("hex");
const near = (a,b,tol,msg) => assert(Math.abs(a-b)<=tol, msg+": "+a+" != "+b);
function crc32(bytes) {
  let c=0xffffffff;
  for (const byte of bytes) {
    c^=byte;
    for(let i=0;i<8;i++) c=(c>>>1)^((c&1)?0xedb88320:0);
  }
  return (~c)>>>0;
}

// This is not a general glTF validator. It is a bounded wire check of the
// exact two-chunk locally supplied embedded test asset, with negative controls.
function container(bytes) {
  assert(bytes instanceof Uint8Array && bytes.length>=28 && bytes.length<=MAX_INPUT,
    "GLB input byte bound");
  const b=Buffer.from(bytes.buffer,bytes.byteOffset,bytes.byteLength);
  assert.equal(b.toString("ascii",0,4),"glTF");
  assert.equal(b.readUInt32LE(4),2);
  assert.equal(b.readUInt32LE(8),b.length);
  const j=b.readUInt32LE(12);
  assert(j>0 && j<=64*1024 && j%4===0 && 28+j<=b.length,"GLB JSON span");
  assert.equal(b.toString("ascii",16,20),"JSON");
  const doc=JSON.parse(b.toString("utf8",20,20+j));
  const n=b.readUInt32LE(20+j);
  assert.equal(b.toString("hex",24+j,28+j),"42494e00");
  assert(n%4===0 && 28+j+n===b.length,"GLB BIN span");
  const bin=b.subarray(28+j);
  assert.equal(doc.asset.version,"2.0");
  assert.equal(doc.buffers.length,1);
  const buffer=doc.buffers[0];
  assert.equal(buffer.uri,undefined,"standalone embedded GLB only");
  assert(Number.isInteger(buffer.byteLength)&&buffer.byteLength>0 &&
    buffer.byteLength<=bin.length && bin.length-buffer.byteLength<=3,"declared buffer length");
  assert(bin.subarray(buffer.byteLength).every(x=>x===0),"BIN padding");
  for(const view of doc.bufferViews??[]) {
    const offset=view.byteOffset??0;
    assert(view.buffer===0 && Number.isInteger(offset) && offset>=0 &&
      Number.isInteger(view.byteLength) && view.byteLength>0 &&
      offset+view.byteLength<=buffer.byteLength,"bufferView span");
  }
  for(const img of doc.images??[]) {
    assert.equal(img.uri,undefined,"embedded images only");
    assert(Number.isInteger(img.bufferView)&&doc.bufferViews?.[img.bufferView],"image view");
  }
  return {doc,bin,jsonBytes:j,binBytes:n};
}
function verifyPin(bytes,pin=PIN) {
  assert.equal(bytes.length,pin.bytes,"pinned byte length");
  assert.equal(sha(bytes),pin.sha256,"pinned SHA256");
  return container(bytes);
}

// Independent bounded PNG decode, RGBA8 noninterlaced (the actual label
// texture's format). Not used for production or as a substitute for Tria.
function decodeRgbaPng(data) {
  assert(data.length<=256*1024&&data.subarray(0,8).toString("hex")===PNG_SIG,
    "PNG byte bound/signature");
  let at=8,w,h,ended=false;const idat=[];
  while(at<data.length) {
    assert(at+12<=data.length,"PNG chunk header");
    const n=data.readUInt32BE(at),end=at+12+n;
    assert(end<=data.length,"PNG chunk range");
    const name=data.toString("ascii",at+4,at+8),body=data.subarray(at+8,at+8+n);
    assert.equal(crc32(data.subarray(at+4,at+8+n)),data.readUInt32BE(at+8+n),"PNG CRC");
    if(name==="IHDR") {
      assert(at===8&&n===13,"PNG IHDR");
      w=body.readUInt32BE(0);h=body.readUInt32BE(4);
      assert(w>0&&h>0&&w<=1024&&h<=1024&&body[8]===8&&body[9]===6&&
        body[10]===0&&body[11]===0&&body[12]===0,"bounded RGBA8 noninterlaced");
    } else if(name==="IDAT") idat.push(body);
    else if(name==="IEND") { assert(n===0&&end===data.length,"PNG IEND");ended=true; }
    else assert((name.charCodeAt(0)&32)!==0,"unknown PNG critical chunk");
    at=end;
  }
  assert(ended&&w&&h&&idat.length>0,"PNG structure");
  const row=w*4,max=(row+1)*h;
  const raw=inflateSync(Buffer.concat(idat),{maxOutputLength:max});
  assert.equal(raw.length,max,"PNG inflated byte length");
  const rgba=Buffer.alloc(row*h);
  const paeth=(a,b,c)=>{
    const p=a+b-c,A=Math.abs(p-a),B=Math.abs(p-b),C=Math.abs(p-c);
    return A<=B&&A<=C?a:B<=C?b:c;
  };
  for(let y=0;y<h;y++) {
    const f=raw[y*(row+1)];assert(f<=4,"PNG filter");
    for(let x=0;x<row;x++) {
      const i=y*row+x,a=x>=4?rgba[i-4]:0,b=y>0?rgba[i-row]:0,
        c=y>0&&x>=4?rgba[i-row-4]:0;
      const delta=[0,a,b,Math.floor((a+b)/2),paeth(a,b,c)][f];
      rgba[i]=(raw[y*(row+1)+1+x]+delta)&255;
    }
  }
  return {w,h,rgba};
}
function pixel(rgba,width,x,y) {
  assert(Number.isInteger(x)&&Number.isInteger(y)&&x>=0&&y>=0&&x<width&&
    (y*width+x+1)*4<=rgba.length,"pixel range");
  return [...rgba.subarray((y*width+x)*4,(y*width+x+1)*4)];
}
function expectedAlpha(card,alpha) {
  if(card.mode==="OPAQUE")return 255;
  if(card.mode==="BLEND")return alpha;
  return alpha/255>=card.cutoff?255:0;
}
function worldProbe(card,probe) {
  // Actual pinned quad accessor extremes (same positions/UVs for all five cards).
  const x0=-.550000011920929,x1=.550000011920929;
  const y0=.10000008344650269,y1=1.9699997901916504;
  const u0=.1250002235174179,u1=.675000011920929;
  const v0=.050000011920928955,v1=.9850000143051147;
  return [card.x+x0+(x1-x0)*(probe.u-u0)/(u1-u0),
    y1-(y1-y0)*(probe.v-v0)/(v1-v0),0];
}
function screenProbe(p) {
  const [w,h]=SCENARIO.physical,focal=h/(2*Math.tan(Math.PI/8)),z=6-p[2];
  return [w/2+focal*p[0]/z,h/2-focal*(p[1]-1.1)/z];
}
function structural(bytes) {
  const {doc,bin,jsonBytes,binBytes}=verifyPin(bytes);
  assert.equal(jsonBytes,12148);assert.equal(binBytes,2966636);
  assert.equal(doc.accessors.length,45);assert.equal(doc.bufferViews.length,49);
  assert.equal(doc.meshes.length,9);assert.equal(doc.materials.length,6);
  assert.equal(doc.nodes.length,9);assert.equal(doc.images.length,4);
  assert.equal(doc.scene,0);assert.equal(doc.scenes.length,1);
  assert.deepEqual(doc.extensionsUsed??[],[]);assert.deepEqual(doc.extensionsRequired??[],[]);
  assert.deepEqual(doc.nodes.map(n=>n.name).sort(),[...NODES].sort());
  let vertices=0,indices=0;
  for(const mesh of doc.meshes) for(const p of mesh.primitives) {
    assert.equal(p.mode??4,4);
    vertices+=doc.accessors[p.attributes.POSITION].count;indices+=doc.accessors[p.indices].count;
  }
  assert.equal(vertices,137);assert.equal(indices,183);
  for(const c of CARDS) {
    const node=doc.nodes.find(n=>n.name===c.name),p=doc.meshes[node.mesh].primitives[0];
    const m=doc.materials[p.material];
    assert.equal(m.name,c.material);assert.equal(m.alphaMode??"OPAQUE",c.mode);
    if(c.mode==="MASK")assert.equal(m.alphaCutoff??.5,c.cutoff);
    assert.equal(m.pbrMetallicRoughness.baseColorTexture.index,3);
    assert.deepEqual(node.translation??[0,0,0],[c.x,0,0]);
  }
  const im=doc.images[3],v=doc.bufferViews[im.bufferView];
  assert.equal(im.mimeType,"image/png");assert.equal(v.byteLength,58424);
  const png=bin.subarray(v.byteOffset,v.byteOffset+v.byteLength);
  assert.equal(sha(png),"19c705f7e207384ca1ab01e0665601c051ca33c5848c03ce4fffad625b416b53");
  const {w,h,rgba}=decodeRgbaPng(png);
  assert.deepEqual([w,h],[1024,1024]);
  assert.equal(sha(rgba),"f472d6ed8de13d4b9b6a147aadcb0e218b7077169397da773eece5ed6fb56758");
  const probes=PROBES.map(p=>{
    const xy=[Math.floor(p.u*w),Math.floor(p.v*h)],color=pixel(rgba,w,...xy);
    assert.equal(color[3],p.alpha);
    if(p.v===.2||p.v===.8)assert.deepEqual(color.slice(0,3),[223,229,71]);
    return {...p,xy,color};
  });
  return {fixture:PIN,scenario:SCENARIO,geometry:{nodes:9,meshes:9,materials:6,
    vertices,indices,triangles:61,images:4},
    alphaTexture:{bytes:png.length,width:w,height:h,rgbaSha256:sha(rgba),probes},
    expected:CARDS.map(c=>({name:c.name,material:c.material,mode:c.mode,cutoff:c.cutoff,
      tests:PROBES.map(p=>({v:p.v,world:worldProbe(c,p),
        screen:screenProbe(worldProbe(c,p)).map(Math.floor),alpha:expectedAlpha(c,p.alpha)}))})),
    officialComparison:false};
}
function checkPng(bytes,w,h) {
  assert(bytes.length>=24&&bytes.length<=16*1024*1024,"output PNG size");
  assert.equal(bytes.subarray(0,8).toString("hex"),PNG_SIG);
  assert.equal(bytes.readUInt32BE(16),w);assert.equal(bytes.readUInt32BE(20),h);
}
async function renderDiagnostic(bytes,out,info) {
  // Imported modules are intentionally absent from --self-test and --inspect-only.
  const {initTriaSync,TriaEngine,version}=await import("@tria-rs/web/gpu");
  const wasm=readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm")));
  initTriaSync(wasm);
  const [w,h]=SCENARIO.physical,e=new TriaEngine(w,h);
  try {
    e.setClearColor([0,0,0,0]);
    e.camera.lookAt({eye:SCENARIO.eye,target:SCENARIO.target,up:[0,1,0],
      fovY:Math.PI/4,near:SCENARIO.near,far:SCENARIO.far});
    e.postProcess.set({toneMap:"aces",exposure:1});
    e.lights.enableStudioIbl(1);
    const model=e.models.loadGlb(bytes,{name:"AlphaBlendModeTest",lights:false});
    assert.deepEqual(model.warnings,[]);assert.deepEqual(model.clips,[]);
    const ids=new Map(NODES.map(name=>[name,model.find(name)]));
    assert([...ids.values()].every(id=>id!==undefined),"source nodes");
    const mats=CARDS.map(c=>{
      const id=model.material(c.material);assert.notEqual(id,undefined);
      const m=e.materials.get(id);
      assert.equal(m.blend,c.mode==="BLEND");
      assert.equal(m.alphaCutoff,c.cutoff);
      assert.equal(m.unlit,false);assert.notEqual(m.texture,null);
      assert(e.scene.getMaterials(ids.get(c.name)).includes(id));
      return {name:c.name,material:c.material,blend:m.blend,cutoff:m.alphaCutoff,texture:m.texture};
    });
    const full=Buffer.from(e.renderCpu()),png=Buffer.from(e.exportPng());
    assert.equal(full.length,w*h*4);checkPng(png,w,h);
    assert.equal(full[3],0,"transparent corner for native CPU output");
    const telemetry=e.telemetry();
    assert(telemetry.triangles>0&&telemetry.triangles<=61);
    let covered=0;for(let i=3;i<full.length;i+=4)covered+=Number(full[i]>0);
    assert(covered>0&&covered<w*h,"nonempty scene and background");
    const readings=[];
    // Hide all other cards/bed/decals only for the auxiliary coverage controls.
    // This is not the author scene and never compared with an official golden.
    for(const c of CARDS) {
      for(const [name,id] of ids)e.scene.setVisible(id,name===c.name);
      const rgba=Buffer.from(e.renderCpu());
      assert.equal(rgba[3],0,"isolated transparent background");
      const samples=PROBES.map(p=>{
        const world=worldProbe(c,p),screen=e.camera.toScreen(world),exact=screenProbe(world);
        assert(screen?.visible,"probe in camera");
        near(screen.x,exact[0],.1,"camera X");near(screen.y,exact[1],.1,"camera Y");
        const xy=[Math.floor(screen.x),Math.floor(screen.y)],color=pixel(rgba,w,...xy);
        const expect=expectedAlpha(c,p.alpha);
        // Margins far from mask cutoff; at most a few alpha levels from sampling.
        near(color[3],expect,c.mode==="BLEND"?4:0,c.name+" v="+p.v+" alpha");
        return {v:p.v,xy,rgba:color,expectedAlpha:expect};
      });
      readings.push({name:c.name,rgbaSha256:sha(rgba),samples});
    }
    // Isolate OPAQUE and switch to unlit only for a source RGB preservation check.
    for(const [name,id] of ids)e.scene.setVisible(id,name==="TestOpaque");
    const opaque=model.material("MatOpaque");
    e.materials.update(opaque,{unlit:true,shadingModel:"unlit"});
    e.postProcess.set({toneMap:"linear",exposure:1});
    const color=Buffer.from(e.renderCpu()),unlitPng=Buffer.from(e.exportPng());
    checkPng(unlitPng,w,h);
    const rgbChecks=[PROBES[0],PROBES[3]].map(p=>{
      const screen=e.camera.toScreen(worldProbe(CARDS[0],p)),xy=[Math.floor(screen.x),Math.floor(screen.y)];
      const q=pixel(color,w,...xy);assert.equal(q[3],255);
      for(let i=0;i<3;i++)near(q[i],[223,229,71][i],2,"opaque unlit RGB preserved");
      return {v:p.v,xy,rgba:q};
    });
    const receipt={...info,backend:"cpu",triaVersion:version(),wasmSha256:sha(wasm),
      actualEnvironment:"Tria procedural studio IBL, NOT lightroom_14b.hdr",
      clear:[0,0,0,0],visualMismatchDeclared:true,materials:mats,telemetry,coveredPixels:covered,
      images:{full:{name:"tria-studio-cpu.png",width:w,height:h,sha256:sha(png),rgbaSha256:sha(full)},
        unlitOpaque:{name:"tria-opaque-unlit-control.png",width:w,height:h,
          sha256:sha(unlitPng),rgbaSha256:sha(color)}},isolatedAlpha:readings,opaqueRgb:rgbChecks};
    // Use a fresh directory; never overwrite previous evidence. Only write success output after checks.
    mkdirSync(out);
    writeFileSync(join(out,receipt.images.full.name),png);
    writeFileSync(join(out,receipt.images.unlitOpaque.name),unlitPng);
    writeFileSync(join(out,"receipt.json"),JSON.stringify(receipt,null,2)+"\n");
    console.log(JSON.stringify(receipt,null,2));
  } finally { e.dispose(); }
}

function syntheticGlb(doc={asset:{version:"2.0"},buffers:[{byteLength:4}],
  bufferViews:[{buffer:0,byteOffset:0,byteLength:4}]}) {
  const j=Buffer.from(JSON.stringify(doc)),jn=Math.ceil(j.length/4)*4;
  const b=Buffer.alloc(28+jn+4);
  b.write("glTF",0);b.writeUInt32LE(2,4);b.writeUInt32LE(b.length,8);
  b.writeUInt32LE(jn,12);b.write("JSON",16);b.fill(32,20,20+jn);j.copy(b,20);
  b.writeUInt32LE(4,20+jn);b.write("BIN\0",24+jn);return b;
}
function pngChunk(name,payload) {
  const body=Buffer.concat([Buffer.from(name),payload]),out=Buffer.alloc(8+body.length);
  out.writeUInt32BE(payload.length,0);body.copy(out,4);out.writeUInt32BE(crc32(body),4+body.length);return out;
}
function syntheticPng(raw) {
  const ihdr=Buffer.alloc(13);ihdr.writeUInt32BE(2,0);ihdr.writeUInt32BE(2,4);ihdr[8]=8;ihdr[9]=6;
  return Buffer.concat([Buffer.from(PNG_SIG,"hex"),pngChunk("IHDR",ihdr),
    pngChunk("IDAT",deflateSync(raw)),pngChunk("IEND",Buffer.alloc(0))]);
}
function selfTest() {
  let passed=0;
  const check=(name,fn)=>{fn();passed++;console.log("PASS "+name);};
  const valid=syntheticGlb();
  check("embedded GLB and independent exact pin",()=>{
    assert.equal(container(valid).binBytes,4);
    assert.equal(verifyPin(valid,{bytes:valid.length,sha256:sha(valid)}).binBytes,4);
  });
  check("wrong sample byte length",()=>assert.throws(()=>verifyPin(valid)));
  check("wrong digest",()=>assert.throws(()=>verifyPin(valid,{bytes:valid.length,sha256:"0".repeat(64)})));
  check("bad GLB magic",()=>{const b=Buffer.from(valid);b[0]=0;assert.throws(()=>container(b));});
  check("GLB truncated",()=>assert.throws(()=>container(valid.subarray(0,-1))));
  check("bad JSON span",()=>{const b=Buffer.from(valid);b.writeUInt32LE(3,12);assert.throws(()=>container(b));});
  check("wrong BIN type",()=>{const b=Buffer.from(valid);b[b.length-8]=0;assert.throws(()=>container(b));});
  check("embedded view escape",()=>assert.throws(()=>container(syntheticGlb({
    asset:{version:"2.0"},buffers:[{byteLength:4}],bufferViews:[{buffer:0,byteOffset:3,byteLength:2}]}))));
  check("external resource",()=>assert.throws(()=>container(syntheticGlb({
    asset:{version:"2.0"},buffers:[{byteLength:4,uri:"unexpected.bin"}]}))));
  const raw=Buffer.from([0,255,0,0,0,0,255,0,64,0,0,0,255,128,255,255,255,255]);
  const png=syntheticPng(raw);
  check("RGBA8 texture preserves hidden color and alpha",()=>{
    const {rgba}=decodeRgbaPng(png);
    assert.deepEqual(pixel(rgba,2,0,0),[255,0,0,0]);
    assert.deepEqual([rgba[3],rgba[7],rgba[11],rgba[15]],[0,64,128,255]);
  });
  check("PNG wrong CRC",()=>{const b=Buffer.from(png);b[29]^=1;assert.throws(()=>decodeRgbaPng(b));});
  check("PNG truncation",()=>assert.throws(()=>decodeRgbaPng(png.subarray(0,-1))));
  check("PNG inflated length",()=>assert.throws(()=>decodeRgbaPng(syntheticPng(Buffer.alloc(1)))));
  check("PNG invalid filter",()=>{const b=Buffer.from(raw);b[0]=5;assert.throws(()=>decodeRgbaPng(syntheticPng(b)));});
  check("coverage oracle and camera geometry",()=>{
    assert.deepEqual(CARDS.map(c=>PROBES.map(p=>expectedAlpha(c,p.alpha))),
      [[255,255,255,255],[29,95,161,227],[0,255,255,255],[0,0,255,255],[0,0,0,255]]);
    for(const c of CARDS)for(const p of PROBES) {
      const xy=screenProbe(worldProbe(c,p));
      assert(xy[0]>0&&xy[0]<2048&&xy[1]>0&&xy[1]<1024);
    }
    assert.deepEqual(screenProbe([0,1.1,0]),[1024,512]);
  });
  console.log(JSON.stringify({selfTests:passed,actualTriaRender:false,officialComparison:false,node:process.version}));
}
const args=process.argv.slice(2);
if(args[0]==="--self-test"&&args.length===1) selfTest();
else {
  const inspection=args[0]==="--inspect-only";
  const [,file,out] = inspection ? args : ["",...args];
  assert(file&&((inspection&&args.length===2)||(!inspection&&args.length===2)),
    "Usage: node alpha-blend-mode-cpu.mjs --self-test | --inspect-only PINNED.glb | PINNED.glb NEW_OUTPUT_DIR");
  const stat=statSync(file);
  assert(stat.isFile()&&stat.size===PIN.bytes&&stat.size<=MAX_INPUT,"pinned local file size");
  const bytes=readFileSync(file),info=structural(bytes);
  if(inspection)console.log(JSON.stringify(info,null,2));
  else await renderDiagnostic(bytes,out,info);
}
