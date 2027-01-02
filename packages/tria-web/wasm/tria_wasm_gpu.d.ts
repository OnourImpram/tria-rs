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
export function wasm_memory(): WebAssembly.Memory;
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
   * with WebGL2. `shadow_size` 0 draws no shadow for scenes without cascades.
   * Positive `shadow_size` values below 16 use 16 texels.
   */
  static create(canvas: HTMLCanvasElement | OffscreenCanvas, backend: string, width: number, height: number, sample_count: number, shadow_size: number): Promise<GpuRenderer>;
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
   * Changes the named image effects, all of them or, on an error, none.
   *
   * `names` is separated by commas and `values` holds the numbers of each in turn.
   */
  set_post_process(names: string, values: Float64Array): void;
  /**
   * Selects a node with everything below it, or takes it out of the selection. Selected
   * nodes get an outline.
   */
  set_node_selected(id: number, selected: boolean): void;
  /**
   * Numbers of the named image effects, in the form that `set_post_process` takes.
   */
  post_process_values(names: string): Float64Array;
  /**
   * Nodes with exactly this name at or below `under`, or in the whole scene, in the order
   * of the tree. All nodes without a name.
   */
  find_nodes(name?: string | null, under?: number | null): Uint32Array;
  /**
   * Column-major matrix from the space of a node to the world.
   */
  node_world(id: number): Float32Array;
  /**
   * Geometric selection at the center of a viewport pixel (top-left origin).
   *
   * Returns `[node id, primitive tag, ordinal, depth, x, y, z, u, v]` or
   * an empty list. Tag 0 is a mesh triangle, tag 1 a viewport-expanded
   * triangle of a styled line or sprite. Ignores alpha and custom shader
   * displacement; does not cover unstyled lines/points, splats or particles.
   */
  pick_pixel(x: number, y: number): Float64Array;
  /**
   * Node above `id`, if any.
   */
  node_parent(id: number): number | undefined;
  /**
   * Position, rotation as `[x, y, z, w]` and scale of a node within its parent.
   */
  node_values(id: number): Float32Array;
  /**
   * Removes a node with everything below it and returns how many nodes that were.
   *
   * Lights and physics bodies that belong to them go too. The root of a loaded model also
   * frees what the model brought, unless something else shows it.
   */
  remove_node(id: number): number;
  /**
   * Whether a node is switched on, independently of its draw-layer masks.
   */
  node_visible(id: number): boolean;
  /**
   * Bounded world-radius geometric query of retained unstyled indexed line
   * segments and point occurrences. Does not draw or advance frame history.
   *
   * Returns an empty array or exactly 14 numbers: node id, retained draw
   * ordinal, primitive tag, source ordinal, first vertex, second vertex,
   * source fraction, ray distance, separation, world x/y/z, source u/v.
   * Tag 0 is a point (second vertex and fraction are reserved zero);
   * tag 1 is a line in original ordered endpoint order.
   */
  pick_raw_ray(origin: Float32Array, direction: Float32Array, radius: number, near: number, far: number): Float64Array;
  /**
   * `[min x, y, z, max x, y, z]` in the world of a node with everything below it, or of the
   * scene. Hidden nodes count. Empty if there is no mesh.
   */
  world_bounds(id?: number | null): Float32Array;
  /**
   * Nodes directly below `id`, or at the top without one.
   */
  node_children(id?: number | null): Uint32Array;
  /**
   * Where a world point is in the picture: `[x, y, depth]` in pixels from the top left and
   * clip depth from 0 to 1. Empty for a point beside or behind the camera plane.
   */
  project_point(x: number, y: number, z: number): Float32Array;
  /**
   * Shows one mesh at a node in place of what it showed, detaching the old
   * mesh's skin and morph animation bindings (not the node's transform).
   */
  set_node_mesh(id: number, geometry: number, material: number): void;
  /**
   * Renames a node.
   */
  set_node_name(id: number, name: string): void;
  /**
   * Rotation `[x, y, z, w]` of three angles in radians, as three.js reads them.
   */
  euler_rotation(x: number, y: number, z: number, order: string): Float32Array;
  /**
   * Ids of the materials that a node shows, one for each part.
   */
  node_materials(id: number): Uint32Array;
  /**
   * Returns one nearest double-sided geometric triangle hit per retained
   * draw, ordered by nonnegative world-ray distance, then retained draw
   * ordinal. Different attachments of the same node remain separate.
   * The caller supplies a world ray and a retained draw limit (1..=4096).
   * The limit counts every retained draw (including non-triangles); excess
   * rejects the query before building the complete validated frame picker,
   * not after truncating results. It is not a scene extraction budget.
   * No camera culling, alpha/occlusion or custom displacement is evaluated.
   * Does not render or advance frame history.
   *
   * The flat packet contains nine numbers per hit: node id, retained draw
   * ordinal, distance, world x/y/z, source u/v, original triangle ordinal.
   */
  pick_draw_hits(origin: Float32Array, direction: Float32Array, max_draws: number): Float64Array;
  /**
   * Resizes a node within its parent.
   */
  set_node_scale(id: number, x: number, y: number, z: number): void;
  /**
   * Ids of the geometries that a node shows, one for each part.
   */
  node_geometries(id: number): Uint32Array;
  /**
   * Moves a node below another one, or to the top. With `keep_world` it stays where it is.
   */
  set_node_parent(id: number, parent: number | null | undefined, keep_world: boolean): void;
  /**
   * Inverse of an unjittered projected point at continuous physical viewport
   * pixels (top-left origin), with explicit WebGPU clip depth in `[0, 1]`.
   * Finite offscreen coordinates are allowed. Uses the active perspective or
   * orthographic camera; unrepresentable homogeneous inverses return an error.
   * This query does not render, pose the scene or advance frame history.
   */
  unproject_point(x: number, y: number, depth: number): Float32Array;
  /**
   * Lets the meshes of a node and of everything below it cast and receive shadows, or not.
   * `None` keeps a setting.
   */
  set_node_shadows(id: number, cast?: boolean | null, receive?: boolean | null): void;
  /**
   * Shows or hides a node with everything below it.
   */
  set_node_visible(id: number, visible: boolean): void;
  /**
   * Whether the mesh of a node casts shadows.
   */
  node_casts_shadow(id: number): boolean;
  /**
   * Gives every part of a node this material.
   */
  set_node_material(id: number, material: number): void;
  /**
   * Moves a node within its parent.
   */
  set_node_position(id: number, x: number, y: number, z: number): void;
  /**
   * Turns a node within its parent.
   */
  set_node_rotation(id: number, x: number, y: number, z: number, w: number): void;
  /**
   * Owned reverse-use rows `[node id, part index, layer mask]` for one
   * registered geometry (kind 0) or material (kind 1), by handle identity.
   *
   * Both explicit limits are 0..=65536 and count all live registered nodes
   * and authored parts, including nonmatches, hidden and inactive nodes.
   * Missing or stale selected resources, inconsistent node registrations,
   * stale matching counterparts and exceeded limits fail as a whole.
   * This does not evaluate visibility, pose, transforms or rendering.
   */
  resource_node_uses(kind: number, id: number, max_nodes: number, max_parts: number): Uint32Array;
  /**
   * Converts a local point through the current authored world transform.
   * Returns an owned finite position. A singular forward transform can
   * collapse axes and remains valid when the resulting point is finite.
   */
  node_local_to_world(id: number, point: Float32Array): Float32Array;
  /**
   * Converts a world point through the inverse current authored transform.
   * Numerically singular or unrepresentable inverses and nonfinite results
   * are errors. This does not change or render the scene.
   */
  node_world_to_local(id: number, point: Float32Array): Float32Array;
  /**
   * Whether shadows darken the mesh of a node.
   */
  node_receives_shadow(id: number): boolean;
  /**
   * One-off geometric query of retained unstyled indexed PointList draws at
   * an integer physical viewport pixel, measured from the top left.
   * Uses the current posed frame and the unjittered CPU raw-point raster
   * convention. Nearest depth wins, with original draw/occurrence ties.
   * This is not a framebuffer visibility, alpha, world-radius or styled
   * primitive query and does not render or advance frame history.
   *
   * Returns an empty list or ten numbers: live node id, retained draw
   * ordinal, original index occurrence, source vertex index, depth in
   * [0, 1), posed world x/y/z and source u/v before material transforms.
   */
  pick_raw_point_pixel(x: number, y: number): Float64Array;
  /**
   * Rebinds one zero-based static triangular attachment to an existing mesh.
   *
   * The current and replacement attachment must be triangle lists. No
   * binding at this node may use skinning or morph targets/weights. Other
   * parts, materials, render layers, hierarchy and resource ownership stay
   * unchanged. The selected material must accept the replacement's UVs.
   */
  set_node_geometry_at(id: number, part_index: number, geometry: number): void;
  /**
   * Gives one zero-based attachment of a mesh node another material.
   *
   * Leaves every other attachment, skin palette, morph driver, layer,
   * geometry and owned resource in place.
   */
  set_node_material_at(id: number, part_index: number, material: number): void;
  /**
   * Owned draw-layer masks in attachment order. A live group has no masks.
   */
  node_draw_layer_masks(id: number): Uint32Array;
  /**
   * Reads selected authored local transforms, without resolving world matrices.
   *
   * The explicit payload limit is 0..=16 MiB, with 44 bytes per record;
   * the fixed eight-byte header and transport allocations are additional.
   * The owned packet contains BTS1, the record count, then the public ID
   * and ten exact f32 words (position xyz, quaternion xyzw, scale xyz)
   * for each requested ID in order, including duplicates. Empty requests
   * return only the header. No scene state, animation or pose is changed.
   */
  node_transforms_batch(ids: Uint32Array, max_bytes: number): Uint32Array;
  /**
   * Checked authored world-space edit, without reparenting or rendering.
   * The matrix has exactly sixteen finite column-major f32 values with an
   * affine bottom row. The explicit 1..=16384 limit covers current ancestors
   * and the selected subtree; hidden descendants are included. Validates
   * the represented local TRS and every affected old and new authored
   * world before a single scene edit. Exact current world is a checked no-op.
   */
  set_node_world_matrix(id: number, matrix: Float32Array, max_visited: number): void;
  /**
   * The current stage-wide active draw-layer mask.
   */
  active_draw_layer_mask(): number;
  /**
   * Supplements the nearest geometric triangle per retained draw with
   * original stored vertex indices and weights on the current posed triangle.
   * Uses the same unculled frame and explicit 1..=4096 retained-draw budget
   * as [`Self::pick_draw_hits`]. Does not render or advance frame history.
   *
   * Each hit contains 15 numbers: the original nine draw-hit fields,
   * three index-buffer vertex indices and three corresponding barycentric
   * weights. An empty packet is a miss, not coverage of every triangle.
   */
  pick_draw_surface_hits(origin: Float32Array, direction: Float32Array, max_draws: number): Float64Array;
  /**
   * Captures owned authored hierarchy rows as the bounded little-endian THS1 packet.
   *
   * Header: magic THS1, row count, UTF-8 name-table byte count, visited
   * count. Each 124-byte row has ID, actual parent or zero, flags (parent
   * present, local visible, inherited visible), name offset and byte length,
   * ten local TRS and sixteen column-major world f32 values. The final name
   * table is contiguous, in row order. Zero is a valid registered node ID.
   * Visit limits are 1..=16384; byte limits are 16..=16777216, including the
   * header. Hidden nodes and outside ancestors count, but the latter are
   * not returned. No pose, rendering or authoring state is changed.
   */
  node_hierarchy_snapshot(max_visited: number, max_bytes: number, under?: number | null): Uint8Array;
  /**
   * Returns owned authored visibility rows in root/child preorder, including
   * hidden descendants and nodes outside the camera or active draw layers.
   *
   * Rows contain [id, has_parent, parent_or_zero, local, effective] (five
   * unsigned words). A root has no parent; zero is a valid node ID.
   * The explicit 1..=16384 limit counts every selected node and ancestors
   * outside a selected subtree. Invalid or inconsistently registered nodes,
   * or a selection exceeding that limit, fail without a partial result.
   * Does not resolve transforms, pose or render the scene.
   */
  node_visibility_snapshot(max_visited: number, under?: number | null): Uint32Array;
  /**
   * Sets the draw-layer mask of every current attachment on one live mesh
   * node. Does not change authored visibility, descendants or resources.
   * A group with no attachments is an error.
   */
  set_node_draw_layer_mask(id: number, mask: number): void;
  /**
   * Atomically replaces one zero-based static triangular attachment's
   * geometry, material and unsigned draw-layer mask.
   *
   * The explicit part limit is 1..=4096 and bounds the complete current
   * attachment list. Selected meshes must be triangle lists; no attachment
   * on this node may carry skinning or morph targets/weights. All current
   * handles must be live, and the final material must accept the replacement
   * mesh's UVs. A fully validated equal tuple is a no-op.
   * No other attachment, node state or resource ownership changes.
   */
  replace_node_part_binding(id: number, part_index: number, geometry: number, material: number, mask: number, max_parts: number): void;
  /**
   * Converts an authored local normal with the inverse-transpose world linear basis.
   * Returns an owned unit normal; translation is ignored, reflections and shear
   * are preserved. Rejects singular or unrepresentable linear inverses.
   */
  node_local_normal_to_world(id: number, normal: Float32Array): Float32Array;
  /**
   * Converts a world normal to the current authored local space with the
   * transposed world linear basis. Shares the same checked linear inverse
   * admission as the forward conversion. Does not change or render the scene.
   */
  node_world_normal_to_local(id: number, normal: Float32Array): Float32Array;
  /**
   * Atomically replaces a nonempty subset of one live node's authored
   * attachments: [part index, geometry id, material id, layer mask] per row.
   *
   * The explicit 1..=4096 part limit bounds both the complete current list
   * and the number of replacement rows. Indices may be unsorted, but must
   * be unique. All current and replacement resources must be live, uniquely
   * registered handles. Selected meshes before and after must be static
   * triangle lists; no binding on the node may have skin or morph data.
   * Final materials must accept their replacement meshes' UVs.
   * All validation precedes any edit; equal tuples are a no-op.
   */
  replace_node_part_bindings(id: number, replacements: Uint32Array, max_parts: number): void;
  /**
   * Sets the stage-wide active draw-layer mask. Draw attachments participate
   * when their mask intersects this one, subject to authored visibility.
   * All bits are active by default. This is not camera-specific.
   */
  set_active_draw_layer_mask(mask: number): void;
  /**
   * Duplicates the authored unskinned subtree under `parent`, or at the top.
   * Returns flattened original/new JS node ID pairs in original preorder.
   * Mesh/material/shader resources stay shared; local pose and current morph
   * weights are copied independently. External model playback, physics,
   * lights, selection and other node-keyed attachments are not duplicated.
   * The full ID bridge is preflighted before the native scene transaction.
   */
  duplicate_unskinned_subtree(source: number, parent?: number | null): Uint32Array;
  /**
   * One owned, ordered packet of a live node's authored draw attachments:
   * `[part index, geometry id, material id, layer mask]` per part.
   *
   * The explicit limits are 1..=4096 parts and 1..=65536 live geometry plus
   * material registrations. A group returns no rows without scanning resources.
   * Missing, ambiguous or stale selected resources fail without partial output.
   * Visibility, pose, active masks and rendering are not evaluated.
   */
  node_part_bindings_snapshot(id: number, max_parts: number, max_resources: number): Uint32Array;
  /**
   * Sets the layer mask of one zero-based draw attachment on a live mesh
   * node. Preserves the order and all other fields of every attachment,
   * including skin and morph bindings, as well as authored visibility.
   * Invalid indices or stale mesh/material handles anywhere on this node
   * fail atomically, including when the selected mask is unchanged.
   */
  set_node_draw_layer_mask_at(id: number, part_index: number, mask: number): void;
  /**
   * Converts an authored local direction through its world linear basis.
   * Returns an owned unit vector; ignores translation, preserves reflection
   * and shear, and allows singular forward bases only for nonzero results.
   */
  node_local_direction_to_world(id: number, direction: Float32Array): Float32Array;
  /**
   * Converts a world direction through the inverse authored linear basis.
   * Rejects singular or unrepresentable linear inverses and zero/nonfinite
   * directions. Returns an owned unit vector without changing or rendering.
   */
  node_world_direction_to_local(id: number, direction: Float32Array): Float32Array;
  /**
   * Atomically moves disjoint selected subtrees beneath one existing parent
   * (or to roots), preserving their current world transforms within the
   * native represented-matrix tolerance. Empty selections are no-ops.
   * Native validation happens before any graph edit or transform change.
   */
  reparent_many_preserving_world(ids: Uint32Array, parent?: number | null): void;
  /**
   * Adds a node below `parent`, or at the top, and returns its id.
   *
   * Without a geometry it is a group. `trs` holds position, rotation as `[x, y, z, w]` and
   * scale.
   */
  add_node(name: string, parent: number | null | undefined, geometry: number | null | undefined, material: number | null | undefined, trs: Float32Array, visible: boolean): number;
  /**
   * Casts a ray through normalized device coordinates, -1 to 1 with y up.
   *
   * Returns `[node id, distance, x, y, z, u, v, triangle]` of the nearest surface, as drawn
   * with skins and morph targets, or an empty list.
   */
  pick_ndc(ndc_x: number, ndc_y: number): Float64Array;
  /**
   * Name of a node.
   */
  node_name(id: number): string;
  /**
   * Parses one bounded ordinary PCD v0.7 file into a new independent static
   * point geometry. Native ASCII, little-endian binary and field-major LZF
   * decoding retain the admitted order and attributes. No node, material,
   * URL or Gaussian-splat resource is created.
   */
  import_pcd(bytes: Uint8Array): number;
  /**
   * Parses caller-owned ordinary ASCII or binary PLY into a new independent
   * static geometry with the fixed bounded import profile. This does not
   * load Gaussian splats or create a node, material or external resource.
   */
  import_ply(bytes: Uint8Array): number;
  /**
   * Parses one caller-owned binary or ASCII STL file into an independent
   * static geometry. Source bytes are limited to 8 MiB; the parser's own
   * geometry admission remains in force. No node or material is created.
   */
  import_stl(bytes: Uint8Array): number;
  /**
   * Parses one bounded single-model MagicaVoxel VOX v150 or v200 file into
   * independent local geometry containing only exposed unit faces and opaque
   * palette colors. No node, material, URL or scene graph is created.
   */
  import_vox(bytes: Uint8Array): number;
  /**
   * Parses one bounded ordinary legacy ASCII or big-endian binary VTK
   * indexed triangular POLYDATA file into new independent static geometry.
   * Finite represented positions, ordered triangle indices and supported
   * authored normals/colors are retained. No node, material or URL is created.
   */
  import_vtk(bytes: Uint8Array): number;
  /**
   * Parses one bounded ordinary headerless ASCII XYZ or XYZRGB file into
   * a new independent static point geometry. Finite represented positions,
   * point order and optional opaque sRGB-byte colors are retained; no
   * node, material, URL or Gaussian-splat resource is created.
   */
  import_xyz(bytes: Uint8Array): number;
  /**
   * `[vertices, indices, min x, y, z, max x, y, z]` of a mesh. The box is missing when it
   * has no vertices.
   */
  geometry_info(id: number): Float64Array;
  /**
   * Creates an independent static geometry ID with the same stored mesh.
   * Initially shares the immutable allocation; later stream updates replace
   * only the chosen handle. Skin and morph streams are not cloned.
   */
  clone_geometry(id: number): number;
  /**
   * Derives independent local-space border and crease lines from a triangle mesh.
   * Uses its stored base positions, not a posed instance. The angle is in radians.
   */
  geometry_edges(id: number, angle_radians: number): number;
  /**
   * Adds a mesh from flat lists and returns its id. Missing normals of triangles are
   * computed, missing indices count up from 0.
   */
  create_geometry(positions: Float32Array, indices?: Uint32Array | null, normals?: Float32Array | null, uvs?: Float32Array | null, uvs1?: Float32Array | null, colors?: Float32Array | null, tangents?: Float32Array | null, topology_name?: string | null): number;
  /**
   * Frees a mesh. It must not be in use.
   */
  remove_geometry(id: number): void;
  /**
   * Replaces the given streams of a mesh. All nodes that show it change.
   */
  update_geometry(id: number, positions?: Float32Array | null, indices?: Uint32Array | null, normals?: Float32Array | null, uvs?: Float32Array | null, uvs1?: Float32Array | null, colors?: Float32Array | null, tangents?: Float32Array | null, topology_name?: string | null): void;
  /**
   * Id of a built-in shape. All nodes with the same shape share it.
   */
  primitive_geometry(kind: string): number;
  /**
   * Copies one stored nonempty static local mesh as owned UTF-8 OBJ.
   * The whole file fits max_bytes, at most 8 MiB, with 250,000 stored vertices
   * and 750,000 index items. Ordered triangle, line and point topology uses
   * the existing raw OBJ records; unsupported extra streams or nonopaque
   * colors are rejected. No scene, transform, render or geometry changes.
   */
  export_geometry_obj(id: number, max_bytes: number): Uint8Array;
  /**
   * Copies one stored static local identity-indexed point cloud as owned ordinary
   * little-endian binary PCD. Complete file at most max_bytes and 8 MiB, with
   * 250,000 stored points. Explicit finite position/normal words, optional
   * exactly representable opaque sRGB8 colors, and bitwise zero UVs only.
   * No geometry, scene, material, transform, or ID mutation.
   */
  export_geometry_pcd(id: number, max_bytes: number): Uint8Array;
  /**
   * Copies one stored ordinary static local mesh as bounded binary little-endian PLY.
   * The whole file is limited to max_bytes, at most 8 MiB, and the regular
   * import vertex/index limits. Unsupported topology or streams are rejected.
   * No scene, transform, material, rendering or geometry allocation changes.
   */
  export_geometry_ply(id: number, max_bytes: number): Uint8Array;
  /**
   * Copies one stored nonempty static local triangle mesh as owned binary STL.
   * The whole file fits max_bytes, at most 8 MiB, and 250,000 stored vertices.
   * Facet normals are geometric; primary UVs and authored normals are not stored.
   * Extra attribute streams are rejected. No scene, transform or render changes.
   */
  export_geometry_stl(id: number, max_bytes: number): Uint8Array;
  /**
   * Builds independent static typography from bounded, caller-owned simple
   * TrueType glyf outlines. No node or material is created. Numeric options
   * are size, depth, reserved zero bevel size, reserved zero bevel segments.
   * The maxBytes cap covers the complete represented static mesh payload.
   */
  create_text_geometry(font: Uint8Array, text: string, options: Float64Array, max_bytes: number): number;
  /**
   * Copies an arbitrary interval of authored stored index items as owned u32 words.
   * Packet: topology, vertex count, total index count, first index, selected count,
   * followed by the selected stored indices. The explicit cap covers the selected
   * payload only (not the five-word header), at most 64 MiB. No pose or GPU reads.
   */
  geometry_index_range(id: number, first_index: number, index_count: number, max_bytes: number): Uint32Array;
  /**
   * Bakes a finite, invertible column-major affine matrix into a new static
   * local geometry. Preserves represented streams and the source's normal
   * update policy. The stored payload (including hidden UV0) must fit the
   * caller's byte budget, at most 64 MiB; transport memory is additional.
   */
  transformed_geometry(id: number, matrix: Float32Array, max_bytes: number): number;
  /**
   * Copies a stored mesh's local position and index streams in one native read.
   * The little-endian packet starts with topology, vertex count and index count (u32),
   * followed by xyz f32 values and u32 indices. `max_bytes` bounds their combined payload
   * (excluding the header) to at most 64 MiB before allocation.
   */
  geometry_mesh_snapshot(id: number, max_bytes: number): Uint8Array;
  /**
   * Copies one interval of one represented stored static local vertex stream.
   * Selectors 0/1/2/3/4/5/6 are positions, normals, primary sampling UVs,
   * UV1, complementary source UV0, RGBA colors and tangents, respectively.
   * The explicit cap covers only selected float32 payload bytes, at most 64 MiB.
   * Absent optional streams fail even for empty intervals. No pose or GPU reads.
   */
  geometry_attribute_range(id: number, attribute: number, first_vertex: number, vertex_count: number, max_bytes: number): Float32Array;
  /**
   * Copies one stored nonempty static local line mesh as owned binary
   * little-endian edge-only PLY. The complete file fits max_bytes (at most
   * 8 MiB), 250,000 stored vertices and 750,000 index items. Retains every
   * ordered pair and all supported vertex attributes without scene mutation.
   */
  export_geometry_ply_edges(id: number, max_bytes: number): Uint8Array;
  /**
   * Edits nonempty contiguous pairs of stored primary sampling UVs.
   *
   * The complete represented static mesh, including hidden UV0, must fit
   * max_bytes (at most 64 MiB). The selected transport and native mesh
   * copy are additional temporary memory. All other stored attributes
   * (including normals, UV1, complementary UV0 and tangents), topology,
   * normal update policy, mesh handle and node bindings are retained.
   * Skin and morph streams are rejected. Exact bitwise no-ops retain the
   * shared allocation and primitive cache; an actual edit retires only
   * that geometry's cached primitive. No rendering or upload is implied.
   */
  update_geometry_uvs_range(id: number, first_vertex: number, uvs: Float32Array, max_bytes: number): void;
  /**
   * Copies one stored nonempty local triangle geometry to owned Magics-style
   * binary STL with exactly representable facet RGB and common alpha8.
   * The complete file fits max_bytes, at most 8 MiB, and 250,000 stored vertices.
   * No other streams, scene, transform, material, rendering or ID changes.
   */
  export_geometry_stl_magics(id: number, max_bytes: number): Uint8Array;
  /**
   * Merges compatible stored static meshes into a new independent geometry.
   * The explicit limits count stored vertices and indices, and the 64 MiB
   * cap covers stored mesh payload (temporary transport memory is additional).
   */
  merge_compatible_geometries(ids: Uint32Array, max_vertices: number, max_indices: number): number;
  /**
   * Recomputes the stored indexed static triangle mesh's tangent stream
   * using its base normals and primary sampling UVs. Retains the same
   * geometry ID, mesh handle, other stored streams and normal update
   * policy. The complete destination payload, including hidden UV0 and
   * the new tangent stream, must fit max_bytes (at most 64 MiB). Temporary
   * calculation and rebuild memory are additional. Skin/morph streams,
   * empty/nontriangle meshes and more than 250,000 vertices or 750,000
   * index occurrences are rejected. A bitwise no-op retains the original
   * allocation and primitive cache; a changed stream retires that cache
   * entry. No pose, rendering or node mutation is performed.
   */
  recompute_geometry_tangents(id: number, max_bytes: number): void;
  /**
   * Copies all represented static local geometry attributes in independent little-endian bytes.
   * Header: version 1, topology, vertex count, index count, optional stream flags (u32).
   * Flags 1/2/4/8 denote stored UV1, complementary source UV0, RGBA colors and tangents.
   * Streams are positions, normals, primary sampling UVs, flagged streams in that order,
   * and explicit indices. `max_bytes` caps their combined payload (not the 20-byte header)
   * to 64 MiB. No pose sampling, rendering or geometry mutation.
   */
  geometry_attributes_snapshot(id: number, max_bytes: number): Uint8Array;
  /**
   * Replaces a contiguous range of an existing stored linear RGBA stream.
   *
   * The geometry ID, mesh handle, topology, all other stored streams and
   * normal update policy are retained. The complete static payload, including
   * hidden UV0, must fit max_bytes (at most 64 MiB). Transport and rebuild
   * temporaries are additional. Missing colors, skin/morph streams, empty
   * or out-of-range edits and nonfinite values are rejected before mutation.
   * An exact bitwise no-op retains the allocation and primitive cache.
   */
  update_geometry_colors_range(id: number, first_vertex: number, rgba: Float32Array, max_bytes: number): void;
  /**
   * Replaces a nonempty interval of stored scalar index items, with the
   * same cardinality and topology. The explicit max_bytes bounds the
   * complete represented static mesh (including hidden UV0), at most
   * 64 MiB. Transport and full native rebuild temporaries are additional.
   * Skin and morph streams are rejected. Exact no-ops retain the shared
   * allocation and primitive cache; changed connectivity uses the existing
   * whole-stream rebuild and normal policy without changing the handle.
   */
  update_geometry_indices_range(id: number, first_index: number, indices: Uint32Array, max_bytes: number): void;
  /**
   * One bounded closest-point query on the stored static indexed triangle surface.
   *
   * Empty `matrix` selects local units; 16 column-major finite affine numbers
   * select explicit world units, including singular/reflected/sheared transforms.
   * The triangle-occurrence cap applies before the scan, even to misses. The
   * result has 11 f64 words (triangle, distance, xyz, original vertex indices,
   * barycentric weights), or is empty for no representable hit at the inclusive
   * cutoff. No node placement, visibility, pose, renderer or resource mutation.
   */
  geometry_closest_surface_point(id: number, point: Float32Array, max_distance: number, max_triangles: number, matrix: Float32Array): Float64Array;
  /**
   * Edits a contiguous range of stored local positions, retaining the ID,
   * handle, topology, other streams and existing normal update policy.
   * Static mesh payload (including hidden UV0) is bounded by max_bytes,
   * at most 64 MiB; temporary rebuild and transport memory are additional.
   * Skin and morph streams are rejected. An exact bitwise no-op does not
   * replace the shared allocation or evict a cached primitive.
   */
  update_geometry_positions_range(id: number, first_vertex: number, positions: Float32Array, max_bytes: number): void;
  /**
   * Recomputes the stored indexed triangle mesh's base normals in place.
   *
   * Retains the geometry ID, other vertex streams and normal update policy.
   * Non-triangles, tangent attributes and nonempty normal/tangent morph
   * deltas are rejected before replacing the mesh or retiring its cache entry.
   */
  recompute_geometry_smooth_normals(id: number): void;
  /**
   * Returns `[origin x, y, z, unit direction x, y, z]` of the unbounded
   * camera ray through NDC (positive Y is up), starting on the near plane.
   */
  camera_ray(ndc_x: number, ndc_y: number): Float32Array;
  /**
   * Moves the camera along its view direction until a node, or the scene, fits into the
   * picture, `margin` times as far as needed. Returns false if there is no mesh.
   */
  fit_camera(id: number | null | undefined, margin: number): boolean;
  /**
   * Slides the view by a pointer movement in pixels.
   */
  pan_controls(dx: number, dy: number, height: number): void;
  /**
   * `[eye, target, fov y, near, far]` of the retained perspective camera, 9 numbers.
   * Use `orthographic_camera_bounds_values` to query the active orthographic setup.
   */
  camera_values(): Float32Array;
  /**
   * Ends orbit controls. The camera stays where it is.
   */
  stop_controls(): void;
  /**
   * Zooms by a factor, below 1 for closer, towards a point in normalized device coordinates.
   */
  zoom_controls(factor: number, ndc_x: number, ndc_y: number): void;
  /**
   * Starts orbit controls at the current view. Angles are radians.
   */
  start_controls(smoothing: number, auto_rotate: number, ground: boolean, min_distance: number, max_distance: number, min_elevation: number, max_elevation: number): void;
  /**
   * Turns the view by a pointer movement in pixels of an element `height` pixels high.
   */
  rotate_controls(dx: number, dy: number, height: number): void;
  /**
   * Owned column-major world-to-view, view-to-clip and combined matrices
   * of the active unjittered camera (48 floats). An empty region selects
   * the full viewport; otherwise pass [x, y, width, height] in top-left
   * physical pixels. The native sub-view validates bounds and represented
   * projection without changing pose, clip depth, scene or render history.
   */
  camera_view_matrices(region: Uint32Array): Float32Array;
  /**
   * Whether the native pointer controls are still active after a scene import.
   */
  camera_controls_active(): boolean;
  /**
   * Frames a node or the whole scene using the active orthographic
   * camera and the same conservative bounds policy as world_bounds.
   * Preserves orientation, authored rectangle aspect and relative offset.
   * The finite margin must be >= 1. Empty bounds return false; invalid or
   * unrepresentable requests leave the active camera unchanged.
   */
  fit_orthographic_camera(id: number | null | undefined, margin: number): boolean;
  /**
   * Activates an explicitly authored symmetric orthographic camera.
   * Magnifications are positive half-extents; resize does not change them.
   * End orbit first. Projected Gaussian splat batches require perspective.
   * Every failed validation preserves the active projection and scene.
   */
  set_orthographic_camera(eye: Float32Array, target: Float32Array, up: Float32Array, x_mag: number, y_mag: number, near: number, far: number): void;
  /**
   * Owned `[eye3, target3, up3, xMag, yMag, near, far]` of the active
   * orthographic camera, or an empty list for perspective. Magnifications
   * are half-extents only; use `orthographic_camera_bounds_values` to
   * distinguish asymmetric bounds without losing their authored offsets.
   */
  orthographic_camera_values(): Float32Array;
  /**
   * Activates an explicitly authored orthographic camera at its fixed eye.
   * Ordered finite view-space bounds may be asymmetric and survive resize.
   * End orbit first; projected Gaussian splat batches require perspective.
   * An invalid pose, projection or viewport ray leaves the previous camera intact.
   */
  set_orthographic_camera_bounds(eye: Float32Array, target: Float32Array, up: Float32Array, left: number, right: number, bottom: number, top: number, near: number, far: number): void;
  /**
   * Owned `[eye3, target3, up3, left, right, bottom, top, near, far]`
   * of the active orthographic camera (symmetric or not), empty for perspective.
   */
  orthographic_camera_bounds_values(): Float32Array;
  /**
   * Advances animations and camera controls. Returns whether anything still moves.
   */
  update(dt: number): boolean;
  /**
   * The authored world-up vector of the active camera.
   */
  camera_up(): Float32Array;
  /**
   * Advances physics simulation by `dt` seconds and syncs body transforms to linked scene nodes.
   * A nonsingular sheared parent still permits position synchronization, retaining the node's
   * local rotation when a parent TRS cannot be recovered. Singular parents keep their pose.
   */
  step_physics(dt: number): number;
  /**
   * Binds a dynamic box rigid body to an existing scene node. Mass 0 makes it immovable.
   */
  add_physics_box(node_idx: number, hx: number, hy: number, hz: number, mass: number): number;
  /**
   * Casts a world-space ray against the solid physics colliders, not the visible scene.
   * Returns the stable body id, distance, hit point xyz and outward normal xyz (or no values).
   */
  raycast_physics(origin: Float32Array, direction: Float32Array, max_distance: number): Float64Array;
  /**
   * Takes a snapshot of a triangle geometry as one-sided, fixed world-space terrain.
   * Rotation is an xyzw quaternion. The collider lasts until scene replacement or disposal.
   */
  add_physics_mesh(geometry: number, position: Float32Array, rotation: Float32Array): number;
  /**
   * Holds two bodies together at a world-space anchor; they can rotate freely.
   */
  join_physics_ball(a: number, b: number, anchor: Float32Array): number;
  /**
   * Adds a static horizontal ground plane at `y` to the physics world.
   */
  add_physics_ground(y: number): number;
  /**
   * Binds a dynamic sphere rigid body to an existing scene node. Mass 0 makes it immovable.
   */
  add_physics_sphere(node_idx: number, radius: number, mass: number): number;
  /**
   * Pins two bodies at the world-space anchor, permitting rotation around the given world axis.
   */
  join_physics_hinge(a: number, b: number, anchor: Float32Array, axis: Float32Array): number;
  /**
   * Binds a capsule along the node's local +Y axis. Half height is half the cylinder length,
   * excluding the hemispheres. Mass 0 makes it immovable.
   */
  add_physics_capsule(node_idx: number, radius: number, half_height: number, mass: number): number;
  /**
   * Releases the joint and wakes both its bodies.
   */
  remove_physics_joint(joint: number): void;
  /**
   * Holds the initial distance between two distinct world-space anchor points.
   */
  join_physics_distance(a: number, b: number, anchor_a: Float32Array, anchor_b: Float32Array): number;
  /**
   * `[width, height]` of a texture.
   */
  texture_size(id: number): Uint32Array;
  /**
   * Adds an independent decoded texture view, sharing immutable level-zero
   * RGBA texels but retaining a distinct resource identity. Existing material
   * bindings are unchanged. Compressed and stored-pyramid textures are not
   * admitted by this level-zero clone API.
   */
  clone_texture(id: number): number;
  /**
   * Adds an image of RGBA bytes, top row first, and returns its id.
   */
  create_texture(width: number, height: number, rgba: Uint8Array, space: string, wrap_u: string, wrap_v: string): number;
  /**
   * Frees a texture. It must not be in use.
   */
  remove_texture(id: number): void;
  /**
   * Replaces the pixels, and the size if it differs, in every material that shows the
   * texture.
   */
  update_texture(id: number, width: number, height: number, rgba: Uint8Array): void;
  /**
   * Changes the wrapping and filter of an existing texture. Omitted settings
   * retain their current values, including an authored level-zero linear
   * policy. Explicitly choosing a filter selects the ordinary native
   * filter policy. Pixel data and resource IDs stay unchanged.
   */
  set_texture_sampling(id: number, wrap_u?: string | null, wrap_v?: string | null, sampling?: string | null): void;
  /**
   * Copies a nonempty rectangle of stored decoded level-zero RGBA8 bytes.
   * The payload budget bounds only the requested rectangle (at most 64 MiB).
   * The eleven little-endian u32 header words describe the full dimensions,
   * rectangle, color space, U/V wrapping, filter and linear-level-zero flag.
   * No mip filtering, GPU readback, color conversion or full-image copy.
   */
  texture_pixel_region(id: number, x: number, y: number, width: number, height: number, max_bytes: number): Uint8Array;
  /**
   * Returns owned ordered pairs of registered material IDs and authored
   * texture-slot masks for the live texture view. Bits zero through five
   * identify base color, normal, metallic-roughness, occlusion, emissive
   * and matcap slots respectively. The budget admits the complete live
   * material registry (zero through 65536 entries), not just matches.
   * This observes material handles, including unbound or hidden users,
   * without reading texels, rendering or changing the scene.
   */
  texture_material_uses(id: number, max_materials: number): Uint32Array;
  /**
   * Edits a nonempty top-first RGBA8 rectangle of a live decoded level-zero
   * texture without changing its size, ID or material bindings. The entire
   * stored RGBA payload (not just the rectangle) must be within max_bytes,
   * at most 64 MiB. Compressed textures, stored mip pyramids and active CPU
   * mip sampling are rejected. A byte-identical edit keeps the old view;
   * changed texels use an independent immutable backing with the existing
   * sampling metadata. This does not issue a partial GPU upload.
   */
  update_texture_region(id: number, x: number, y: number, width: number, height: number, rgba: Uint8Array, max_bytes: number): void;
  /**
   * Copies the stored decoded level-zero RGBA8 pixels and sampling metadata.
   * The little-endian packet contains seven u32 header values, then the
   * original top-first RGBA bytes. The payload budget is at most 64 MiB.
   * GPU-compressed views have no decoded RGBA here and are rejected.
   */
  texture_pixel_snapshot(id: number, max_bytes: number): Uint8Array;
  /**
   * Reinterprets the stored RGB texels as sRGB or linear, without converting
   * or copying them, and keeps the same texture ID. All referencing materials
   * use the new view; independently cloned texture IDs are unaffected.
   * Compressed textures and stored mip pyramids are not admitted. A texture
   * used by any live normal, metallic-roughness or occlusion slot must stay
   * linear, even if that material is not bound to a node.
   */
  set_texture_color_space(id: number, space: string): void;
  /**
   * Reads the authoritative stored texture metadata without copying texels.
   * The owned packet contains twelve u32 values: dimensions, color space,
   * U/V wrapping, filter, explicit linear-level-zero flag, stored and
   * theoretical maximum mip counts, storage family, alpha-known flag and
   * alpha byte (zero when unknown). Storage families are decoded RGBA8
   * (0), BC7 (1), ETC2 RGBA8 (2) and ASTC 4x4 RGBA (3).
   * No decoding, rendering, or device/mip-residency query is performed.
   */
  texture_metadata_snapshot(id: number): Uint32Array;
  /**
   * Adds an RGBA image with the given sampling filter. `nearest` uses
   * mip level zero on both renderers; `linear` keeps the default behavior.
   */
  create_texture_with_filter(width: number, height: number, rgba: Uint8Array, space: string, wrap_u: string, wrap_v: string, sampling: string): number;
  /**
   * Changes the named fields of a material, or of a new one without `id`. Returns its id.
   *
   * `names` is separated by commas and `values` holds the numbers of each field in turn.
   * An error changes nothing.
   */
  set_material(id: number | null | undefined, names: string, values: Float64Array): number;
  /**
   * Adds an independent editable material ID with the same current values.
   * Referenced texture views and the custom shader handle remain shared.
   * The source and existing node bindings are unchanged.
   */
  clone_material(id: number): number;
  /**
   * Numbers of the named fields of a material, in the form that `set_material` takes.
   */
  material_values(id: number, names: string): Float64Array;
  /**
   * Frees a material. It must not be in use.
   */
  remove_material(id: number): void;
  /**
   * Kind of a light: `"directional"`, `"point"`, `"spot"` or `"rect"`.
   */
  light_kind(id: number): string;
  /**
   * Sets the light that reaches every surface from everywhere.
   */
  set_ambient(r: number, g: number, b: number): void;
  /**
   * Lets a light follow a node, or stand still again without one.
   * Detaching keeps the stored values; callers that want the current world
   * pose before a draw can obtain it with `light_resolved_values`.
   */
  attach_light(id: number, node?: number | null): void;
  /**
   * Numbers of a light in the order that `add_light` takes.
   */
  light_values(id: number): Float32Array;
  /**
   * Removes a light with its shadow.
   */
  remove_light(id: number): void;
  /**
   * Authored attachment and shadow ownership of one regular light, without
   * resolving its world pose, drawing, or changing the rig.
   *
   * The owned packet is `[node_present, node_id, shadow_present, near, bias]`.
   * Presence flags are exactly 0 or 1; absent payload fields are +0. Node
   * numbers (including 0) retain all u32 bits. Authored shadow settings are
   * widened from f32 without the projection-time near clamp or bias offset.
   */
  light_binding(id: number): Float64Array;
  /**
   * Sets the light from sky and ground.
   */
  set_hemisphere(sky_r: number, sky_g: number, sky_b: number, ground_r: number, ground_g: number, ground_b: number, intensity: number): void;
  /**
   * Turns the light from sky and ground off.
   */
  clear_hemisphere(): void;
  /**
   * Turns the shadow of a point or spot light on or off.
   */
  set_light_shadow(id: number, on: boolean, near: number, bias: number): void;
  /**
   * Adopts a Radiance RGBE HDR environment, with bounded native decoding and
   * spherical harmonic preparation. Invalid input leaves the previous IBL intact.
   * No frame is drawn. The encoded data is not retained.
   */
  set_hdr_environment(bytes: Uint8Array, intensity: number): void;
  /**
   * Numbers of one light at its current node-resolved pose, without drawing
   * or changing the live rig. The regular `light_values` remain the stored
   * values for edits and rollback. Only this light's node is resolved.
   */
  light_resolved_values(id: number): Float32Array;
  /**
   * Adopts owned equirectangular linear RGB f32 pixels as the environment.
   * Positive dimensions up to 4096, at most 4 Mi pixels, and exactly three
   * finite nonnegative values up to 65504 per pixel are required. Failed
   * validation or preparation leaves the previous IBL intact.
   */
  set_hdr_environment_pixels(width: number, height: number, data: Float32Array, intensity: number): void;
  /**
   * Turns cascaded shadows of the sun on.
   */
  set_csm(cascades: number, resolution: number, max_distance: number, lambda: number, depth_bias: number, normal_bias: number): void;
  /**
   * Adds a `"directional"`, `"point"`, `"spot"` or `"rect"` light and returns its id.
   *
   * Directional lights take the direction towards them, color and intensity. Points take position, color, intensity and range. Spots take position, direction, color,
   * intensity, range, inner and outer angle. Rectangles take position, rotation as
   * `[x, y, z, w]`, color, intensity, width and height.
   */
  add_light(kind: string, values: Float32Array): number;
  /**
   * Turns cascaded shadows off.
   */
  clear_csm(): void;
  /**
   * Turns image based lighting off.
   */
  clear_ibl(): void;
  /**
   * Turns the sun off.
   */
  clear_sun(): void;
  /**
   * Ids of all directional, point, spot and rect lights. The sun has none.
   */
  light_ids(): Uint32Array;
  /**
   * Replaces the numbers of a light.
   */
  set_light(id: number, values: Float32Array): void;
  /**
   * Clip, time and speed of what was played last, or an empty list.
   */
  clip_state(id: number): Float64Array;
  /**
   * Node that holds everything of a model.
   */
  model_root(id: number): number;
  /**
   * Stops all clips. The model returns to the pose of the file over `fade` seconds.
   */
  stop_clips(id: number, fade: number): void;
  /**
   * Clip names in the order of the file.
   */
  model_clips(id: number): string[];
  /**
   * Starts a clip at a precise f64 clock, mapping playback before sampling.
   * An invalid sample leaves the prior actions and scene pose unchanged.
   */
  play_clip_at(id: number, clip: number, mode: string, speed: number, start: number, fade: number): void;
  /**
   * Loads a binary glTF file whose external resources are in `files`.
   */
  load_glb_with(bytes: Uint8Array, files: Map<string, Uint8Array>, name: string, lights: boolean): number;
  /**
   * Imports one explicitly authored GLB scene, keeping core materials.
   */
  load_glb_scene(bytes: Uint8Array, files: Map<string, Uint8Array>, name: string, lights: boolean, ordinal: number): number;
  /**
   * What the file asked for and the engine left out.
   */
  model_warnings(id: number): string[];
  /**
   * Changes the time or the speed of what was played last.
   */
  set_clip_state(id: number, time: number, speed: number): void;
  /**
   * Imports one explicitly authored JSON glTF scene, keeping core materials.
   */
  load_gltf_scene(json: string, files: Map<string, Uint8Array>, name: string, lights: boolean, ordinal: number): number;
  /**
   * Clip lengths in seconds in the order of the file.
   */
  model_durations(id: number): Float32Array;
  /**
   * Material ids of a model, in the order of `model_material_names`.
   */
  model_materials(id: number): Uint32Array;
  /**
   * Imports binary glTF with one authored material variant selected at load time.
   */
  load_glb_variant(bytes: Uint8Array, files: Map<string, Uint8Array>, name: string, lights: boolean, ordinal: number): number;
  /**
   * Imports JSON glTF with one authored material variant selected at load time.
   */
  load_gltf_variant(json: string, files: Map<string, Uint8Array>, name: string, lights: boolean, ordinal: number): number;
  /**
   * Owned current weights in authored target order of a live model morph
   * node, including during playback and for skinned nodes.
   */
  model_morph_weights(id: number, node: number): Float32Array;
  /**
   * Validates binary glTF metadata and returns unique literal external resource names.
   * The container and embedded BIN are checked without resolving or importing sidecars.
   */
  glb_dependency_names(bytes: Uint8Array): string[];
  /**
   * Material names of the file whose imported material is still live.
   */
  model_material_names(id: number): string[];
  /**
   * Validates glTF metadata using the native import limits and returns unique
   * literal external resource names, before any Web transport or scene change.
   */
  gltf_dependency_names(json: string): string[];
  /**
   * Bounded, owned readback of the retained model actions in their stored order.
   * Each row has ten f64 words: clip, clock, sample time, duration, speed,
   * loop (once=0, repeat=1, pingpong=2), weight, target weight, moving and
   * primary. Weights are the stored fade weights, not normalized layer
   * influences. No evaluation, clock advance or scene mutation occurs.
   */
  model_action_snapshot(id: number, max_actions: number): Float64Array;
  /**
   * Edits the current weights of an owned, unskinned, position-only morph
   * node without changing its authored rest pose or animation channels.
   * Active or fading actions, incompatible attachments and nonfinite bounds
   * are rejected before any state changes.
   */
  set_model_morph_weights(id: number, node: number, weights: Float32Array): void;
  /**
   * Validates an authored GLB scene ordinal before any sidecar reads.
   */
  glb_scene_dependency_names(bytes: Uint8Array, ordinal: number): string[];
  /**
   * Inspects ordered material variant names in JSON glTF or GLB bytes,
   * without resolving resources or adopting an asset.
   */
  gltf_material_variant_names(bytes: Uint8Array): string[];
  /**
   * Validates an authored JSON glTF scene ordinal and metadata before any
   * sidecar reads or scene change. Returns the full document dependency list.
   */
  gltf_scene_dependency_names(json: string, ordinal: number): string[];
  /**
   * Validates a binary glTF variant ordinal and metadata before sidecar reads.
   */
  glb_variant_dependency_names(bytes: Uint8Array, ordinal: number): string[];
  /**
   * Validates a JSON glTF variant ordinal and metadata before sidecar reads.
   */
  gltf_variant_dependency_names(json: string, ordinal: number): string[];
  /**
   * Bounded owned version-1 little-endian authored glTF camera metadata
   * and current live source bindings. No active camera or scene changes.
   * Empty ordinary models return a header; unavailable retention is an error.
   */
  model_authored_camera_snapshot(id: number, max_bytes: number): Uint8Array;
  /**
   * Loads a binary glTF file and returns the id of the model.
   */
  load_glb(bytes: Uint8Array, name: string, lights: boolean): number;
  /**
   * Imports caller-owned UTF-8 OBJ and literal MTL/image bytes as a static
   * model. Each packed offset table starts at zero and ends at its buffer
   * length. No URL, filesystem, or JavaScript resolver is consulted.
   */
  load_obj(source: Uint8Array, names: Uint8Array, name_offsets: Uint32Array, data: Uint8Array, data_offsets: Uint32Array, name: string): number;
  /**
   * Loads a JSON glTF file whose other files are in `files`.
   */
  load_gltf(json: string, files: Map<string, Uint8Array>, name: string, lights: boolean): number;
  /**
   * Starts a clip and fades all others out over `fade` seconds. A clip that already plays
   * takes the new settings. Kept with its original f32-start signature.
   */
  play_clip(id: number, clip: number, mode: string, speed: number, start: number, fade: number): void;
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
   * Renders a frame and returns the WASM linear memory pointer to the internal RGBA8 pixels
   * for zero-copy `Uint8ClampedArray` blitting.
   */
  render_cpu_ptr(): number;
  /**
   * Returns a JSON telemetry snapshot of live engine statistics.
   */
  telemetry_json(): string;
  /**
   * Returns the compiled WGSL text for a registered shader handle index.
   */
  get_shader_wgsl(shader_id: number): string | undefined;
  /**
   * Loads one strict standard float32 3DGS PLY cloud, retaining spherical harmonics.
   * Failed input preserves the prior cloud and projected batches. Successful input
   * clears old batches; explicitly project with the desired camera before drawing.
   */
  load_splats_ply(bytes: Uint8Array, max_splats: number): number;
  /**
   * Sets the linear RGBA background clear color. Finite values are clamped to `[0, 1]`.
   */
  set_clear_color(r: number, g: number, b: number, a: number): void;
  /**
   * Loaded spherical-harmonic degree, even for an empty schema. Zero if no cloud.
   */
  splat_sh_degree(): number;
  /**
   * Exports the visible authoring scene as an embedded binary glTF 2.0 snapshot.
   * Unlike scene JSON, includes supported image textures, morph weights and live skin
   * bindings. Current world-resolved punctual lights and an optional active camera
   * are saved without drawing or modifying the stage. Running animation clips, physics,
   * particles, splats, shadows, environment and post effects are not exported.
   */
  export_scene_glb(camera: boolean): Uint8Array;
  /**
   * Enables procedural studio Image-Based Lighting.
   */
  enable_studio_ibl(intensity: number): void;
  /**
   * Exports the current perspective scene state as deterministic canonical JSON.
   * The scene document does not represent an active orthographic projection.
   */
  export_scene_json(): string;
  /**
   * Replaces the current stage and camera from a canonical `tria::serialize` JSON document.
   * The camera keeps the aspect ratio of this viewport. Runtime-only
   * particle emitters and splat clouds from the previous scene are discarded.
   */
  import_scene_json(json: string): number;
  /**
   * Loads packed 3D Gaussian splats (`14` floats per splat: `pos3, scale3, quat4, rgba4`).
   */
  load_splats_packed(data: Float32Array): number;
  /**
   * Loads one bounded standalone gzip SPZ v3 cloud via the native decoder.
   * Returns copied metadata: count, source version, and source antialias flag
   * (0 or 1). The flag is not a renderer mode. Failed input preserves the prior
   * cloud and projected batches; success clears batches until explicitly projected.
   */
  load_splats_spz_v3(bytes: Uint8Array, max_splats: number): Uint32Array;
  /**
   * Updates and activates the perspective camera with an explicit world-up vector.
   * Invalid poses or an incompatible active orbit leave the previous
   * camera and controls intact.
   */
  set_camera_with_up(eye: Float32Array, target: Float32Array, up: Float32Array, fov_y: number, near: number, far: number): void;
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
   * A loaded cloud requires perspective; an absent cloud still returns zero.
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
   * Packed batch transform update: `ids[i]` receives column-major `Mat4` from `matrices[i*16..i*16+16]`.
   * An unknown id or a matrix that is not translation, rotation and scale changes nothing.
   * Counts records; if a live id occurs more than once, its last record wins.
   */
  update_instances_batch(ids: Uint32Array, matrices: Float32Array): number;
  /**
   * Exports the selected visible static triangle branch as owned GLB bytes.
   * Keeps transform-only ancestors, active draw filtering and the fixed native
   * work limits. Checks the complete result against max_bytes (at most 64 MiB).
   * Does not draw, allocate handles, or change the stage.
   */
  export_scene_glb_branch(id: number, max_bytes: number): Uint8Array;
  /**
   * Packed local TRS update. Each id receives 10 floats: position xyz,
   * rotation xyzw and scale xyz. Unlike decomposing matrices, this preserves
   * authored components and supports zero scale. A bad record changes
   * nothing. Counts records; the last record for a duplicate live id wins.
   */
  update_transforms_batch(ids: Uint32Array, transforms: Float32Array): number;
  /**
   * Switches between default Reinhard and cinematic (ACES + Bloom + SSAO + FXAA) post-processing.
   */
  set_post_process_cinematic(enabled: boolean): void;
  /**
   * Explicitly includes retained imported ordinary glTF clips in the GLB
   * snapshot. Hidden, retired and replaced morph drivers are omitted; source
   * duration and keys are retained under the writer's usual normalization.
   * Requires the asset-capable module. Does not bake the live mixer or clock.
   */
  export_scene_glb_with_animations(camera: boolean): Uint8Array;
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
   * Resizes the viewport. Perspective aspect follows the viewport; authored
   * orthographic magnifications remain fixed.
   */
  resize(width: number, height: number): void;
  /**
   * Configures the primary directional sun light. The direction points from the surface
   * towards the sun and must not be zero.
   */
  set_sun(dx: number, dy: number, dz: number, r: number, g: number, b: number): void;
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
  readonly triaengine_active_draw_layer_mask: (a: number) => number;
  readonly triaengine_add_light: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_add_node: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number) => void;
  readonly triaengine_add_particle_preset: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: bigint) => void;
  readonly triaengine_add_physics_box: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => void;
  readonly triaengine_add_physics_capsule: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_add_physics_ground: (a: number, b: number, c: number) => void;
  readonly triaengine_add_physics_mesh: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => void;
  readonly triaengine_add_physics_sphere: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_attach_light: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_camera_controls_active: (a: number) => number;
  readonly triaengine_camera_ray: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_camera_up: (a: number, b: number) => void;
  readonly triaengine_camera_values: (a: number, b: number) => void;
  readonly triaengine_camera_view_matrices: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_clear_csm: (a: number) => void;
  readonly triaengine_clear_fog: (a: number) => void;
  readonly triaengine_clear_hemisphere: (a: number) => void;
  readonly triaengine_clear_ibl: (a: number) => void;
  readonly triaengine_clear_sun: (a: number) => void;
  readonly triaengine_clip_state: (a: number, b: number, c: number) => void;
  readonly triaengine_clone_geometry: (a: number, b: number, c: number) => void;
  readonly triaengine_clone_material: (a: number, b: number, c: number) => void;
  readonly triaengine_clone_texture: (a: number, b: number, c: number) => void;
  readonly triaengine_compile_shader_preset: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_create_geometry: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number, k: number, l: number, m: number, n: number, o: number, p: number, q: number, r: number) => void;
  readonly triaengine_create_text_geometry: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number) => void;
  readonly triaengine_create_texture: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number, k: number, l: number) => void;
  readonly triaengine_create_texture_with_filter: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number, k: number, l: number, m: number, n: number) => void;
  readonly triaengine_duplicate_unskinned_subtree: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_enable_studio_ibl: (a: number, b: number, c: number) => void;
  readonly triaengine_euler_rotation: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => void;
  readonly triaengine_export_geometry_obj: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_export_geometry_pcd: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_export_geometry_ply: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_export_geometry_ply_edges: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_export_geometry_stl: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_export_geometry_stl_magics: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_export_png: (a: number, b: number) => void;
  readonly triaengine_export_scene_glb: (a: number, b: number, c: number) => void;
  readonly triaengine_export_scene_glb_branch: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_export_scene_glb_with_animations: (a: number, b: number, c: number) => void;
  readonly triaengine_export_scene_json: (a: number, b: number) => void;
  readonly triaengine_find_nodes: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_fit_camera: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_fit_orthographic_camera: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_geometry_attribute_range: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => void;
  readonly triaengine_geometry_attributes_snapshot: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_geometry_closest_surface_point: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number) => void;
  readonly triaengine_geometry_edges: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_geometry_index_range: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_geometry_info: (a: number, b: number, c: number) => void;
  readonly triaengine_geometry_mesh_snapshot: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_get_shader_wgsl: (a: number, b: number, c: number) => void;
  readonly triaengine_glb_dependency_names: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_glb_scene_dependency_names: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_glb_variant_dependency_names: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_gltf_dependency_names: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_gltf_material_variant_names: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_gltf_scene_dependency_names: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_gltf_variant_dependency_names: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_height: (a: number) => number;
  readonly triaengine_import_pcd: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_import_ply: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_import_scene_json: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_import_stl: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_import_vox: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_import_vtk: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_import_xyz: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_join_physics_ball: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_join_physics_distance: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number) => void;
  readonly triaengine_join_physics_hinge: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number) => void;
  readonly triaengine_light_binding: (a: number, b: number, c: number) => void;
  readonly triaengine_light_ids: (a: number, b: number) => void;
  readonly triaengine_light_kind: (a: number, b: number, c: number) => void;
  readonly triaengine_light_resolved_values: (a: number, b: number, c: number) => void;
  readonly triaengine_light_values: (a: number, b: number, c: number) => void;
  readonly triaengine_load_glb: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => void;
  readonly triaengine_load_glb_scene: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number) => void;
  readonly triaengine_load_glb_variant: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number) => void;
  readonly triaengine_load_glb_with: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number) => void;
  readonly triaengine_load_gltf: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number) => void;
  readonly triaengine_load_gltf_scene: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number) => void;
  readonly triaengine_load_gltf_variant: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number) => void;
  readonly triaengine_load_obj: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number, k: number, l: number, m: number, n: number) => void;
  readonly triaengine_load_splats_packed: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_load_splats_ply: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_load_splats_spz_v3: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_material_values: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_merge_compatible_geometries: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_model_action_snapshot: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_model_authored_camera_snapshot: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_model_clips: (a: number, b: number, c: number) => void;
  readonly triaengine_model_durations: (a: number, b: number, c: number) => void;
  readonly triaengine_model_material_names: (a: number, b: number, c: number) => void;
  readonly triaengine_model_materials: (a: number, b: number, c: number) => void;
  readonly triaengine_model_morph_weights: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_model_root: (a: number, b: number, c: number) => void;
  readonly triaengine_model_warnings: (a: number, b: number, c: number) => void;
  readonly triaengine_new: (a: number, b: number, c: number) => void;
  readonly triaengine_node_casts_shadow: (a: number, b: number, c: number) => void;
  readonly triaengine_node_children: (a: number, b: number, c: number) => void;
  readonly triaengine_node_draw_layer_masks: (a: number, b: number, c: number) => void;
  readonly triaengine_node_geometries: (a: number, b: number, c: number) => void;
  readonly triaengine_node_hierarchy_snapshot: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_node_local_direction_to_world: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_node_local_normal_to_world: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_node_local_to_world: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_node_materials: (a: number, b: number, c: number) => void;
  readonly triaengine_node_name: (a: number, b: number, c: number) => void;
  readonly triaengine_node_parent: (a: number, b: number, c: number) => void;
  readonly triaengine_node_part_bindings_snapshot: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_node_receives_shadow: (a: number, b: number, c: number) => void;
  readonly triaengine_node_transforms_batch: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_node_values: (a: number, b: number, c: number) => void;
  readonly triaengine_node_visibility_snapshot: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_node_visible: (a: number, b: number, c: number) => void;
  readonly triaengine_node_world: (a: number, b: number, c: number) => void;
  readonly triaengine_node_world_direction_to_local: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_node_world_normal_to_local: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_node_world_to_local: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_orthographic_camera_bounds_values: (a: number, b: number) => void;
  readonly triaengine_orthographic_camera_values: (a: number, b: number) => void;
  readonly triaengine_pan_controls: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_pick_draw_hits: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => void;
  readonly triaengine_pick_draw_surface_hits: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => void;
  readonly triaengine_pick_ndc: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_pick_pixel: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_pick_raw_point_pixel: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_pick_raw_ray: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number) => void;
  readonly triaengine_play_clip: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number) => void;
  readonly triaengine_play_clip_at: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number) => void;
  readonly triaengine_post_process_values: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_primitive_geometry: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_project_point: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_project_splats_batch: (a: number, b: number) => void;
  readonly triaengine_raycast_physics: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => void;
  readonly triaengine_recompute_geometry_smooth_normals: (a: number, b: number, c: number) => void;
  readonly triaengine_recompute_geometry_tangents: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_remove_geometry: (a: number, b: number, c: number) => void;
  readonly triaengine_remove_light: (a: number, b: number, c: number) => void;
  readonly triaengine_remove_material: (a: number, b: number, c: number) => void;
  readonly triaengine_remove_node: (a: number, b: number, c: number) => void;
  readonly triaengine_remove_physics_joint: (a: number, b: number, c: number) => void;
  readonly triaengine_remove_texture: (a: number, b: number, c: number) => void;
  readonly triaengine_render_cpu: (a: number, b: number) => void;
  readonly triaengine_render_cpu_ptr: (a: number, b: number) => void;
  readonly triaengine_reparent_many_preserving_world: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_replace_node_part_binding: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number) => void;
  readonly triaengine_replace_node_part_bindings: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_resize: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_resource_node_uses: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_rotate_controls: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_set_active_draw_layer_mask: (a: number, b: number) => void;
  readonly triaengine_set_ambient: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_set_camera: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number, k: number) => void;
  readonly triaengine_set_camera_with_up: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number, k: number) => void;
  readonly triaengine_set_clear_color: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_set_clip_state: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_set_csm: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number) => void;
  readonly triaengine_set_fog_exp2: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_set_hdr_environment: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_set_hdr_environment_pixels: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => void;
  readonly triaengine_set_hemisphere: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number) => void;
  readonly triaengine_set_light: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_set_light_shadow: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_set_material: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => void;
  readonly triaengine_set_model_morph_weights: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_set_node_draw_layer_mask: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_set_node_draw_layer_mask_at: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_set_node_geometry_at: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_set_node_material: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_set_node_material_at: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_set_node_mesh: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_set_node_name: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_set_node_parent: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_set_node_position: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_set_node_rotation: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => void;
  readonly triaengine_set_node_scale: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_set_node_selected: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_set_node_shadows: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_set_node_transform: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number, k: number, l: number, m: number) => void;
  readonly triaengine_set_node_visible: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_set_node_world_matrix: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_set_orthographic_camera: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number, k: number, l: number) => void;
  readonly triaengine_set_orthographic_camera_bounds: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number, k: number, l: number, m: number, n: number) => void;
  readonly triaengine_set_post_process: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_set_post_process_cinematic: (a: number, b: number) => void;
  readonly triaengine_set_sun: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number) => void;
  readonly triaengine_set_texture_color_space: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_set_texture_sampling: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number) => void;
  readonly triaengine_set_time: (a: number, b: number, c: number) => void;
  readonly triaengine_splat_sh_degree: (a: number) => number;
  readonly triaengine_start_controls: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number) => void;
  readonly triaengine_step_particles_batch: (a: number, b: number, c: number) => void;
  readonly triaengine_step_physics: (a: number, b: number, c: number) => void;
  readonly triaengine_stop_clips: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_stop_controls: (a: number) => void;
  readonly triaengine_telemetry_json: (a: number, b: number) => void;
  readonly triaengine_texture_material_uses: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_texture_metadata_snapshot: (a: number, b: number, c: number) => void;
  readonly triaengine_texture_pixel_region: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number) => void;
  readonly triaengine_texture_pixel_snapshot: (a: number, b: number, c: number, d: number) => void;
  readonly triaengine_texture_size: (a: number, b: number, c: number) => void;
  readonly triaengine_transformed_geometry: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_unproject_point: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly triaengine_update: (a: number, b: number, c: number) => void;
  readonly triaengine_update_geometry: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number, k: number, l: number, m: number, n: number, o: number, p: number, q: number, r: number, s: number) => void;
  readonly triaengine_update_geometry_colors_range: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => void;
  readonly triaengine_update_geometry_indices_range: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => void;
  readonly triaengine_update_geometry_positions_range: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => void;
  readonly triaengine_update_geometry_uvs_range: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => void;
  readonly triaengine_update_instances_batch: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_update_texture: (a: number, b: number, c: number, d: number, e: number, f: number, g: number) => void;
  readonly triaengine_update_texture_region: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: number, i: number, j: number) => void;
  readonly triaengine_update_transforms_batch: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
  readonly triaengine_width: (a: number) => number;
  readonly triaengine_world_bounds: (a: number, b: number, c: number) => void;
  readonly triaengine_zoom_controls: (a: number, b: number, c: number, d: number, e: number) => void;
  readonly update_instances_10k: (a: number) => number;
  readonly wasm_memory: () => number;
  readonly traverse_flat_10k: () => number;
  readonly traverse_hier_10k: () => number;
  readonly __wasm_bindgen_func_elem_2181: (a: number, b: number, c: number, d: number) => void;
  readonly __wasm_bindgen_func_elem_2059: (a: number, b: number) => void;
  readonly __wasm_bindgen_func_elem_2583: (a: number, b: number, c: number) => void;
  readonly __wasm_bindgen_func_elem_2495: (a: number, b: number) => void;
  readonly __wasm_bindgen_func_elem_3494: (a: number, b: number, c: number) => void;
  readonly __wasm_bindgen_func_elem_3485: (a: number, b: number) => void;
  readonly __wasm_bindgen_func_elem_1000: (a: number, b: number, c: number) => void;
  readonly __wasm_bindgen_func_elem_831: (a: number, b: number) => void;
  readonly __wasm_bindgen_func_elem_9041: (a: number, b: number, c: number, d: number) => void;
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
