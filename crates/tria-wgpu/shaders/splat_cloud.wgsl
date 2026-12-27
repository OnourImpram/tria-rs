// Tria.rs resident Gaussian cloud: the splats stay in a texture, the vertex shader projects them.
// `tria_render::SplatCloudBatch::project` is the reference for the arithmetic.

struct Cloud {
    clip_from_local: mat4x4<f32>,
    camera: vec4<f32>,      // position (w = 1) or reversed direction (w = 0) in the space of the cloud
    viewport: vec2<f32>,
    degree: u32,
    srgb: u32,
};

@group(0) @binding(0) var<uniform> cloud: Cloud;
@group(0) @binding(1) var splats: texture_2d<u32>;
@group(0) @binding(2) var harmonics: texture_2d<u32>;

struct SplatOut {
    @builtin(position) clip: vec4<f32>,
    @location(0) sigmas: vec2<f32>,
    @location(1) @interpolate(flat) rgba: vec4<f32>,
};

const MIN_ALPHA: f32 = 0.004;

fn texel_of(index: u32, width: u32) -> vec2<u32> {
    return vec2<u32>(index % width, index / width);
}

/// The coefficients of one splat, two to a word.
var<private> coefficients: array<vec4<u32>, 6>;

fn half_at(i: u32) -> f32 {
    let pair = unpack2x16float(coefficients[i / 8u][(i / 2u) % 4u]);
    return select(pair.x, pair.y, (i & 1u) == 1u);
}

fn coefficient(k: u32) -> vec3<f32> {
    return vec3<f32>(half_at(3u * k), half_at(3u * k + 1u), half_at(3u * k + 2u));
}

fn view_dependent(index: u32, d: vec3<f32>) -> vec3<f32> {
    let texels = select(select(6u, 3u, cloud.degree == 2u), 2u, cloud.degree == 1u);
    let width = textureDimensions(harmonics).x;
    for (var i = 0u; i < texels; i++) {
        coefficients[i] = textureLoad(harmonics, texel_of(index * texels + i, width), 0);
    }
    let q = d * d;
    var rgb = 0.4886025 * (d.z * coefficient(1u) - d.y * coefficient(0u) - d.x * coefficient(2u));
    if (cloud.degree >= 2u) {
        rgb += 1.0925484 * (d.x * d.y * coefficient(3u) - d.y * d.z * coefficient(4u) - d.x * d.z * coefficient(6u))
            + 0.31539157 * (2.0 * q.z - q.x - q.y) * coefficient(5u)
            + 0.5462742 * (q.x - q.y) * coefficient(7u);
    }
    if (cloud.degree >= 3u) {
        rgb += -0.5900436 * (d.y * (3.0 * q.x - q.y) * coefficient(8u) + d.x * (q.x - 3.0 * q.y) * coefficient(14u))
            - 0.4570458 * (4.0 * q.z - q.x - q.y) * (d.y * coefficient(10u) + d.x * coefficient(12u))
            + 2.8906114 * d.x * d.y * d.z * coefficient(9u)
            + 0.37317634 * d.z * (2.0 * q.z - 3.0 * q.x - 3.0 * q.y) * coefficient(11u)
            + 1.4453057 * d.z * (q.x - q.y) * coefficient(13u);
    }
    return rgb;
}

fn to_linear(c: vec3<f32>) -> vec3<f32> {
    let v = max(c, vec3<f32>(0.0));
    return select(pow((v + 0.055) / 1.055, vec3<f32>(2.4)), v / 12.92, v <= vec3<f32>(0.04045));
}

fn small(bits: u32) -> f32 {
    return (f32(bits & 0x7fffu) / 32767.0 - 0.5) * 1.4142135623730951;
}

@vertex
fn vs_cloud(@location(0) corner: vec2<f32>, @location(1) index: u32) -> SplatOut {
    var out: SplatOut;
    // Outside of every clip volume, for splats that cannot be seen.
    out.clip = vec4<f32>(0.0, 0.0, 2.0, 1.0);
    out.sigmas = vec2<f32>(0.0);
    out.rgba = vec4<f32>(0.0);

    let width = textureDimensions(splats).x;
    let place = texel_of(2u * index, width);
    let first = textureLoad(splats, place, 0);
    let p = bitcast<vec3<f32>>(first.xyz);
    let clip = cloud.clip_from_local * vec4<f32>(p, 1.0);
    if (!(clip.w > 0.05)) { return out; }
    let ndc = clip.xyz / clip.w;
    if (max(abs(ndc.x), abs(ndc.y)) > 1.3 || ndc.z < 0.0 || ndc.z > 1.0) { return out; }

    let rest = textureLoad(splats, vec2<u32>(place.x + 1u, place.y), 0);
    let scale = vec3<f32>(unpack2x16float(first.w), unpack2x16float(rest.x).x);
    let three = vec3<f32>(small(rest.x >> 16u), small(rest.y), small(rest.y >> 15u));
    let fourth = sqrt(max(0.0, 1.0 - dot(three, three)));
    var q: vec4<f32>;
    switch ((rest.x >> 31u) | (((rest.y >> 30u) & 1u) << 1u)) {
        case 0u: { q = vec4<f32>(fourth, three); }
        case 1u: { q = vec4<f32>(three.x, fourth, three.yz); }
        case 2u: { q = vec4<f32>(three.xy, fourth, three.z); }
        default: { q = vec4<f32>(three, fourth); }
    }

    // How the pixel moves when the point does, taken from the projection itself.
    let m = cloud.clip_from_local;
    let row_w = vec3<f32>(m[0].w, m[1].w, m[2].w);
    let g = 0.5 * cloud.viewport / clip.w;
    let g0 = (vec3<f32>(m[0].x, m[1].x, m[2].x) - ndc.x * row_w) * g.x;
    let g1 = (vec3<f32>(m[0].y, m[1].y, m[2].y) - ndc.y * row_w) * g.y;
    // The columns of `R * S` in pixels. Rotating a gradient back gives its products with them.
    let u = (g0 + 2.0 * cross(cross(g0, q.xyz) + q.w * g0, q.xyz)) * scale;
    let v = (g1 + 2.0 * cross(cross(g1, q.xyz) + q.w * g1, q.xyz)) * scale;
    let xx = dot(u, u) + 0.3;
    let xy = dot(u, v);
    let yy = dot(v, v) + 0.3;

    let mid = 0.5 * (xx + yy);
    let spread = length(vec2<f32>(0.5 * (xx - yy), xy));
    let largest = mid + spread;
    // From the determinant, because the difference of two large numbers is not a small one.
    let smallest = max((xx * yy - xy * xy) / largest, 0.3);
    var axis = vec2<f32>(xy, largest - xx);
    if (xx > yy) { axis = vec2<f32>(largest - yy, xy); }
    axis = select(vec2<f32>(1.0, 0.0), normalize(axis), dot(axis, axis) > 1e-12);

    let end = unpack2x16float(rest.w);
    let opacity = end.y;
    let reach = sqrt(max(0.0, 2.0 * log(opacity / MIN_ALPHA)));
    let sigma = sqrt(vec2<f32>(largest, smallest));
    // A splat of less than a pixel still covers the center of one.
    // Beyond this length there is no pixel, from the farthest center that is drawn at all.
    let extent = clamp(reach * sigma, vec2<f32>(1.0), vec2<f32>(1.15 * length(cloud.viewport)));
    let along = corner * extent;
    let offset = axis * along.x + vec2<f32>(-axis.y, axis.x) * along.y;

    var rgb = vec3<f32>(unpack2x16float(rest.z), end.x);
    if (cloud.degree > 0u) {
        let toward = p * cloud.camera.w - cloud.camera.xyz;
        let far = dot(toward, toward);
        let d = select(vec3<f32>(0.0, 0.0, -1.0), toward * inverseSqrt(max(far, 1e-30)), far > 0.0);
        rgb = max(rgb + view_dependent(index, d), vec3<f32>(0.0));
    }
    if (cloud.srgb != 0u) { rgb = to_linear(rgb); }
    out.clip = vec4<f32>(ndc.xy + 2.0 * offset / cloud.viewport, ndc.z, 1.0);
    out.sigmas = along / sigma;
    out.rgba = vec4<f32>(rgb, opacity);
    return out;
}

@fragment
fn fs_cloud(in: SplatOut) -> @location(0) vec4<f32> {
    let alpha = min(0.99, in.rgba.a * exp(-0.5 * dot(in.sigmas, in.sigmas)));
    if (alpha < MIN_ALPHA) { discard; }
    return vec4<f32>(in.rgba.rgb * alpha, alpha);
}
