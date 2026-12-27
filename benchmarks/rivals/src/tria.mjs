import { initTria, TriaEngine, GpuRenderer } from '../../../packages/tria-web/dist/gpu.js';
import { SCENES, PALETTE, ROUGHNESS, SUN, CLEAR, FOV_Y, NEAR, FAR, shapeOf, objectsOf, cloud, splatPly, crowd, lift, eyeAt, MODEL_CAMERA, GROUND, SHADOW } from './scenes.mjs';

export const version = 'workspace';
export async function start({ canvas, backend, scene: name, count, model, width, height }) {
  const kind = SCENES[name];
  const ready = initTria(new URL('./tria_wasm_gpu_bg.wasm', import.meta.url));
  const [renderer] = await Promise.all([GpuRenderer.create(canvas, { backend, samples: 1, splatSorting: 'worker' }), ready]);
  const engine = new TriaEngine(width, height);
  engine.setClearColor([...CLEAR, 1]);
  engine.postProcess.setCinematic(false).set({ toneMap: 'linear', exposure: 1 });
  engine.lights.setSun(SUN.direction, SUN.color.map(c => c * SUN.irradiance));
  engine.lights.setAmbient([0.6 / Math.PI, 0.6 / Math.PI, 0.6 / Math.PI]);
  let update = () => {}, view = MODEL_CAMERA, variant = '';
  let after = () => {};
  // The browser decodes the images, as for the other engines. Versions before `loadGlbAsync()` decode the images themselves.
  const load = (bytes, options) => engine.models.loadGlbAsync?.(bytes, { ...options, jpeg: 'browser' }) ?? engine.models.loadGlb(bytes, options);
  if (kind.skinned) {
    const { places, camera } = crowd(count);
    view = camera;
    // One load, then copies that share its geometry and textures.
    const first = await load(new Uint8Array(model), { position: places[0] });
    // Versions before `clone()` and `addInstances()` load the file again and take a node for each copy.
    const models = [first, ...places.slice(1).map(position => (first.clone ? first.clone({ position }) : engine.models.loadGlb(new Uint8Array(model), { position })))];
    for (const m of models) m.play(0);
    let last = 0;
    update = time => { engine.update(Math.max(0, time - last)); last = time; };
  } else if (kind.model) {
    await load(new Uint8Array(model));
  } else if (kind.points) {
    const { positions, colors, camera } = cloud(count);
    view = camera;
    const rgba = new Float32Array(4 * count).fill(1);
    for (let i = 0; i < count; i += 1) for (let k = 0; k < 3; k += 1) rgba[4 * i + k] = colors[3 * i + k];
    const material = engine.materials.create({ unlit: true, baseColor: [1, 1, 1, 1] });
    engine.scene.addMesh('points', engine.geometries.create({ positions, colors: rgba, topology: 'points' }), material);
  } else if (kind.splats) {
    const { file, camera } = splatPly(count);
    view = camera;
    engine.splats.loadPly(file);
    // `project()` is what earlier versions had.
    if (engine.splats.show) engine.splats.show();
    else after = () => engine.splats.project();
  } else {
    const data = objectsOf(kind, count), shape = shapeOf(kind, count);
    if (kind.shadows) {
      engine.lights.setSunShadow({ cascades: 1, resolution: SHADOW.resolution, maxDistance: SHADOW.far });
      const paint = engine.materials.create({ baseColor: [...GROUND.color, 1], roughness: 1, metallic: 0 });
      engine.scene.addMesh('ground', engine.geometries.create(shape), paint, { position: [0, -0.5, 0], scale: [GROUND.size, 1, GROUND.size] });
    }
    view = data.camera;
    const mesh = engine.geometries.create(shape);
    const materials = PALETTE.map(rgb => engine.materials.create({ baseColor: [...rgb, 1], roughness: ROUGHNESS, metallic: 0 }));
    if (kind.instanced && engine.scene.addInstances) {
      variant = 'addInstances';
      const groups = PALETTE.map((_, m) => data.objects.filter(o => o.material === m));
      const buffers = groups.map(group => new Float32Array(10 * group.length));
      // Writes whole placements, as the matrices of the other engines are written.
      const write = time => groups.forEach((group, m) => {
        const to = buffers[m];
        for (let i = 0, at = 0; i < group.length; i += 1) {
          const o = group[i];
          to[at++] = o.position[0]; to[at++] = time === null ? o.position[1] : lift(o, time); to[at++] = o.position[2];
          for (let k = 0; k < 4; k += 1) to[at++] = o.rotation[k];
          for (let k = 0; k < 3; k += 1) to[at++] = o.scale;
        }
      });
      write(null);
      const nodes = groups.map((_, m) => engine.scene.addInstances('m' + m, mesh, materials[m], { transforms: buffers[m] }));
      if (kind.moving) update = time => {
        write(time);
        nodes.forEach((node, m) => engine.scene.setInstances(node, { transforms: buffers[m] }));
      };
    } else {
      variant = 'setPosition';
      const nodes = data.objects.map((o, i) => engine.scene.addMesh('n' + i, mesh, materials[o.material], { position: o.position, rotation: o.rotation, scale: [o.scale, o.scale, o.scale] }));
      if (kind.moving) update = time => {
        for (let i = 0; i < count; i += kind.every ?? 1) { const o = data.objects[i]; engine.scene.setPosition(nodes[i], o.position[0], lift(o, time), o.position[2]); }
      };
    }
  }
  return {
    variant,
    frame(time) {
      update(time);
      engine.camera.lookAt({ eye: eyeAt(kind, view, time), target: view.target, up: [0, 1, 0], fovY: FOV_Y, near: NEAR, far: FAR });
      after();
      if (!renderer.render(engine)) throw new Error('Tria.rs drew nothing');
    },
  };
}
