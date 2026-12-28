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

/** A unit sphere with about `count` vertices, counter-clockwise from outside. */
export function ball(count) {
  const rings = Math.max(4, Math.round(Math.sqrt(count / 2))), around = 2 * rings;
  const positions = [], normals = [], uvs = [], indices = [];
  for (let j = 0; j <= rings; j += 1) for (let i = 0; i <= around; i += 1) {
    const a = (i / around) * 2 * Math.PI, b = (j / rings) * Math.PI;
    const n = [Math.cos(a) * Math.sin(b), Math.cos(b), -Math.sin(a) * Math.sin(b)];
    normals.push(...n);
    positions.push(n[0] / 2, n[1] / 2, n[2] / 2);
    uvs.push(i / around, 1 - j / rings);
    const at = j * (around + 1) + i;
    if (j < rings && i < around) indices.push(at, at + around + 1, at + 1, at + 1, at + around + 1, at + around + 2);
  }
  return { positions, normals, uvs, indices };
}

/** The mesh of the objects of a scene, and where they are. */
export const shapeOf = (kind, count) => (kind.dense ? ball(count / 8) : cube());
export const objectsOf = (kind, count) => (kind.shadows ? shadowField(count) : field(kind.dense ? 8 : count));

/** `count` cubes in a box in front of the camera, every one with its own place, turn and size. */
export function field(count) {
  const next = random(7), n = Math.cbrt(count || 1), objects = [];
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
  empty: { title: 'Nothing but the background', counts: [0] },
  still: { title: 'Still, one node per object', moving: false },
  // The engines with a switch for scenes that never change get it here, the others stay as they are.
  frozen: { title: 'Still and told so, one node per object', moving: false, frozen: true },
  moving: { title: 'All move, one node per object', moving: true },
  // What most programs look like. No engine is told which ones move.
  mixed: { title: 'One of a hundred moves, one node per object', moving: true, every: 100 },
  'instanced-still': { title: 'Still, instancing API', moving: false, instanced: true },
  'instanced-moving': { title: 'All move, instancing API', moving: true, instanced: true },
  dense: { title: 'Eight spheres with this many vertices together', dense: true, counts: [1000000] },
  orbit: { title: 'Still, camera moves', moving: false, orbit: true },
  shadows: { title: 'All move over a ground, sun with one 2048 shadow map', moving: true, shadows: true },
  points: { title: 'Colored points, camera moves', points: true, orbit: true, counts: [100000, 1000000] },
  splats: { title: '3D Gaussian splats from a PLY file, camera moves', splats: true, orbit: true, counts: [50000, 200000] },
  model: { title: 'glTF model with its textures', model: 'WaterBottle.glb', counts: [1] },
  skinned: { title: 'Animated characters from one glTF file', model: 'CesiumMan.glb', skinned: true, counts: [1, 25] },
};

/** Why an engine has no result for a scene, apart from a run that failed. */
export function unsupported(/* engine, backend, scene */) {
  return null;
}

/** The field pressed flat over a ground of 60 by 60, seen from above. */
export function shadowField(count) {
  const { objects } = field(count);
  for (const o of objects) o.position[1] = 1.5 + (o.position[1] + 16) * 0.25;
  return { objects, camera: { eye: [0, 34, 46], target: [0, 0, 0] } };
}
export const GROUND = { size: 60, color: [0.5, 0.5, 0.5] };
export const SHADOW = { resolution: 2048, far: 120 };

/** Points on nested spheres with a color each, linear from 0 to 1. */
export function cloud(count) {
  const next = random(11), positions = new Float32Array(3 * count), colors = new Float32Array(3 * count);
  for (let i = 0; i < count; i += 1) {
    const z = 2 * next() - 1, a = 2 * Math.PI * next(), shell = 1 + Math.floor(next() * 4), r = 4 * shell + Math.sin(6 * a) * z;
    const s = Math.sqrt(1 - z * z), n = [Math.cos(a) * s, z, Math.sin(a) * s];
    const tint = PALETTE[shell];
    for (let k = 0; k < 3; k += 1) { positions[3 * i + k] = n[k] * r; colors[3 * i + k] = tint[k] * (0.6 + 0.4 * n[k]); }
  }
  return { positions, colors, camera: { eye: [0, 0, 46], target: [0, 0, 0] } };
}

/** The same shells as flat discs in the PLY layout of the Gaussian splatting paper, without view-dependent color. */
export function splatPly(count) {
  const { positions, colors, camera } = cloud(count);
  const names = ['x', 'y', 'z', 'f_dc_0', 'f_dc_1', 'f_dc_2', 'opacity', 'scale_0', 'scale_1', 'scale_2', 'rot_0', 'rot_1', 'rot_2', 'rot_3'];
  const head = new TextEncoder().encode(`ply\nformat binary_little_endian 1.0\nelement vertex ${count}\n${names.map(n => `property float ${n}\n`).join('')}end_header\n`);
  const body = new Float32Array(names.length * count), size = Math.log(14 / Math.sqrt(count));
  for (let i = 0, at = 0; i < count; i += 1) {
    const p = positions.subarray(3 * i, 3 * i + 3), n = norm([...p]);
    // Turns +z to the normal.
    const q = norm(n[2] < -0.9999 ? [0, 1, 0, 0] : [1 + n[2], -n[1], n[0], 0]);
    body.set(p, at);
    for (let k = 0; k < 3; k += 1) body[at + 3 + k] = (colors[3 * i + k] - 0.5) / 0.28209479177387814;
    body.set([2.2, size, size, size - 2.5, ...q], at + 6);
    at += names.length;
  }
  const file = new Uint8Array(head.length + body.byteLength);
  file.set(head);
  file.set(new Uint8Array(body.buffer), head.length);
  return { file: file.buffer, camera };
}
/** Places of characters of about 1.5 units, in rows around the middle. */
export function crowd(count) {
  const side = Math.ceil(Math.sqrt(count));
  const places = Array.from({ length: count }, (_, i) => [((i % side) - (side - 1) / 2) * 1.2, 0, (Math.floor(i / side) - (side - 1) / 2) * 1.2]);
  return { places, camera: { eye: [0, 1.2 + side * 0.6, 1.8 + side * 1.6], target: [0, 0.6, 0] } };
}

export function eyeAt(scene, camera, time) {
  if (!scene.orbit) return camera.eye;
  const a = time * 0.4, r = Math.hypot(...camera.eye);
  return [Math.sin(a) * r, 0, Math.cos(a) * r];
}
export const MODEL_CAMERA = { eye: [0.28, 0.16, 0.42], target: [0, 0, 0] };
