// Native completed display RGBA8 grading. Raw copy-buffer words, not sRGB sampled textures.
struct Params {
    // Width, height, padded row stride in u32 words, LUT edge size.
    grid: vec4<u32>,
    // Intensity and uniform padding.
    grading: vec4<f32>,
};

@group(0) @binding(0) var<storage, read_write> pixels: array<u32>;
// 256 canonical decode f32s, 256 encode lower thresholds, then R-fastest scalar RGB.
@group(0) @binding(1) var<storage, read> data: array<f32>;
@group(0) @binding(2) var<uniform> params: Params;

struct Axis {
    low: u32,
    high: u32,
    fraction: f32,
};

fn axis(channel: f32) -> Axis {
    let last = params.grid.w - 1u;
    let grid = clamp(channel, 0.0, 1.0) * f32(last);
    let low = min(u32(floor(grid)), last);
    return Axis(low, min(low + 1u, last), grid - f32(low));
}

fn node(r: u32, g: u32, b: u32) -> vec3<f32> {
    let n = params.grid.w;
    let i = 512u + ((b * n + g) * n + r) * 3u;
    return vec3<f32>(data[i], data[i + 1u], data[i + 2u]);
}

fn lerp_rgb(a: vec3<f32>, b: vec3<f32>, t: f32) -> vec3<f32> {
    return a * (1.0 - t) + b * t;
}

fn grade(rgb: vec3<f32>) -> vec3<f32> {
    let r = axis(rgb.r);
    let g = axis(rgb.g);
    let b = axis(rgb.b);
    let r00 = lerp_rgb(node(r.low, g.low, b.low), node(r.high, g.low, b.low), r.fraction);
    let r10 = lerp_rgb(node(r.low, g.high, b.low), node(r.high, g.high, b.low), r.fraction);
    let r01 = lerp_rgb(node(r.low, g.low, b.high), node(r.high, g.low, b.high), r.fraction);
    let r11 = lerp_rgb(node(r.low, g.high, b.high), node(r.high, g.high, b.high), r.fraction);
    let graded = lerp_rgb(lerp_rgb(r00, r10, g.fraction), lerp_rgb(r01, r11, g.fraction), b.fraction);
    return lerp_rgb(rgb, graded, params.grading.x);
}

// The canonical CPU encode table contains the smallest admitted f32 for each code.
// Classify by interval, avoiding hardware sRGB transfer and backend pow rounding.
fn encode_byte(value: f32) -> u32 {
    let x = clamp(value, 0.0, 1.0);
    var low = 0u;
    var high = 256u;
    while low + 1u < high {
        let mid = low + (high - low) / 2u;
        if x >= data[256u + mid] {
            low = mid;
        } else {
            high = mid;
        }
    }
    return low;
}

@compute @workgroup_size(8, 8, 1)
fn cs_display_color_lut(@builtin(global_invocation_id) id: vec3<u32>) {
    if id.x >= params.grid.x || id.y >= params.grid.y {
        return;
    }
    let i = id.y * params.grid.z + id.x;
    let word = pixels[i];
    let linear = vec3<f32>(
        data[word & 255u],
        data[(word >> 8u) & 255u],
        data[(word >> 16u) & 255u],
    );
    let result = grade(linear);
    // Each invocation owns exactly one word; row padding and original alpha stay untouched.
    pixels[i] = (word & 0xff000000u)
        | encode_byte(result.r)
        | (encode_byte(result.g) << 8u)
        | (encode_byte(result.b) << 16u);
}
