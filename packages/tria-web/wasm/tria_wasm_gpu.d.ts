/* tslint:disable */
/* eslint-disable */
/**
 * Returns the semantic version string of the compiled `tria-wasm` package.
 */
export function tria_wasm_version(): string;
/**
 * Exposes the WASM linear memory object so JS/TS wrappers can create zero-copy
 * typed-array views over framebuffers and packed instance buffers.
 */
export function wasm_memory(): any;
/**
 * Evaluates a simple transform round-trip using `tria::math` to verify WASM bridge liveness.
 */
export function transform_point_identity(x: number, y: number, z: number): Float32Array;
/**
 * Prints a panic, which would otherwise be a bare `RuntimeError: unreachable`, or nothing
 * at all while a renderer is being created.
 */
export function report_panics(): void;
/**
 * Packed 1D CSS cubic-bezier batch evaluator (`5` `f64`s per curve: `[t, x1, y1, x2, y2]`).
 *
 * Returns one `f64` per curve with exact IEEE-754 parity against Three.js / `rust-anything`.
 */
export function sample_curves_batch(params: Float64Array): Float64Array;
/**
 * Packed 3D cubic Bezier batch evaluator (`13` `f64`s per curve: `[t, p0..p3]`).
 *
 * Returns `N * 3` `f64`s (`[x, y, z, ...]`).
 */
export function bezier3d_batch(params: Float64Array): Float64Array;
/**
 * Resets the resident 100,000-particle SoA benchmark buffers to deterministic seed `18709`.
 */
export function reset_particles_100k(): void;
/**
 * Traverses a persistent 10,000-node flat `tria::scene::Scene` and returns the sum of world X translations.
 */
export function traverse_flat_10k(): number;
/**
 * Evaluates `count` 3D cubic Bezier points in-place from the resident input scratch buffer
 * into the resident output scratch buffer with zero allocations.
 */
export function bezier3d_scratch(count: number): void;
/**
 * Steps 100,000 WASM-resident SoA particles with gravity, drag, and ground bounce;
 * returns the sum of Y coordinates.
 */
export function step_particles_100k(dt: number): number;
/**
 * Traverses a persistent 10,000-node depth-4 hierarchical `tria::scene::Scene` and returns the sum of world X translations.
 */
export function traverse_hier_10k(): number;
/**
 * Updates all 10,000 instance world matrices inside WASM linear memory using `tria::math::Mat4`
 * and returns the X-translation checksum. Use [`bench_instances_ptr`] for zero-copy readback.
 */
export function update_instances_10k(time: number): number;
/**
 * Returns the byte offset of the resident 10,000-instance `Float32Array` (`160,000` floats)
 * inside WASM linear memory for zero-copy JS `Float32Array` transfer.
 */
export function bench_instances_ptr(): number;
/**
 * Returns the byte offset of the resident `Float64Array` input scratch buffer for 1D curves (`4096 * 5` f64s).
 */
export function bench_curve_in_ptr(): number;
/**
 * Returns the byte offset of the resident `Float64Array` output scratch buffer for 1D curves (`4096` f64s).
 */
export function bench_curve_out_ptr(): number;
/**
 * Evaluates `count` 1D cubic-bezier curves in-place from the resident input scratch buffer
 * into the resident output scratch buffer with zero allocations.
 */
export function sample_curves_scratch(count: number): void;
/**
 * Returns the byte offset of the resident `Float64Array` input scratch buffer for 3D Beziers (`4096 * 13` f64s).
 */
export function bench_bezier3d_in_ptr(): number;
/**
 * Returns the byte offset of the resident `Float64Array` output scratch buffer for 3D Beziers (`4096 * 3` f64s).
 */
export function bench_bezier3d_out_ptr(): number;
/**
 * A canvas with the WebGPU or WebGL2 renderer that draws on it.
 */
export class GpuRenderer {
  private constructor();
  free(): void;
  [Symbol.dispose](): void;
  /**
   * Opens `canvas` with `"webgpu"` or `"webgl2"` and compiles the pipelines.
   *
   * If WebGPU is not usable the canvas is untouched, so the same one can be opened
   * with WebGL2. `shadow_size` 0 disables shadows without cascades.
   */
  static create(canvas: any, backend: string, width: number, height: number, sample_count: number, shadow_size: number): Promise<GpuRenderer>;
  /**
   * Backend and quality tier in words, such as `WebGPU · 4× MSAA`.
   */
  label(): string;
  /**
   * Draws the engine's stage with its camera. The engine takes the size of the canvas.
   *
   * Returns `[instances, triangles, draw calls, shadow draw calls, meshes, textures]`,
   * or an empty vector if the frame was skipped.
   */
  render(engine: TriaEngine): Float64Array;
  /**
   * Resizes the canvas in physical pixels. A zero side pauses drawing.
   */
  resize(width: number, height: number): void;
}
/**
 * Stateful Rust/WASM 3D engine instance keeping all scene, physics, particle,
 * splat, shader, and software rasterizer state inside WASM linear memory.
 */
export class TriaEngine {
  free(): void;
  [Symbol.dispose](): void;
  /**
   * Enables Cascaded Shadow Maps with 1 to 4 cascades of at least 16 texels.
   */
  enable_csm(cascade_count: number, resolution: number, max_distance: number): void;
  /**
   * Encodes the latest CPU render into a standards-compliant PNG byte buffer.
   */
  export_png(): Uint8Array;
  /**
   * Extracts a frame and renders it via the deterministic CPU `SoftwareFramebuffer`,
   * returning tightly packed RGBA8 bytes (`width * height * 4`).
   */
  render_cpu(): Uint8Array;
  /**
   * Updates the perspective camera pose and projection.
   */
  set_camera(eye_x: number, eye_y: number, eye_z: number, target_x: number, target_y: number, target_z: number, fov_y: number, near: number, far: number): void;
  /**
   * Enables exponential-squared atmospheric fog.
   */
  set_fog_exp2(r: number, g: number, b: number, density: number): void;
  /**
   * Advances physics simulation by `dt` seconds and syncs body transforms to linked scene nodes.
   */
  step_physics(dt: number): number;
  /**
   * Adds a procedural primitive mesh node to the scene and returns its compact node index.
   */
  add_primitive(name: string, kind: string, material_id: number, tx: number, ty: number, tz: number, sx: number, sy: number, sz: number): number;
  /**
   * Appends a spotlight and returns its index. The angles are half-angles in radians,
   * `0 <= inner <= outer <= PI`.
   */
  add_spot_light(px: number, py: number, pz: number, dx: number, dy: number, dz: number, r: number, g: number, b: number, intensity: number, range: number, inner_angle: number, outer_angle: number): number;
  /**
   * Renders a frame and returns the WASM linear memory pointer to the internal RGBA8 pixels
   * for zero-copy `Uint8ClampedArray` blitting.
   */
  render_cpu_ptr(): number;
  /**
   * Returns a JSON telemetry snapshot of live engine statistics.
   */
  telemetry_json(): string;
  /**
   * Binds a dynamic box rigid body to an existing scene node. Mass 0 makes it immovable.
   */
  add_physics_box(node_idx: number, hx: number, hy: number, hz: number, mass: number): number;
  /**
   * Appends a point light and returns its index.
   */
  add_point_light(x: number, y: number, z: number, r: number, g: number, b: number, intensity: number, range: number): number;
  /**
   * Registers a physical PBR material and returns its compact handle index.
   */
  create_material(r: number, g: number, b: number, a: number, metallic: number, roughness: number, clearcoat: number, iridescence: number): number;
  /**
   * Returns the compiled WGSL text for a registered shader handle index.
   */
  get_shader_wgsl(shader_id: number): string | undefined;
  /**
   * Sets the linear RGBA background clear color. Finite values are clamped to `[0, 1]`.
   */
  set_clear_color(r: number, g: number, b: number, a: number): void;
  /**
   * Enables procedural studio Image-Based Lighting.
   */
  enable_studio_ibl(intensity: number): void;
  /**
   * Exports the current scene state as deterministic canonical JSON via `tria::serialize`.
   */
  export_scene_json(): string;
  /**
   * Replaces the current stage and camera from a canonical `tria::serialize` JSON document.
   * The camera keeps the aspect ratio of this viewport.
   */
  import_scene_json(json: string): number;
  /**
   * Adds a static horizontal ground plane at `y` to the physics world.
   */
  add_physics_ground(y: number): number;
  /**
   * Binds a dynamic sphere rigid body to an existing scene node. Mass 0 makes it immovable.
   */
  add_physics_sphere(node_idx: number, radius: number, mass: number): number;
  /**
   * Loads packed 3D Gaussian splats (`14` floats per splat: `pos3, scale3, quat4, rgba4`).
   */
  load_splats_packed(data: Float32Array): number;
  /**
   * Sets the local TRS transform of a node by compact node index.
   */
  set_node_transform(node_idx: number, tx: number, ty: number, tz: number, rx: number, ry: number, rz: number, rw: number, sx: number, sy: number, sz: number): void;
  /**
   * Spawns a deterministic particle emitter preset (`"sparks"`, `"fire"`, `"smoke"`, `"snow"`, `"fountain"`).
   */
  add_particle_preset(preset: string, x: number, y: number, z: number, seed: bigint): number;
  /**
   * Projects and depth-sorts loaded Gaussian splats into `Stage::splat_batches`.
   */
  project_splats_batch(): number;
  /**
   * Steps all resident particle emitters by `dt`, updates `Stage::particle_batches`,
   * and returns total active particles across all emitters.
   */
  step_particles_batch(dt: number): number;
  /**
   * Compiles a built-in `tria-shader` preset (`"hologram"`, `"marble"`, `"toon"`, `"water"`,
   * `"dissolve"`, `"iridescent_plasma"`, `"displaced_waves"`) to WGSL and registers it on the stage.
   * `params` holds up to 16 uniform values, the rest are zero.
   */
  compile_shader_preset(preset: string, params: Float32Array): number;
  /**
   * Creates a material backed by a registered custom shader handle index.
   */
  create_shader_material(shader_id: number): number;
  /**
   * Packed batch transform update: `ids[i]` receives column-major `Mat4` from `matrices[i*16..i*16+16]`.
   * An unknown id or a matrix that is not translation, rotation and scale changes nothing.
   */
  update_instances_batch(ids: Uint32Array, matrices: Float32Array): number;
  /**
   * Switches between default Reinhard and cinematic (ACES + Bloom + SSAO + FXAA) post-processing.
   */
  set_post_process_cinematic(enabled: boolean): void;
  /**
   * Creates a new engine with a `width x height` viewport.
   */
  constructor(width: number, height: number);
  /**
   * Current viewport width in pixels.
   */
  width(): number;
  /**
   * Current viewport height in pixels.
   */
  height(): number;
  /**
   * Resizes the viewport and updates the camera aspect ratio.
   */
  resize(width: number, height: number): void;
  /**
   * Configures the primary directional sun light. The direction points from the surface
   * towards the sun and must not be zero.
   */
  set_sun(dx: number, dy: number, dz: number, r: number, g: number, b: number): void;
  /**
   * Performs raycast picking at NDC coordinates `(ndc_x, ndc_y)` in `[-1, 1]`.
   *
   * Returns `[node_idx, distance, hit_x, hit_y, hit_z, u, v]` on hit, or an empty vector on miss.
   */
  pick_ndc(ndc_x: number, ndc_y: number): Float32Array;
  /**
   * Sets elapsed scene time in seconds for animated shaders.
   */
  set_time(seconds: number): void;
  /**
   * Disables atmospheric fog.
   */
  clear_fog(): void;
}

export type InitInput = RequestInfo | URL | Response | BufferSource | WebAssembly.Module;

export interface InitOutput {
  readonly memory: WebAssembly.Memory;
  readonly __wbg_gpurenderer_free: (a: number, b: number) => void;
  readonly __wbg_triaengine_free: (a: number, b: number) => void;
  readonly bench_bezier3d_in_ptr: () => number;
  readonly bench_bezier3d_out_ptr: () => number;
  readonly bench_curve_in_ptr: () => number;
  readonly bench_curve_out_ptr: () => number;
  readonly bench_instances_ptr: () => number;
  readonly bezier3d_batch: (a: number, b: number, c: number) => void;
  readonly bezier3d_scratch: (a: number) => void;
  readonly gpurenderer_create: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => number;
  readonly gpurenderer_label: (a: number, b: number) => void;
  readonly gpurenderer_render: (a: number, b: number, c: number) => void;
  readonly gpurenderer_resize: (a: number, b: number, c: number, d: number) => void;
  readonly report_panics: () => void;
  readonly reset_particles_100k: () => void;
  readonly sample_curves_batch: (a: number, b: number, c: number) => void;
  readonly sample_curves_scratch: (a: number) => void;
  readonly step_particles_100k: (a: number) => number;
  readonly transform_point_identity: (a: number, b: number, c: number, d: number) => void;
  readonly tria_wasm_version: (a: number) => void;
  readonly triaengine_add_particle_preset: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: bigint) => void;
  readonly triaengine_add_physics_box: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => void;
  readonly triaengine_add_physics_ground: (a: number, b: number, c: number) => void;
  readonly triaengine_add_physics_sphere: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_add_point_light: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number) => void;
  readonly triaengine_add_primitive: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number, k: number, l: number, m: number) => void;
  readonly triaengine_add_spot_light: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number, k: number, l: number, m: number, n: number, o: number) => void;
  readonly triaengine_clear_fog: (a: number) => void;
  readonly triaengine_compile_shader_preset: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_create_material: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number) => void;
  readonly triaengine_create_shader_material: (a: number, b: number, c: number) => void;
  readonly triaengine_enable_csm: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_enable_studio_ibl: (a: number, b: number, c: number) => void;
  readonly triaengine_export_png: (a: number, b: number) => void;
  readonly triaengine_export_scene_json: (a: number, b: number) => void;
  readonly triaengine_get_shader_wgsl: (a: number, b: number, c: number) => void;
  readonly triaengine_height: (a: number) => number;
  readonly triaengine_import_scene_json: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_load_splats_packed: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_new: (a: number, b: number, c: number) => void;
  readonly triaengine_pick_ndc: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_project_splats_batch: (a: number, b: number) => void;
  readonly triaengine_render_cpu: (a: number, b: number) => void;
  readonly triaengine_render_cpu_ptr: (a: number, b: number) => void;
  readonly triaengine_resize: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_set_camera: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number, k: number) => void;
  readonly triaengine_set_clear_color: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_set_fog_exp2: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_set_node_transform: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number, k: number, l: number, m: number) => void;
  readonly triaengine_set_post_process_cinematic: (a: number, b: number) => void;
  readonly triaengine_set_sun: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number) => void;
  readonly triaengine_set_time: (a: number, b: number, c: number) => void;
  readonly triaengine_step_particles_batch: (a: number, b: number, c: number) => void;
  readonly triaengine_step_physics: (a: number, b: number, c: number) => void;
  readonly triaengine_telemetry_json: (a: number, b: number) => void;
  readonly triaengine_update_instances_batch: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_width: (a: number) => number;
  readonly update_instances_10k: (a: number) => number;
  readonly wasm_memory: () => number;
  readonly traverse_flat_10k: () => number;
  readonly traverse_hier_10k: () => number;
  readonly __wasm_bindgen_func_elem_1273: (a: number, b: number, c: number) => void;
  readonly __wasm_bindgen_func_elem_1185: (a: number, b: number) => void;
  readonly __wasm_bindgen_func_elem_2147: (a: number, b: number, c: number) => void;
  readonly __wasm_bindgen_func_elem_2138: (a: number, b: number) => void;
  readonly __wasm_bindgen_func_elem_7706: (a: number, b: number, c: number, d: number) => void;
  readonly __wbindgen_export: (a: number, b: number) => number;
  readonly __wbindgen_export2: (a: number, b: number, c: number, d: number) => number;
  readonly __wbindgen_export3: (a: number) => void;
  readonly __wbindgen_add_to_stack_pointer: (a: number) => number;
  readonly __wbindgen_export4: (a: number, b: number, c: number) => void;
  readonly __wbindgen_start: () => void;
}

export type SyncInitInput = BufferSource | WebAssembly.Module;
/**
* Instantiates the given `module`, which can either be bytes or
* a precompiled `WebAssembly.Module`.
*
* @param {{ module: SyncInitInput }} module - Passing `SyncInitInput` directly is deprecated.
*
* @returns {InitOutput}
*/
export function initSync(module: { module: SyncInitInput } | SyncInitInput): InitOutput;

/**
* If `module_or_path` is {RequestInfo} or {URL}, makes a request and
* for everything else, calls `WebAssembly.instantiate` directly.
*
* @param {{ module_or_path: InitInput | Promise<InitInput> }} module_or_path - Passing `InitInput` directly is deprecated.
*
* @returns {Promise<InitOutput>}
*/
export default function __wbg_init (module_or_path?: { module_or_path: InitInput | Promise<InitInput> } | InitInput | Promise<InitInput>): Promise<InitOutput>;
