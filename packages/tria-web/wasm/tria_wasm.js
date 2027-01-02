let wasm;

let cachedUint8ArrayMemory0 = null;

function getUint8ArrayMemory0() {
    if (cachedUint8ArrayMemory0 === null || cachedUint8ArrayMemory0.byteLength === 0) {
        cachedUint8ArrayMemory0 = new Uint8Array(wasm.memory.buffer);
    }
    return cachedUint8ArrayMemory0;
}

let cachedTextDecoder = new TextDecoder('utf-8', { ignoreBOM: true, fatal: true });

cachedTextDecoder.decode();

const MAX_SAFARI_DECODE_BYTES = 2146435072;
let numBytesDecoded = 0;
function decodeText(ptr, len) {
    numBytesDecoded += len;
    if (numBytesDecoded >= MAX_SAFARI_DECODE_BYTES) {
        cachedTextDecoder = new TextDecoder('utf-8', { ignoreBOM: true, fatal: true });
        cachedTextDecoder.decode();
        numBytesDecoded = len;
    }
    return cachedTextDecoder.decode(getUint8ArrayMemory0().subarray(ptr, ptr + len));
}

function getStringFromWasm0(ptr, len) {
    ptr = ptr >>> 0;
    return decodeText(ptr, len);
}
/**
 * Returns the semantic version string of the compiled `tria-wasm` package.
 * @returns {string}
 */
export function tria_wasm_version() {
    let deferred1_0;
    let deferred1_1;
    try {
        const ret = wasm.tria_wasm_version();
        deferred1_0 = ret[0];
        deferred1_1 = ret[1];
        return getStringFromWasm0(ret[0], ret[1]);
    } finally {
        wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
}

/**
 * Exposes the WASM linear memory object so JS/TS wrappers can create zero-copy
 * typed-array views over framebuffers and packed instance buffers.
 * @returns {WebAssembly.Memory}
 */
export function wasm_memory() {
    const ret = wasm.wasm_memory();
    return ret;
}

let cachedFloat32ArrayMemory0 = null;

function getFloat32ArrayMemory0() {
    if (cachedFloat32ArrayMemory0 === null || cachedFloat32ArrayMemory0.byteLength === 0) {
        cachedFloat32ArrayMemory0 = new Float32Array(wasm.memory.buffer);
    }
    return cachedFloat32ArrayMemory0;
}

function getArrayF32FromWasm0(ptr, len) {
    ptr = ptr >>> 0;
    return getFloat32ArrayMemory0().subarray(ptr / 4, ptr / 4 + len);
}
/**
 * Evaluates a simple transform round-trip using `tria::math` to verify WASM bridge liveness.
 * @param {number} x
 * @param {number} y
 * @param {number} z
 * @returns {Float32Array}
 */
export function transform_point_identity(x, y, z) {
    const ret = wasm.transform_point_identity(x, y, z);
    var v1 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
    wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
    return v1;
}

let cachedFloat64ArrayMemory0 = null;

function getFloat64ArrayMemory0() {
    if (cachedFloat64ArrayMemory0 === null || cachedFloat64ArrayMemory0.byteLength === 0) {
        cachedFloat64ArrayMemory0 = new Float64Array(wasm.memory.buffer);
    }
    return cachedFloat64ArrayMemory0;
}

let WASM_VECTOR_LEN = 0;

function passArrayF64ToWasm0(arg, malloc) {
    const ptr = malloc(arg.length * 8, 8) >>> 0;
    getFloat64ArrayMemory0().set(arg, ptr / 8);
    WASM_VECTOR_LEN = arg.length;
    return ptr;
}

function getArrayF64FromWasm0(ptr, len) {
    ptr = ptr >>> 0;
    return getFloat64ArrayMemory0().subarray(ptr / 8, ptr / 8 + len);
}
/**
 * Packed 1D CSS cubic-bezier batch evaluator (`5` `f64`s per curve: `[t, x1, y1, x2, y2]`).
 *
 * Returns one `f64` per curve with exact IEEE-754 parity against Three.js / `rust-anything`.
 * @param {Float64Array} params
 * @returns {Float64Array}
 */
export function sample_curves_batch(params) {
    const ptr0 = passArrayF64ToWasm0(params, wasm.__wbindgen_malloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.sample_curves_batch(ptr0, len0);
    var v2 = getArrayF64FromWasm0(ret[0], ret[1]).slice();
    wasm.__wbindgen_free(ret[0], ret[1] * 8, 8);
    return v2;
}

/**
 * Packed 3D cubic Bezier batch evaluator (`13` `f64`s per curve: `[t, p0..p3]`).
 *
 * Returns `N * 3` `f64`s (`[x, y, z, ...]`).
 * @param {Float64Array} params
 * @returns {Float64Array}
 */
export function bezier3d_batch(params) {
    const ptr0 = passArrayF64ToWasm0(params, wasm.__wbindgen_malloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.bezier3d_batch(ptr0, len0);
    var v2 = getArrayF64FromWasm0(ret[0], ret[1]).slice();
    wasm.__wbindgen_free(ret[0], ret[1] * 8, 8);
    return v2;
}

/**
 * Resets the resident 100,000-particle SoA benchmark buffers to deterministic seed `18709`.
 */
export function reset_particles_100k() {
    wasm.reset_particles_100k();
}

/**
 * Traverses a persistent 10,000-node flat `tria::scene::Scene` and returns the sum of world X translations.
 * @returns {number}
 */
export function traverse_flat_10k() {
    const ret = wasm.traverse_flat_10k();
    return ret;
}

/**
 * Evaluates `count` 3D cubic Bezier points in-place from the resident input scratch buffer
 * into the resident output scratch buffer with zero allocations.
 * @param {number} count
 */
export function bezier3d_scratch(count) {
    wasm.bezier3d_scratch(count);
}

/**
 * Steps 100,000 WASM-resident SoA particles with gravity, drag, and ground bounce;
 * returns the sum of Y coordinates.
 * @param {number} dt
 * @returns {number}
 */
export function step_particles_100k(dt) {
    const ret = wasm.step_particles_100k(dt);
    return ret;
}

/**
 * Traverses a persistent 10,000-node depth-4 hierarchical `tria::scene::Scene` and returns the sum of world X translations.
 * @returns {number}
 */
export function traverse_hier_10k() {
    const ret = wasm.traverse_hier_10k();
    return ret;
}

/**
 * Updates all 10,000 instance world matrices inside WASM linear memory using `tria::math::Mat4`
 * and returns the X-translation checksum. Use [`bench_instances_ptr`] for zero-copy readback.
 * @param {number} time
 * @returns {number}
 */
export function update_instances_10k(time) {
    const ret = wasm.update_instances_10k(time);
    return ret;
}

/**
 * Returns the byte offset of the resident 10,000-instance `Float32Array` (`160,000` floats)
 * inside WASM linear memory for zero-copy JS `Float32Array` transfer.
 * @returns {number}
 */
export function bench_instances_ptr() {
    const ret = wasm.bench_instances_ptr();
    return ret >>> 0;
}

/**
 * Returns the byte offset of the resident `Float64Array` input scratch buffer for 1D curves (`4096 * 5` f64s).
 * @returns {number}
 */
export function bench_curve_in_ptr() {
    const ret = wasm.bench_curve_in_ptr();
    return ret >>> 0;
}

/**
 * Returns the byte offset of the resident `Float64Array` output scratch buffer for 1D curves (`4096` f64s).
 * @returns {number}
 */
export function bench_curve_out_ptr() {
    const ret = wasm.bench_curve_out_ptr();
    return ret >>> 0;
}

/**
 * Evaluates `count` 1D cubic-bezier curves in-place from the resident input scratch buffer
 * into the resident output scratch buffer with zero allocations.
 * @param {number} count
 */
export function sample_curves_scratch(count) {
    wasm.sample_curves_scratch(count);
}

/**
 * Returns the byte offset of the resident `Float64Array` input scratch buffer for 3D Beziers (`4096 * 13` f64s).
 * @returns {number}
 */
export function bench_bezier3d_in_ptr() {
    const ret = wasm.bench_bezier3d_in_ptr();
    return ret >>> 0;
}

/**
 * Returns the byte offset of the resident `Float64Array` output scratch buffer for 3D Beziers (`4096 * 3` f64s).
 * @returns {number}
 */
export function bench_bezier3d_out_ptr() {
    const ret = wasm.bench_bezier3d_out_ptr();
    return ret >>> 0;
}

const cachedTextEncoder = new TextEncoder();

if (!('encodeInto' in cachedTextEncoder)) {
    cachedTextEncoder.encodeInto = function (arg, view) {
        const buf = cachedTextEncoder.encode(arg);
        view.set(buf);
        return {
            read: arg.length,
            written: buf.length
        };
    }
}

function passStringToWasm0(arg, malloc, realloc) {

    if (realloc === undefined) {
        const buf = cachedTextEncoder.encode(arg);
        const ptr = malloc(buf.length, 1) >>> 0;
        getUint8ArrayMemory0().subarray(ptr, ptr + buf.length).set(buf);
        WASM_VECTOR_LEN = buf.length;
        return ptr;
    }

    let len = arg.length;
    let ptr = malloc(len, 1) >>> 0;

    const mem = getUint8ArrayMemory0();

    let offset = 0;

    for (; offset < len; offset++) {
        const code = arg.charCodeAt(offset);
        if (code > 0x7F) break;
        mem[ptr + offset] = code;
    }

    if (offset !== len) {
        if (offset !== 0) {
            arg = arg.slice(offset);
        }
        ptr = realloc(ptr, len, len = offset + arg.length * 3, 1) >>> 0;
        const view = getUint8ArrayMemory0().subarray(ptr + offset, ptr + len);
        const ret = cachedTextEncoder.encodeInto(arg, view);

        offset += ret.written;
        ptr = realloc(ptr, len, offset, 1) >>> 0;
    }

    WASM_VECTOR_LEN = offset;
    return ptr;
}

function takeFromExternrefTable0(idx) {
    const value = wasm.__wbindgen_externrefs.get(idx);
    wasm.__externref_table_dealloc(idx);
    return value;
}

function isLikeNone(x) {
    return x === undefined || x === null;
}

let cachedUint32ArrayMemory0 = null;

function getUint32ArrayMemory0() {
    if (cachedUint32ArrayMemory0 === null || cachedUint32ArrayMemory0.byteLength === 0) {
        cachedUint32ArrayMemory0 = new Uint32Array(wasm.memory.buffer);
    }
    return cachedUint32ArrayMemory0;
}

function getArrayU32FromWasm0(ptr, len) {
    ptr = ptr >>> 0;
    return getUint32ArrayMemory0().subarray(ptr / 4, ptr / 4 + len);
}

function passArrayF32ToWasm0(arg, malloc) {
    const ptr = malloc(arg.length * 4, 4) >>> 0;
    getFloat32ArrayMemory0().set(arg, ptr / 4);
    WASM_VECTOR_LEN = arg.length;
    return ptr;
}

function passArray32ToWasm0(arg, malloc) {
    const ptr = malloc(arg.length * 4, 4) >>> 0;
    getUint32ArrayMemory0().set(arg, ptr / 4);
    WASM_VECTOR_LEN = arg.length;
    return ptr;
}

function getArrayU8FromWasm0(ptr, len) {
    ptr = ptr >>> 0;
    return getUint8ArrayMemory0().subarray(ptr / 1, ptr / 1 + len);
}

function passArray8ToWasm0(arg, malloc) {
    const ptr = malloc(arg.length * 1, 1) >>> 0;
    getUint8ArrayMemory0().set(arg, ptr / 1);
    WASM_VECTOR_LEN = arg.length;
    return ptr;
}

const TriaEngineFinalization = (typeof FinalizationRegistry === 'undefined')
    ? { register: () => {}, unregister: () => {} }
    : new FinalizationRegistry(ptr => wasm.__wbg_triaengine_free(ptr >>> 0, 1));
/**
 * Stateful Rust/WASM 3D engine instance keeping all scene, physics, particle,
 * splat, shader, and software rasterizer state inside WASM linear memory.
 */
export class TriaEngine {

    __destroy_into_raw() {
        const ptr = this.__wbg_ptr;
        this.__wbg_ptr = 0;
        TriaEngineFinalization.unregister(this);
        return ptr;
    }

    free() {
        const ptr = this.__destroy_into_raw();
        wasm.__wbg_triaengine_free(ptr, 0);
    }
    /**
     * Changes the named image effects, all of them or, on an error, none.
     *
     * `names` is separated by commas and `values` holds the numbers of each in turn.
     * @param {string} names
     * @param {Float64Array} values
     */
    set_post_process(names, values) {
        const ptr0 = passStringToWasm0(names, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passArrayF64ToWasm0(values, wasm.__wbindgen_malloc);
        const len1 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_set_post_process(this.__wbg_ptr, ptr0, len0, ptr1, len1);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Selects a node with everything below it, or takes it out of the selection. Selected
     * nodes get an outline.
     * @param {number} id
     * @param {boolean} selected
     */
    set_node_selected(id, selected) {
        const ret = wasm.triaengine_set_node_selected(this.__wbg_ptr, id, selected);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Numbers of the named image effects, in the form that `set_post_process` takes.
     * @param {string} names
     * @returns {Float64Array}
     */
    post_process_values(names) {
        const ptr0 = passStringToWasm0(names, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_post_process_values(this.__wbg_ptr, ptr0, len0);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v2 = getArrayF64FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 8, 8);
        return v2;
    }
    /**
     * Nodes with exactly this name at or below `under`, or in the whole scene, in the order
     * of the tree. All nodes without a name.
     * @param {string | null} [name]
     * @param {number | null} [under]
     * @returns {Uint32Array}
     */
    find_nodes(name, under) {
        var ptr0 = isLikeNone(name) ? 0 : passStringToWasm0(name, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        var len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_find_nodes(this.__wbg_ptr, ptr0, len0, isLikeNone(under) ? 0x100000001 : (under) >>> 0);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v2 = getArrayU32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v2;
    }
    /**
     * Column-major matrix from the space of a node to the world.
     * @param {number} id
     * @returns {Float32Array}
     */
    node_world(id) {
        const ret = wasm.triaengine_node_world(this.__wbg_ptr, id);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Geometric selection at the center of a viewport pixel (top-left origin).
     *
     * Returns `[node id, primitive tag, ordinal, depth, x, y, z, u, v]` or
     * an empty list. Tag 0 is a mesh triangle, tag 1 a viewport-expanded
     * triangle of a styled line or sprite. Ignores alpha and custom shader
     * displacement; does not cover unstyled lines/points, splats or particles.
     * @param {number} x
     * @param {number} y
     * @returns {Float64Array}
     */
    pick_pixel(x, y) {
        const ret = wasm.triaengine_pick_pixel(this.__wbg_ptr, x, y);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayF64FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 8, 8);
        return v1;
    }
    /**
     * Node above `id`, if any.
     * @param {number} id
     * @returns {number | undefined}
     */
    node_parent(id) {
        const ret = wasm.triaengine_node_parent(this.__wbg_ptr, id);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] === 0x100000001 ? undefined : ret[0];
    }
    /**
     * Position, rotation as `[x, y, z, w]` and scale of a node within its parent.
     * @param {number} id
     * @returns {Float32Array}
     */
    node_values(id) {
        const ret = wasm.triaengine_node_values(this.__wbg_ptr, id);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Removes a node with everything below it and returns how many nodes that were.
     *
     * Lights and physics bodies that belong to them go too. The root of a loaded model also
     * frees what the model brought, unless something else shows it.
     * @param {number} id
     * @returns {number}
     */
    remove_node(id) {
        const ret = wasm.triaengine_remove_node(this.__wbg_ptr, id);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Whether a node is switched on, independently of its draw-layer masks.
     * @param {number} id
     * @returns {boolean}
     */
    node_visible(id) {
        const ret = wasm.triaengine_node_visible(this.__wbg_ptr, id);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] !== 0;
    }
    /**
     * Bounded world-radius geometric query of retained unstyled indexed line
     * segments and point occurrences. Does not draw or advance frame history.
     *
     * Returns an empty array or exactly 14 numbers: node id, retained draw
     * ordinal, primitive tag, source ordinal, first vertex, second vertex,
     * source fraction, ray distance, separation, world x/y/z, source u/v.
     * Tag 0 is a point (second vertex and fraction are reserved zero);
     * tag 1 is a line in original ordered endpoint order.
     * @param {Float32Array} origin
     * @param {Float32Array} direction
     * @param {number} radius
     * @param {number} near
     * @param {number} far
     * @returns {Float64Array}
     */
    pick_raw_ray(origin, direction, radius, near, far) {
        const ptr0 = passArrayF32ToWasm0(origin, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passArrayF32ToWasm0(direction, wasm.__wbindgen_malloc);
        const len1 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_pick_raw_ray(this.__wbg_ptr, ptr0, len0, ptr1, len1, radius, near, far);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v3 = getArrayF64FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 8, 8);
        return v3;
    }
    /**
     * `[min x, y, z, max x, y, z]` in the world of a node with everything below it, or of the
     * scene. Hidden nodes count. Empty if there is no mesh.
     * @param {number | null} [id]
     * @returns {Float32Array}
     */
    world_bounds(id) {
        const ret = wasm.triaengine_world_bounds(this.__wbg_ptr, isLikeNone(id) ? 0x100000001 : (id) >>> 0);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Nodes directly below `id`, or at the top without one.
     * @param {number | null} [id]
     * @returns {Uint32Array}
     */
    node_children(id) {
        const ret = wasm.triaengine_node_children(this.__wbg_ptr, isLikeNone(id) ? 0x100000001 : (id) >>> 0);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Where a world point is in the picture: `[x, y, depth]` in pixels from the top left and
     * clip depth from 0 to 1. Empty for a point beside or behind the camera plane.
     * @param {number} x
     * @param {number} y
     * @param {number} z
     * @returns {Float32Array}
     */
    project_point(x, y, z) {
        const ret = wasm.triaengine_project_point(this.__wbg_ptr, x, y, z);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Shows one mesh at a node in place of what it showed, detaching the old
     * mesh's skin and morph animation bindings (not the node's transform).
     * @param {number} id
     * @param {number} geometry
     * @param {number} material
     */
    set_node_mesh(id, geometry, material) {
        const ret = wasm.triaengine_set_node_mesh(this.__wbg_ptr, id, geometry, material);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Renames a node.
     * @param {number} id
     * @param {string} name
     */
    set_node_name(id, name) {
        const ptr0 = passStringToWasm0(name, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_set_node_name(this.__wbg_ptr, id, ptr0, len0);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Rotation `[x, y, z, w]` of three angles in radians, as three.js reads them.
     * @param {number} x
     * @param {number} y
     * @param {number} z
     * @param {string} order
     * @returns {Float32Array}
     */
    euler_rotation(x, y, z, order) {
        const ptr0 = passStringToWasm0(order, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_euler_rotation(this.__wbg_ptr, x, y, z, ptr0, len0);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v2 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v2;
    }
    /**
     * Ids of the materials that a node shows, one for each part.
     * @param {number} id
     * @returns {Uint32Array}
     */
    node_materials(id) {
        const ret = wasm.triaengine_node_materials(this.__wbg_ptr, id);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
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
     * @param {Float32Array} origin
     * @param {Float32Array} direction
     * @param {number} max_draws
     * @returns {Float64Array}
     */
    pick_draw_hits(origin, direction, max_draws) {
        const ptr0 = passArrayF32ToWasm0(origin, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passArrayF32ToWasm0(direction, wasm.__wbindgen_malloc);
        const len1 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_pick_draw_hits(this.__wbg_ptr, ptr0, len0, ptr1, len1, max_draws);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v3 = getArrayF64FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 8, 8);
        return v3;
    }
    /**
     * Resizes a node within its parent.
     * @param {number} id
     * @param {number} x
     * @param {number} y
     * @param {number} z
     */
    set_node_scale(id, x, y, z) {
        const ret = wasm.triaengine_set_node_scale(this.__wbg_ptr, id, x, y, z);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Ids of the geometries that a node shows, one for each part.
     * @param {number} id
     * @returns {Uint32Array}
     */
    node_geometries(id) {
        const ret = wasm.triaengine_node_geometries(this.__wbg_ptr, id);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Moves a node below another one, or to the top. With `keep_world` it stays where it is.
     * @param {number} id
     * @param {number | null | undefined} parent
     * @param {boolean} keep_world
     */
    set_node_parent(id, parent, keep_world) {
        const ret = wasm.triaengine_set_node_parent(this.__wbg_ptr, id, isLikeNone(parent) ? 0x100000001 : (parent) >>> 0, keep_world);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Inverse of an unjittered projected point at continuous physical viewport
     * pixels (top-left origin), with explicit WebGPU clip depth in `[0, 1]`.
     * Finite offscreen coordinates are allowed. Uses the active perspective or
     * orthographic camera; unrepresentable homogeneous inverses return an error.
     * This query does not render, pose the scene or advance frame history.
     * @param {number} x
     * @param {number} y
     * @param {number} depth
     * @returns {Float32Array}
     */
    unproject_point(x, y, depth) {
        const ret = wasm.triaengine_unproject_point(this.__wbg_ptr, x, y, depth);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Lets the meshes of a node and of everything below it cast and receive shadows, or not.
     * `None` keeps a setting.
     * @param {number} id
     * @param {boolean | null} [cast]
     * @param {boolean | null} [receive]
     */
    set_node_shadows(id, cast, receive) {
        const ret = wasm.triaengine_set_node_shadows(this.__wbg_ptr, id, isLikeNone(cast) ? 0xFFFFFF : cast ? 1 : 0, isLikeNone(receive) ? 0xFFFFFF : receive ? 1 : 0);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Shows or hides a node with everything below it.
     * @param {number} id
     * @param {boolean} visible
     */
    set_node_visible(id, visible) {
        const ret = wasm.triaengine_set_node_visible(this.__wbg_ptr, id, visible);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Whether the mesh of a node casts shadows.
     * @param {number} id
     * @returns {boolean}
     */
    node_casts_shadow(id) {
        const ret = wasm.triaengine_node_casts_shadow(this.__wbg_ptr, id);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] !== 0;
    }
    /**
     * Gives every part of a node this material.
     * @param {number} id
     * @param {number} material
     */
    set_node_material(id, material) {
        const ret = wasm.triaengine_set_node_material(this.__wbg_ptr, id, material);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Moves a node within its parent.
     * @param {number} id
     * @param {number} x
     * @param {number} y
     * @param {number} z
     */
    set_node_position(id, x, y, z) {
        const ret = wasm.triaengine_set_node_position(this.__wbg_ptr, id, x, y, z);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Turns a node within its parent.
     * @param {number} id
     * @param {number} x
     * @param {number} y
     * @param {number} z
     * @param {number} w
     */
    set_node_rotation(id, x, y, z, w) {
        const ret = wasm.triaengine_set_node_rotation(this.__wbg_ptr, id, x, y, z, w);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Owned reverse-use rows `[node id, part index, layer mask]` for one
     * registered geometry (kind 0) or material (kind 1), by handle identity.
     *
     * Both explicit limits are 0..=65536 and count all live registered nodes
     * and authored parts, including nonmatches, hidden and inactive nodes.
     * Missing or stale selected resources, inconsistent node registrations,
     * stale matching counterparts and exceeded limits fail as a whole.
     * This does not evaluate visibility, pose, transforms or rendering.
     * @param {number} kind
     * @param {number} id
     * @param {number} max_nodes
     * @param {number} max_parts
     * @returns {Uint32Array}
     */
    resource_node_uses(kind, id, max_nodes, max_parts) {
        const ret = wasm.triaengine_resource_node_uses(this.__wbg_ptr, kind, id, max_nodes, max_parts);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Converts a local point through the current authored world transform.
     * Returns an owned finite position. A singular forward transform can
     * collapse axes and remains valid when the resulting point is finite.
     * @param {number} id
     * @param {Float32Array} point
     * @returns {Float32Array}
     */
    node_local_to_world(id, point) {
        const ptr0 = passArrayF32ToWasm0(point, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_node_local_to_world(this.__wbg_ptr, id, ptr0, len0);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v2 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v2;
    }
    /**
     * Converts a world point through the inverse current authored transform.
     * Numerically singular or unrepresentable inverses and nonfinite results
     * are errors. This does not change or render the scene.
     * @param {number} id
     * @param {Float32Array} point
     * @returns {Float32Array}
     */
    node_world_to_local(id, point) {
        const ptr0 = passArrayF32ToWasm0(point, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_node_world_to_local(this.__wbg_ptr, id, ptr0, len0);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v2 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v2;
    }
    /**
     * Whether shadows darken the mesh of a node.
     * @param {number} id
     * @returns {boolean}
     */
    node_receives_shadow(id) {
        const ret = wasm.triaengine_node_receives_shadow(this.__wbg_ptr, id);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] !== 0;
    }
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
     * @param {number} x
     * @param {number} y
     * @returns {Float64Array}
     */
    pick_raw_point_pixel(x, y) {
        const ret = wasm.triaengine_pick_raw_point_pixel(this.__wbg_ptr, x, y);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayF64FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 8, 8);
        return v1;
    }
    /**
     * Rebinds one zero-based static triangular attachment to an existing mesh.
     *
     * The current and replacement attachment must be triangle lists. No
     * binding at this node may use skinning or morph targets/weights. Other
     * parts, materials, render layers, hierarchy and resource ownership stay
     * unchanged. The selected material must accept the replacement's UVs.
     * @param {number} id
     * @param {number} part_index
     * @param {number} geometry
     */
    set_node_geometry_at(id, part_index, geometry) {
        const ret = wasm.triaengine_set_node_geometry_at(this.__wbg_ptr, id, part_index, geometry);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Gives one zero-based attachment of a mesh node another material.
     *
     * Leaves every other attachment, skin palette, morph driver, layer,
     * geometry and owned resource in place.
     * @param {number} id
     * @param {number} part_index
     * @param {number} material
     */
    set_node_material_at(id, part_index, material) {
        const ret = wasm.triaengine_set_node_material_at(this.__wbg_ptr, id, part_index, material);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Owned draw-layer masks in attachment order. A live group has no masks.
     * @param {number} id
     * @returns {Uint32Array}
     */
    node_draw_layer_masks(id) {
        const ret = wasm.triaengine_node_draw_layer_masks(this.__wbg_ptr, id);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Reads selected authored local transforms, without resolving world matrices.
     *
     * The explicit payload limit is 0..=16 MiB, with 44 bytes per record;
     * the fixed eight-byte header and transport allocations are additional.
     * The owned packet contains BTS1, the record count, then the public ID
     * and ten exact f32 words (position xyz, quaternion xyzw, scale xyz)
     * for each requested ID in order, including duplicates. Empty requests
     * return only the header. No scene state, animation or pose is changed.
     * @param {Uint32Array} ids
     * @param {number} max_bytes
     * @returns {Uint32Array}
     */
    node_transforms_batch(ids, max_bytes) {
        const ptr0 = passArray32ToWasm0(ids, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_node_transforms_batch(this.__wbg_ptr, ptr0, len0, max_bytes);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v2 = getArrayU32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v2;
    }
    /**
     * Checked authored world-space edit, without reparenting or rendering.
     * The matrix has exactly sixteen finite column-major f32 values with an
     * affine bottom row. The explicit 1..=16384 limit covers current ancestors
     * and the selected subtree; hidden descendants are included. Validates
     * the represented local TRS and every affected old and new authored
     * world before a single scene edit. Exact current world is a checked no-op.
     * @param {number} id
     * @param {Float32Array} matrix
     * @param {number} max_visited
     */
    set_node_world_matrix(id, matrix, max_visited) {
        const ptr0 = passArrayF32ToWasm0(matrix, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_set_node_world_matrix(this.__wbg_ptr, id, ptr0, len0, max_visited);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * The current stage-wide active draw-layer mask.
     * @returns {number}
     */
    active_draw_layer_mask() {
        const ret = wasm.triaengine_active_draw_layer_mask(this.__wbg_ptr);
        return ret >>> 0;
    }
    /**
     * Supplements the nearest geometric triangle per retained draw with
     * original stored vertex indices and weights on the current posed triangle.
     * Uses the same unculled frame and explicit 1..=4096 retained-draw budget
     * as [`Self::pick_draw_hits`]. Does not render or advance frame history.
     *
     * Each hit contains 15 numbers: the original nine draw-hit fields,
     * three index-buffer vertex indices and three corresponding barycentric
     * weights. An empty packet is a miss, not coverage of every triangle.
     * @param {Float32Array} origin
     * @param {Float32Array} direction
     * @param {number} max_draws
     * @returns {Float64Array}
     */
    pick_draw_surface_hits(origin, direction, max_draws) {
        const ptr0 = passArrayF32ToWasm0(origin, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passArrayF32ToWasm0(direction, wasm.__wbindgen_malloc);
        const len1 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_pick_draw_surface_hits(this.__wbg_ptr, ptr0, len0, ptr1, len1, max_draws);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v3 = getArrayF64FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 8, 8);
        return v3;
    }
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
     * @param {number} max_visited
     * @param {number} max_bytes
     * @param {number | null} [under]
     * @returns {Uint8Array}
     */
    node_hierarchy_snapshot(max_visited, max_bytes, under) {
        const ret = wasm.triaengine_node_hierarchy_snapshot(this.__wbg_ptr, max_visited, max_bytes, isLikeNone(under) ? 0x100000001 : (under) >>> 0);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
        return v1;
    }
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
     * @param {number} max_visited
     * @param {number | null} [under]
     * @returns {Uint32Array}
     */
    node_visibility_snapshot(max_visited, under) {
        const ret = wasm.triaengine_node_visibility_snapshot(this.__wbg_ptr, max_visited, isLikeNone(under) ? 0x100000001 : (under) >>> 0);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Sets the draw-layer mask of every current attachment on one live mesh
     * node. Does not change authored visibility, descendants or resources.
     * A group with no attachments is an error.
     * @param {number} id
     * @param {number} mask
     */
    set_node_draw_layer_mask(id, mask) {
        const ret = wasm.triaengine_set_node_draw_layer_mask(this.__wbg_ptr, id, mask);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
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
     * @param {number} id
     * @param {number} part_index
     * @param {number} geometry
     * @param {number} material
     * @param {number} mask
     * @param {number} max_parts
     */
    replace_node_part_binding(id, part_index, geometry, material, mask, max_parts) {
        const ret = wasm.triaengine_replace_node_part_binding(this.__wbg_ptr, id, part_index, geometry, material, mask, max_parts);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Converts an authored local normal with the inverse-transpose world linear basis.
     * Returns an owned unit normal; translation is ignored, reflections and shear
     * are preserved. Rejects singular or unrepresentable linear inverses.
     * @param {number} id
     * @param {Float32Array} normal
     * @returns {Float32Array}
     */
    node_local_normal_to_world(id, normal) {
        const ptr0 = passArrayF32ToWasm0(normal, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_node_local_normal_to_world(this.__wbg_ptr, id, ptr0, len0);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v2 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v2;
    }
    /**
     * Converts a world normal to the current authored local space with the
     * transposed world linear basis. Shares the same checked linear inverse
     * admission as the forward conversion. Does not change or render the scene.
     * @param {number} id
     * @param {Float32Array} normal
     * @returns {Float32Array}
     */
    node_world_normal_to_local(id, normal) {
        const ptr0 = passArrayF32ToWasm0(normal, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_node_world_normal_to_local(this.__wbg_ptr, id, ptr0, len0);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v2 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v2;
    }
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
     * @param {number} id
     * @param {Uint32Array} replacements
     * @param {number} max_parts
     */
    replace_node_part_bindings(id, replacements, max_parts) {
        const ptr0 = passArray32ToWasm0(replacements, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_replace_node_part_bindings(this.__wbg_ptr, id, ptr0, len0, max_parts);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Sets the stage-wide active draw-layer mask. Draw attachments participate
     * when their mask intersects this one, subject to authored visibility.
     * All bits are active by default. This is not camera-specific.
     * @param {number} mask
     */
    set_active_draw_layer_mask(mask) {
        wasm.triaengine_set_active_draw_layer_mask(this.__wbg_ptr, mask);
    }
    /**
     * Duplicates the authored unskinned subtree under `parent`, or at the top.
     * Returns flattened original/new JS node ID pairs in original preorder.
     * Mesh/material/shader resources stay shared; local pose and current morph
     * weights are copied independently. External model playback, physics,
     * lights, selection and other node-keyed attachments are not duplicated.
     * The full ID bridge is preflighted before the native scene transaction.
     * @param {number} source
     * @param {number | null} [parent]
     * @returns {Uint32Array}
     */
    duplicate_unskinned_subtree(source, parent) {
        const ret = wasm.triaengine_duplicate_unskinned_subtree(this.__wbg_ptr, source, isLikeNone(parent) ? 0x100000001 : (parent) >>> 0);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * One owned, ordered packet of a live node's authored draw attachments:
     * `[part index, geometry id, material id, layer mask]` per part.
     *
     * The explicit limits are 1..=4096 parts and 1..=65536 live geometry plus
     * material registrations. A group returns no rows without scanning resources.
     * Missing, ambiguous or stale selected resources fail without partial output.
     * Visibility, pose, active masks and rendering are not evaluated.
     * @param {number} id
     * @param {number} max_parts
     * @param {number} max_resources
     * @returns {Uint32Array}
     */
    node_part_bindings_snapshot(id, max_parts, max_resources) {
        const ret = wasm.triaengine_node_part_bindings_snapshot(this.__wbg_ptr, id, max_parts, max_resources);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Sets the layer mask of one zero-based draw attachment on a live mesh
     * node. Preserves the order and all other fields of every attachment,
     * including skin and morph bindings, as well as authored visibility.
     * Invalid indices or stale mesh/material handles anywhere on this node
     * fail atomically, including when the selected mask is unchanged.
     * @param {number} id
     * @param {number} part_index
     * @param {number} mask
     */
    set_node_draw_layer_mask_at(id, part_index, mask) {
        const ret = wasm.triaengine_set_node_draw_layer_mask_at(this.__wbg_ptr, id, part_index, mask);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Converts an authored local direction through its world linear basis.
     * Returns an owned unit vector; ignores translation, preserves reflection
     * and shear, and allows singular forward bases only for nonzero results.
     * @param {number} id
     * @param {Float32Array} direction
     * @returns {Float32Array}
     */
    node_local_direction_to_world(id, direction) {
        const ptr0 = passArrayF32ToWasm0(direction, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_node_local_direction_to_world(this.__wbg_ptr, id, ptr0, len0);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v2 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v2;
    }
    /**
     * Converts a world direction through the inverse authored linear basis.
     * Rejects singular or unrepresentable linear inverses and zero/nonfinite
     * directions. Returns an owned unit vector without changing or rendering.
     * @param {number} id
     * @param {Float32Array} direction
     * @returns {Float32Array}
     */
    node_world_direction_to_local(id, direction) {
        const ptr0 = passArrayF32ToWasm0(direction, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_node_world_direction_to_local(this.__wbg_ptr, id, ptr0, len0);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v2 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v2;
    }
    /**
     * Atomically moves disjoint selected subtrees beneath one existing parent
     * (or to roots), preserving their current world transforms within the
     * native represented-matrix tolerance. Empty selections are no-ops.
     * Native validation happens before any graph edit or transform change.
     * @param {Uint32Array} ids
     * @param {number | null} [parent]
     */
    reparent_many_preserving_world(ids, parent) {
        const ptr0 = passArray32ToWasm0(ids, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_reparent_many_preserving_world(this.__wbg_ptr, ptr0, len0, isLikeNone(parent) ? 0x100000001 : (parent) >>> 0);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Adds a node below `parent`, or at the top, and returns its id.
     *
     * Without a geometry it is a group. `trs` holds position, rotation as `[x, y, z, w]` and
     * scale.
     * @param {string} name
     * @param {number | null | undefined} parent
     * @param {number | null | undefined} geometry
     * @param {number | null | undefined} material
     * @param {Float32Array} trs
     * @param {boolean} visible
     * @returns {number}
     */
    add_node(name, parent, geometry, material, trs, visible) {
        const ptr0 = passStringToWasm0(name, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passArrayF32ToWasm0(trs, wasm.__wbindgen_malloc);
        const len1 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_add_node(this.__wbg_ptr, ptr0, len0, isLikeNone(parent) ? 0x100000001 : (parent) >>> 0, isLikeNone(geometry) ? 0x100000001 : (geometry) >>> 0, isLikeNone(material) ? 0x100000001 : (material) >>> 0, ptr1, len1, visible);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Casts a ray through normalized device coordinates, -1 to 1 with y up.
     *
     * Returns `[node id, distance, x, y, z, u, v, triangle]` of the nearest surface, as drawn
     * with skins and morph targets, or an empty list.
     * @param {number} ndc_x
     * @param {number} ndc_y
     * @returns {Float64Array}
     */
    pick_ndc(ndc_x, ndc_y) {
        const ret = wasm.triaengine_pick_ndc(this.__wbg_ptr, ndc_x, ndc_y);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayF64FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 8, 8);
        return v1;
    }
    /**
     * Name of a node.
     * @param {number} id
     * @returns {string}
     */
    node_name(id) {
        let deferred2_0;
        let deferred2_1;
        try {
            const ret = wasm.triaengine_node_name(this.__wbg_ptr, id);
            var ptr1 = ret[0];
            var len1 = ret[1];
            if (ret[3]) {
                ptr1 = 0; len1 = 0;
                throw takeFromExternrefTable0(ret[2]);
            }
            deferred2_0 = ptr1;
            deferred2_1 = len1;
            return getStringFromWasm0(ptr1, len1);
        } finally {
            wasm.__wbindgen_free(deferred2_0, deferred2_1, 1);
        }
    }
    /**
     * Parses one bounded ordinary PCD v0.7 file into a new independent static
     * point geometry. Native ASCII, little-endian binary and field-major LZF
     * decoding retain the admitted order and attributes. No node, material,
     * URL or Gaussian-splat resource is created.
     * @param {Uint8Array} bytes
     * @returns {number}
     */
    import_pcd(bytes) {
        const ptr0 = passArray8ToWasm0(bytes, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_import_pcd(this.__wbg_ptr, ptr0, len0);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Parses caller-owned ordinary ASCII or binary PLY into a new independent
     * static geometry with the fixed bounded import profile. This does not
     * load Gaussian splats or create a node, material or external resource.
     * @param {Uint8Array} bytes
     * @returns {number}
     */
    import_ply(bytes) {
        const ptr0 = passArray8ToWasm0(bytes, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_import_ply(this.__wbg_ptr, ptr0, len0);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Parses one caller-owned binary or ASCII STL file into an independent
     * static geometry. Source bytes are limited to 8 MiB; the parser's own
     * geometry admission remains in force. No node or material is created.
     * @param {Uint8Array} bytes
     * @returns {number}
     */
    import_stl(bytes) {
        const ptr0 = passArray8ToWasm0(bytes, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_import_stl(this.__wbg_ptr, ptr0, len0);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Parses one bounded single-model MagicaVoxel VOX v150 or v200 file into
     * independent local geometry containing only exposed unit faces and opaque
     * palette colors. No node, material, URL or scene graph is created.
     * @param {Uint8Array} bytes
     * @returns {number}
     */
    import_vox(bytes) {
        const ptr0 = passArray8ToWasm0(bytes, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_import_vox(this.__wbg_ptr, ptr0, len0);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Parses one bounded ordinary legacy ASCII or big-endian binary VTK
     * indexed triangular POLYDATA file into new independent static geometry.
     * Finite represented positions, ordered triangle indices and supported
     * authored normals/colors are retained. No node, material or URL is created.
     * @param {Uint8Array} bytes
     * @returns {number}
     */
    import_vtk(bytes) {
        const ptr0 = passArray8ToWasm0(bytes, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_import_vtk(this.__wbg_ptr, ptr0, len0);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Parses one bounded ordinary headerless ASCII XYZ or XYZRGB file into
     * a new independent static point geometry. Finite represented positions,
     * point order and optional opaque sRGB-byte colors are retained; no
     * node, material, URL or Gaussian-splat resource is created.
     * @param {Uint8Array} bytes
     * @returns {number}
     */
    import_xyz(bytes) {
        const ptr0 = passArray8ToWasm0(bytes, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_import_xyz(this.__wbg_ptr, ptr0, len0);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * `[vertices, indices, min x, y, z, max x, y, z]` of a mesh. The box is missing when it
     * has no vertices.
     * @param {number} id
     * @returns {Float64Array}
     */
    geometry_info(id) {
        const ret = wasm.triaengine_geometry_info(this.__wbg_ptr, id);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayF64FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 8, 8);
        return v1;
    }
    /**
     * Creates an independent static geometry ID with the same stored mesh.
     * Initially shares the immutable allocation; later stream updates replace
     * only the chosen handle. Skin and morph streams are not cloned.
     * @param {number} id
     * @returns {number}
     */
    clone_geometry(id) {
        const ret = wasm.triaengine_clone_geometry(this.__wbg_ptr, id);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Derives independent local-space border and crease lines from a triangle mesh.
     * Uses its stored base positions, not a posed instance. The angle is in radians.
     * @param {number} id
     * @param {number} angle_radians
     * @returns {number}
     */
    geometry_edges(id, angle_radians) {
        const ret = wasm.triaengine_geometry_edges(this.__wbg_ptr, id, angle_radians);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Adds a mesh from flat lists and returns its id. Missing normals of triangles are
     * computed, missing indices count up from 0.
     * @param {Float32Array} positions
     * @param {Uint32Array | null} [indices]
     * @param {Float32Array | null} [normals]
     * @param {Float32Array | null} [uvs]
     * @param {Float32Array | null} [uvs1]
     * @param {Float32Array | null} [colors]
     * @param {Float32Array | null} [tangents]
     * @param {string | null} [topology_name]
     * @returns {number}
     */
    create_geometry(positions, indices, normals, uvs, uvs1, colors, tangents, topology_name) {
        const ptr0 = passArrayF32ToWasm0(positions, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        var ptr1 = isLikeNone(indices) ? 0 : passArray32ToWasm0(indices, wasm.__wbindgen_malloc);
        var len1 = WASM_VECTOR_LEN;
        var ptr2 = isLikeNone(normals) ? 0 : passArrayF32ToWasm0(normals, wasm.__wbindgen_malloc);
        var len2 = WASM_VECTOR_LEN;
        var ptr3 = isLikeNone(uvs) ? 0 : passArrayF32ToWasm0(uvs, wasm.__wbindgen_malloc);
        var len3 = WASM_VECTOR_LEN;
        var ptr4 = isLikeNone(uvs1) ? 0 : passArrayF32ToWasm0(uvs1, wasm.__wbindgen_malloc);
        var len4 = WASM_VECTOR_LEN;
        var ptr5 = isLikeNone(colors) ? 0 : passArrayF32ToWasm0(colors, wasm.__wbindgen_malloc);
        var len5 = WASM_VECTOR_LEN;
        var ptr6 = isLikeNone(tangents) ? 0 : passArrayF32ToWasm0(tangents, wasm.__wbindgen_malloc);
        var len6 = WASM_VECTOR_LEN;
        var ptr7 = isLikeNone(topology_name) ? 0 : passStringToWasm0(topology_name, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        var len7 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_create_geometry(this.__wbg_ptr, ptr0, len0, ptr1, len1, ptr2, len2, ptr3, len3, ptr4, len4, ptr5, len5, ptr6, len6, ptr7, len7);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Frees a mesh. It must not be in use.
     * @param {number} id
     */
    remove_geometry(id) {
        const ret = wasm.triaengine_remove_geometry(this.__wbg_ptr, id);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Replaces the given streams of a mesh. All nodes that show it change.
     * @param {number} id
     * @param {Float32Array | null} [positions]
     * @param {Uint32Array | null} [indices]
     * @param {Float32Array | null} [normals]
     * @param {Float32Array | null} [uvs]
     * @param {Float32Array | null} [uvs1]
     * @param {Float32Array | null} [colors]
     * @param {Float32Array | null} [tangents]
     * @param {string | null} [topology_name]
     */
    update_geometry(id, positions, indices, normals, uvs, uvs1, colors, tangents, topology_name) {
        var ptr0 = isLikeNone(positions) ? 0 : passArrayF32ToWasm0(positions, wasm.__wbindgen_malloc);
        var len0 = WASM_VECTOR_LEN;
        var ptr1 = isLikeNone(indices) ? 0 : passArray32ToWasm0(indices, wasm.__wbindgen_malloc);
        var len1 = WASM_VECTOR_LEN;
        var ptr2 = isLikeNone(normals) ? 0 : passArrayF32ToWasm0(normals, wasm.__wbindgen_malloc);
        var len2 = WASM_VECTOR_LEN;
        var ptr3 = isLikeNone(uvs) ? 0 : passArrayF32ToWasm0(uvs, wasm.__wbindgen_malloc);
        var len3 = WASM_VECTOR_LEN;
        var ptr4 = isLikeNone(uvs1) ? 0 : passArrayF32ToWasm0(uvs1, wasm.__wbindgen_malloc);
        var len4 = WASM_VECTOR_LEN;
        var ptr5 = isLikeNone(colors) ? 0 : passArrayF32ToWasm0(colors, wasm.__wbindgen_malloc);
        var len5 = WASM_VECTOR_LEN;
        var ptr6 = isLikeNone(tangents) ? 0 : passArrayF32ToWasm0(tangents, wasm.__wbindgen_malloc);
        var len6 = WASM_VECTOR_LEN;
        var ptr7 = isLikeNone(topology_name) ? 0 : passStringToWasm0(topology_name, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        var len7 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_update_geometry(this.__wbg_ptr, id, ptr0, len0, ptr1, len1, ptr2, len2, ptr3, len3, ptr4, len4, ptr5, len5, ptr6, len6, ptr7, len7);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Id of a built-in shape. All nodes with the same shape share it.
     * @param {string} kind
     * @returns {number}
     */
    primitive_geometry(kind) {
        const ptr0 = passStringToWasm0(kind, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_primitive_geometry(this.__wbg_ptr, ptr0, len0);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Copies one stored nonempty static local mesh as owned UTF-8 OBJ.
     * The whole file fits max_bytes, at most 8 MiB, with 250,000 stored vertices
     * and 750,000 index items. Ordered triangle, line and point topology uses
     * the existing raw OBJ records; unsupported extra streams or nonopaque
     * colors are rejected. No scene, transform, render or geometry changes.
     * @param {number} id
     * @param {number} max_bytes
     * @returns {Uint8Array}
     */
    export_geometry_obj(id, max_bytes) {
        const ret = wasm.triaengine_export_geometry_obj(this.__wbg_ptr, id, max_bytes);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
        return v1;
    }
    /**
     * Copies one stored static local identity-indexed point cloud as owned ordinary
     * little-endian binary PCD. Complete file at most max_bytes and 8 MiB, with
     * 250,000 stored points. Explicit finite position/normal words, optional
     * exactly representable opaque sRGB8 colors, and bitwise zero UVs only.
     * No geometry, scene, material, transform, or ID mutation.
     * @param {number} id
     * @param {number} max_bytes
     * @returns {Uint8Array}
     */
    export_geometry_pcd(id, max_bytes) {
        const ret = wasm.triaengine_export_geometry_pcd(this.__wbg_ptr, id, max_bytes);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
        return v1;
    }
    /**
     * Copies one stored ordinary static local mesh as bounded binary little-endian PLY.
     * The whole file is limited to max_bytes, at most 8 MiB, and the regular
     * import vertex/index limits. Unsupported topology or streams are rejected.
     * No scene, transform, material, rendering or geometry allocation changes.
     * @param {number} id
     * @param {number} max_bytes
     * @returns {Uint8Array}
     */
    export_geometry_ply(id, max_bytes) {
        const ret = wasm.triaengine_export_geometry_ply(this.__wbg_ptr, id, max_bytes);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
        return v1;
    }
    /**
     * Copies one stored nonempty static local triangle mesh as owned binary STL.
     * The whole file fits max_bytes, at most 8 MiB, and 250,000 stored vertices.
     * Facet normals are geometric; primary UVs and authored normals are not stored.
     * Extra attribute streams are rejected. No scene, transform or render changes.
     * @param {number} id
     * @param {number} max_bytes
     * @returns {Uint8Array}
     */
    export_geometry_stl(id, max_bytes) {
        const ret = wasm.triaengine_export_geometry_stl(this.__wbg_ptr, id, max_bytes);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
        return v1;
    }
    /**
     * Builds independent static typography from bounded, caller-owned simple
     * TrueType glyf outlines. No node or material is created. Numeric options
     * are size, depth, reserved zero bevel size, reserved zero bevel segments.
     * The maxBytes cap covers the complete represented static mesh payload.
     * @param {Uint8Array} font
     * @param {string} text
     * @param {Float64Array} options
     * @param {number} max_bytes
     * @returns {number}
     */
    create_text_geometry(font, text, options, max_bytes) {
        const ptr0 = passArray8ToWasm0(font, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passStringToWasm0(text, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len1 = WASM_VECTOR_LEN;
        const ptr2 = passArrayF64ToWasm0(options, wasm.__wbindgen_malloc);
        const len2 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_create_text_geometry(this.__wbg_ptr, ptr0, len0, ptr1, len1, ptr2, len2, max_bytes);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Copies an arbitrary interval of authored stored index items as owned u32 words.
     * Packet: topology, vertex count, total index count, first index, selected count,
     * followed by the selected stored indices. The explicit cap covers the selected
     * payload only (not the five-word header), at most 64 MiB. No pose or GPU reads.
     * @param {number} id
     * @param {number} first_index
     * @param {number} index_count
     * @param {number} max_bytes
     * @returns {Uint32Array}
     */
    geometry_index_range(id, first_index, index_count, max_bytes) {
        const ret = wasm.triaengine_geometry_index_range(this.__wbg_ptr, id, first_index, index_count, max_bytes);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Bakes a finite, invertible column-major affine matrix into a new static
     * local geometry. Preserves represented streams and the source's normal
     * update policy. The stored payload (including hidden UV0) must fit the
     * caller's byte budget, at most 64 MiB; transport memory is additional.
     * @param {number} id
     * @param {Float32Array} matrix
     * @param {number} max_bytes
     * @returns {number}
     */
    transformed_geometry(id, matrix, max_bytes) {
        const ptr0 = passArrayF32ToWasm0(matrix, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_transformed_geometry(this.__wbg_ptr, id, ptr0, len0, max_bytes);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Copies a stored mesh's local position and index streams in one native read.
     * The little-endian packet starts with topology, vertex count and index count (u32),
     * followed by xyz f32 values and u32 indices. `max_bytes` bounds their combined payload
     * (excluding the header) to at most 64 MiB before allocation.
     * @param {number} id
     * @param {number} max_bytes
     * @returns {Uint8Array}
     */
    geometry_mesh_snapshot(id, max_bytes) {
        const ret = wasm.triaengine_geometry_mesh_snapshot(this.__wbg_ptr, id, max_bytes);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
        return v1;
    }
    /**
     * Copies one interval of one represented stored static local vertex stream.
     * Selectors 0/1/2/3/4/5/6 are positions, normals, primary sampling UVs,
     * UV1, complementary source UV0, RGBA colors and tangents, respectively.
     * The explicit cap covers only selected float32 payload bytes, at most 64 MiB.
     * Absent optional streams fail even for empty intervals. No pose or GPU reads.
     * @param {number} id
     * @param {number} attribute
     * @param {number} first_vertex
     * @param {number} vertex_count
     * @param {number} max_bytes
     * @returns {Float32Array}
     */
    geometry_attribute_range(id, attribute, first_vertex, vertex_count, max_bytes) {
        const ret = wasm.triaengine_geometry_attribute_range(this.__wbg_ptr, id, attribute, first_vertex, vertex_count, max_bytes);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Copies one stored nonempty static local line mesh as owned binary
     * little-endian edge-only PLY. The complete file fits max_bytes (at most
     * 8 MiB), 250,000 stored vertices and 750,000 index items. Retains every
     * ordered pair and all supported vertex attributes without scene mutation.
     * @param {number} id
     * @param {number} max_bytes
     * @returns {Uint8Array}
     */
    export_geometry_ply_edges(id, max_bytes) {
        const ret = wasm.triaengine_export_geometry_ply_edges(this.__wbg_ptr, id, max_bytes);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
        return v1;
    }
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
     * @param {number} id
     * @param {number} first_vertex
     * @param {Float32Array} uvs
     * @param {number} max_bytes
     */
    update_geometry_uvs_range(id, first_vertex, uvs, max_bytes) {
        const ptr0 = passArrayF32ToWasm0(uvs, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_update_geometry_uvs_range(this.__wbg_ptr, id, first_vertex, ptr0, len0, max_bytes);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Copies one stored nonempty local triangle geometry to owned Magics-style
     * binary STL with exactly representable facet RGB and common alpha8.
     * The complete file fits max_bytes, at most 8 MiB, and 250,000 stored vertices.
     * No other streams, scene, transform, material, rendering or ID changes.
     * @param {number} id
     * @param {number} max_bytes
     * @returns {Uint8Array}
     */
    export_geometry_stl_magics(id, max_bytes) {
        const ret = wasm.triaengine_export_geometry_stl_magics(this.__wbg_ptr, id, max_bytes);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
        return v1;
    }
    /**
     * Merges compatible stored static meshes into a new independent geometry.
     * The explicit limits count stored vertices and indices, and the 64 MiB
     * cap covers stored mesh payload (temporary transport memory is additional).
     * @param {Uint32Array} ids
     * @param {number} max_vertices
     * @param {number} max_indices
     * @returns {number}
     */
    merge_compatible_geometries(ids, max_vertices, max_indices) {
        const ptr0 = passArray32ToWasm0(ids, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_merge_compatible_geometries(this.__wbg_ptr, ptr0, len0, max_vertices, max_indices);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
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
     * @param {number} id
     * @param {number} max_bytes
     */
    recompute_geometry_tangents(id, max_bytes) {
        const ret = wasm.triaengine_recompute_geometry_tangents(this.__wbg_ptr, id, max_bytes);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Copies all represented static local geometry attributes in independent little-endian bytes.
     * Header: version 1, topology, vertex count, index count, optional stream flags (u32).
     * Flags 1/2/4/8 denote stored UV1, complementary source UV0, RGBA colors and tangents.
     * Streams are positions, normals, primary sampling UVs, flagged streams in that order,
     * and explicit indices. `max_bytes` caps their combined payload (not the 20-byte header)
     * to 64 MiB. No pose sampling, rendering or geometry mutation.
     * @param {number} id
     * @param {number} max_bytes
     * @returns {Uint8Array}
     */
    geometry_attributes_snapshot(id, max_bytes) {
        const ret = wasm.triaengine_geometry_attributes_snapshot(this.__wbg_ptr, id, max_bytes);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
        return v1;
    }
    /**
     * Replaces a contiguous range of an existing stored linear RGBA stream.
     *
     * The geometry ID, mesh handle, topology, all other stored streams and
     * normal update policy are retained. The complete static payload, including
     * hidden UV0, must fit max_bytes (at most 64 MiB). Transport and rebuild
     * temporaries are additional. Missing colors, skin/morph streams, empty
     * or out-of-range edits and nonfinite values are rejected before mutation.
     * An exact bitwise no-op retains the allocation and primitive cache.
     * @param {number} id
     * @param {number} first_vertex
     * @param {Float32Array} rgba
     * @param {number} max_bytes
     */
    update_geometry_colors_range(id, first_vertex, rgba, max_bytes) {
        const ptr0 = passArrayF32ToWasm0(rgba, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_update_geometry_colors_range(this.__wbg_ptr, id, first_vertex, ptr0, len0, max_bytes);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Replaces a nonempty interval of stored scalar index items, with the
     * same cardinality and topology. The explicit max_bytes bounds the
     * complete represented static mesh (including hidden UV0), at most
     * 64 MiB. Transport and full native rebuild temporaries are additional.
     * Skin and morph streams are rejected. Exact no-ops retain the shared
     * allocation and primitive cache; changed connectivity uses the existing
     * whole-stream rebuild and normal policy without changing the handle.
     * @param {number} id
     * @param {number} first_index
     * @param {Uint32Array} indices
     * @param {number} max_bytes
     */
    update_geometry_indices_range(id, first_index, indices, max_bytes) {
        const ptr0 = passArray32ToWasm0(indices, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_update_geometry_indices_range(this.__wbg_ptr, id, first_index, ptr0, len0, max_bytes);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * One bounded closest-point query on the stored static indexed triangle surface.
     *
     * Empty `matrix` selects local units; 16 column-major finite affine numbers
     * select explicit world units, including singular/reflected/sheared transforms.
     * The triangle-occurrence cap applies before the scan, even to misses. The
     * result has 11 f64 words (triangle, distance, xyz, original vertex indices,
     * barycentric weights), or is empty for no representable hit at the inclusive
     * cutoff. No node placement, visibility, pose, renderer or resource mutation.
     * @param {number} id
     * @param {Float32Array} point
     * @param {number} max_distance
     * @param {number} max_triangles
     * @param {Float32Array} matrix
     * @returns {Float64Array}
     */
    geometry_closest_surface_point(id, point, max_distance, max_triangles, matrix) {
        const ptr0 = passArrayF32ToWasm0(point, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passArrayF32ToWasm0(matrix, wasm.__wbindgen_malloc);
        const len1 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_geometry_closest_surface_point(this.__wbg_ptr, id, ptr0, len0, max_distance, max_triangles, ptr1, len1);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v3 = getArrayF64FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 8, 8);
        return v3;
    }
    /**
     * Edits a contiguous range of stored local positions, retaining the ID,
     * handle, topology, other streams and existing normal update policy.
     * Static mesh payload (including hidden UV0) is bounded by max_bytes,
     * at most 64 MiB; temporary rebuild and transport memory are additional.
     * Skin and morph streams are rejected. An exact bitwise no-op does not
     * replace the shared allocation or evict a cached primitive.
     * @param {number} id
     * @param {number} first_vertex
     * @param {Float32Array} positions
     * @param {number} max_bytes
     */
    update_geometry_positions_range(id, first_vertex, positions, max_bytes) {
        const ptr0 = passArrayF32ToWasm0(positions, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_update_geometry_positions_range(this.__wbg_ptr, id, first_vertex, ptr0, len0, max_bytes);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Recomputes the stored indexed triangle mesh's base normals in place.
     *
     * Retains the geometry ID, other vertex streams and normal update policy.
     * Non-triangles, tangent attributes and nonempty normal/tangent morph
     * deltas are rejected before replacing the mesh or retiring its cache entry.
     * @param {number} id
     */
    recompute_geometry_smooth_normals(id) {
        const ret = wasm.triaengine_recompute_geometry_smooth_normals(this.__wbg_ptr, id);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Returns `[origin x, y, z, unit direction x, y, z]` of the unbounded
     * camera ray through NDC (positive Y is up), starting on the near plane.
     * @param {number} ndc_x
     * @param {number} ndc_y
     * @returns {Float32Array}
     */
    camera_ray(ndc_x, ndc_y) {
        const ret = wasm.triaengine_camera_ray(this.__wbg_ptr, ndc_x, ndc_y);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Moves the camera along its view direction until a node, or the scene, fits into the
     * picture, `margin` times as far as needed. Returns false if there is no mesh.
     * @param {number | null | undefined} id
     * @param {number} margin
     * @returns {boolean}
     */
    fit_camera(id, margin) {
        const ret = wasm.triaengine_fit_camera(this.__wbg_ptr, isLikeNone(id) ? 0x100000001 : (id) >>> 0, margin);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] !== 0;
    }
    /**
     * Slides the view by a pointer movement in pixels.
     * @param {number} dx
     * @param {number} dy
     * @param {number} height
     */
    pan_controls(dx, dy, height) {
        const ret = wasm.triaengine_pan_controls(this.__wbg_ptr, dx, dy, height);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * `[eye, target, fov y, near, far]` of the retained perspective camera, 9 numbers.
     * Use `orthographic_camera_bounds_values` to query the active orthographic setup.
     * @returns {Float32Array}
     */
    camera_values() {
        const ret = wasm.triaengine_camera_values(this.__wbg_ptr);
        var v1 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Ends orbit controls. The camera stays where it is.
     */
    stop_controls() {
        wasm.triaengine_stop_controls(this.__wbg_ptr);
    }
    /**
     * Zooms by a factor, below 1 for closer, towards a point in normalized device coordinates.
     * @param {number} factor
     * @param {number} ndc_x
     * @param {number} ndc_y
     */
    zoom_controls(factor, ndc_x, ndc_y) {
        const ret = wasm.triaengine_zoom_controls(this.__wbg_ptr, factor, ndc_x, ndc_y);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Starts orbit controls at the current view. Angles are radians.
     * @param {number} smoothing
     * @param {number} auto_rotate
     * @param {boolean} ground
     * @param {number} min_distance
     * @param {number} max_distance
     * @param {number} min_elevation
     * @param {number} max_elevation
     */
    start_controls(smoothing, auto_rotate, ground, min_distance, max_distance, min_elevation, max_elevation) {
        const ret = wasm.triaengine_start_controls(this.__wbg_ptr, smoothing, auto_rotate, ground, min_distance, max_distance, min_elevation, max_elevation);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Turns the view by a pointer movement in pixels of an element `height` pixels high.
     * @param {number} dx
     * @param {number} dy
     * @param {number} height
     */
    rotate_controls(dx, dy, height) {
        const ret = wasm.triaengine_rotate_controls(this.__wbg_ptr, dx, dy, height);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Owned column-major world-to-view, view-to-clip and combined matrices
     * of the active unjittered camera (48 floats). An empty region selects
     * the full viewport; otherwise pass [x, y, width, height] in top-left
     * physical pixels. The native sub-view validates bounds and represented
     * projection without changing pose, clip depth, scene or render history.
     * @param {Uint32Array} region
     * @returns {Float32Array}
     */
    camera_view_matrices(region) {
        const ptr0 = passArray32ToWasm0(region, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_camera_view_matrices(this.__wbg_ptr, ptr0, len0);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v2 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v2;
    }
    /**
     * Whether the native pointer controls are still active after a scene import.
     * @returns {boolean}
     */
    camera_controls_active() {
        const ret = wasm.triaengine_camera_controls_active(this.__wbg_ptr);
        return ret !== 0;
    }
    /**
     * Frames a node or the whole scene using the active orthographic
     * camera and the same conservative bounds policy as world_bounds.
     * Preserves orientation, authored rectangle aspect and relative offset.
     * The finite margin must be >= 1. Empty bounds return false; invalid or
     * unrepresentable requests leave the active camera unchanged.
     * @param {number | null | undefined} id
     * @param {number} margin
     * @returns {boolean}
     */
    fit_orthographic_camera(id, margin) {
        const ret = wasm.triaengine_fit_orthographic_camera(this.__wbg_ptr, isLikeNone(id) ? 0x100000001 : (id) >>> 0, margin);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] !== 0;
    }
    /**
     * Activates an explicitly authored symmetric orthographic camera.
     * Magnifications are positive half-extents; resize does not change them.
     * End orbit first. Projected Gaussian splat batches require perspective.
     * Every failed validation preserves the active projection and scene.
     * @param {Float32Array} eye
     * @param {Float32Array} target
     * @param {Float32Array} up
     * @param {number} x_mag
     * @param {number} y_mag
     * @param {number} near
     * @param {number} far
     */
    set_orthographic_camera(eye, target, up, x_mag, y_mag, near, far) {
        const ptr0 = passArrayF32ToWasm0(eye, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passArrayF32ToWasm0(target, wasm.__wbindgen_malloc);
        const len1 = WASM_VECTOR_LEN;
        const ptr2 = passArrayF32ToWasm0(up, wasm.__wbindgen_malloc);
        const len2 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_set_orthographic_camera(this.__wbg_ptr, ptr0, len0, ptr1, len1, ptr2, len2, x_mag, y_mag, near, far);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Owned `[eye3, target3, up3, xMag, yMag, near, far]` of the active
     * orthographic camera, or an empty list for perspective. Magnifications
     * are half-extents only; use `orthographic_camera_bounds_values` to
     * distinguish asymmetric bounds without losing their authored offsets.
     * @returns {Float32Array}
     */
    orthographic_camera_values() {
        const ret = wasm.triaengine_orthographic_camera_values(this.__wbg_ptr);
        var v1 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Activates an explicitly authored orthographic camera at its fixed eye.
     * Ordered finite view-space bounds may be asymmetric and survive resize.
     * End orbit first; projected Gaussian splat batches require perspective.
     * An invalid pose, projection or viewport ray leaves the previous camera intact.
     * @param {Float32Array} eye
     * @param {Float32Array} target
     * @param {Float32Array} up
     * @param {number} left
     * @param {number} right
     * @param {number} bottom
     * @param {number} top
     * @param {number} near
     * @param {number} far
     */
    set_orthographic_camera_bounds(eye, target, up, left, right, bottom, top, near, far) {
        const ptr0 = passArrayF32ToWasm0(eye, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passArrayF32ToWasm0(target, wasm.__wbindgen_malloc);
        const len1 = WASM_VECTOR_LEN;
        const ptr2 = passArrayF32ToWasm0(up, wasm.__wbindgen_malloc);
        const len2 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_set_orthographic_camera_bounds(this.__wbg_ptr, ptr0, len0, ptr1, len1, ptr2, len2, left, right, bottom, top, near, far);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Owned `[eye3, target3, up3, left, right, bottom, top, near, far]`
     * of the active orthographic camera (symmetric or not), empty for perspective.
     * @returns {Float32Array}
     */
    orthographic_camera_bounds_values() {
        const ret = wasm.triaengine_orthographic_camera_bounds_values(this.__wbg_ptr);
        var v1 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Advances animations and camera controls. Returns whether anything still moves.
     * @param {number} dt
     * @returns {boolean}
     */
    update(dt) {
        const ret = wasm.triaengine_update(this.__wbg_ptr, dt);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] !== 0;
    }
    /**
     * The authored world-up vector of the active camera.
     * @returns {Float32Array}
     */
    camera_up() {
        const ret = wasm.triaengine_camera_up(this.__wbg_ptr);
        var v1 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Advances physics simulation by `dt` seconds and syncs body transforms to linked scene nodes.
     * A nonsingular sheared parent still permits position synchronization, retaining the node's
     * local rotation when a parent TRS cannot be recovered. Singular parents keep their pose.
     * @param {number} dt
     * @returns {number}
     */
    step_physics(dt) {
        const ret = wasm.triaengine_step_physics(this.__wbg_ptr, dt);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Binds a dynamic box rigid body to an existing scene node. Mass 0 makes it immovable.
     * @param {number} node_idx
     * @param {number} hx
     * @param {number} hy
     * @param {number} hz
     * @param {number} mass
     * @returns {number}
     */
    add_physics_box(node_idx, hx, hy, hz, mass) {
        const ret = wasm.triaengine_add_physics_box(this.__wbg_ptr, node_idx, hx, hy, hz, mass);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Casts a world-space ray against the solid physics colliders, not the visible scene.
     * Returns the stable body id, distance, hit point xyz and outward normal xyz (or no values).
     * @param {Float32Array} origin
     * @param {Float32Array} direction
     * @param {number} max_distance
     * @returns {Float64Array}
     */
    raycast_physics(origin, direction, max_distance) {
        const ptr0 = passArrayF32ToWasm0(origin, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passArrayF32ToWasm0(direction, wasm.__wbindgen_malloc);
        const len1 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_raycast_physics(this.__wbg_ptr, ptr0, len0, ptr1, len1, max_distance);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v3 = getArrayF64FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 8, 8);
        return v3;
    }
    /**
     * Takes a snapshot of a triangle geometry as one-sided, fixed world-space terrain.
     * Rotation is an xyzw quaternion. The collider lasts until scene replacement or disposal.
     * @param {number} geometry
     * @param {Float32Array} position
     * @param {Float32Array} rotation
     * @returns {number}
     */
    add_physics_mesh(geometry, position, rotation) {
        const ptr0 = passArrayF32ToWasm0(position, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passArrayF32ToWasm0(rotation, wasm.__wbindgen_malloc);
        const len1 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_add_physics_mesh(this.__wbg_ptr, geometry, ptr0, len0, ptr1, len1);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Holds two bodies together at a world-space anchor; they can rotate freely.
     * @param {number} a
     * @param {number} b
     * @param {Float32Array} anchor
     * @returns {number}
     */
    join_physics_ball(a, b, anchor) {
        const ptr0 = passArrayF32ToWasm0(anchor, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_join_physics_ball(this.__wbg_ptr, a, b, ptr0, len0);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Adds a static horizontal ground plane at `y` to the physics world.
     * @param {number} y
     * @returns {number}
     */
    add_physics_ground(y) {
        const ret = wasm.triaengine_add_physics_ground(this.__wbg_ptr, y);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Binds a dynamic sphere rigid body to an existing scene node. Mass 0 makes it immovable.
     * @param {number} node_idx
     * @param {number} radius
     * @param {number} mass
     * @returns {number}
     */
    add_physics_sphere(node_idx, radius, mass) {
        const ret = wasm.triaengine_add_physics_sphere(this.__wbg_ptr, node_idx, radius, mass);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Pins two bodies at the world-space anchor, permitting rotation around the given world axis.
     * @param {number} a
     * @param {number} b
     * @param {Float32Array} anchor
     * @param {Float32Array} axis
     * @returns {number}
     */
    join_physics_hinge(a, b, anchor, axis) {
        const ptr0 = passArrayF32ToWasm0(anchor, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passArrayF32ToWasm0(axis, wasm.__wbindgen_malloc);
        const len1 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_join_physics_hinge(this.__wbg_ptr, a, b, ptr0, len0, ptr1, len1);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Binds a capsule along the node's local +Y axis. Half height is half the cylinder length,
     * excluding the hemispheres. Mass 0 makes it immovable.
     * @param {number} node_idx
     * @param {number} radius
     * @param {number} half_height
     * @param {number} mass
     * @returns {number}
     */
    add_physics_capsule(node_idx, radius, half_height, mass) {
        const ret = wasm.triaengine_add_physics_capsule(this.__wbg_ptr, node_idx, radius, half_height, mass);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Releases the joint and wakes both its bodies.
     * @param {number} joint
     */
    remove_physics_joint(joint) {
        const ret = wasm.triaengine_remove_physics_joint(this.__wbg_ptr, joint);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Holds the initial distance between two distinct world-space anchor points.
     * @param {number} a
     * @param {number} b
     * @param {Float32Array} anchor_a
     * @param {Float32Array} anchor_b
     * @returns {number}
     */
    join_physics_distance(a, b, anchor_a, anchor_b) {
        const ptr0 = passArrayF32ToWasm0(anchor_a, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passArrayF32ToWasm0(anchor_b, wasm.__wbindgen_malloc);
        const len1 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_join_physics_distance(this.__wbg_ptr, a, b, ptr0, len0, ptr1, len1);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * `[width, height]` of a texture.
     * @param {number} id
     * @returns {Uint32Array}
     */
    texture_size(id) {
        const ret = wasm.triaengine_texture_size(this.__wbg_ptr, id);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Adds an independent decoded texture view, sharing immutable level-zero
     * RGBA texels but retaining a distinct resource identity. Existing material
     * bindings are unchanged. Compressed and stored-pyramid textures are not
     * admitted by this level-zero clone API.
     * @param {number} id
     * @returns {number}
     */
    clone_texture(id) {
        const ret = wasm.triaengine_clone_texture(this.__wbg_ptr, id);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Adds an image of RGBA bytes, top row first, and returns its id.
     * @param {number} width
     * @param {number} height
     * @param {Uint8Array} rgba
     * @param {string} space
     * @param {string} wrap_u
     * @param {string} wrap_v
     * @returns {number}
     */
    create_texture(width, height, rgba, space, wrap_u, wrap_v) {
        const ptr0 = passArray8ToWasm0(rgba, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passStringToWasm0(space, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len1 = WASM_VECTOR_LEN;
        const ptr2 = passStringToWasm0(wrap_u, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len2 = WASM_VECTOR_LEN;
        const ptr3 = passStringToWasm0(wrap_v, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len3 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_create_texture(this.__wbg_ptr, width, height, ptr0, len0, ptr1, len1, ptr2, len2, ptr3, len3);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Frees a texture. It must not be in use.
     * @param {number} id
     */
    remove_texture(id) {
        const ret = wasm.triaengine_remove_texture(this.__wbg_ptr, id);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Replaces the pixels, and the size if it differs, in every material that shows the
     * texture.
     * @param {number} id
     * @param {number} width
     * @param {number} height
     * @param {Uint8Array} rgba
     */
    update_texture(id, width, height, rgba) {
        const ptr0 = passArray8ToWasm0(rgba, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_update_texture(this.__wbg_ptr, id, width, height, ptr0, len0);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Changes the wrapping and filter of an existing texture. Omitted settings
     * retain their current values, including an authored level-zero linear
     * policy. Explicitly choosing a filter selects the ordinary native
     * filter policy. Pixel data and resource IDs stay unchanged.
     * @param {number} id
     * @param {string | null} [wrap_u]
     * @param {string | null} [wrap_v]
     * @param {string | null} [sampling]
     */
    set_texture_sampling(id, wrap_u, wrap_v, sampling) {
        var ptr0 = isLikeNone(wrap_u) ? 0 : passStringToWasm0(wrap_u, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        var len0 = WASM_VECTOR_LEN;
        var ptr1 = isLikeNone(wrap_v) ? 0 : passStringToWasm0(wrap_v, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        var len1 = WASM_VECTOR_LEN;
        var ptr2 = isLikeNone(sampling) ? 0 : passStringToWasm0(sampling, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        var len2 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_set_texture_sampling(this.__wbg_ptr, id, ptr0, len0, ptr1, len1, ptr2, len2);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Copies a nonempty rectangle of stored decoded level-zero RGBA8 bytes.
     * The payload budget bounds only the requested rectangle (at most 64 MiB).
     * The eleven little-endian u32 header words describe the full dimensions,
     * rectangle, color space, U/V wrapping, filter and linear-level-zero flag.
     * No mip filtering, GPU readback, color conversion or full-image copy.
     * @param {number} id
     * @param {number} x
     * @param {number} y
     * @param {number} width
     * @param {number} height
     * @param {number} max_bytes
     * @returns {Uint8Array}
     */
    texture_pixel_region(id, x, y, width, height, max_bytes) {
        const ret = wasm.triaengine_texture_pixel_region(this.__wbg_ptr, id, x, y, width, height, max_bytes);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
        return v1;
    }
    /**
     * Returns owned ordered pairs of registered material IDs and authored
     * texture-slot masks for the live texture view. Bits zero through five
     * identify base color, normal, metallic-roughness, occlusion, emissive
     * and matcap slots respectively. The budget admits the complete live
     * material registry (zero through 65536 entries), not just matches.
     * This observes material handles, including unbound or hidden users,
     * without reading texels, rendering or changing the scene.
     * @param {number} id
     * @param {number} max_materials
     * @returns {Uint32Array}
     */
    texture_material_uses(id, max_materials) {
        const ret = wasm.triaengine_texture_material_uses(this.__wbg_ptr, id, max_materials);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Edits a nonempty top-first RGBA8 rectangle of a live decoded level-zero
     * texture without changing its size, ID or material bindings. The entire
     * stored RGBA payload (not just the rectangle) must be within max_bytes,
     * at most 64 MiB. Compressed textures, stored mip pyramids and active CPU
     * mip sampling are rejected. A byte-identical edit keeps the old view;
     * changed texels use an independent immutable backing with the existing
     * sampling metadata. This does not issue a partial GPU upload.
     * @param {number} id
     * @param {number} x
     * @param {number} y
     * @param {number} width
     * @param {number} height
     * @param {Uint8Array} rgba
     * @param {number} max_bytes
     */
    update_texture_region(id, x, y, width, height, rgba, max_bytes) {
        const ptr0 = passArray8ToWasm0(rgba, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_update_texture_region(this.__wbg_ptr, id, x, y, width, height, ptr0, len0, max_bytes);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Copies the stored decoded level-zero RGBA8 pixels and sampling metadata.
     * The little-endian packet contains seven u32 header values, then the
     * original top-first RGBA bytes. The payload budget is at most 64 MiB.
     * GPU-compressed views have no decoded RGBA here and are rejected.
     * @param {number} id
     * @param {number} max_bytes
     * @returns {Uint8Array}
     */
    texture_pixel_snapshot(id, max_bytes) {
        const ret = wasm.triaengine_texture_pixel_snapshot(this.__wbg_ptr, id, max_bytes);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
        return v1;
    }
    /**
     * Reinterprets the stored RGB texels as sRGB or linear, without converting
     * or copying them, and keeps the same texture ID. All referencing materials
     * use the new view; independently cloned texture IDs are unaffected.
     * Compressed textures and stored mip pyramids are not admitted. A texture
     * used by any live normal, metallic-roughness or occlusion slot must stay
     * linear, even if that material is not bound to a node.
     * @param {number} id
     * @param {string} space
     */
    set_texture_color_space(id, space) {
        const ptr0 = passStringToWasm0(space, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_set_texture_color_space(this.__wbg_ptr, id, ptr0, len0);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Reads the authoritative stored texture metadata without copying texels.
     * The owned packet contains twelve u32 values: dimensions, color space,
     * U/V wrapping, filter, explicit linear-level-zero flag, stored and
     * theoretical maximum mip counts, storage family, alpha-known flag and
     * alpha byte (zero when unknown). Storage families are decoded RGBA8
     * (0), BC7 (1), ETC2 RGBA8 (2) and ASTC 4x4 RGBA (3).
     * No decoding, rendering, or device/mip-residency query is performed.
     * @param {number} id
     * @returns {Uint32Array}
     */
    texture_metadata_snapshot(id) {
        const ret = wasm.triaengine_texture_metadata_snapshot(this.__wbg_ptr, id);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Adds an RGBA image with the given sampling filter. `nearest` uses
     * mip level zero on both renderers; `linear` keeps the default behavior.
     * @param {number} width
     * @param {number} height
     * @param {Uint8Array} rgba
     * @param {string} space
     * @param {string} wrap_u
     * @param {string} wrap_v
     * @param {string} sampling
     * @returns {number}
     */
    create_texture_with_filter(width, height, rgba, space, wrap_u, wrap_v, sampling) {
        const ptr0 = passArray8ToWasm0(rgba, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passStringToWasm0(space, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len1 = WASM_VECTOR_LEN;
        const ptr2 = passStringToWasm0(wrap_u, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len2 = WASM_VECTOR_LEN;
        const ptr3 = passStringToWasm0(wrap_v, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len3 = WASM_VECTOR_LEN;
        const ptr4 = passStringToWasm0(sampling, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len4 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_create_texture_with_filter(this.__wbg_ptr, width, height, ptr0, len0, ptr1, len1, ptr2, len2, ptr3, len3, ptr4, len4);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Changes the named fields of a material, or of a new one without `id`. Returns its id.
     *
     * `names` is separated by commas and `values` holds the numbers of each field in turn.
     * An error changes nothing.
     * @param {number | null | undefined} id
     * @param {string} names
     * @param {Float64Array} values
     * @returns {number}
     */
    set_material(id, names, values) {
        const ptr0 = passStringToWasm0(names, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passArrayF64ToWasm0(values, wasm.__wbindgen_malloc);
        const len1 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_set_material(this.__wbg_ptr, isLikeNone(id) ? 0x100000001 : (id) >>> 0, ptr0, len0, ptr1, len1);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Adds an independent editable material ID with the same current values.
     * Referenced texture views and the custom shader handle remain shared.
     * The source and existing node bindings are unchanged.
     * @param {number} id
     * @returns {number}
     */
    clone_material(id) {
        const ret = wasm.triaengine_clone_material(this.__wbg_ptr, id);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Numbers of the named fields of a material, in the form that `set_material` takes.
     * @param {number} id
     * @param {string} names
     * @returns {Float64Array}
     */
    material_values(id, names) {
        const ptr0 = passStringToWasm0(names, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_material_values(this.__wbg_ptr, id, ptr0, len0);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v2 = getArrayF64FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 8, 8);
        return v2;
    }
    /**
     * Frees a material. It must not be in use.
     * @param {number} id
     */
    remove_material(id) {
        const ret = wasm.triaengine_remove_material(this.__wbg_ptr, id);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Kind of a light: `"directional"`, `"point"`, `"spot"` or `"rect"`.
     * @param {number} id
     * @returns {string}
     */
    light_kind(id) {
        let deferred2_0;
        let deferred2_1;
        try {
            const ret = wasm.triaengine_light_kind(this.__wbg_ptr, id);
            var ptr1 = ret[0];
            var len1 = ret[1];
            if (ret[3]) {
                ptr1 = 0; len1 = 0;
                throw takeFromExternrefTable0(ret[2]);
            }
            deferred2_0 = ptr1;
            deferred2_1 = len1;
            return getStringFromWasm0(ptr1, len1);
        } finally {
            wasm.__wbindgen_free(deferred2_0, deferred2_1, 1);
        }
    }
    /**
     * Sets the light that reaches every surface from everywhere.
     * @param {number} r
     * @param {number} g
     * @param {number} b
     */
    set_ambient(r, g, b) {
        const ret = wasm.triaengine_set_ambient(this.__wbg_ptr, r, g, b);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Lets a light follow a node, or stand still again without one.
     * Detaching keeps the stored values; callers that want the current world
     * pose before a draw can obtain it with `light_resolved_values`.
     * @param {number} id
     * @param {number | null} [node]
     */
    attach_light(id, node) {
        const ret = wasm.triaengine_attach_light(this.__wbg_ptr, id, isLikeNone(node) ? 0x100000001 : (node) >>> 0);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Numbers of a light in the order that `add_light` takes.
     * @param {number} id
     * @returns {Float32Array}
     */
    light_values(id) {
        const ret = wasm.triaengine_light_values(this.__wbg_ptr, id);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Removes a light with its shadow.
     * @param {number} id
     */
    remove_light(id) {
        const ret = wasm.triaengine_remove_light(this.__wbg_ptr, id);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Authored attachment and shadow ownership of one regular light, without
     * resolving its world pose, drawing, or changing the rig.
     *
     * The owned packet is `[node_present, node_id, shadow_present, near, bias]`.
     * Presence flags are exactly 0 or 1; absent payload fields are +0. Node
     * numbers (including 0) retain all u32 bits. Authored shadow settings are
     * widened from f32 without the projection-time near clamp or bias offset.
     * @param {number} id
     * @returns {Float64Array}
     */
    light_binding(id) {
        const ret = wasm.triaengine_light_binding(this.__wbg_ptr, id);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayF64FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 8, 8);
        return v1;
    }
    /**
     * Sets the light from sky and ground.
     * @param {number} sky_r
     * @param {number} sky_g
     * @param {number} sky_b
     * @param {number} ground_r
     * @param {number} ground_g
     * @param {number} ground_b
     * @param {number} intensity
     */
    set_hemisphere(sky_r, sky_g, sky_b, ground_r, ground_g, ground_b, intensity) {
        const ret = wasm.triaengine_set_hemisphere(this.__wbg_ptr, sky_r, sky_g, sky_b, ground_r, ground_g, ground_b, intensity);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Turns the light from sky and ground off.
     */
    clear_hemisphere() {
        wasm.triaengine_clear_hemisphere(this.__wbg_ptr);
    }
    /**
     * Turns the shadow of a point or spot light on or off.
     * @param {number} id
     * @param {boolean} on
     * @param {number} near
     * @param {number} bias
     */
    set_light_shadow(id, on, near, bias) {
        const ret = wasm.triaengine_set_light_shadow(this.__wbg_ptr, id, on, near, bias);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Adopts a Radiance RGBE HDR environment, with bounded native decoding and
     * spherical harmonic preparation. Invalid input leaves the previous IBL intact.
     * No frame is drawn. The encoded data is not retained.
     * @param {Uint8Array} bytes
     * @param {number} intensity
     */
    set_hdr_environment(bytes, intensity) {
        const ptr0 = passArray8ToWasm0(bytes, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_set_hdr_environment(this.__wbg_ptr, ptr0, len0, intensity);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Numbers of one light at its current node-resolved pose, without drawing
     * or changing the live rig. The regular `light_values` remain the stored
     * values for edits and rollback. Only this light's node is resolved.
     * @param {number} id
     * @returns {Float32Array}
     */
    light_resolved_values(id) {
        const ret = wasm.triaengine_light_resolved_values(this.__wbg_ptr, id);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Adopts owned equirectangular linear RGB f32 pixels as the environment.
     * Positive dimensions up to 4096, at most 4 Mi pixels, and exactly three
     * finite nonnegative values up to 65504 per pixel are required. Failed
     * validation or preparation leaves the previous IBL intact.
     * @param {number} width
     * @param {number} height
     * @param {Float32Array} data
     * @param {number} intensity
     */
    set_hdr_environment_pixels(width, height, data, intensity) {
        const ptr0 = passArrayF32ToWasm0(data, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_set_hdr_environment_pixels(this.__wbg_ptr, width, height, ptr0, len0, intensity);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Turns cascaded shadows of the sun on.
     * @param {number} cascades
     * @param {number} resolution
     * @param {number} max_distance
     * @param {number} lambda
     * @param {number} depth_bias
     * @param {number} normal_bias
     */
    set_csm(cascades, resolution, max_distance, lambda, depth_bias, normal_bias) {
        const ret = wasm.triaengine_set_csm(this.__wbg_ptr, cascades, resolution, max_distance, lambda, depth_bias, normal_bias);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Adds a `"directional"`, `"point"`, `"spot"` or `"rect"` light and returns its id.
     *
     * Directional lights take the direction towards them, color and intensity. Points take position, color, intensity and range. Spots take position, direction, color,
     * intensity, range, inner and outer angle. Rectangles take position, rotation as
     * `[x, y, z, w]`, color, intensity, width and height.
     * @param {string} kind
     * @param {Float32Array} values
     * @returns {number}
     */
    add_light(kind, values) {
        const ptr0 = passStringToWasm0(kind, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passArrayF32ToWasm0(values, wasm.__wbindgen_malloc);
        const len1 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_add_light(this.__wbg_ptr, ptr0, len0, ptr1, len1);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Turns cascaded shadows off.
     */
    clear_csm() {
        wasm.triaengine_clear_csm(this.__wbg_ptr);
    }
    /**
     * Turns image based lighting off.
     */
    clear_ibl() {
        wasm.triaengine_clear_ibl(this.__wbg_ptr);
    }
    /**
     * Turns the sun off.
     */
    clear_sun() {
        wasm.triaengine_clear_sun(this.__wbg_ptr);
    }
    /**
     * Ids of all directional, point, spot and rect lights. The sun has none.
     * @returns {Uint32Array}
     */
    light_ids() {
        const ret = wasm.triaengine_light_ids(this.__wbg_ptr);
        var v1 = getArrayU32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
    }
    /**
     * Replaces the numbers of a light.
     * @param {number} id
     * @param {Float32Array} values
     */
    set_light(id, values) {
        const ptr0 = passArrayF32ToWasm0(values, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_set_light(this.__wbg_ptr, id, ptr0, len0);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Encodes the latest CPU render into a standards-compliant PNG byte buffer.
     * @returns {Uint8Array}
     */
    export_png() {
        const ret = wasm.triaengine_export_png(this.__wbg_ptr);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
        return v1;
    }
    /**
     * Extracts a frame and renders it via the deterministic CPU `SoftwareFramebuffer`,
     * returning tightly packed RGBA8 bytes (`width * height * 4`).
     * @returns {Uint8Array}
     */
    render_cpu() {
        const ret = wasm.triaengine_render_cpu(this.__wbg_ptr);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
        return v1;
    }
    /**
     * Updates the perspective camera pose and projection.
     * @param {number} eye_x
     * @param {number} eye_y
     * @param {number} eye_z
     * @param {number} target_x
     * @param {number} target_y
     * @param {number} target_z
     * @param {number} fov_y
     * @param {number} near
     * @param {number} far
     */
    set_camera(eye_x, eye_y, eye_z, target_x, target_y, target_z, fov_y, near, far) {
        const ret = wasm.triaengine_set_camera(this.__wbg_ptr, eye_x, eye_y, eye_z, target_x, target_y, target_z, fov_y, near, far);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Enables exponential-squared atmospheric fog.
     * @param {number} r
     * @param {number} g
     * @param {number} b
     * @param {number} density
     */
    set_fog_exp2(r, g, b, density) {
        const ret = wasm.triaengine_set_fog_exp2(this.__wbg_ptr, r, g, b, density);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Renders a frame and returns the WASM linear memory pointer to the internal RGBA8 pixels
     * for zero-copy `Uint8ClampedArray` blitting.
     * @returns {number}
     */
    render_cpu_ptr() {
        const ret = wasm.triaengine_render_cpu_ptr(this.__wbg_ptr);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Returns a JSON telemetry snapshot of live engine statistics.
     * @returns {string}
     */
    telemetry_json() {
        let deferred1_0;
        let deferred1_1;
        try {
            const ret = wasm.triaengine_telemetry_json(this.__wbg_ptr);
            deferred1_0 = ret[0];
            deferred1_1 = ret[1];
            return getStringFromWasm0(ret[0], ret[1]);
        } finally {
            wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
        }
    }
    /**
     * Returns the compiled WGSL text for a registered shader handle index.
     * @param {number} shader_id
     * @returns {string | undefined}
     */
    get_shader_wgsl(shader_id) {
        const ret = wasm.triaengine_get_shader_wgsl(this.__wbg_ptr, shader_id);
        let v1;
        if (ret[0] !== 0) {
            v1 = getStringFromWasm0(ret[0], ret[1]).slice();
            wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
        }
        return v1;
    }
    /**
     * Loads one strict standard float32 3DGS PLY cloud, retaining spherical harmonics.
     * Failed input preserves the prior cloud and projected batches. Successful input
     * clears old batches; explicitly project with the desired camera before drawing.
     * @param {Uint8Array} bytes
     * @param {number} max_splats
     * @returns {number}
     */
    load_splats_ply(bytes, max_splats) {
        const ptr0 = passArray8ToWasm0(bytes, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_load_splats_ply(this.__wbg_ptr, ptr0, len0, max_splats);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Sets the linear RGBA background clear color. Finite values are clamped to `[0, 1]`.
     * @param {number} r
     * @param {number} g
     * @param {number} b
     * @param {number} a
     */
    set_clear_color(r, g, b, a) {
        const ret = wasm.triaengine_set_clear_color(this.__wbg_ptr, r, g, b, a);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Loaded spherical-harmonic degree, even for an empty schema. Zero if no cloud.
     * @returns {number}
     */
    splat_sh_degree() {
        const ret = wasm.triaengine_splat_sh_degree(this.__wbg_ptr);
        return ret;
    }
    /**
     * Exports the visible authoring scene as an embedded binary glTF 2.0 snapshot.
     * Unlike scene JSON, includes supported image textures, morph weights and live skin
     * bindings. Current world-resolved punctual lights and an optional active camera
     * are saved without drawing or modifying the stage. Running animation clips, physics,
     * particles, splats, shadows, environment and post effects are not exported.
     * @param {boolean} camera
     * @returns {Uint8Array}
     */
    export_scene_glb(camera) {
        const ret = wasm.triaengine_export_scene_glb(this.__wbg_ptr, camera);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
        return v1;
    }
    /**
     * Enables procedural studio Image-Based Lighting.
     * @param {number} intensity
     */
    enable_studio_ibl(intensity) {
        const ret = wasm.triaengine_enable_studio_ibl(this.__wbg_ptr, intensity);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Exports the current perspective scene state as deterministic canonical JSON.
     * The scene document does not represent an active orthographic projection.
     * @returns {string}
     */
    export_scene_json() {
        let deferred2_0;
        let deferred2_1;
        try {
            const ret = wasm.triaengine_export_scene_json(this.__wbg_ptr);
            var ptr1 = ret[0];
            var len1 = ret[1];
            if (ret[3]) {
                ptr1 = 0; len1 = 0;
                throw takeFromExternrefTable0(ret[2]);
            }
            deferred2_0 = ptr1;
            deferred2_1 = len1;
            return getStringFromWasm0(ptr1, len1);
        } finally {
            wasm.__wbindgen_free(deferred2_0, deferred2_1, 1);
        }
    }
    /**
     * Replaces the current stage and camera from a canonical `tria::serialize` JSON document.
     * The camera keeps the aspect ratio of this viewport. Runtime-only
     * particle emitters and splat clouds from the previous scene are discarded.
     * @param {string} json
     * @returns {number}
     */
    import_scene_json(json) {
        const ptr0 = passStringToWasm0(json, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_import_scene_json(this.__wbg_ptr, ptr0, len0);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Loads packed 3D Gaussian splats (`14` floats per splat: `pos3, scale3, quat4, rgba4`).
     * @param {Float32Array} data
     * @returns {number}
     */
    load_splats_packed(data) {
        const ptr0 = passArrayF32ToWasm0(data, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_load_splats_packed(this.__wbg_ptr, ptr0, len0);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Loads one bounded standalone gzip SPZ v3 cloud via the native decoder.
     * Returns copied metadata: count, source version, and source antialias flag
     * (0 or 1). The flag is not a renderer mode. Failed input preserves the prior
     * cloud and projected batches; success clears batches until explicitly projected.
     * @param {Uint8Array} bytes
     * @param {number} max_splats
     * @returns {Uint32Array}
     */
    load_splats_spz_v3(bytes, max_splats) {
        const ptr0 = passArray8ToWasm0(bytes, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_load_splats_spz_v3(this.__wbg_ptr, ptr0, len0, max_splats);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v2 = getArrayU32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v2;
    }
    /**
     * Updates and activates the perspective camera with an explicit world-up vector.
     * Invalid poses or an incompatible active orbit leave the previous
     * camera and controls intact.
     * @param {Float32Array} eye
     * @param {Float32Array} target
     * @param {Float32Array} up
     * @param {number} fov_y
     * @param {number} near
     * @param {number} far
     */
    set_camera_with_up(eye, target, up, fov_y, near, far) {
        const ptr0 = passArrayF32ToWasm0(eye, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passArrayF32ToWasm0(target, wasm.__wbindgen_malloc);
        const len1 = WASM_VECTOR_LEN;
        const ptr2 = passArrayF32ToWasm0(up, wasm.__wbindgen_malloc);
        const len2 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_set_camera_with_up(this.__wbg_ptr, ptr0, len0, ptr1, len1, ptr2, len2, fov_y, near, far);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Sets the local TRS transform of a node by compact node index.
     * @param {number} node_idx
     * @param {number} tx
     * @param {number} ty
     * @param {number} tz
     * @param {number} rx
     * @param {number} ry
     * @param {number} rz
     * @param {number} rw
     * @param {number} sx
     * @param {number} sy
     * @param {number} sz
     */
    set_node_transform(node_idx, tx, ty, tz, rx, ry, rz, rw, sx, sy, sz) {
        const ret = wasm.triaengine_set_node_transform(this.__wbg_ptr, node_idx, tx, ty, tz, rx, ry, rz, rw, sx, sy, sz);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Spawns a deterministic particle emitter preset (`"sparks"`, `"fire"`, `"smoke"`, `"snow"`, `"fountain"`).
     * @param {string} preset
     * @param {number} x
     * @param {number} y
     * @param {number} z
     * @param {bigint} seed
     * @returns {number}
     */
    add_particle_preset(preset, x, y, z, seed) {
        const ptr0 = passStringToWasm0(preset, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len0 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_add_particle_preset(this.__wbg_ptr, ptr0, len0, x, y, z, seed);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Projects and depth-sorts loaded Gaussian splats into `Stage::splat_batches`.
     * A loaded cloud requires perspective; an absent cloud still returns zero.
     * @returns {number}
     */
    project_splats_batch() {
        const ret = wasm.triaengine_project_splats_batch(this.__wbg_ptr);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Steps all resident particle emitters by `dt`, updates `Stage::particle_batches`,
     * and returns total active particles across all emitters.
     * @param {number} dt
     * @returns {number}
     */
    step_particles_batch(dt) {
        const ret = wasm.triaengine_step_particles_batch(this.__wbg_ptr, dt);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Compiles a built-in `tria-shader` preset (`"hologram"`, `"marble"`, `"toon"`, `"water"`,
     * `"dissolve"`, `"iridescent_plasma"`, `"displaced_waves"`) to WGSL and registers it on the stage.
     * `params` holds up to 16 uniform values, the rest are zero.
     * @param {string} preset
     * @param {Float32Array} params
     * @returns {number}
     */
    compile_shader_preset(preset, params) {
        const ptr0 = passStringToWasm0(preset, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passArrayF32ToWasm0(params, wasm.__wbindgen_malloc);
        const len1 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_compile_shader_preset(this.__wbg_ptr, ptr0, len0, ptr1, len1);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Packed batch transform update: `ids[i]` receives column-major `Mat4` from `matrices[i*16..i*16+16]`.
     * An unknown id or a matrix that is not translation, rotation and scale changes nothing.
     * Counts records; if a live id occurs more than once, its last record wins.
     * @param {Uint32Array} ids
     * @param {Float32Array} matrices
     * @returns {number}
     */
    update_instances_batch(ids, matrices) {
        const ptr0 = passArray32ToWasm0(ids, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passArrayF32ToWasm0(matrices, wasm.__wbindgen_malloc);
        const len1 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_update_instances_batch(this.__wbg_ptr, ptr0, len0, ptr1, len1);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Exports the selected visible static triangle branch as owned GLB bytes.
     * Keeps transform-only ancestors, active draw filtering and the fixed native
     * work limits. Checks the complete result against max_bytes (at most 64 MiB).
     * Does not draw, allocate handles, or change the stage.
     * @param {number} id
     * @param {number} max_bytes
     * @returns {Uint8Array}
     */
    export_scene_glb_branch(id, max_bytes) {
        const ret = wasm.triaengine_export_scene_glb_branch(this.__wbg_ptr, id, max_bytes);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
        return v1;
    }
    /**
     * Packed local TRS update. Each id receives 10 floats: position xyz,
     * rotation xyzw and scale xyz. Unlike decomposing matrices, this preserves
     * authored components and supports zero scale. A bad record changes
     * nothing. Counts records; the last record for a duplicate live id wins.
     * @param {Uint32Array} ids
     * @param {Float32Array} transforms
     * @returns {number}
     */
    update_transforms_batch(ids, transforms) {
        const ptr0 = passArray32ToWasm0(ids, wasm.__wbindgen_malloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passArrayF32ToWasm0(transforms, wasm.__wbindgen_malloc);
        const len1 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_update_transforms_batch(this.__wbg_ptr, ptr0, len0, ptr1, len1);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Switches between default Reinhard and cinematic (ACES + Bloom + SSAO + FXAA) post-processing.
     * @param {boolean} enabled
     */
    set_post_process_cinematic(enabled) {
        wasm.triaengine_set_post_process_cinematic(this.__wbg_ptr, enabled);
    }
    /**
     * Explicitly includes retained imported ordinary glTF clips in the GLB
     * snapshot. Hidden, retired and replaced morph drivers are omitted; source
     * duration and keys are retained under the writer's usual normalization.
     * Requires the asset-capable module. Does not bake the live mixer or clock.
     * @param {boolean} camera
     * @returns {Uint8Array}
     */
    export_scene_glb_with_animations(camera) {
        const ret = wasm.triaengine_export_scene_glb_with_animations(this.__wbg_ptr, camera);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
        return v1;
    }
    /**
     * Creates a new engine with a `width x height` viewport.
     * @param {number} width
     * @param {number} height
     */
    constructor(width, height) {
        const ret = wasm.triaengine_new(width, height);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        this.__wbg_ptr = ret[0] >>> 0;
        TriaEngineFinalization.register(this, this.__wbg_ptr, this);
        return this;
    }
    /**
     * Current viewport width in pixels.
     * @returns {number}
     */
    width() {
        const ret = wasm.triaengine_width(this.__wbg_ptr);
        return ret >>> 0;
    }
    /**
     * Current viewport height in pixels.
     * @returns {number}
     */
    height() {
        const ret = wasm.triaengine_height(this.__wbg_ptr);
        return ret >>> 0;
    }
    /**
     * Resizes the viewport. Perspective aspect follows the viewport; authored
     * orthographic magnifications remain fixed.
     * @param {number} width
     * @param {number} height
     */
    resize(width, height) {
        const ret = wasm.triaengine_resize(this.__wbg_ptr, width, height);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Configures the primary directional sun light. The direction points from the surface
     * towards the sun and must not be zero.
     * @param {number} dx
     * @param {number} dy
     * @param {number} dz
     * @param {number} r
     * @param {number} g
     * @param {number} b
     */
    set_sun(dx, dy, dz, r, g, b) {
        const ret = wasm.triaengine_set_sun(this.__wbg_ptr, dx, dy, dz, r, g, b);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Sets elapsed scene time in seconds for animated shaders.
     * @param {number} seconds
     */
    set_time(seconds) {
        const ret = wasm.triaengine_set_time(this.__wbg_ptr, seconds);
        if (ret[1]) {
            throw takeFromExternrefTable0(ret[0]);
        }
    }
    /**
     * Disables atmospheric fog.
     */
    clear_fog() {
        wasm.triaengine_clear_fog(this.__wbg_ptr);
    }
}
if (Symbol.dispose) TriaEngine.prototype[Symbol.dispose] = TriaEngine.prototype.free;

const EXPECTED_RESPONSE_TYPES = new Set(['basic', 'cors', 'default']);

async function __wbg_load(module, imports) {
    if (typeof Response === 'function' && module instanceof Response) {
        if (typeof WebAssembly.instantiateStreaming === 'function') {
            try {
                return await WebAssembly.instantiateStreaming(module, imports);

            } catch (e) {
                const validResponse = module.ok && EXPECTED_RESPONSE_TYPES.has(module.type);

                if (validResponse && module.headers.get('Content-Type') !== 'application/wasm') {
                    console.warn("`WebAssembly.instantiateStreaming` failed because your server does not serve Wasm with `application/wasm` MIME type. Falling back to `WebAssembly.instantiate` which is slower. Original error:\n", e);

                } else {
                    throw e;
                }
            }
        }

        const bytes = await module.arrayBuffer();
        return await WebAssembly.instantiate(bytes, imports);

    } else {
        const instance = await WebAssembly.instantiate(module, imports);

        if (instance instanceof WebAssembly.Instance) {
            return { instance, module };

        } else {
            return instance;
        }
    }
}

function __wbg_get_imports() {
    const imports = {};
    imports.wbg = {};
    imports.wbg.__wbg_Error_e83987f665cf5504 = function(arg0, arg1) {
        const ret = Error(getStringFromWasm0(arg0, arg1));
        return ret;
    };
    imports.wbg.__wbg___wbindgen_memory_27faa6e0e73716bd = function() {
        const ret = wasm.memory;
        return ret;
    };
    imports.wbg.__wbg___wbindgen_throw_b855445ff6a94295 = function(arg0, arg1) {
        throw new Error(getStringFromWasm0(arg0, arg1));
    };
    imports.wbg.__wbindgen_init_externref_table = function() {
        const table = wasm.__wbindgen_externrefs;
        const offset = table.grow(4);
        table.set(0, undefined);
        table.set(offset + 0, undefined);
        table.set(offset + 1, null);
        table.set(offset + 2, true);
        table.set(offset + 3, false);
        ;
    };

    return imports;
}

function __wbg_finalize_init(instance, module) {
    wasm = instance.exports;
    __wbg_init.__wbindgen_wasm_module = module;
    cachedFloat32ArrayMemory0 = null;
    cachedFloat64ArrayMemory0 = null;
    cachedUint32ArrayMemory0 = null;
    cachedUint8ArrayMemory0 = null;


    wasm.__wbindgen_start();
    return wasm;
}

function initSync(module) {
    if (wasm !== undefined) return wasm;


    if (typeof module !== 'undefined') {
        if (Object.getPrototypeOf(module) === Object.prototype) {
            ({module} = module)
        } else {
            console.warn('using deprecated parameters for `initSync()`; pass a single object instead')
        }
    }

    const imports = __wbg_get_imports();

    if (!(module instanceof WebAssembly.Module)) {
        module = new WebAssembly.Module(module);
    }

    const instance = new WebAssembly.Instance(module, imports);

    return __wbg_finalize_init(instance, module);
}

async function __wbg_init(module_or_path) {
    if (wasm !== undefined) return wasm;


    if (typeof module_or_path !== 'undefined') {
        if (Object.getPrototypeOf(module_or_path) === Object.prototype) {
            ({module_or_path} = module_or_path)
        } else {
            console.warn('using deprecated parameters for the initialization function; pass a single object instead')
        }
    }

    if (typeof module_or_path === 'undefined') {
        module_or_path = new URL('tria_wasm_bg.wasm', import.meta.url);
    }
    const imports = __wbg_get_imports();

    if (typeof module_or_path === 'string' || (typeof Request === 'function' && module_or_path instanceof Request) || (typeof URL === 'function' && module_or_path instanceof URL)) {
        module_or_path = fetch(module_or_path);
    }

    const { instance, module } = await __wbg_load(await module_or_path, imports);

    return __wbg_finalize_init(instance, module);
}

export { initSync };
export default __wbg_init;
