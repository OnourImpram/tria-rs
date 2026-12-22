// Depth of field, camera motion blur and outlines. `tria-render/src/post.rs` does the same math
// on the CPU, so change both together.

struct Effects {
    size: vec4<f32>,         // width, height, 1 / width, 1 / height of the full image
    distance: vec4<f32>,     // distance along the view = dot(distance, p) / dot(scale, p)
    scale: vec4<f32>,        // for p = (ndc.x, ndc.y, depth, 1)
    lens: vec4<f32>,         // focus distance, radius of a far point and largest radius in pixels
    previous: mat4x4<f32>,   // from the clip space of this frame to that of the last one
    motion: vec4<f32>,       // open share of the shutter, longest streak in pixels, jitter
    outline: vec4<f32>,      // width in pixels
};

@group(0) @binding(0) var<uniform> u: Effects;
@group(0) @binding(1) var t_a: texture_2d<f32>;
@group(0) @binding(2) var t_b: texture_2d<f32>;
@group(0) @binding(3) var t_c: texture_2d<f32>;
@group(0) @binding(6) var t_d: texture_2d<f32>;
@group(0) @binding(4) var s_linear: sampler;
// === TRIA_DEPTH_BEGIN ===
// Read as plain numbers, because WebGL2 cannot load texels from a depth texture type.
@group(0) @binding(5) var t_depth: texture_2d<f32>;

fn depth_at(at: vec2<i32>) -> f32 {
    return textureLoad(t_depth, at, 0).r;
}
// === TRIA_DEPTH_END ===

struct FsIn {
    @builtin(position) pos: vec4<f32>,
    @location(0) uv: vec2<f32>,
};

@vertex
fn vs_fullscreen(@builtin(vertex_index) idx: u32) -> FsIn {
    let p = vec2<f32>(select(-1.0, 3.0, idx == 2u), select(1.0, -3.0, idx == 0u));
    var out: FsIn;
    out.pos = vec4<f32>(p, 0.0, 1.0);
    out.uv = vec2<f32>(p.x * 0.5 + 0.5, 0.5 - p.y * 0.5);
    return out;
}

fn dither(at: vec2<i32>) -> f32 {
    return fract(52.982918 * fract(0.06711056 * f32(at.x) + 0.00583715 * f32(at.y)));
}

fn ndc_at(at: vec2<i32>) -> vec2<f32> {
    let uv = (vec2<f32>(at) + vec2<f32>(0.5)) * u.size.zw;
    return vec2<f32>(uv.x * 2.0 - 1.0, 1.0 - uv.y * 2.0);
}

fn last_of(size: vec2<u32>) -> vec2<i32> {
    return vec2<i32>(size) - vec2<i32>(1);
}

// --- Depth of field ---
const LENS_TAPS: i32 = 48;
const LENS_TILE: i32 = 32;
// Weight of a background that is only seen past the edge of something in front of it.
const LENS_FILL: f32 = 0.0625;

// Blur radius in pixels, negative in front of the focus distance.
fn blur_radius(at: vec2<i32>) -> f32 {
    let p = vec4<f32>(ndc_at(at), depth_at(at), 1.0);
    let distance = dot(u.distance, p);
    if (distance <= 0.0) {
        return -u.lens.z;
    }
    let radius = u.lens.y * (1.0 - u.lens.x * max(dot(u.scale, p), 0.0) / distance);
    return clamp(radius, -u.lens.z, u.lens.z);
}

// Radii are kept as 0.5 + 0.5 * radius / largest radius, which an 8 bit image can hold too.
fn pack_radius(radius: f32) -> f32 {
    return 0.5 + 0.5 * radius / max(u.lens.z, 1e-6);
}

fn unpack_radius(packed: f32) -> f32 {
    return (packed * 2.0 - 1.0) * u.lens.z;
}

fn blurred_share(radius: f32) -> f32 {
    return clamp(abs(radius) - 0.5, 0.0, 1.0);
}

// The image with the ambient occlusion in it. `t_a` is the image and `t_c` the occlusion.
fn lit(at: vec2<i32>) -> vec4<f32> {
    let c = textureLoad(t_a, at, 0);
    let uv = (vec2<f32>(at) + vec2<f32>(0.5)) * u.size.zw;
    return vec4<f32>(c.rgb * textureSampleLevel(t_c, s_linear, uv, 0.0).r, c.a);
}

// Half size: color with the radius of the nearest of four pixels.
@fragment
fn fs_lens_half(in: FsIn) -> @location(0) vec4<f32> {
    let last = vec2<i32>(u.size.xy) - vec2<i32>(1);
    let base = max(vec2<i32>(in.uv * u.size.xy - vec2<f32>(0.5)), vec2<i32>(0));
    var radii: array<f32, 4>;
    for (var k: i32 = 0; k < 4; k = k + 1) {
        radii[k] = blur_radius(min(base + vec2<i32>(k & 1, k >> 1u), last));
    }
    let nearest = min(min(radii[0], radii[1]), min(radii[2], radii[3]));
    var sum = vec4<f32>(0.0);
    for (var k: i32 = 0; k < 4; k = k + 1) {
        let weight = clamp(1.0 - (radii[k] - nearest), 0.0, 1.0);
        let c = lit(min(base + vec2<i32>(k & 1, k >> 1u), last));
        sum = sum + vec4<f32>(c.rgb * weight, weight);
    }
    return vec4<f32>(sum.rgb / sum.w, pack_radius(nearest));
}

// Largest radius of a tile. `t_a` is the half-size image.
@fragment
fn fs_lens_tiles(in: FsIn) -> @location(0) vec4<f32> {
    let start = vec2<i32>(in.pos.xy) * LENS_TILE;
    let size = vec2<i32>(textureDimensions(t_a));
    var largest = 0.0;
    for (var y: i32 = start.y; y < min(start.y + LENS_TILE, size.y); y = y + 1) {
        for (var x: i32 = start.x; x < min(start.x + LENS_TILE, size.x); x = x + 1) {
            largest = max(largest, abs(textureLoad(t_a, vec2<i32>(x, y), 0).a * 2.0 - 1.0));
        }
    }
    return vec4<f32>(largest, 0.0, 0.0, 1.0);
}

// Colors are multiplied with their alpha.
struct Layers {
    @location(0) far: vec4<f32>,
    @location(1) near: vec4<f32>,
};

// `t_a` is the half-size image and `t_b` the tiles.
@fragment
fn fs_lens_gather(in: FsIn) -> Layers {
    var out: Layers;
    out.far = vec4<f32>(0.0);
    out.near = vec4<f32>(0.0);
    let at = vec2<i32>(in.pos.xy);
    let last = last_of(textureDimensions(t_a));
    let tile = at / LENS_TILE;
    let last_tile = last_of(textureDimensions(t_b));
    var reach = 0.0;
    for (var i: i32 = 0; i < 9; i = i + 1) {
        let q = tile + vec2<i32>(i % 3 - 1, i / 3 - 1);
        reach = max(reach, textureLoad(t_b, clamp(q, vec2<i32>(0), last_tile), 0).r);
    }
    reach = reach * u.lens.z;
    if (reach < 0.5) {
        return out;
    }
    reach = reach + 1.0; // the soft rim
    let own = unpack_radius(textureLoad(t_a, at, 0).a);
    let turn = dither(at) * 6.2831853;
    var far = vec4<f32>(0.0);
    var near = vec4<f32>(0.0);
    var behind = vec4<f32>(0.0);
    for (var i: i32 = 0; i < LENS_TAPS; i = i + 1) {
        let t = (f32(i) + 0.5) / f32(LENS_TAPS);
        let r = t * (1.5 - 0.5 * t) * reach;
        let ring = r * (1.5 - t);
        let angle = f32(i) * 2.3999632 + turn;
        let step = vec2<i32>(round(vec2<f32>(cos(angle), sin(angle)) * r * 0.5));
        let tap = textureLoad(t_a, clamp(at + step, vec2<i32>(0), last), 0);
        let radius = unpack_radius(tap.a);
        let size = abs(radius);
        let share = blurred_share(size);
        let color = vec4<f32>(tap.rgb, 1.0);
        if (radius > 0.0) {
            let limit = select(size, min(size, own), own > 0.0);
            far = far + color * (ring * share * clamp(limit - r + 1.0, 0.0, 1.0));
        } else {
            let area = 2.0 * ring * reach / f32(LENS_TAPS) / (size * size + size + 1.0 / 3.0);
            near = near + color * (area * share * clamp(size - r + 1.0, 0.0, 1.0));
        }
        behind = behind + color * (ring * clamp(radius - own - 1.0, 0.0, 1.0));
    }
    // A pixel that is no background itself keeps what the taps find behind it.
    let back = select(far, behind, own < 0.0);
    if (back.w > 0.0) {
        let weight = mix(LENS_FILL, 1.0, select(0.0, blurred_share(own), own > 0.0));
        out.far = vec4<f32>(back.rgb / back.w * weight, weight);
    }
    if (near.w > 0.0) {
        let opacity = min(near.w, 1.0);
        out.near = vec4<f32>(near.rgb / near.w * opacity, opacity);
    }
    return out;
}

// 3x3 blur against the noise of the turned taps. `t_a` is the background, `t_b` the foreground.
@fragment
fn fs_lens_blur(in: FsIn) -> Layers {
    let at = vec2<i32>(in.pos.xy);
    let last = last_of(textureDimensions(t_a));
    var out: Layers;
    out.far = vec4<f32>(0.0);
    out.near = vec4<f32>(0.0);
    for (var i: i32 = 0; i < 9; i = i + 1) {
        let q = clamp(at + vec2<i32>(i % 3 - 1, i / 3 - 1), vec2<i32>(0), last);
        out.far = out.far + textureLoad(t_a, q, 0) / 9.0;
        out.near = out.near + textureLoad(t_b, q, 0) / 9.0;
    }
    return out;
}

// Puts the background layer in `t_b` and the foreground layer in `t_d` over the image in `t_a`.
@fragment
fn fs_lens_apply(in: FsIn) -> @location(0) vec4<f32> {
    let at = vec2<i32>(in.pos.xy);
    let sharp = lit(at);
    let far = textureSampleLevel(t_b, s_linear, in.uv, 0.0);
    let near = textureSampleLevel(t_d, s_linear, in.uv, 0.0);
    let own = blur_radius(at);
    // Without anything behind it a foreground shows its own color at the rim.
    var under = sharp.rgb;
    if (far.a > 1e-3) {
        under = far.rgb / far.a;
    } else if (own < 0.0 && near.a > 1e-3) {
        under = near.rgb / near.a;
    }
    let share = blurred_share(own);
    var parts = vec2<f32>(1.0 - share, share) * (1.0 - near.a);
    if (own < 0.0) {
        // The rim of a foreground replaces the sharp pixel, background shows through it.
        parts = vec2<f32>(1.0 - max(share, near.a), max(share - near.a, 0.0));
    }
    return vec4<f32>(sharp.rgb * parts.x + under * parts.y + near.rgb, sharp.a);
}

// --- Motion blur of the camera ---
const STREAK_TAPS: i32 = 16;

// Way of a pixel on the image while the shutter is open.
fn streak(at: vec2<i32>) -> vec2<f32> {
    let ndc = ndc_at(at);
    let p = u.previous * vec4<f32>(ndc, depth_at(at), 1.0);
    if (p.w <= 0.0) {
        return vec2<f32>(0.0);
    }
    let moved = (ndc - u.motion.zw - p.xy / p.w) * vec2<f32>(0.5, -0.5);
    let way = moved * u.size.xy * u.motion.x;
    return way * (u.motion.y / max(length(way), u.motion.y));
}

@fragment
fn fs_motion(in: FsIn) -> @location(0) vec4<f32> {
    let at = vec2<i32>(in.pos.xy);
    let own = textureLoad(t_a, at, 0);
    let way = streak(at);
    let long = length(way);
    if (long < 0.5) {
        return own;
    }
    let last = vec2<i32>(u.size.xy) - vec2<i32>(1);
    let shift = dither(at);
    var sum = vec4<f32>(own.rgb, 1.0);
    for (var i: i32 = 0; i < STREAK_TAPS; i = i + 1) {
        let t = (f32(i) + shift) / f32(STREAK_TAPS) - 0.5;
        let q = clamp(at + vec2<i32>(round(way * t)), vec2<i32>(0), last);
        let reach = length(streak(q)) * 0.5;
        let weight = clamp(reach - long * abs(t) + 1.0, 0.0, 1.0);
        sum = sum + vec4<f32>(textureLoad(t_a, q, 0).rgb, 1.0) * weight;
    }
    return vec4<f32>(sum.rgb / sum.w, own.a);
}

// --- Outline of selected objects ---
// Distances up to the reach are kept as 32 - distance in steps of 1/255. Zero means none.
const OUTLINE_NONE: f32 = 1e4;

fn unpack_steps(v: vec2<f32>) -> vec2<f32> {
    let steps = round(v * 255.0);
    return select(vec2<f32>(32.0) - steps, vec2<f32>(OUTLINE_NONE), steps < vec2<f32>(0.5));
}

// Nearest visible and nearest hidden pixel of the selection in the same row. The red channel of
// `t_a` holds the selected objects and the green one their visible parts.
@fragment
fn fs_outline_rows(in: FsIn) -> @location(0) vec4<f32> {
    let at = vec2<i32>(in.pos.xy);
    let width = i32(u.size.x);
    let reach = i32(ceil(u.outline.x));
    var best = vec2<f32>(0.0);
    for (var d: i32 = -reach; d <= reach; d = d + 1) {
        let x = at.x + d;
        if (x < 0 || x >= width) {
            continue;
        }
        let m = textureLoad(t_a, vec2<i32>(x, at.y), 0);
        if (m.r >= 0.5) {
            let steps = 32.0 - f32(abs(d));
            if (m.g * 2.0 >= m.r) {
                best.x = max(best.x, steps);
            } else {
                best.y = max(best.y, steps);
            }
        }
    }
    return vec4<f32>(best / 255.0, 0.0, 1.0);
}

// Share of each pixel that the outline covers, visible in red and hidden in green.
@fragment
fn fs_outline_columns(in: FsIn) -> @location(0) vec4<f32> {
    let at = vec2<i32>(in.pos.xy);
    let none = vec4<f32>(0.0, 0.0, 0.0, 1.0);
    let own = unpack_steps(textureLoad(t_a, at, 0).rg);
    if (min(own.x, own.y) == 0.0) {
        return none;
    }
    let height = i32(u.size.y);
    let reach = i32(ceil(u.outline.x));
    var nearest = vec2<f32>(OUTLINE_NONE);
    for (var d: i32 = -reach; d <= reach; d = d + 1) {
        let y = at.y + d;
        if (y < 0 || y >= height) {
            continue;
        }
        let across = unpack_steps(textureLoad(t_a, vec2<i32>(at.x, y), 0).rg);
        nearest = min(nearest, sqrt(across * across + vec2<f32>(f32(d * d))));
    }
    let cover = clamp(u.outline.x + 1.0 - min(nearest.x, nearest.y), 0.0, 1.0);
    if (nearest.x <= nearest.y) {
        return vec4<f32>(cover, 0.0, 0.0, 1.0);
    }
    return vec4<f32>(0.0, cover, 0.0, 1.0);
}
