/// <reference lib="esnext.disposable" preserve="true" />
import type { TriaEngine as RawEngine } from "../wasm/tria_wasm.js";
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
} from "./types.ts";

/**
 * WebAssembly turns `undefined`, NaN and fractions into some valid looking index, so an id
 * is checked before it gets there.
 */
function checkId(name: string, id: number): number {
  if (!Number.isInteger(id) || id < 0) {
    throw new TypeError(`\`${name}\` is ${String(id)}, expected an id returned by this engine`);
  }
  return id;
}

/** Ergonomic camera controller bound to a WASM-resident `TriaEngine`. */
export class Camera {
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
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
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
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
    return this.raw.create_shader_material(checkId("shaderId", shaderId));
  }
}

/** Lighting, fog, IBL, and CSM controller bound to a WASM-resident `TriaEngine`. */
export class Lights {
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
    this.raw = raw;
  }

  /** Sets the sun. `direction` points from the surface towards it and must not be zero. */
  setSun(direction: Vec3Tuple, color: RgbTuple): this {
    this.raw.set_sun(direction[0], direction[1], direction[2], color[0], color[1], color[2]);
    return this;
  }

  /** Adds a point light. `range` must be greater than 0, the light ends there. */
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

  /** Adds a spot light. The angles are half-angles, `0 <= innerAngle <= outerAngle <= PI`. */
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
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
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
      checkId("materialId", materialId),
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
      checkId("nodeId", nodeId),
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

  /**
   * Packed batch transform update (`ids.length * 16` column-major floats).
   * An unknown id or a singular matrix throws and moves nothing.
   */
  updateInstancesBatch(ids: Uint32Array, matrices: Float32Array): number {
    return this.raw.update_instances_batch(ids, matrices);
  }
}

/** Rigid-body physics facade synced with the WASM scene graph. */
export class Physics {
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
    this.raw = raw;
  }

  addGround(y = 0): number {
    return this.raw.add_physics_ground(y);
  }

  addSphere(nodeId: number, radius: number, mass: number): number {
    return this.raw.add_physics_sphere(checkId("nodeId", nodeId), radius, mass);
  }

  addBox(nodeId: number, halfExtents: Vec3Tuple, mass: number): number {
    return this.raw.add_physics_box(
      checkId("nodeId", nodeId),
      halfExtents[0],
      halfExtents[1],
      halfExtents[2],
      mass,
    );
  }

  step(dt: number): number {
    return this.raw.step_physics(dt);
  }
}

/** 3D Gaussian Splatting cloud facade backed by `tria-splats`. */
export class Splats {
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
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
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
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
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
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
  private readonly raw: RawEngine;
  constructor(raw: RawEngine) {
    this.raw = raw;
  }

  setCinematic(enabled: boolean): this {
    this.raw.set_post_process_cinematic(enabled);
    return this;
  }
}

/**
 * Everything `TriaEngine` offers, independent of the WebAssembly module behind it.
 * Create a `TriaEngine` of `@tria-rs/web` or `@tria-rs/web/gpu` instead.
 *
 * All heavy state (`Stage`, `PhysicsWorld`, `ParticleSystem`, `SplatCloud`,
 * `SoftwareFramebuffer`) stays inside Rust/WASM linear memory; JavaScript drives
 * frames via coarse-grained and packed typed-array calls.
 */
export abstract class EngineBase {
  private readonly raw: RawEngine;
  private readonly memory: () => WebAssembly.Memory;
  public readonly scene: Scene;
  public readonly camera: Camera;
  public readonly materials: PhysicalMaterial;
  public readonly lights: Lights;
  public readonly physics: Physics;
  public readonly splats: Splats;
  public readonly particles: Particles;
  public readonly shaderGraph: ShaderGraph;
  public readonly postProcess: PostProcess;

  protected constructor(raw: RawEngine, memory: () => WebAssembly.Memory) {
    this.raw = raw;
    this.memory = memory;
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
    const view = new Uint8ClampedArray(this.memory().buffer, ptr, w * h * 4);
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

  /**
   * Replaces the scene and camera with a canonical `tria::serialize` JSON document.
   * Ids of earlier nodes, materials and shaders are no longer valid.
   */
  importSceneJson(json: string): number {
    return this.raw.import_scene_json(json);
  }

  /** Encodes the latest CPU render at the current size into a PNG byte buffer. */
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
