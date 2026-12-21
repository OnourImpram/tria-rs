import init, {
  initSync,
  TriaEngine as WasmTriaEngine,
  bench_bezier3d_in_ptr,
  bench_bezier3d_out_ptr,
  bench_curve_in_ptr,
  bench_curve_out_ptr,
  bench_instances_ptr,
  bezier3d_batch,
  bezier3d_scratch,
  reset_particles_100k,
  sample_curves_batch,
  sample_curves_scratch,
  step_particles_100k,
  transform_point_identity,
  traverse_flat_10k,
  traverse_hier_10k,
  tria_wasm_version,
  update_instances_10k,
  wasm_memory,
  type InitInput,
} from "../wasm/tria_wasm.js";

import type {
  CameraOptions,
  EngineTelemetry,
  ParticlePreset,
  PhysicalMaterialOptions,
  PickResult,
  PointLightOptions,
  PrimitiveKind,
  QuatTuple,
  RgbaTuple,
  RgbTuple,
  ShaderPreset,
  SpotLightOptions,
  Vec3Tuple,
} from "./types.js";

export type * from "./types.js";

let initialized = false;
const MAX_SCRATCH_CURVES = 4096;
let cachedBuf: ArrayBufferLike | null = null;
let curveInView: Float64Array | null = null;
let curveOutView: Float64Array | null = null;
let bezier3dInView: Float64Array | null = null;
let bezier3dOutView: Float64Array | null = null;
let instView: Float32Array | null = null;

function refreshViewsIfGrown(): void {
  const mem = wasm_memory() as WebAssembly.Memory;
  if (cachedBuf !== mem.buffer || !curveInView || !curveOutView || !bezier3dInView || !bezier3dOutView || !instView) {
    cachedBuf = mem.buffer;
    curveInView = new Float64Array(cachedBuf, bench_curve_in_ptr(), MAX_SCRATCH_CURVES * 5);
    curveOutView = new Float64Array(cachedBuf, bench_curve_out_ptr(), MAX_SCRATCH_CURVES);
    bezier3dInView = new Float64Array(cachedBuf, bench_bezier3d_in_ptr(), MAX_SCRATCH_CURVES * 13);
    bezier3dOutView = new Float64Array(cachedBuf, bench_bezier3d_out_ptr(), MAX_SCRATCH_CURVES * 3);
    instView = new Float32Array(cachedBuf, bench_instances_ptr(), 160_000);
  }
}

/**
 * Initializes the Tria.rs WebAssembly module asynchronously (browser or bundler).
 * Safe to call multiple times; subsequent calls are no-ops.
 */
export async function initTria(moduleOrPath?: InitInput): Promise<void> {
  if (initialized) return;
  await init(moduleOrPath);
  initialized = true;
}

/**
 * Initializes the Tria.rs WebAssembly module synchronously from compiled bytes or a `WebAssembly.Module`
 * (ideal for Node ESM and zero-overhead test/benchmark runners).
 */
export function initTriaSync(moduleBytes: BufferSource | WebAssembly.Module): void {
  if (initialized) return;
  initSync({ module: moduleBytes });
  initialized = true;
}

/** Returns the compiled Rust `tria-wasm` crate version. */
export function version(): string {
  return tria_wasm_version();
}

/** Verifies WASM math bridge liveness via identity transform. */
export function transformPointIdentity(x: number, y: number, z: number): Float32Array {
  return transform_point_identity(x, y, z);
}

/**
 * Packed 1D CSS cubic-bezier batch evaluator (`[t, x1, y1, x2, y2]` per row -> `N` floats).
 * Uses pre-allocated WASM scratch views refreshed automatically if linear memory grows.
 */
export function sampleCurvesBatch(packedFloat64: Float64Array): Float64Array {
  const count = (packedFloat64.length / 5) | 0;
  if (count > MAX_SCRATCH_CURVES) return sample_curves_batch(packedFloat64);
  refreshViewsIfGrown();
  curveInView!.set(packedFloat64);
  sample_curves_scratch(count);
  return curveOutView!.subarray(0, count);
}

/**
 * Packed 3D cubic Bezier batch evaluator (`[t, p0..p3]` 13 floats per row -> `N * 3` floats).
 * Uses pre-allocated WASM scratch views refreshed automatically if linear memory grows.
 */
export function bezier3dBatch(packedFloat64: Float64Array): Float64Array {
  const count = (packedFloat64.length / 13) | 0;
  if (count > MAX_SCRATCH_CURVES) return bezier3d_batch(packedFloat64);
  refreshViewsIfGrown();
  bezier3dInView!.set(packedFloat64);
  bezier3d_scratch(count);
  return bezier3dOutView!.subarray(0, count * 3);
}

/** Traverses a persistent 10,000-node flat `tria::scene::Scene` inside WASM linear memory. */
export function traverseFlat10k(): number {
  return traverse_flat_10k();
}

/** Traverses a persistent 10,000-node depth-4 hierarchical `tria::scene::Scene` inside WASM linear memory. */
export function traverseHier10k(): number {
  return traverse_hier_10k();
}

/**
 * Updates 10,000 instance transforms in WASM linear memory and copies the resulting
 * `160,000` column-major floats into `outMatrices` in a single memcpy.
 */
export function updateInstances10k(outMatrices: Float32Array, time: number): number {
  const sum = update_instances_10k(time);
  refreshViewsIfGrown();
  const count = Math.min(outMatrices.length, 160_000);
  outMatrices.set(instView!.subarray(0, count));
  return sum;
}

/** Resets the 100,000 WASM-resident SoA particles to their deterministic initial seed. */
export function resetParticles100k(): void {
  reset_particles_100k();
}

/** Steps 100,000 WASM-resident SoA particles by `dt` seconds and returns the Y-position checksum. */
export function stepParticles100k(dt: number): number {
  return step_particles_100k(dt);
}

/** Ergonomic camera controller bound to a WASM-resident `TriaEngine`. */
export class Camera {
  private readonly raw: WasmTriaEngine;
  constructor(raw: WasmTriaEngine) {
    this.raw = raw;
  }

  lookAt(options: CameraOptions): this {
    const { eye, target, fovY = 0.9, near = 0.1, far = 250.0 } = options;
    this.raw.set_camera(
      eye[0],
      eye[1],
      eye[2],
      target[0],
      target[1],
      target[2],
      fovY,
      near,
      far,
    );
    return this;
  }
}

/** Ergonomic PBR material factory bound to a WASM-resident `TriaEngine`. */
export class PhysicalMaterial {
  private readonly raw: WasmTriaEngine;
  constructor(raw: WasmTriaEngine) {
    this.raw = raw;
  }

  create(options: PhysicalMaterialOptions = {}): number {
    const [r, g, b, a] = options.baseColor ?? [1, 1, 1, 1];
    return this.raw.create_material(
      r,
      g,
      b,
      a,
      options.metallic ?? 0.0,
      options.roughness ?? 0.5,
      options.clearcoat ?? 0.0,
      options.iridescence ?? 0.0,
    );
  }

  fromShader(shaderId: number): number {
    return this.raw.create_shader_material(shaderId);
  }
}

/** Lighting, fog, IBL, and CSM controller bound to a WASM-resident `TriaEngine`. */
export class Lights {
  private readonly raw: WasmTriaEngine;
  constructor(raw: WasmTriaEngine) {
    this.raw = raw;
  }

  setSun(direction: Vec3Tuple, color: RgbTuple): this {
    this.raw.set_sun(direction[0], direction[1], direction[2], color[0], color[1], color[2]);
    return this;
  }

  addPoint(options: PointLightOptions): number {
    return this.raw.add_point_light(
      options.position[0],
      options.position[1],
      options.position[2],
      options.color[0],
      options.color[1],
      options.color[2],
      options.intensity,
      options.range,
    );
  }

  addSpot(options: SpotLightOptions): number {
    return this.raw.add_spot_light(
      options.position[0],
      options.position[1],
      options.position[2],
      options.direction[0],
      options.direction[1],
      options.direction[2],
      options.color[0],
      options.color[1],
      options.color[2],
      options.intensity,
      options.range,
      options.innerAngle,
      options.outerAngle,
    );
  }

  setFogExp2(color: RgbTuple, density: number): this {
    this.raw.set_fog_exp2(color[0], color[1], color[2], density);
    return this;
  }

  clearFog(): this {
    this.raw.clear_fog();
    return this;
  }

  enableStudioIbl(intensity = 1.0): this {
    this.raw.enable_studio_ibl(intensity);
    return this;
  }

  enableCsm(cascadeCount = 4, resolution = 1024, maxDistance = 120.0): this {
    this.raw.enable_csm(cascadeCount, resolution, maxDistance);
    return this;
  }
}

/** Scene graph facade keeping all nodes, meshes, and transforms inside Rust/WASM. */
export class Scene {
  private readonly raw: WasmTriaEngine;
  constructor(raw: WasmTriaEngine) {
    this.raw = raw;
  }

  addPrimitive(
    name: string,
    kind: PrimitiveKind,
    materialId: number,
    position: Vec3Tuple = [0, 0, 0],
    scale: Vec3Tuple = [1, 1, 1],
  ): number {
    return this.raw.add_primitive(
      name,
      kind,
      materialId,
      position[0],
      position[1],
      position[2],
      scale[0],
      scale[1],
      scale[2],
    );
  }

  setTransform(
    nodeId: number,
    position: Vec3Tuple,
    rotation: QuatTuple = [0, 0, 0, 1],
    scale: Vec3Tuple = [1, 1, 1],
  ): this {
    this.raw.set_node_transform(
      nodeId,
      position[0],
      position[1],
      position[2],
      rotation[0],
      rotation[1],
      rotation[2],
      rotation[3],
      scale[0],
      scale[1],
      scale[2],
    );
    return this;
  }

  /** Packed batch transform update (`ids.length * 16` column-major floats). */
  updateInstancesBatch(ids: Uint32Array, matrices: Float32Array): number {
    return this.raw.update_instances_batch(ids, matrices);
  }
}

/** Rigid-body physics facade synced with the WASM scene graph. */
export class Physics {
  private readonly raw: WasmTriaEngine;
  constructor(raw: WasmTriaEngine) {
    this.raw = raw;
  }

  addGround(y = 0): number {
    return this.raw.add_physics_ground(y);
  }

  addSphere(nodeId: number, radius: number, mass: number): number {
    return this.raw.add_physics_sphere(nodeId, radius, mass);
  }

  addBox(nodeId: number, halfExtents: Vec3Tuple, mass: number): number {
    return this.raw.add_physics_box(nodeId, halfExtents[0], halfExtents[1], halfExtents[2], mass);
  }

  step(dt: number): number {
    return this.raw.step_physics(dt);
  }
}

/** 3D Gaussian Splatting cloud facade backed by `tria-splats`. */
export class Splats {
  private readonly raw: WasmTriaEngine;
  constructor(raw: WasmTriaEngine) {
    this.raw = raw;
  }

  /** Loads packed splats (`14` floats per splat: `pos3, scale3, quat4, rgba4`). */
  loadPacked(data: Float32Array): number {
    return this.raw.load_splats_packed(data);
  }

  /** Projects and sorts loaded splats using the active camera. */
  project(): number {
    return this.raw.project_splats_batch();
  }
}

/** Deterministic GPU-ready particle system facade backed by `tria-particles`. */
export class Particles {
  private readonly raw: WasmTriaEngine;
  constructor(raw: WasmTriaEngine) {
    this.raw = raw;
  }

  addPreset(preset: ParticlePreset, origin: Vec3Tuple = [0, 0, 0], seed = 2026n): number {
    return this.raw.add_particle_preset(preset, origin[0], origin[1], origin[2], seed);
  }

  stepBatch(dt: number): number {
    return this.raw.step_particles_batch(dt);
  }
}

/** Rust-native WGSL shader graph facade backed by `tria-shader`. */
export class ShaderGraph {
  private readonly raw: WasmTriaEngine;
  constructor(raw: WasmTriaEngine) {
    this.raw = raw;
  }

  compilePreset(preset: ShaderPreset, uniformParams: Float32Array = new Float32Array(0)): number {
    return this.raw.compile_shader_preset(preset, uniformParams);
  }

  getWgsl(shaderId: number): string | undefined {
    return this.raw.get_shader_wgsl(shaderId);
  }
}

/** Post-processing facade (ACES/Reinhard, Bloom, SSAO, FXAA). */
export class PostProcess {
  private readonly raw: WasmTriaEngine;
  constructor(raw: WasmTriaEngine) {
    this.raw = raw;
  }

  setCinematic(enabled: boolean): this {
    this.raw.set_post_process_cinematic(enabled);
    return this;
  }
}

/**
 * High-level TypeScript facade around a stateful WASM-resident `TriaEngine`.
 *
 * All heavy state (`Stage`, `PhysicsWorld`, `ParticleSystem`, `SplatCloud`,
 * `SoftwareFramebuffer`) stays inside Rust/WASM linear memory; JavaScript drives
 * frames via coarse-grained and packed typed-array calls.
 */
export class TriaEngine {
  private readonly raw: WasmTriaEngine;
  public readonly scene: Scene;
  public readonly camera: Camera;
  public readonly materials: PhysicalMaterial;
  public readonly lights: Lights;
  public readonly physics: Physics;
  public readonly splats: Splats;
  public readonly particles: Particles;
  public readonly shaderGraph: ShaderGraph;
  public readonly postProcess: PostProcess;

  constructor(width: number, height: number) {
    this.raw = new WasmTriaEngine(width, height);
    this.scene = new Scene(this.raw);
    this.camera = new Camera(this.raw);
    this.materials = new PhysicalMaterial(this.raw);
    this.lights = new Lights(this.raw);
    this.physics = new Physics(this.raw);
    this.splats = new Splats(this.raw);
    this.particles = new Particles(this.raw);
    this.shaderGraph = new ShaderGraph(this.raw);
    this.postProcess = new PostProcess(this.raw);
  }

  get width(): number {
    return this.raw.width();
  }

  get height(): number {
    return this.raw.height();
  }

  resize(width: number, height: number): this {
    this.raw.resize(width, height);
    return this;
  }

  setClearColor(rgba: RgbaTuple): this {
    this.raw.set_clear_color(rgba[0], rgba[1], rgba[2], rgba[3]);
    return this;
  }

  setTime(seconds: number): this {
    this.raw.set_time(seconds);
    return this;
  }

  /** Renders one frame via the deterministic CPU `SoftwareFramebuffer` and returns RGBA8 bytes. */
  renderCpu(): Uint8Array {
    return this.raw.render_cpu();
  }

  /**
   * Renders one frame and blits pixels directly from WASM linear memory into a
   * browser `HTMLCanvasElement` via `putImageData` without extra JS pixel copies.
   */
  renderToCanvas(canvas: HTMLCanvasElement): void {
    const ptr = this.raw.render_cpu_ptr();
    const w = this.raw.width();
    const h = this.raw.height();
    if (canvas.width !== w) canvas.width = w;
    if (canvas.height !== h) canvas.height = h;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("Failed to acquire 2D blit context");
    const mem = wasm_memory() as WebAssembly.Memory;
    const view = new Uint8ClampedArray(mem.buffer, ptr, w * h * 4);
    const img = new ImageData(new Uint8ClampedArray(view), w, h);
    ctx.putImageData(img, 0, 0);
  }

  /** Raycasts at NDC `(x, y)` in `[-1, 1]` and returns the nearest hit, or `null`. */
  pick(ndcX: number, ndcY: number): PickResult | null {
    const hit = this.raw.pick_ndc(ndcX, ndcY);
    if (hit.length < 7) return null;
    return {
      nodeId: hit[0],
      distance: hit[1],
      position: [hit[2], hit[3], hit[4]],
      uv: [hit[5], hit[6]],
    };
  }

  /** Exports the current scene state as deterministic canonical JSON (`tria::serialize`). */
  exportSceneJson(): string {
    return this.raw.export_scene_json();
  }

  /** Loads a canonical `tria::serialize` JSON scene document into the engine. */
  importSceneJson(json: string): number {
    return this.raw.import_scene_json(json);
  }

  /** Encodes the latest rendered frame into a valid PNG byte buffer. */
  exportPng(): Uint8Array {
    return this.raw.export_png();
  }

  /** Returns live engine telemetry metrics. */
  telemetry(): EngineTelemetry {
    return JSON.parse(this.raw.telemetry_json()) as EngineTelemetry;
  }

  /** Releases the underlying WASM heap allocation. */
  dispose(): void {
    this.raw.free();
  }
}
