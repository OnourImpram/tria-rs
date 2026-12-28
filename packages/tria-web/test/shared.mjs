// What a scene can do, run against both entry points of the package.
import assert from "node:assert/strict";
import { test } from "node:test";

/** An element of a page, as far as the package looks at it. */
export class Element extends EventTarget {
  clientWidth = 200;
  clientHeight = 100;
  style = { touchAction: "pan-y" };
  captured = [];
  getBoundingClientRect() {
    return { left: 10, top: 20, width: this.clientWidth, height: this.clientHeight };
  }
  setPointerCapture(id) {
    this.captured.push(id);
  }
}

export function send(element, type, fields = {}) {
  const event = new Event(type, { cancelable: true });
  element.dispatchEvent(Object.assign(event, { pointerId: 1, button: 0, clientX: 0, clientY: 0, deltaMode: 0, ...fields }));
  return event;
}

/** `requestAnimationFrame` and `document` that a test moves by hand. */
export function fakePage(t) {
  const page = Object.assign(new EventTarget(), { hidden: false });
  const frames = new Map();
  let id = 0;
  const globals = {
    document: page,
    requestAnimationFrame: (callback) => (frames.set((id += 1), callback), id),
    cancelAnimationFrame: (number) => frames.delete(number),
  };
  for (const [name, value] of Object.entries(globals)) {
    const saved = Object.getOwnPropertyDescriptor(globalThis, name);
    Object.defineProperty(globalThis, name, { value, configurable: true });
    t.after(() => (saved ? Object.defineProperty(globalThis, name, saved) : delete globalThis[name]));
  }
  return {
    frames,
    /** Runs the waiting frame at `ms`. */
    tick(ms) {
      const waiting = [...frames.values()];
      frames.clear();
      for (const callback of waiting) callback(ms);
    },
    hide(hidden) {
      page.hidden = hidden;
      page.dispatchEvent(new Event("visibilitychange"));
    },
  };
}

const close = (a, b, message, limit = 1e-4) => {
  assert.equal(a.length, b.length, message);
  a.forEach((value, i) => assert.ok(Math.abs(value - b[i]) < limit, `${message ?? "values"}: ${a} and ${b}`));
};

const QUAD = {
  positions: [-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0],
  indices: [0, 1, 2, 0, 2, 3],
  uvs: [0, 1, 1, 1, 1, 0, 0, 0],
};

/** Registers the tests. `load` returns `TriaEngine`, `rgb` and `memory`. */
export function sceneTests(name, load) {
  const make = (size = 64) => {
    const module = load();
    const engine = new module.TriaEngine(size, size);
    engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
    return { ...module, engine };
  };
  const center = (engine) => {
    const at = ((engine.height / 2) * engine.width + engine.width / 2) * 4;
    return [...engine.renderCpu().subarray(at, at + 3)];
  };
  const flat = (engine, baseColor = [1, 0, 0]) => engine.materials.create({ baseColor, unlit: true });

  test(`${name}: raycasts see live capsule and triangle colliders, not rendered nodes or stale ids`, () => {
    const { engine } = make();
    try {
      const physics = engine.physics;
      const geom = engine.geometries.create({ positions: [-4, 0, -4, 0, 0, 4, 4, 0, -4] });
      const floor = physics.addStaticMesh(geom, [0, 1, 0]);
      engine.geometries.remove(geom);
      assert.throws(() => physics.addStaticMesh(geom), /geometryId/);
      // Render-only mesh nearer to the ray origin must not intercept the physics query.
      engine.scene.addPrimitive("decoration", "sphere", flat(engine), [0, 4.5, 0], [1, 1, 1]);
      const ray = (distance = 10) => physics.raycast([0, 5, 0], [0, -4, 0], distance);
      const node = engine.scene.addGroup("character", { position: [0, 3, 0] });
      const dead = physics.addCapsule(node, 0.25, 0.5, 0);
      assert.equal(ray().bodyId, dead);
      close([ray().distance], [1.25]);
      close(ray().point, [0, 3.75, 0]);
      close(ray().normal, [0, 1, 0]);
      assert.equal(ray(1), null);
      // Node removal must not cause a ray to report the recycled native collider's old id.
      engine.scene.remove(node);
      assert.equal(ray().bodyId, floor);
      const other = engine.scene.addGroup("next", { position: [0, 3, 0] });
      const live = physics.addCapsule(other, 0.25, 0.5, 1);
      assert.notEqual(dead, live);
      assert.equal(ray().bodyId, live);
      assert.throws(() => physics.raycast([0, 0, 0], [0, 0, 0], 1), /direction/);
      assert.throws(() => physics.raycast([0, NaN, 0], [0, 0, 1], 1), /origin/);
      assert.throws(() => physics.raycast([0, 0, 0], [0, 0, 1], -1), /maxDistance/);
      assert.throws(() => physics.raycast([0, 0, 0], [0, 0, 1], Infinity), /maxDistance/);
      assert.throws(() => physics.addCapsule(other, 1, -1, 0), /halfHeight/);
      assert.throws(() => physics.addCapsule(other, "1", 0, 1), /radius/);
      engine.scene.remove(other);
      assert.equal(ray().bodyId, floor);
      close(ray().point, [0, 1, 0]);
      close(ray().normal, [0, 1, 0]);
      assert.equal(physics.raycast([20,5,0], [0,-1,0], 10), null);
      engine.importSceneJson('{"nodes":[]}');
      assert.equal(ray(), null);
      const ground = physics.addGround(0);
      assert.notEqual(ground, floor);
      assert.equal(ray().bodyId, ground);
    } finally { engine.dispose(); }
  });

  test(`${name}: constrain bodies, remove joints and collide with fixed geometry`, () => {
    const { engine } = make();
    try {
      const geom = engine.geometries.create({ positions: [-4, 0, -4, 0, 0, 4, 4, 0, -4] });
      const physics = engine.physics;
      const floor = physics.addStaticMesh(geom, [0, 1, 0]);
      engine.geometries.remove(geom);
      const node = engine.scene.addGroup("bob", { position: [0, 3, 0] });
      const body = physics.addSphere(node, 0.25, 1);
      const j = physics.joinBall(floor, body, [0, 3, 0]);
      for (let i = 0; i < 60; ++i) physics.step(1 / 60);
      assert.ok(Math.abs(engine.scene.getTransform(node).position[1] - 3) < 0.02);
      assert.throws(() => physics.joinDistance(floor, body, [0, 1, 0], [0, 1, 0]), /positive length/);
      assert.throws(() => physics.joinBall(floor, undefined, [0, 3, 0]), /body/);
      assert.throws(() => physics.joinHinge(floor, body, [0, 3, 0], [0, 0, 0]), /axis/);
      assert.throws(() => physics.joinBall(floor, body, [0, "3", 0]), /anchor/);
      physics.removeJoint(j);
      assert.throws(() => physics.removeJoint(j), /jointId/);
      for (let i = 0; i < 240; ++i) physics.step(1 / 60);
      assert.ok(Math.abs(engine.scene.getTransform(node).position[1] - 1.25) < 0.02);
    } finally { engine.dispose(); }
  });

  test(`${name}: own geometry is shown, changed and freed`, () => {
    const { engine } = make();
    const red = flat(engine);
    const typed = engine.geometries.create({
      positions: Float32Array.from(QUAD.positions),
      indices: Uint16Array.from(QUAD.indices),
      uvs: Float32Array.from(QUAD.uvs),
      colors: Float32Array.from([...Array(4)].flatMap(() => [0, 1, 0])),
    });
    const node = engine.scene.addMesh("quad", typed, engine.materials.create({ unlit: true }));
    assert.deepEqual(center(engine), [0, 255, 0], "vertex colors");
    engine.scene.setMaterial(node, red);
    assert.deepEqual(center(engine), [0, 0, 0], "red times green");
    engine.geometries.update(typed, { colors: Array(12).fill(1) });
    assert.deepEqual(center(engine), [255, 0, 0]);
    engine.geometries.update(typed, { positions: QUAD.positions.map((v, i) => (i % 3 === 0 ? v + 9 : v)) });
    assert.notDeepEqual(center(engine), [255, 0, 0]);
    const info = engine.geometries.info(typed);
    assert.deepEqual([info.vertices, info.indices, info.bounds.center, info.bounds.size], [4, 6, [9, 0, 0], [2, 2, 0]]);

    assert.throws(() => engine.geometries.remove(typed), /geometry \d+ is still used by 1 node/);
    assert.equal(engine.scene.remove(node), 1);
    engine.geometries.remove(typed);
    assert.throws(() => engine.geometries.info(typed), /`geometryId` is \d+, but this engine has no such object/);

    const lines = engine.geometries.create({ positions: [0, 0, 0, 1, 1, 1], topology: "lines" });
    assert.equal(engine.geometries.info(lines).indices, 2);
    const wrong = [
      [{}, /`positions` is missing/],
      [{ positions: [0, 0] }, /`positions` has 2 numbers/],
      [{ positions: "abc" }, /`positions` is abc, expected a Float32Array/],
      [{ position: [0, 0, 0] }, /unknown geometry option `position`, did you mean `positions`\?/],
      [{ ...QUAD, indices: [0, 1, -1] }, /`indices\[2\]` is -1, expected the number of a vertex/],
      [{ ...QUAD, indices: [0, 1, 9] }, /`indices` has 9, but the geometry has 4 vertices/],
      [{ ...QUAD, normals: [0, 0, 1] }, /`normals` has 3 numbers, expected 12/],
      [{ ...QUAD, topology: "strip" }, /use triangles, lines or points/],
    ];
    for (const [options, message] of wrong) assert.throws(() => engine.geometries.create(options), message);
    engine.dispose();
  });

  test(`${name}: creating and removing takes no memory in the long run`, () => {
    const { engine, memory } = make(16);
    const pixels = new Uint8Array(32 * 32 * 4).fill(255);
    const positions = Float32Array.from({ length: 2997 }, (_, i) => Math.sin(i));
    const group = engine.scene.addGroup("all");
    const cycle = () => {
      const texture = engine.textures.create({ width: 32, height: 32, data: pixels });
      const material = engine.materials.create({ texture });
      const geometry = engine.geometries.create({ positions });
      const node = engine.scene.addMesh("thing", geometry, material, { parent: group });
      const light = engine.lights.addPoint({ position: [0, 1, 0], color: [1, 1, 1], intensity: 1, range: 5, node });
      engine.lights.updatePoint(light, { castShadow: true });
      engine.geometries.update(geometry, { positions });
      engine.textures.update(texture, { width: 32, height: 32, data: pixels });
      engine.physics.addSphere(node, 1, 1);
      engine.scene.remove(node);
      engine.geometries.remove(geometry);
      engine.materials.remove(material);
      engine.textures.remove(texture);
    };
    for (let i = 0; i < 300; i += 1) cycle();
    const before = memory().buffer.byteLength;
    // Without a removal these are 160 MB of positions, normals and pixels.
    for (let i = 0; i < 4000; i += 1) cycle();
    assert.equal(memory().buffer.byteLength, before);
    assert.deepEqual(engine.scene.ids(), [group]);
    assert.deepEqual(engine.lights.ids(), []);
    assert.equal(engine.telemetry().physics_bodies, 0);
    engine.dispose();

    const own = memory().buffer.byteLength;
    for (let i = 0; i < 300; i += 1) {
      const { engine } = make(64);
      engine.scene.addPrimitive("ball", "sphere", engine.materials.create());
      engine.renderCpu();
      engine.dispose();
      engine.dispose();
    }
    assert.equal(memory().buffer.byteLength, own, "engines are freed as well");
  });

  test(`${name}: textures come from bytes, change and wrap`, () => {
    const { engine } = make();
    const pixel = (...rgba) => ({ width: 1, height: 1, data: Uint8ClampedArray.from(rgba) });
    const texture = engine.textures.create(pixel(255, 0, 0, 255), { wrapU: "clamp", wrapV: "mirror" });
    const material = engine.materials.create({ unlit: true, texture });
    engine.scene.addMesh("quad", engine.geometries.create(QUAD), material);
    assert.deepEqual(center(engine), [255, 0, 0]);
    // A canvas or video that changes, here with another size.
    engine.textures.update(texture, { width: 2, height: 2, data: new Uint8Array(16).fill(255) });
    assert.deepEqual(center(engine), [255, 255, 255]);
    assert.deepEqual(engine.textures.size(texture), [2, 2]);
    // Part of a larger buffer.
    const large = Uint8Array.from([9, 9, 9, 9, 0, 0, 255, 255]);
    engine.textures.update(texture, { width: 1, height: 1, data: large.subarray(4) });
    assert.deepEqual(center(engine), [0, 0, 255]);
    assert.throws(() => engine.textures.remove(texture), /texture \d+ is still used by 1 material/);
    engine.materials.update(material, { texture: null });
    engine.textures.remove(texture);

    const color = engine.textures.create(pixel(128, 128, 255, 255));
    assert.throws(() => engine.materials.create({ normalTexture: color }), /colorSpace: "linear"/);
    const normal = engine.textures.create(pixel(128, 128, 255, 255), { colorSpace: "linear" });
    engine.materials.create({ normalTexture: normal });
    const wrong = [
      [() => engine.textures.create({ width: 2, height: 1, data: new Uint8Array(4) }), /`data` has 4 bytes, expected 8/],
      [() => engine.textures.create({ width: 0, height: 1, data: new Uint8Array(0) }), /image is 0 x 1/],
      [() => engine.textures.create({ width: 1, height: 1, data: [1, 2, 3, 4] }), /not a Uint8Array/],
      [() => engine.textures.create(null), /image is null/],
      [() => engine.textures.create(pixel(0, 0, 0, 0), { colorSpace: "p3" }), /use srgb or linear/],
      [() => engine.textures.create(pixel(0, 0, 0, 0), { wrapS: "clamp" }), /did you mean `wrapU`\?/],
      [() => engine.textures.create(pixel(0, 0, 0, 0), { wrapU: "edge" }), /`wrapU` is "edge"/],
    ];
    for (const [call, message] of wrong) assert.throws(call, message);
    engine.dispose();
  });

  test(`${name}: images, canvases, videos and addresses become textures`, async (t) => {
    const { engine } = make();
    const drawn = [];
    const saved = { OffscreenCanvas: globalThis.OffscreenCanvas, createImageBitmap: globalThis.createImageBitmap, fetch: globalThis.fetch };
    t.after(() => Object.assign(globalThis, saved));
    globalThis.OffscreenCanvas = class {
      constructor(width, height) {
        Object.assign(this, { width, height });
      }
      getContext() {
        return {
          canvas: this,
          drawImage: (source) => drawn.push(source),
          getImageData: (x, y, width, height) => ({ data: new Uint8ClampedArray(width * height * 4).fill(200) }),
        };
      }
    };
    const element = { naturalWidth: 3, naturalHeight: 2, width: 30, height: 20 };
    assert.deepEqual(engine.textures.size(engine.textures.create(element)), [3, 2]);
    const video = { videoWidth: 4, videoHeight: 5, width: 0, height: 0 };
    assert.deepEqual(engine.textures.size(engine.textures.create(video)), [4, 5]);
    assert.throws(() => engine.textures.create({ naturalWidth: 0, naturalHeight: 0 }), /wait until it is loaded/);
    assert.deepEqual(drawn, [element, video]);

    let closed = 0;
    globalThis.createImageBitmap = async (blob, options) => {
      assert.equal(blob.size, 7);
      assert.equal(options.premultiplyAlpha, "none");
      return { width: 6, height: 7, close: () => (closed += 1) };
    };
    globalThis.fetch = async (url) =>
      String(url).endsWith("wood.png")
        ? new Response(new Uint8Array(7))
        : new Response(null, { status: 404, statusText: "Not Found" });
    const wood = await engine.textures.load("https://example.org/wood.png", { colorSpace: "linear" });
    assert.deepEqual(engine.textures.size(wood), [6, 7]);
    assert.equal(closed, 1);
    engine.materials.create({ normalTexture: wood });
    await assert.rejects(engine.textures.load("https://example.org/x.png"), /x\.png answered 404 Not Found/);
    engine.dispose();
  });

  test(`${name}: lines have a width and sprites a size`, () => {
    const { engine } = make();
    const count = (color) => {
      const pixels = engine.renderCpu();
      let found = 0;
      for (let i = 0; i < pixels.length; i += 4) found += color.every((c, k) => pixels[i + k] === c);
      return found;
    };
    const across = engine.geometries.create({ positions: [-9, 0, 0, 9, 0, 0], topology: "lines" });
    const wide = engine.materials.create({ baseColor: [1, 0, 0], line: { width: 6 } });
    const line = engine.scene.addMesh("line", across, wide);
    assert.equal(count([255, 0, 0]), 64 * 6);
    engine.materials.update(wide, { line: { width: 6, dash: 0.5, gap: 0.5, dashOffset: 0.25 } });
    const dashed = count([255, 0, 0]) / (64 * 6);
    assert.ok(dashed > 0.4 && dashed < 0.6, `half of it is gaps, not ${dashed}`);
    engine.scene.remove(line);

    const marker = engine.materials.create({ baseColor: [0, 1, 0], point: { size: [10, 20], units: "pixels" } });
    engine.scene.addPrimitive("marker", "point", marker);
    assert.equal(count([0, 255, 0]), 200);
    engine.camera.lookAt({ eye: [30, 9, 2], target: [0, 0, 0] });
    assert.equal(count([0, 255, 0]), 200, "from every side and distance");
    engine.materials.update(marker, { point: null });
    assert.equal(count([0, 255, 0]), 1);

    const wrong = [
      [{ line: { width: 0 } }, /`line.width` is 0, expected /],
      [{ line: { dashOffset: NaN } }, /`line.dashOffset` is NaN/],
      [{ line: { units: "px" } }, /`line.units` is "px", use "pixels" or "world"/],
      [{ line: { dashSize: 1 } }, /unknown line option `dashSize`/],
      [{ point: { size: [1, 2, 3] } }, /`point.size` is \[1,2,3\], expected 2 numbers/],
      [{ point: { size: -1 } }, /`point.size\[0\]` is -1, expected /],
    ];
    for (const [options, message] of wrong) assert.throws(() => engine.materials.create(options), message);
    engine.dispose();
  });

  test(`${name}: every material option is read back as it was set`, () => {
    const { engine } = make();
    const bytes = { width: 1, height: 1, data: new Uint8Array(4) };
    const texture = engine.textures.create(bytes);
    const linear = engine.textures.create(bytes, { colorSpace: "linear" });
    const uv = { offset: [0.5, 0.25], scale: [2, 3], rotation: 1 };
    const all = {
      baseColor: [0.125, 0.25, 0.375, 0.5],
      metallic: 0.5,
      roughness: 0.25,
      emissive: [1, 2, 3],
      emissiveStrength: 4,
      unlit: true,
      texture,
      alphaCutoff: 0.5,
      blend: true,
      blending: 'multiply',
      normalTexture: linear,
      normalScale: 0.5,
      metallicRoughnessTexture: linear,
      occlusionTexture: linear,
      occlusionStrength: 0.5,
      emissiveTexture: texture,
      baseColorUv: uv,
      normalUv: { ...uv, rotation: 2 },
      metallicRoughnessUv: { ...uv, rotation: 3 },
      occlusionUv: { ...uv, rotation: 4 },
      emissiveUv: { ...uv, rotation: 5 },
      clearcoat: 0.5,
      clearcoatRoughness: 0.25,
      sheenColor: [0.5, 0.25, 0.125],
      sheenRoughness: 0.5,
      iridescence: 0.5,
      iridescenceIor: 1.5,
      iridescenceThickness: 300,
      ior: 2,
      specular: 0.5,
      specularColor: [0.5, 0.25, 2],
      anisotropy: 0.5,
      anisotropyRotation: -1,
      transmission: 0.5,
      thickness: 0.25,
      attenuationColor: [0.5, 0.75, 1],
      attenuationDistance: 2,
      matcapTexture: texture,
      doubleSided: true,
      shadingModel: { toon: 4 },
      line: { width: 3, units: "world", dash: 0.5, gap: 0.25, dashOffset: -1 },
      point: { size: [2, 3], units: "pixels", rotation: 0.5, anchor: [0, 1] },
    };
    const id = engine.materials.create(all);
    assert.deepEqual(engine.materials.get(id), all);
    const plain = engine.materials.create();
    const defaults = engine.materials.get(plain);
    assert.deepEqual(Object.keys(defaults).sort(), Object.keys(all).sort());
    for (const key of Object.keys(all)) {
      assert.notDeepEqual(defaults[key], all[key], `${key} is tested with its default`);
      engine.materials.update(plain, { [key]: all[key] });
      assert.deepEqual(engine.materials.get(plain), { ...defaults, [key]: all[key] }, key);
      engine.materials.update(plain, { [key]: defaults[key] });
    }
    engine.materials.update(id, { baseColor: [1, 1, 1], alphaCutoff: null, texture: undefined, normalUv: {} });
    const { baseColor, alphaCutoff, normalUv, texture: kept } = engine.materials.get(id);
    assert.deepEqual([baseColor, alphaCutoff, kept], [[1, 1, 1, 1], null, texture]);
    assert.deepEqual(normalUv, { offset: [0, 0], scale: [1, 1], rotation: 0 });

    for (const model of ["standard", "physical", "unlit", "matcap", "normal", "depth", { toon: 3 }]) {
      const drawn = engine.materials.create({ shadingModel: model });
      assert.deepEqual(engine.materials.get(drawn).shadingModel, model);
    }
    assert.equal(engine.materials.get(engine.materials.create({ clearcoat: 1 })).shadingModel, "physical");
    assert.equal(engine.materials.get(engine.materials.create({ clearcoat: 1, shadingModel: "standard" })).shadingModel, "standard");
    const styled = engine.materials.create({ line: {}, point: { size: 4 } });
    assert.deepEqual(engine.materials.get(styled).line, { width: 1, units: "pixels", dash: 0, gap: 0, dashOffset: 0 });
    assert.deepEqual(engine.materials.get(styled).point, { size: [4, 4], units: "world", rotation: 0, anchor: [0.5, 0.5] });
    const shader = engine.shaderGraph.compilePreset("toon");
    const custom = engine.materials.fromShader(shader);
    assert.deepEqual(engine.materials.get(custom).shadingModel, { shader });
    engine.dispose();
  });

  test(`${name}: signed normal scale reads back exactly and rejects nonfinite updates atomically`, () => {
    const { engine } = make();
    const id = engine.materials.create({ normalScale: -0.5, roughness: 0.25 });
    assert.equal(engine.materials.get(id).normalScale, -0.5);
    for (const normalScale of [-2, 0, 0.5, -1]) {
      engine.materials.update(id, { normalScale });
      assert.equal(engine.materials.get(id).normalScale, normalScale);
      assert.equal(engine.materials.get(id).roughness, 0.25);
    }
    const before = engine.materials.get(id);
    for (const normalScale of [NaN, Infinity, -Infinity, 1e100, -1e100]) {
      assert.throws(() => engine.materials.create({ normalScale }), /`normalScale`.*finite number/);
      assert.throws(
        () => engine.materials.update(id, { roughness: 0.75, normalScale }),
        /`normalScale`.*finite number/,
      );
      assert.deepEqual(engine.materials.get(id), before);
    }
    engine.dispose();
  });

  test(`${name}: legacy zero IOR is authored while nonzero sub-one values are rejected atomically`, () => {
    const { engine } = make();
    const id = engine.materials.create({ ior: 0, roughness: 0.25 });
    assert.equal(engine.materials.get(id).ior, 0);
    for (const ior of [1, 1.5, 1e10, 0]) {
      engine.materials.update(id, { ior });
      assert.equal(engine.materials.get(id).ior, ior);
    }
    const before = engine.materials.get(id);
    for (const ior of [-1, 0.5, 0.999999999, 1e-100, -1e-100, 1e100, NaN, Infinity, -Infinity]) {
      assert.throws(() => engine.materials.create({ ior }), /`ior`/);
      assert.throws(() => engine.materials.update(id, { roughness: 0.75, ior }), /`ior`/);
      assert.deepEqual(engine.materials.get(id), before);
    }
    assert.throws(() => engine.materials.update(id, { iridescenceIor: 0 }), /`iridescenceIor`/);
    assert.deepEqual(engine.materials.get(id), before);
    engine.dispose();
  });

  test(`${name}: a wrong material option names the right one`, () => {
    const { engine } = make();
    const id = engine.materials.create({ metallic: 0.5 });
    const cases = [
      [{ roughnes: 1 }, /unknown material option `roughnes`, did you mean `roughness`\?/],
      [{ metalness: 1 }, /did you mean `metallic`\?/],
      [{ map: 0 }, /did you mean `texture`\?/],
      [{ color: 0xff0000 }, /did you mean `baseColor`\?/],
      [{ CLEARCOAT: 1 }, /did you mean `clearcoat`\?/],
      [{ anisotropyRotaton: 1 }, /did you mean `anisotropyRotation`\?/],
      [{ constructor: 1 }, /unknown material option `constructor`/],
      [{ roughness: "1" }, /`roughness` is "1", expected a number/],
      [{ roughness: NaN }, /`roughness` is NaN, expected a number from 0 to 1/],
      [{ sheenRoughness: 2 }, /`sheenRoughness` is 2, expected a number from 0 to 1/],
      [{ baseColor: [1, 1] }, /`baseColor` is \[1,1\], expected 4 numbers/],
      [{ baseColor: 0xff0000 }, /`baseColor` is 16711680, expected 4 numbers/],
      [{ emissive: null }, /`emissive` is null, expected 3 numbers/],
      [{ doubleSided: 1 }, /`doubleSided` is 1, expected true or false/],
      [{ texture: 99 }, /`textureId` is 99/],
      [{ texture: -1 }, /`texture` is -1, expected an id/],
      [{ normalUv: { offst: [0, 0] } }, /unknown normalUv option `offst`, did you mean `offset`\?/],
      [{ shadingModel: "phong" }, /`shadingModel` is "phong", use "standard", "physical"/],
      [{ shadingModel: { toon: 0 } }, /`toon` is 0, expected a whole number from 1 to 255/],
      [{ shadingModel: { shader: 5 } }, /`shader` is 5, expected an id from compilePreset\(\)/],
      [{ shadingModel: {} }, /`shadingModel` is \{\}/],
      [null, /material options are null, expected an object/],
    ];
    for (const [options, message] of cases) {
      assert.throws(() => engine.materials.update(id, options), message);
      assert.equal(engine.materials.get(id).metallic, 0.5);
    }
    engine.scene.addPrimitive("ball", "sphere", id);
    assert.throws(() => engine.materials.remove(id), /material \d+ is still used by 1 node/);
    engine.dispose();
  });

  test(`${name}: lights are added, changed, shadowed and removed`, () => {
    const { engine } = make();
    engine.lights.clearSun().clearHemisphere().setAmbient([0, 0, 0]);
    engine.scene.addMesh("wall", engine.geometries.create(QUAD), engine.materials.create({ roughness: 1 }));
    assert.deepEqual(center(engine), [0, 0, 0], "no light at all");
    const point = engine.lights.addPoint({ position: [0, 0, 2], color: [1, 0, 0], intensity: 9, range: 10 });
    const [red, green] = center(engine);
    assert.ok(red > 60 && green < red / 2, "the point light");
    engine.lights.updatePoint(point, { color: [0, 1, 0] });
    assert.ok(center(engine)[1] > 60, "it is green now");

    const lit = center(engine);
    engine.lights.updatePoint(point, { castShadow: { near: 0.05, bias: 0.001 } });
    const blocker = engine.scene.addPrimitive("lid", "box", flat(engine), [0, 0, 1], [0.4, 0.4, 0.1]);
    engine.camera.lookAt({ eye: [3, 0, 3], target: [0, 0, 0] });
    assert.ok(center(engine)[1] < lit[1] / 4, "the box is in the way");
    const shaded = center(engine);
    engine.scene.setShadows(blocker, { cast: false });
    assert.deepEqual(engine.scene.getShadows(blocker), { cast: false, receive: true });
    assert.ok(center(engine)[1] > lit[1] / 2, "it casts no shadow now");
    engine.scene.setShadows(blocker, { cast: true });
    const [wall] = engine.scene.findAll("wall");
    engine.scene.setShadows(wall, { receive: false });
    assert.ok(center(engine)[1] > lit[1] / 2, "the wall ignores the shadow");
    engine.scene.setShadows(wall, { receive: true });
    assert.deepEqual(center(engine), shaded);
    assert.throws(() => engine.scene.setShadows(wall, { casts: true }), /did you mean `cast`\?/);
    assert.throws(() => engine.scene.setShadows(wall, { cast: 1 }), /`cast` is 1, expected true or false/);
    engine.lights.updatePoint(point, { castShadow: false });
    assert.ok(center(engine)[1] > lit[1] / 2, "without a shadow it is not");
    engine.scene.remove(blocker);
    engine.lights.remove(point);
    assert.deepEqual(center(engine), [0, 0, 0]);
    assert.throws(() => engine.lights.updatePoint(point, { range: 1 }), /`lightId` is \d+, but/);

    const spot = { position: [0, 0, 3], direction: [0, 0, -1], color: [1, 1, 1], intensity: 9, range: 9, innerAngle: 0.2, outerAngle: 0.4 };
    const spots = Array.from({ length: 40 }, () => engine.lights.addSpot(spot));
    for (const id of spots.slice(0, 4)) engine.lights.updateSpot(id, { castShadow: true });
    assert.throws(() => engine.lights.addSpot({ ...spot, castShadow: true }), /4 spot lights cast shadows already/);
    assert.equal(engine.lights.ids().length, 40, "the rejected one is not left behind");
    engine.lights.remove(spots[0]);
    engine.lights.updateSpot(spots[9], { castShadow: true });
    assert.ok(center(engine)[0] > 100);
    assert.throws(() => engine.lights.updatePoint(spots[1], { range: 1 }), /is a spot light, not a point light/);
    for (const id of engine.lights.ids()) engine.lights.remove(id);

    const window = engine.lights.addRect({ position: [0, 0, 1.5], intensity: 4, width: 2, height: 1 });
    assert.ok(center(engine)[0] > 60, "the rectangle shines along -Z");
    engine.lights.updateRect(window, { rotation: [0, 1, 0, 0] });
    assert.deepEqual(center(engine), [0, 0, 0], "its back is dark");
    engine.lights.remove(window);

    const key = engine.lights.addDirectional({ direction: [0, 0, 2], color: [1, 0, 0], intensity: 3 });
    const fill = engine.lights.addDirectional({ direction: [0, 0, 1], color: [0, 1, 0] });
    const both = center(engine);
    assert.ok(both[0] > both[1] && both[1] > 60 && both[2] < 20, "both shine next to each other");
    engine.lights.updateDirectional(key, { direction: [0, 0, -1] });
    assert.ok(center(engine)[0] < 20, "from behind it lights nothing");
    const holder = engine.scene.addGroup("holder");
    engine.lights.updateDirectional(key, { node: holder });
    assert.equal(center(engine)[0], both[0], "it shines along the -Z axis of the node");
    assert.throws(() => engine.lights.updatePoint(fill, { range: 1 }), /is a directional light, not a point/);
    engine.scene.remove(holder);
    assert.deepEqual(engine.lights.ids(), [fill], "the light goes with its node");
    engine.lights.remove(fill);

    engine.lights.setHemisphere({ skyColor: [0, 0, 1], groundColor: [0, 0, 1] });
    assert.ok(center(engine)[2] > 60);
    engine.lights.clearHemisphere();
    engine.lights.enableStudioIbl(1);
    assert.ok(center(engine)[0] > 20);
    engine.lights.clearIbl();
    engine.lights.setSun([0, 0, 1], [1, 1, 1]).setSunShadow({ cascades: 2, resolution: 64, maxDistance: 20 });
    assert.ok(center(engine)[0] > 20);
    engine.lights.setSunShadow(false).setSunShadow(true).enableCsm();

    const wrong = [
      [() => engine.lights.addPoint({ position: [0, 0, 0], color: [1, 1, 1], intensity: 1, distance: 3 }), /did you mean `range`\?/],
      [() => engine.lights.addPoint({ position: [0, 0, 0], color: [1, 1, 1], range: 1 }), /`intensity` is undefined, expected a number/],
      [() => engine.lights.addPoint({ position: [0, 0], color: [1, 1, 1], range: 1, intensity: 1 }), /`position` is \[0,0\], expected 3/],
      [() => engine.lights.addSpot({ ...spot, castShadow: { neer: 1 } }), /unknown castShadow option `neer`, did you mean `near`/],
      [() => engine.lights.addSpot({ ...spot, node: 77 }), /`nodeId` is 77/],
      [() => engine.lights.addDirectional({ direction: [0, 0, 0] }), /`light direction`/],
      [() => engine.lights.addDirectional({}), /`direction` is undefined/],
      [() => engine.lights.addDirectional({ direction: [0, 1, 0], intensity: -1 }), /`intensity` is -1/],
      [() => engine.lights.addRect({ position: [0, 0, 0], width: 0 }), /`width` is 0/],
      [() => engine.lights.addRect({}), /`position` is undefined/],
      [() => engine.lights.setSunShadow({ cascades: 9 }), /cascade_count/],
      [() => engine.lights.setHemisphere({ skyColor: [1, 1, 1], groundColor: [1, -1, 1] }), /`groundColor` is -1/],
    ];
    for (const [call, message] of wrong) assert.throws(call, message);
    assert.deepEqual(engine.lights.ids(), []);
    engine.dispose();
  });

  test(`${name}: groups, names, parents, transforms and bounds`, () => {
    const { engine } = make();
    const { scene } = engine;
    const red = flat(engine);
    const car = scene.addGroup("car", { position: [1, 0, 0], euler: [0, 0, Math.PI / 2], scale: 2 });
    const box = engine.geometries.primitive("box");
    const wheel = scene.addMesh("wheel", box, red, { parent: car, position: [1, 0, 0] });
    close(scene.worldPosition(wheel), [1, 2, 0], "turned by its parent");
    const { min, max } = scene.worldBounds(car);
    close([...min, ...max], [0, 1, -1, 2, 3, 1], "bounds");
    close(scene.getTransform(car).rotation, [0, 0, Math.SQRT1_2, Math.SQRT1_2], "euler");

    assert.equal(scene.find("wheel"), wheel);
    assert.equal(scene.find("nobody"), undefined);
    scene.setName(wheel, "tyre");
    assert.deepEqual([scene.getName(wheel), scene.findAll("wheel")], ["tyre", []]);
    assert.deepEqual([scene.getParent(wheel), scene.getParent(car)], [car, null]);
    assert.deepEqual([scene.children(), scene.children(car), scene.ids()], [[car], [wheel], [car, wheel]]);

    scene.setParent(wheel, null, true);
    close(scene.worldPosition(wheel), [1, 2, 0], "kept in the world");
    scene.setParent(wheel, car);
    assert.throws(() => scene.setParent(car, wheel), /cannot move a node under itself/);

    scene.setPosition(car, 0, 0, 0).setEuler(car, 0, 0, 0).setScale(car, 1).setPosition(wheel, 0, 0, 0);
    assert.deepEqual(center(engine), [255, 0, 0]);
    scene.setVisible(car, false);
    assert.notDeepEqual(center(engine), [255, 0, 0], "hidden with its group");
    assert.equal(engine.pick(0, 0), null);
    assert.deepEqual([scene.isVisible(car), scene.isVisible(wheel)], [false, true]);
    scene.setVisible(car, true).setRotation(car, 0, 0, 1, 0).setScale(car, 1, 2, 3);
    assert.deepEqual(scene.getTransform(car), { position: [0, 0, 0], rotation: [0, 0, 1, 0], scale: [1, 2, 3] });

    const blue = flat(engine, [0, 0, 1]);
    scene.setMesh(wheel, engine.geometries.primitive("sphere"), blue);
    assert.deepEqual([scene.getMaterials(wheel), scene.getGeometries(car)], [[blue], []]);
    assert.deepEqual(center(engine), [0, 0, 255]);

    assert.equal(scene.remove(car), 2);
    assert.throws(() => scene.getName(wheel), /`nodeId` is \d+, but/);
    assert.equal(scene.worldBounds(), null);
    const wrong = [
      [() => scene.addGroup("x", { positon: [0, 0, 0] }), /did you mean `position`\?/],
      [() => scene.addGroup("x", { parent: wheel }), /`nodeId` is \d+, but/],
      [() => scene.addGroup("x", { rotation: [0, 0, 0, 1], euler: [0, 0, 0] }), /`rotation` or `euler`, not both/],
      [() => scene.addGroup("x", { scale: [1, 1] }), /`scale` is \[1,1\], expected 3 numbers/],
      [() => scene.addMesh("x", box, 1e9), /`materialId` is 1000000000/],
      [() => scene.addMesh("x", undefined, red), /`geometryId` is undefined/],
      [() => scene.setEuler(scene.addGroup("x"), 0, 0, 0, "XYX"), /`order` is "XYX"/],
      [() => scene.setMaterial(scene.addGroup("x"), red), /is a group and shows no mesh/],
    ];
    for (const [call, message] of wrong) assert.throws(call, message);
    engine.dispose();
  });

  test(`${name}: pixels to nodes and points to pixels`, () => {
    const { engine } = make(100);
    const node = engine.scene.addPrimitive("ball", "sphere", flat(engine), [1, 0.5, 0]);
    const at = engine.camera.toScreen([1, 0.5, 0]);
    assert.ok(at.visible && at.x > 50 && at.y < 50);
    const hit = engine.pickAt(at.x, at.y);
    assert.equal(hit.nodeId, node);
    assert.ok(Math.hypot(hit.position[0] - 1, hit.position[1] - 0.5, hit.position[2]) < 0.52);
    assert.ok(hit.distance > 3 && hit.distance < 4 && Number.isInteger(hit.triangle));
    // The element shows the picture at another size.
    const element = Object.assign(new Element(), { clientWidth: 50, clientHeight: 200 });
    const css = engine.camera.toScreen([1, 0.5, 0], element);
    close([css.x, css.y], [at.x / 2, at.y * 2]);
    assert.equal(engine.pickAt(css.x, css.y, element)?.nodeId, node);
    assert.equal(engine.pickAt(1, 1), null);
    assert.equal(engine.camera.toScreen([0, 0, 9]), null, "behind the camera");
    assert.equal(engine.camera.toScreen([90, 0, 0]).visible, false);

    assert.equal(engine.camera.fit(node), true);
    const { target, eye, fovY } = engine.camera.get();
    close(target, [1, 0.5, 0], "it looks at the ball");
    close([fovY], [0.9]);
    assert.ok(Math.abs(eye[2]) < 3 && engine.pick(0, 0.4)?.nodeId === node, "from nearby");
    engine.camera.lookAt({ eye: [0, 0, 5], target: [0, 0, 0], fovY: 0.5 }).lookAt({ eye: [0, 0, 6], target: [0, 0, 0] });
    close([engine.camera.get().fovY], [0.5], "kept");
    assert.throws(() => engine.camera.lookAt({ eye: [0, 0, 1], target: [0, 0, 0], fov: 1 }), /did you mean `fovY`\?/);
    engine.dispose();
  });

  test(`${name}: pointer, wheel and touch move the camera until dispose()`, () => {
    const { engine } = make();
    const element = new Element();
    const controls = engine.camera.orbit(element, { smoothing: 0, minDistance: 2, maxDistance: 20 });
    const eye = () => (engine.update(0.016), engine.camera.get().eye);
    const target = () => engine.camera.get().target;
    assert.equal(element.style.touchAction, "none");

    send(element, "pointermove", { clientX: 50 });
    close(eye(), [0, 0, 4], "only a pressed pointer");
    send(element, "pointerdown");
    send(element, "pointermove", { clientX: 25 });
    close(eye(), [-4, 0, 0], "a quarter of the height is a quarter turn");
    assert.deepEqual(element.captured, [1]);
    send(element, "pointermove", { clientX: 0 });
    send(element, "pointerup");
    send(element, "pointermove", { clientX: 80 });
    close(eye(), [0, 0, 4], "back, and released");

    send(element, "pointerdown", { button: 2 });
    send(element, "pointermove", { clientX: 10 });
    send(element, "pointerup");
    const [x] = (eye(), target());
    assert.ok(x < -0.1, "the right button slides");
    assert.equal(send(element, "contextmenu").defaultPrevented, true);
    engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
    close(eye(), [0, 0, 4], "a view set by the page counts");

    // The middle of the element, so nothing slides.
    const wheel = { deltaY: 100, clientX: 110, clientY: 70 };
    assert.equal(send(element, "wheel", wheel).defaultPrevented, true);
    close(eye(), [0, 0, 4 * Math.exp(0.05)], "one step of the wheel", 1e-3);
    send(element, "wheel", { ...wheel, deltaY: 6.25, deltaMode: 1 });
    close(eye(), [0, 0, 4 * Math.exp(0.1)], "a wheel that counts in lines", 1e-3);
    for (let i = 0; i < 99; i += 1) send(element, "wheel", { ...wheel, deltaY: 1e5 });
    close(eye(), [0, 0, 20], "the limit", 1e-3);

    engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
    send(element, "pointerdown", { pointerId: 1, clientX: 60, clientY: 70 });
    send(element, "pointerdown", { pointerId: 2, clientX: 160, clientY: 70 });
    send(element, "pointermove", { pointerId: 1, clientX: 10, clientY: 70 });
    send(element, "pointermove", { pointerId: 2, clientX: 210, clientY: 70 });
    close([Math.hypot(...eye().map((v, i) => v - target()[i]))], [2], "two fingers apart by twice", 1e-3);
    send(element, "pointercancel", { pointerId: 2 });
    send(element, "pointerup", { pointerId: 1 });

    controls.enabled = false;
    const before = eye();
    assert.equal(send(element, "wheel", wheel).defaultPrevented, false);
    send(element, "pointerdown");
    send(element, "pointermove", { clientX: 40 });
    close(eye(), before, "switched off");
    controls.enabled = true;
    controls.dispose();
    controls.dispose();
    assert.equal(element.style.touchAction, "pan-y");
    assert.equal(send(element, "wheel", wheel).defaultPrevented, false);
    send(element, "pointerdown");
    send(element, "pointermove", { clientX: 40 });
    close(eye(), before, "disposed");

    const second = new Element();
    engine.camera.orbit(element, { rotate: false, zoom: false, pan: false });
    engine.camera.orbit(second);
    assert.equal(element.style.touchAction, "pan-y", "the second call ends the first");
    assert.throws(() => engine.camera.orbit(element, { enableDamping: true }), /unknown orbit option/);
    assert.throws(() => engine.camera.orbit(null), /not an element/);
    assert.throws(() => engine.camera.orbit(element, { minDistance: 5, maxDistance: 1 }), /minDistance <= maxDistance/);
    engine.dispose();
    assert.equal(send(second, "wheel", wheel).defaultPrevented, false, "gone with the engine");
  });

  test(`${name}: the loop counts time, rests while hidden and ends`, (t) => {
    const page = fakePage(t);
    const { engine } = make();
    const calls = [];
    const loop = engine.animate((dt, time) => calls.push([dt, time]));
    page.tick(1000);
    page.tick(1016);
    page.tick(9000);
    const seconds = [...calls[1], calls[2][0]];
    close([...calls[0], ...seconds], [0, 0, 0.016, 0.016, 0.1], "a long pause is one short step");
    page.hide(true);
    assert.equal(page.frames.size, 0, "nothing is scheduled while hidden");
    page.hide(false);
    page.hide(false);
    assert.equal(page.frames.size, 1);
    page.tick(99000);
    assert.equal(calls.at(-1)[0], 0, "no jump after the page comes back");
    loop.stop();
    assert.deepEqual([loop.running, page.frames.size], [false, 0]);
    page.hide(false);
    assert.equal(page.frames.size, 0);

    const drawn = [];
    const renderer = { state: "ready", render: (what) => drawn.push(what) };
    const second = engine.animate(() => {}, { renderer });
    page.tick(0);
    assert.deepEqual(drawn, [engine]);
    renderer.state = "freed";
    page.tick(16);
    assert.deepEqual([drawn.length, second.running], [1, false]);

    const failing = engine.animate(() => {
      throw new Error("mine");
    });
    assert.throws(() => page.tick(0), /mine/);
    assert.equal(failing.running, false);

    const last = engine.animate(() => engine.dispose(), { renderer: { render: () => assert.fail("drawn after dispose") } });
    page.tick(0);
    assert.deepEqual([last.running, page.frames.size], [false, 0]);
    delete globalThis.requestAnimationFrame;
    const { engine: other } = make();
    assert.throws(() => other.animate(() => {}), /call update\(\) yourself/);
    other.dispose();
  });

  test(`${name}: image effects are set, read back and drawn`, () => {
    const { TriaEngine } = load();
    const engine = new TriaEngine(48, 32);
    engine.camera.lookAt({ eye: [0, 0, 4], target: [0, 0, 0] });
    const node = engine.scene.addPrimitive("box", "box", engine.materials.create());
    const plain = engine.renderCpu();
    const before = engine.postProcess.get();
    assert.equal(before.toneMap, "reinhard");
    engine.postProcess.set({ outlineColor: [1, 0, 0], outlineWidth: 3 });
    assert.deepEqual(engine.renderCpu(), plain, "no outline without a selection");
    engine.scene.setSelected(node, true);
    const outlined = engine.renderCpu();
    let red = 0;
    for (let i = 0; i < outlined.length; i += 4) {
      if (outlined[i] === 255 && outlined[i + 1] === 0 && outlined[i + 2] === 0) red += 1;
    }
    assert.ok(red > 40, `${red} red pixels`);
    engine.scene.setSelected(node, false);
    assert.deepEqual(engine.renderCpu(), plain);
    const all = Object.fromEntries(
      Object.entries(before).map(([key, value]) => [key, typeof value === "boolean" ? true : value]),
    );
    engine.postProcess.set({ ...all, toneMap: "neutral", dofFocusDistance: 2.5 });
    const now = engine.postProcess.get();
    assert.equal(now.toneMap, "neutral");
    assert.equal(now.dofFocusDistance, 2.5);
    assert.ok(Object.values(now).every((value) => value !== false));
    assert.notDeepEqual(engine.renderCpu(), plain);
    assert.throws(() => engine.postProcess.set({ bloom: true }), /did you mean `bloomEnabled`/);
    assert.throws(() => engine.postProcess.set({ toneMap: "filmic" }), /"neutral"/);
    assert.throws(() => engine.postProcess.set({ exposure: 2, dofMaxBlur: 5 }), /dofMaxBlur/);
    assert.equal(engine.postProcess.get().exposure, before.exposure, "an error changes nothing");
    engine.dispose();
  });

  test(`${name}: an imported scene has ids that work`, () => {
    const { engine } = make();
    const group = engine.scene.addGroup("group");
    const node = engine.scene.addMesh("quad", engine.geometries.create(QUAD), flat(engine), { parent: group });
    engine.lights.addPoint({ position: [0, 0, 2], color: [1, 1, 1], intensity: 1, range: 5 });
    assert.equal(engine.importSceneJson(engine.exportSceneJson()), 2);
    assert.throws(() => engine.scene.getName(node), /`nodeId` is/);
    const quad = engine.scene.find("quad");
    assert.equal(engine.scene.getName(engine.scene.getParent(quad)), "group");
    engine.materials.update(engine.scene.getMaterials(quad)[0], { baseColor: [0, 1, 0] });
    assert.deepEqual(center(engine), [0, 255, 0]);
    for (const id of engine.lights.ids()) engine.lights.remove(id);
    engine.dispose();
  });

  test(`${name}: colors from CSS`, () => {
    const { rgb } = load();
    close(rgb(0xffffff), [1, 1, 1]);
    close(rgb("#ff8000"), [1, 0.21586, 0]);
    close(rgb("0f0"), [0, 1, 0]);
    for (const wrong of ["red", "#12345", -1, 0x1000000, 1.5, null]) assert.throws(() => rgb(wrong), /color is/);
  });
}
