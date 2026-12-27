import { initTria, TriaEngine, GpuRenderer } from '../../../packages/tria-web/dist/gpu.js';
import { SCENES, PALETTE, ROUGHNESS, SUN, CLEAR, FOV_Y, NEAR, FAR, cube, field, lift, eyeAt, MODEL_CAMERA } from './scenes.mjs';

export const version = 'workspace';
export async function start({ canvas, backend, scene: name, count, model, width, height }) {
  const kind = SCENES[name];
  await initTria(new URL('./tria_wasm_gpu_bg.wasm', import.meta.url));
  const renderer = await GpuRenderer.create(canvas, { backend, samples: 1 });
  const engine = new TriaEngine(width, height);
  engine.setClearColor([...CLEAR, 1]);
  engine.postProcess.setCinematic(false).set({ toneMap: 'linear', exposure: 1 });
  engine.lights.setSun(SUN.direction, SUN.color.map(c => c * SUN.irradiance));
  engine.lights.setAmbient([0.6 / Math.PI, 0.6 / Math.PI, 0.6 / Math.PI]);
  let update = () => {}, view = MODEL_CAMERA, variant = '';
  if (kind.model) {
    engine.models.loadGlb(new Uint8Array(model));
  } else {
    const data = field(count), shape = cube();
    view = data.camera;
    const mesh = engine.geometries.create(shape);
    const materials = PALETTE.map(rgb => engine.materials.create({ baseColor: [...rgb, 1], roughness: ROUGHNESS, metallic: 0 }));
    const nodes = data.objects.map((o, i) => engine.scene.addMesh('n' + i, mesh, materials[o.material], { position: o.position, rotation: o.rotation, scale: [o.scale, o.scale, o.scale] }));
    if (kind.instanced) {
      variant = 'updateTransformsBatch';
      const ids = new Uint32Array(nodes), transforms = new Float32Array(10 * count);
      data.objects.forEach((o, i) => transforms.set([...o.position, ...o.rotation, o.scale, o.scale, o.scale], 10 * i));
      if (kind.moving) update = time => {
        for (let i = 0; i < count; i += 1) transforms[10 * i + 1] = lift(data.objects[i], time);
        engine.scene.updateTransformsBatch(ids, transforms);
      };
    } else {
      variant = 'setPosition';
      if (kind.moving) update = time => {
        for (let i = 0; i < count; i += 1) { const o = data.objects[i]; engine.scene.setPosition(nodes[i], o.position[0], lift(o, time), o.position[2]); }
      };
    }
  }
  return {
    variant,
    frame(time) {
      update(time);
      engine.camera.lookAt({ eye: eyeAt(kind, view, time), target: view.target, up: [0, 1, 0], fovY: FOV_Y, near: NEAR, far: FAR });
      if (!renderer.render(engine)) throw new Error('Tria.rs drew nothing');
    },
  };
}
