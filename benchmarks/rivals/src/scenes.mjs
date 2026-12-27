// The data that every engine gets. Nothing here depends on an engine.
export const WIDTH = 800, HEIGHT = 600;
export const FOV_Y = (50 * Math.PI) / 180, NEAR = 0.1, FAR = 400;
export const CLEAR = [0.02, 0.03, 0.05]; // linear
export const SUN = { direction: norm([0.4, 0.8, 0.45]), color: [1, 1, 1], irradiance: 3 }; // towards the light, out = albedo / PI * irradiance * cos
export const PALETTE = [
  [0.8, 0.12, 0.1], [0.1, 0.45, 0.8], [0.12, 0.6, 0.25], [0.85, 0.6, 0.1],
  [0.55, 0.2, 0.7], [0.1, 0.6, 0.6], [0.8, 0.8, 0.8], [0.25, 0.25, 0.3],
];
export const ROUGHNESS = 0.6;

function norm(v) { const l = Math.hypot(...v); return v.map(x => x / l); }

/** Repeatable numbers from 0 to 1. */
export function random(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** A unit cube with 24 vertices, normals and UVs, counter-clockwise from outside. */
export function cube() {
  const positions = [], normals = [], uvs = [], indices = [];
  const faces = [[[1, 0, 0], [0, 1, 0]], [[-1, 0, 0], [0, 1, 0]], [[0, 1, 0], [0, 0, 1]], [[0, -1, 0], [0, 0, 1]], [[0, 0, 1], [0, 1, 0]], [[0, 0, -1], [0, 1, 0]]];
  for (const [n, u] of faces) {
    const v = [n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0]];
    const base = positions.length / 3;
    for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
      for (let k = 0; k < 3; k += 1) positions.push((n[k] + a * u[k] + b * v[k]) / 2);
      normals.push(...n);
      uvs.push((a + 1) / 2, (b + 1) / 2);
    }
    indices.push(base, base + 1, base + 2, base, base + 2, base + 3);
  }
  return { positions, normals, uvs, indices };
}

/** `count` cubes in a box in front of the camera, every one with its own place, turn and size. */
export function field(count) {
  const next = random(7), n = Math.cbrt(count), objects = [];
  const size = 0.55 * (22 / n);
  for (let i = 0; i < count; i += 1) {
    const axis = norm([next() - 0.5, next() - 0.5, next() - 0.5]), angle = next() * Math.PI, s = Math.sin(angle / 2);
    objects.push({
      position: [(next() - 0.5) * 44, (next() - 0.5) * 32, (next() - 0.5) * 40],
      rotation: [axis[0] * s, axis[1] * s, axis[2] * s, Math.cos(angle / 2)],
      scale: size * (0.6 + 0.8 * next()),
      material: i % PALETTE.length,
      phase: next() * 6.283,
    });
  }
  return { objects, camera: { eye: [0, 0, 52], target: [0, 0, 0] } };
}

/** Height of a moving object at a time: the same formula in every engine. */
export function lift(object, time) { return object.position[1] + Math.sin(time * 2 + object.phase) * 0.6; }

export const SCENES = {
  still: { title: 'Still, one node per object', moving: false },
  moving: { title: 'All move, one node per object', moving: true },
  'instanced-still': { title: 'Still, instancing API', moving: false, instanced: true },
  'instanced-moving': { title: 'All move, instancing API', moving: true, instanced: true },
  orbit: { title: 'Still, camera moves', moving: false, orbit: true },
  model: { title: 'glTF model with its textures', model: true },
};

export function eyeAt(scene, camera, time) {
  if (!scene.orbit) return camera.eye;
  const a = time * 0.4, r = Math.hypot(...camera.eye);
  return [Math.sin(a) * r, 0, Math.cos(a) * r];
}
export const MODEL_CAMERA = { eye: [0.28, 0.16, 0.42], target: [0, 0, 0] };
