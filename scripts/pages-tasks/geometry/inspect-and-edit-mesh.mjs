// Stored local triangle mesh: inspect an owned copy, then explicitly edit it.
// Run with Node in a local consumer of the Tria package. No assets or GPU needed.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { initTriaSync, TriaEngine } from "@tria-rs/web";

const sha = bytes => createHash("sha256").update(bytes).digest("hex");
const wasm = readFileSync(new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm")));
initTriaSync(wasm);

const positions = Float32Array.from([-1,-.5,0, 1,-.5,0, 1,.5,0, -1,.5,0]);
const indices = Uint32Array.from([0,1,2,0,2,3]);
// Independently authored expanded reference, not derived from the readback.
const expanded = Float32Array.from([-2,-.5,0, 2,-.5,0, 2,.5,0, -2,.5,0]);
const width = 96, height = 72;
const eye = [0,0,4], fovY = .9, translation = [.75,0,0];
const black = [0,0,0,255], red = [255,0,0,255];

function triangleArea(p, i) {
  let area = 0;
  for (let k = 0; k < i.length; k += 3) {
    const [a,b,c] = [i[k],i[k+1],i[k+2]].map(j => [p[3*j],p[3*j+1],p[3*j+2]]);
    const u = b.map((x,j) => x-a[j]), v = c.map((x,j) => x-a[j]);
    area += Math.hypot(u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2],
                       u[0]*v[1]-u[1]*v[0]) / 2;
  }
  return area;
}

function createScene(p) {
  const engine = new TriaEngine(width, height);
  engine.camera.lookAt({eye, target:[0,0,0], up:[0,1,0], fovY});
  engine.setClearColor(black);
  engine.postProcess.set({toneMap:"linear"});
  const geometry = engine.geometries.create({positions:p, indices, topology:"triangles"});
  const material = engine.materials.create({baseColor:[1,0,0,1], unlit:true});
  const node = engine.scene.addMesh("original rectangle", geometry, material, {position:translation});
  return {engine, geometry, node};
}

function exactSnapshot(mesh, expectedPositions) {
  assert.deepEqual(Object.keys(mesh).sort(), ["indices","positions","topology"]);
  assert(mesh.positions instanceof Float32Array && mesh.indices instanceof Uint32Array);
  assert.equal(mesh.topology, "triangles");
  assert.deepEqual(mesh.positions, expectedPositions);
  assert.deepEqual(mesh.indices, indices);
  assert.notEqual(mesh.positions.buffer, mesh.indices.buffer);
  assert.equal(mesh.positions.byteLength + mesh.indices.byteLength, 72);
}

// Two analytically projected probes, one inside both rectangles and one only
// inside the wider rectangle. Each frame also has an independent full-byte check.
function screenX(x) {
  return Math.floor(width/2 + x*height/(2*eye[2]*Math.tan(fovY/2)));
}
const center = [screenX(.75), height/2], target = [screenX(2), height/2];
function draw(scene, changed) {
  const {engine} = scene;
  const rgba = Buffer.from(engine.renderCpu());
  assert.equal(rgba.length, width*height*4);
  const pixels = [center,target].map(([x,y]) => {
    const offset = 4*(y*width+x), hit = engine.pickPixel(x,y);
    return {at:[x,y], rgba:[...rgba.subarray(offset,offset+4)],
            hit:hit ? engine.scene.getName(hit.nodeId) : null};
  });
  assert.deepEqual(pixels[0], {at:center,rgba:red,hit:"original rectangle"});
  assert.deepEqual(pixels[1], {at:target,rgba:changed?red:black,hit:changed?"original rectangle":null});
  return {rgba,pixels};
}

const original = createScene(positions), reference = createScene(expanded);
let result;
try {
  const {engine,geometry,node} = original, store = engine.geometries;
  const before = draw(original,false);

  // 4 xyz vertices (48 bytes) + 6 u32 indices (24 bytes) = 72 bytes.
  // The byte limit covers only these returned arrays, not overall memory.
  const first = store.readMesh(geometry,72);
  const retained = store.readMesh(geometry,72);
  exactSnapshot(first,positions);
  exactSnapshot(retained,positions);
  assert.notEqual(first.positions.buffer,retained.positions.buffer);
  assert.notEqual(first.indices.buffer,retained.indices.buffer);
  const areaBefore = triangleArea(first.positions,first.indices);
  assert.equal(areaBefore,2);
  const originalLocal = store.info(geometry).bounds;
  const originalWorld = engine.scene.worldBounds(node);
  assert.deepEqual(originalLocal.min,[-1,-.5,0]);
  assert.deepEqual(originalLocal.max,[1,.5,0]);
  assert.deepEqual(originalWorld.min,[-.25,-.5,0]);
  assert.deepEqual(originalWorld.max,[1.75,.5,0]);
  let budgetError;
  assert.throws(() => store.readMesh(geometry,71), error => {
    budgetError = error.message;
    return /maxBytes|budget/i.test(error.message);
  });
  assert.deepEqual(draw(original,false).rgba,before.rgba);

  // A snapshot is an owned local copy, not a live GPU/WASM view.
  // This edit changes our copy but has no effect on the engine.
  for (let i=0; i<first.positions.length; i+=3) first.positions[i] *= 2;
  assert.deepEqual(first.positions,expanded);
  const callerArea = triangleArea(first.positions,first.indices);
  assert.equal(callerArea,4);
  exactSnapshot(retained,positions);
  exactSnapshot(store.readMesh(geometry,72),positions);
  assert.deepEqual(store.info(geometry).bounds,originalLocal);
  assert.deepEqual(engine.scene.worldBounds(node),originalWorld);
  const copyOnly = draw(original,false);
  assert.deepEqual(copyOnly.rgba,before.rgba);

  // Only an explicit update changes the stored geometry. All nodes sharing
  // this geometry would see the edit. The old owned snapshot stays independent.
  store.update(geometry,{positions:first.positions});
  const after = store.readMesh(geometry,72);
  exactSnapshot(after,expanded);
  exactSnapshot(retained,positions);
  const updated = draw(original,true), expected = draw(reference,true);
  assert.notDeepEqual(updated.rgba,before.rgba);
  assert.deepEqual(updated.rgba,expected.rgba);
  const updatedLocal = store.info(geometry).bounds;
  const updatedWorld = engine.scene.worldBounds(node);
  assert.deepEqual(updatedLocal.min,[-2,-.5,0]);
  assert.deepEqual(updatedLocal.max,[2,.5,0]);
  assert.deepEqual(updatedWorld.min,[-1.25,-.5,0]);
  assert.deepEqual(updatedWorld.max,[2.75,.5,0]);
  const areaAfter = triangleArea(after.positions,after.indices);
  const retainedArea = triangleArea(retained.positions,retained.indices);
  assert.equal(areaAfter,4);
  assert.equal(retainedArea,2);

  result = {
    scope:"Stored local mesh, Node CPU owned snapshot and explicit update",
    wasmSha256:sha(wasm), geometry:{vertices:4,indices:6,order:[...indices],translation},
    viewport:[width,height], payload:{accepted:72,denied:71,budgetError},
    area:{storedBefore:areaBefore,callerEdited:callerArea,storedAfter:areaAfter,retained:retainedArea},
    bounds:{originalLocal,originalWorld,updatedLocal,updatedWorld},
    pixels:{before:before.pixels,copyOnly:copyOnly.pixels,updated:updated.pixels,reference:expected.pixels},
    rgba:{before:sha(before.rgba),copyOnly:sha(copyOnly.rgba),updated:sha(updated.rgba),
          reference:sha(expected.rgba),copyOnlyExact:true,updatedIndependentReferenceExact:true},
    retainedOwnershipAfterEdit:true
  };
} finally {
  original.engine.dispose();
  reference.engine.dispose();
}
console.log(JSON.stringify(result,null,2));
