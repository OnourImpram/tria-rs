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
 * @returns {any}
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

function takeFromExternrefTable0(idx) {
    const value = wasm.__wbindgen_externrefs.get(idx);
    wasm.__externref_table_dealloc(idx);
    return value;
}

function getArrayU8FromWasm0(ptr, len) {
    ptr = ptr >>> 0;
    return getUint8ArrayMemory0().subarray(ptr / 1, ptr / 1 + len);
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

function passArrayF32ToWasm0(arg, malloc) {
    const ptr = malloc(arg.length * 4, 4) >>> 0;
    getFloat32ArrayMemory0().set(arg, ptr / 4);
    WASM_VECTOR_LEN = arg.length;
    return ptr;
}

let cachedUint32ArrayMemory0 = null;

function getUint32ArrayMemory0() {
    if (cachedUint32ArrayMemory0 === null || cachedUint32ArrayMemory0.byteLength === 0) {
        cachedUint32ArrayMemory0 = new Uint32Array(wasm.memory.buffer);
    }
    return cachedUint32ArrayMemory0;
}

function passArray32ToWasm0(arg, malloc) {
    const ptr = malloc(arg.length * 4, 4) >>> 0;
    getUint32ArrayMemory0().set(arg, ptr / 4);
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
     * Enables Cascaded Shadow Maps with 1 to 4 cascades of at least 16 texels.
     * @param {number} cascade_count
     * @param {number} resolution
     * @param {number} max_distance
     */
    enable_csm(cascade_count, resolution, max_distance) {
        const ret = wasm.triaengine_enable_csm(this.__wbg_ptr, cascade_count, resolution, max_distance);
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
     * Advances physics simulation by `dt` seconds and syncs body transforms to linked scene nodes.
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
     * Adds a procedural primitive mesh node to the scene and returns its compact node index.
     * @param {string} name
     * @param {string} kind
     * @param {number} material_id
     * @param {number} tx
     * @param {number} ty
     * @param {number} tz
     * @param {number} sx
     * @param {number} sy
     * @param {number} sz
     * @returns {number}
     */
    add_primitive(name, kind, material_id, tx, ty, tz, sx, sy, sz) {
        const ptr0 = passStringToWasm0(name, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len0 = WASM_VECTOR_LEN;
        const ptr1 = passStringToWasm0(kind, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        const len1 = WASM_VECTOR_LEN;
        const ret = wasm.triaengine_add_primitive(this.__wbg_ptr, ptr0, len0, ptr1, len1, material_id, tx, ty, tz, sx, sy, sz);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Appends a spotlight and returns its index. The angles are half-angles in radians,
     * `0 <= inner <= outer <= PI`.
     * @param {number} px
     * @param {number} py
     * @param {number} pz
     * @param {number} dx
     * @param {number} dy
     * @param {number} dz
     * @param {number} r
     * @param {number} g
     * @param {number} b
     * @param {number} intensity
     * @param {number} range
     * @param {number} inner_angle
     * @param {number} outer_angle
     * @returns {number}
     */
    add_spot_light(px, py, pz, dx, dy, dz, r, g, b, intensity, range, inner_angle, outer_angle) {
        const ret = wasm.triaengine_add_spot_light(this.__wbg_ptr, px, py, pz, dx, dy, dz, r, g, b, intensity, range, inner_angle, outer_angle);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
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
     * Appends a point light and returns its index.
     * @param {number} x
     * @param {number} y
     * @param {number} z
     * @param {number} r
     * @param {number} g
     * @param {number} b
     * @param {number} intensity
     * @param {number} range
     * @returns {number}
     */
    add_point_light(x, y, z, r, g, b, intensity, range) {
        const ret = wasm.triaengine_add_point_light(this.__wbg_ptr, x, y, z, r, g, b, intensity, range);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Registers a physical PBR material and returns its compact handle index.
     * @param {number} r
     * @param {number} g
     * @param {number} b
     * @param {number} a
     * @param {number} metallic
     * @param {number} roughness
     * @param {number} clearcoat
     * @param {number} iridescence
     * @returns {number}
     */
    create_material(r, g, b, a, metallic, roughness, clearcoat, iridescence) {
        const ret = wasm.triaengine_create_material(this.__wbg_ptr, r, g, b, a, metallic, roughness, clearcoat, iridescence);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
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
     * Exports the current scene state as deterministic canonical JSON via `tria::serialize`.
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
     * The camera keeps the aspect ratio of this viewport.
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
     * Creates a material backed by a registered custom shader handle index.
     * @param {number} shader_id
     * @returns {number}
     */
    create_shader_material(shader_id) {
        const ret = wasm.triaengine_create_shader_material(this.__wbg_ptr, shader_id);
        if (ret[2]) {
            throw takeFromExternrefTable0(ret[1]);
        }
        return ret[0] >>> 0;
    }
    /**
     * Packed batch transform update: `ids[i]` receives column-major `Mat4` from `matrices[i*16..i*16+16]`.
     * An unknown id or a matrix that is not translation, rotation and scale changes nothing.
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
     * Switches between default Reinhard and cinematic (ACES + Bloom + SSAO + FXAA) post-processing.
     * @param {boolean} enabled
     */
    set_post_process_cinematic(enabled) {
        wasm.triaengine_set_post_process_cinematic(this.__wbg_ptr, enabled);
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
     * Resizes the viewport and updates the camera aspect ratio.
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
     * Performs raycast picking at NDC coordinates `(ndc_x, ndc_y)` in `[-1, 1]`.
     *
     * Returns `[node_idx, distance, hit_x, hit_y, hit_z, u, v]` on hit, or an empty vector on miss.
     * @param {number} ndc_x
     * @param {number} ndc_y
     * @returns {Float32Array}
     */
    pick_ndc(ndc_x, ndc_y) {
        const ret = wasm.triaengine_pick_ndc(this.__wbg_ptr, ndc_x, ndc_y);
        if (ret[3]) {
            throw takeFromExternrefTable0(ret[2]);
        }
        var v1 = getArrayF32FromWasm0(ret[0], ret[1]).slice();
        wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
        return v1;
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
