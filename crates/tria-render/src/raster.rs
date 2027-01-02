//! Six-plane homogeneous clipping, half-open coverage, perspective interpolation,
//! full multi-light physical PBR, TBN normal mapping, CSM shadows, IBL, fog,
//! line/point/splat/particle reference drawing, and HDR post-processing.
use std::f32::consts::PI;

use tria_geometry::Topology;
use tria_math::{Mat4, Quat, Vec3};

use crate::bands::{Band, auto_workers, band_rows, for_each, for_rows, split};
use crate::{
    CpuAdditiveBlendError, CpuAnisotropyMapError, CpuBakedLightmap, CpuBakedLightmapError,
    CpuBumpMapError, CpuClassicDirectError, CpuClearcoatMapError, CpuClearcoatNormalMapError,
    CpuDepthOffsetError, CpuDepthOnlyError, CpuDiffuseRoughnessError, CpuDrawAnisotropyMap,
    CpuDrawBumpMap, CpuDrawClassicDirectLighting, CpuDrawClearcoatMaps, CpuDrawClearcoatNormalMap,
    CpuDrawClipPlane, CpuDrawClipVolume, CpuDrawDepthOffset, CpuDrawDiffuseRoughness,
    CpuDrawIridescenceMaps, CpuDrawObjectNormalMap, CpuDrawOpacityMask, CpuDrawSheenMaps,
    CpuDrawSpecularMaps, CpuDrawToonGradient, CpuDrawViewDepthFog, CpuEnvironmentYaw,
    CpuEnvironmentYawError, CpuFlatShadingError, CpuFrustumCullReport, CpuIblOcclusionError,
    CpuIridescenceMapError, CpuLocalLightCullReport, CpuObjectNormalMapError, CpuOpacityMaskError,
    CpuPunctualLight, CpuPunctualLightingError, CpuScanlineSpanReport, CpuSheenMapError,
    CpuSpecularMapError, CpuToonGradientError, CpuViewDepthFogError, CpuWorldClipError,
    CpuWorldClipVolumeError, CsmSettings, DirectionalLight, Draw, EnvironmentBackgroundStatus,
    EnvironmentLighting, FlatVertex, Frame, FrameError, HemisphereLight, LightingRig, Material,
    NativeRenderProfile, NativeRenderProfileStatus, ParticleBatch, ParticleInstance,
    ParticlePixelPick, PickPrimitive, PixelPick, PostProcessConfig, RawPointPixelPick,
    ShadingModel, SoftwareFramebuffer, Texture, TextureTransform, ToneMapMode, additive_blend,
    anisotropy_map::{self, PreparedAnisotropyMap},
    background::{BackgroundAdmission, background_admission},
    baked_lightmap::{self, PreparedLightmap},
    bump_map::{self, BumpStencil, PreparedBumpMap},
    classic_direct::{self, PreparedClassicDirect},
    clearcoat_map::{self, PreparedClearcoatMaps},
    clearcoat_normal_map::{self, PreparedClearcoatNormalMap},
    clustered::evaluate_eon_diffuse,
    depth_offset, depth_only,
    diffuse_roughness::{self, PreparedDiffuseRoughness},
    effects::{apply_tone_map, luma},
    environment_yaw::{self, YawLookup},
    flat_shading::{self, PreparedFlatShading},
    frame::casts_shadow,
    frustum_culling,
    ibl::{Environment, EnvironmentSurface},
    ibl_occlusion,
    iridescence_map::{self, PreparedIridescenceMaps},
    lighting::SpotCone,
    local_light_lists::{
        self, BandWork, Bounds as LocalLightBounds, Candidates as LocalLightCandidates,
    },
    local_lights::{RectEmitter, RectSurface, rect_light},
    local_shadows::{LocalShadows, Receiver},
    object_normal_map::{self, PreparedObjectNormalMap},
    opacity_mask::{self, PreparedOpacityMask},
    post::{self, Layer, Selection, ambient_occlusion, bloom},
    punctual_lighting::{self, PreparedPunctualLighting},
    refraction::{
        OpaqueSnapshot, ScreenRefractionAbsorptionError, ScreenRefractionSettings,
        ScreenRefractionStatus, absorption_factors,
    },
    scanline_spans::{self, SpanWork},
    sheen_map::{self, PreparedSheenMaps},
    specular_map::{self, PreparedSpecularMaps},
    surface::{Anisotropy, dielectric_f0, grazing_reflectance, toon_band, view_shading},
    toon_gradient::{self, PreparedToonGradient},
    view_depth_fog::{self, PreparedViewDepthFog},
    world_clip,
};

#[derive(Clone, Copy, Default)]
struct Corner {
    clip: [f32; 4],
    world: Vec3,
    normal: Vec3,
    tangent: [f32; 4],
    uv: [f32; 2],
    secondary_uv: [f32; 2],
    color: [f32; 4],
}

impl Corner {
    fn mix(self, b: Self, t: f32) -> Self {
        // A constant alpha must remain exact through clipping, including
        // fractional values later tested at an equal mask cutoff.
        let mut color = std::array::from_fn(|i| self.color[i] * (1. - t) + b.color[i] * t);
        if self.color[3] == b.color[3] {
            color[3] = self.color[3];
        }
        Self {
            clip: std::array::from_fn(|i| self.clip[i] * (1. - t) + b.clip[i] * t),
            world: self.world.lerp(b.world, t),
            normal: self.normal.lerp(b.normal, t),
            tangent: std::array::from_fn(|i| self.tangent[i] * (1. - t) + b.tangent[i] * t),
            uv: std::array::from_fn(|i| self.uv[i] * (1. - t) + b.uv[i] * t),
            secondary_uv: std::array::from_fn(|i| {
                self.secondary_uv[i] * (1. - t) + b.secondary_uv[i] * t
            }),
            color,
        }
    }
    fn distances(self) -> [f32; 6] {
        let [x, y, z, w] = self.clip;
        [w + x, w - x, w + y, w - y, z, w - z]
    }
}

fn clip_triangle(tri: [Corner; 3], mut emit: impl FnMut([Corner; 3])) {
    let mut poly = [Corner::default(); 12];
    poly[..3].copy_from_slice(&tri);
    let mut scratch = poly;
    let mut n = 3;
    for plane in 0..6 {
        let mut prev = poly[n - 1];
        let mut d0 = prev.distances()[plane];
        let mut next = 0;
        for &p in &poly[..n] {
            let d = p.distances()[plane];
            if (d0 < 0.) != (d < 0.) && d != 0. && d0 != 0. {
                if next == scratch.len() {
                    return;
                }
                // Always from the inside out. Two triangles walk their shared edge in opposite
                // directions and have to cut it at the same point.
                scratch[next] = if d0 > 0. {
                    prev.mix(p, d0 / (d0 - d))
                } else {
                    p.mix(prev, d / (d - d0))
                };
                next += 1;
            }
            if d >= 0. {
                if next == scratch.len() {
                    return;
                }
                scratch[next] = p;
                next += 1;
            }
            prev = p;
            d0 = d;
        }
        if next < 3 {
            return;
        }
        n = next;
        std::mem::swap(&mut poly, &mut scratch);
    }
    for i in 2..n {
        emit([poly[0], poly[i - 1], poly[i]]);
    }
}

fn clip_segment(mut a: Corner, mut b: Corner) -> Option<(Corner, Corner)> {
    for plane in 0..6 {
        let da = a.distances()[plane];
        let db = b.distances()[plane];
        if da < 0.0 && db < 0.0 {
            return None;
        }
        if da < 0.0 {
            let t = da / (da - db);
            a = if t == 1.0 && db > 0.0 {
                // The outside-first parameter can round to one, erasing
                // the still-interior endpoint's distance to the plane.
                // Recover only that collapsed crossing from the inside.
                b.mix(a, db / (db - da))
            } else {
                a.mix(b, t)
            };
        } else if db < 0.0 {
            let t = da / (da - db);
            b = a.mix(b, t);
        }
    }
    if a.clip[3] <= 0.0 || b.clip[3] <= 0.0 {
        return None;
    }
    Some((a, b))
}

/// Encodes linear light to an sRGB byte.
///
/// The curve is monotonic, so each byte owns one interval of inputs. The table holds
/// the first `f32` of every interval, found with [`encode_reference`], and a coarse
/// index by exponent and leading mantissa bits leaves a few comparisons per call.
/// The result equals the reference for every input, without a `powf` per channel.
pub(crate) fn encode(c: f32) -> u8 {
    encode_table().encode(c)
}

fn encode_table() -> &'static EncodeTable {
    static TABLE: std::sync::OnceLock<EncodeTable> = std::sync::OnceLock::new();
    TABLE.get_or_init(EncodeTable::new)
}

// Share the exact existing transfer boundaries with the explicit native GPU
// display LUT. The ordinary CPU encode/decode arithmetic is unchanged.
#[cfg(not(target_arch = "wasm32"))]
pub(crate) fn display_transfer_tables() -> ([f32; 256], [f32; 256]) {
    (
        std::array::from_fn(|code| decode(code as u8)),
        encode_table().first,
    )
}

struct EncodeTable {
    // `first[b]` is the smallest input that encodes to byte `b`.
    first: [f32; 256],
    // Byte reached at the start of every group of inputs that share the top bits.
    start: Vec<u8>,
}

impl EncodeTable {
    const SHIFT: u32 = 18;

    fn new() -> Self {
        let mut first = [0.0_f32; 256];
        for (byte, slot) in first.iter_mut().enumerate().skip(1) {
            let (mut lo, mut hi) = (0_u32, 1.0_f32.to_bits());
            while lo < hi {
                let mid = lo + (hi - lo) / 2;
                if usize::from(encode_reference(f32::from_bits(mid))) >= byte {
                    hi = mid;
                } else {
                    lo = mid + 1;
                }
            }
            *slot = f32::from_bits(lo);
        }
        let groups = (1.0_f32.to_bits() >> Self::SHIFT) + 1;
        let start = (0..groups)
            .map(|g| encode_reference(f32::from_bits(g << Self::SHIFT)))
            .collect();
        Self { first, start }
    }

    fn encode(&self, c: f32) -> u8 {
        // Also catches NaN, which the reference casts to zero.
        if c.is_nan() || c <= 0.0 {
            return 0;
        }
        if c >= 1.0 {
            return 255;
        }
        let mut byte = self.start[(c.to_bits() >> Self::SHIFT) as usize];
        while byte < 255 && c >= self.first[usize::from(byte) + 1] {
            byte += 1;
        }
        byte
    }
}

fn encode_reference(c: f32) -> u8 {
    let v = if c <= 0.003_130_8 {
        12.92 * c
    } else {
        1.055 * c.powf(1.0 / 2.4) - 0.055
    };
    (v.clamp(0.0, 1.0) * 255.0).round() as u8
}

pub(crate) fn decode(c: u8) -> f32 {
    let v = c as f32 / 255.0;
    if v <= 0.04045 {
        v / 12.92
    } else {
        ((v + 0.055) / 1.055).powf(2.4)
    }
}

/// `round(clamp(v, 0, 1) * 255)` without the library call that baseline x86 needs.
fn unit_to_byte(v: f32) -> u8 {
    let scaled = v.clamp(0.0, 1.0) * 255.0;
    let whole = scaled as u8;
    whole + u8::from(scaled - f32::from(whole) >= 0.5)
}

fn rgba(c: [f32; 4]) -> [u8; 4] {
    [encode(c[0]), encode(c[1]), encode(c[2]), unit_to_byte(c[3])]
}

fn is_neutral_post(p: &PostProcessConfig) -> bool {
    !p.bloom_enabled
        && !p.ssao_enabled
        && !p.taa_enabled
        && !p.ssr_enabled
        && !p.volumetric_fog_enabled
        && (p.exposure - 1.0).abs() <= 1e-6
        && p.vignette == 0.0
        && p.chromatic_aberration == 0.0
        && !p.dof_enabled
        && !p.motion_blur_enabled
        && p.film_grain == 0.0
        && p.tone_map == ToneMapMode::Reinhard
        && !p.fxaa_enabled
}

pub(crate) fn extract_perspective(proj: Mat4) -> Option<(f32, f32, f32, f32)> {
    let e = proj.elements;
    if (e[11] + 1.0).abs() > 1e-4 || e[15].abs() > 1e-4 || e[0] <= 1e-6 || e[5] <= 1e-6 {
        return None;
    }
    let m22 = e[10];
    let m32 = e[14];
    if m22.abs() < 1e-6 || (m22 + 1.0).abs() < 1e-6 {
        return None;
    }
    let near = m32 / m22;
    let far = m32 / (m22 + 1.0);
    let fov_y = 2.0 * (1.0 / e[5]).atan();
    let aspect = e[5] / e[0];
    if near.is_finite()
        && far.is_finite()
        && near > 0.0
        && far > near
        && fov_y.is_finite()
        && aspect.is_finite()
    {
        Some((fov_y, aspect, near, far))
    } else {
        None
    }
}

struct CpuCascade {
    split_far: f32,
    light_vp: Mat4,
    texel_size: f32,
    resolution: u32,
    depth: Vec<f32>,
}

struct CpuCsm {
    cascades: Vec<CpuCascade>,
    // Single fallback map covers caster bounds, not a bounded camera slice.
    caster_fit: bool,
    depth_bias: f32,
    normal_bias: f32,
}

impl CpuCsm {
    fn build(frame: &Frame, cfg: CsmSettings, sun_to_light: Vec3, workers: usize) -> Self {
        let res = cfg.resolution.clamp(16, 512);
        let n = cfg.cascade_count.clamp(1, 4);
        let l_dir = (-sun_to_light)
            .try_normalize()
            .unwrap_or(Vec3::new(0.0, -1.0, 0.0));
        let up = if l_dir.y.abs() > 0.98 {
            Vec3::Z
        } else {
            Vec3::Y
        };

        let mut cascades = Vec::with_capacity(n);
        let projection = frame.unjittered_projection_matrix();
        let asymmetric = projection.elements[8] != 0.0 || projection.elements[9] != 0.0;
        let perspective = extract_perspective(projection);
        let caster_fit = perspective.is_none();
        if let Some((fov_y, aspect, near, far)) = perspective {
            let clamped_far = far.min(cfg.max_distance.max(near + 1.0));
            let inv_view = frame.view.inverse().unwrap_or(Mat4::IDENTITY);
            let lambda = cfg.lambda.clamp(0.0, 1.0);
            let mut splits = Vec::with_capacity(n + 1);
            splits.push(near);
            for i in 1..=n {
                let p = i as f32 / n as f32;
                let log_s = near * (clamped_far / near).powf(p);
                let uni_s = near + (clamped_far - near) * p;
                splits.push(lambda * log_s + (1.0 - lambda) * uni_s);
            }
            let tan_y = (fov_y * 0.5).tan();
            let tan_x = tan_y * aspect.max(0.1);
            for pair in splits.windows(2) {
                let (zn, zf) = (pair[0], pair[1]);
                let (xn, yn) = (zn * tan_x, zn * tan_y);
                let (xf, yf) = (zf * tan_x, zf * tan_y);
                let symmetric_corners = [
                    Vec3::new(-xn, -yn, -zn),
                    Vec3::new(xn, -yn, -zn),
                    Vec3::new(xn, yn, -zn),
                    Vec3::new(-xn, yn, -zn),
                    Vec3::new(-xf, -yf, -zf),
                    Vec3::new(xf, -yf, -zf),
                    Vec3::new(xf, yf, -zf),
                    Vec3::new(-xf, yf, -zf),
                ];
                let view_corners = if asymmetric {
                    projection
                        .perspective_slice_corners(zn, zf)
                        .unwrap_or(symmetric_corners)
                } else {
                    symmetric_corners
                };
                let mut world_corners = [Vec3::ZERO; 8];
                let mut center = Vec3::ZERO;
                for (i, c) in view_corners.iter().enumerate() {
                    let wc = inv_view.transform_point(*c).unwrap_or(*c);
                    world_corners[i] = wc;
                    center += wc;
                }
                center /= 8.0;
                let mut radius = 0.0_f32;
                for wc in &world_corners {
                    radius = radius.max((*wc - center).length());
                }
                radius = (radius * 16.0).ceil() / 16.0;
                let half = radius * (1.0 + 2.0 / res as f32);
                let texel_size = (half * 2.0) / res as f32;
                let raw_lv = Mat4::look_at_rh(center - l_dir * (radius * 2.5), center, up)
                    .unwrap_or(Mat4::IDENTITY);
                let origin_ls = raw_lv.transform_point(Vec3::ZERO).unwrap_or(Vec3::ZERO);
                let ox = (origin_ls.x / texel_size).round() * texel_size - origin_ls.x;
                let oy = (origin_ls.y / texel_size).round() * texel_size - origin_ls.y;
                let ortho = Mat4::orthographic_rh_zo(
                    -half - ox,
                    half - ox,
                    -half - oy,
                    half - oy,
                    0.1,
                    radius * 6.0,
                )
                .unwrap_or(Mat4::IDENTITY);
                cascades.push(CpuCascade {
                    split_far: zf,
                    light_vp: ortho.mul_mat4(raw_lv),
                    texel_size,
                    resolution: res,
                    depth: vec![1.0; (res as usize) * (res as usize)],
                });
            }
        } else {
            // Scene-bounds fallback for non-perspective cameras
            let (center, radius) = frame.shadow_bounds().map_or((Vec3::ZERO, 5.0), |b| {
                (b.center(), (b.half_extents().length() * 1.04).max(0.001))
            });
            let lv = Mat4::look_at_rh(center - l_dir * (radius * 2.0), center, up)
                .unwrap_or(Mat4::IDENTITY);
            let ortho =
                Mat4::orthographic_rh_zo(-radius, radius, -radius, radius, 0.0, radius * 4.0)
                    .unwrap_or(Mat4::IDENTITY);
            cascades.push(CpuCascade {
                split_far: 1e9,
                light_vp: ortho.mul_mat4(lv),
                texel_size: (radius * 2.0) / res as f32,
                resolution: res,
                depth: vec![1.0; (res as usize) * (res as usize)],
            });
        }

        // Rasterize all opaque/masked triangles into each cascade
        let casters = frame.draws.iter().chain(&frame.shadow_casters);
        let mut casters: Vec<(&Draw, Vec<Vec3>)> = casters.map(|draw| (draw, vec![])).collect();
        let rows = casters.len().div_ceil(workers * 4).max(1);
        for_each(casters.chunks_mut(rows).collect(), workers, |chunk| {
            for (draw, positions) in chunk {
                if draw.shadows.cast && casts_shadow(&draw.mesh, &draw.material) {
                    // Static casters only need authored positions. Keep the full
                    // deformation path for any bound or dormant deformation data.
                    if draw.skin_index.is_none()
                        && draw.mesh.joints().is_none()
                        && draw.mesh.weights().is_none()
                        && draw.morph_weights.is_empty()
                        && draw.mesh.morph_targets().is_empty()
                    {
                        *positions = draw
                            .mesh
                            .vertices()
                            .iter()
                            .map(|v| draw.model.transform_point(v.position).unwrap_or(v.position))
                            .collect();
                    } else {
                        let deformed = deform_vertices(frame, draw);
                        #[cfg(test)]
                        r111_csm_rest_stream_tests::temporary(
                            draw,
                            deformed.len(),
                            deformed.capacity(),
                        );
                        *positions = deformed
                            .iter()
                            .map(|(p, _, _)| draw.model.transform_point(*p).unwrap_or(*p))
                            .collect();
                    }
                    #[cfg(test)]
                    r111_csm_rest_stream_tests::prepared(draw, positions.len());
                }
            }
        });
        for_each(cascades.iter_mut().collect(), workers, |cascade| {
            let w = cascade.resolution as f32;
            let h = cascade.resolution as f32;
            let res_u = cascade.resolution;
            let mut lit = Vec::new();
            for (draw, world_verts) in &casters {
                lit.clear();
                lit.extend(
                    world_verts
                        .iter()
                        .map(|p| cascade.light_vp.transform_point(*p)),
                );
                if lit.is_empty() {
                    continue;
                }
                for tri in draw.mesh.indices().as_chunks::<3>().0 {
                    let (Some(p0), Some(p1), Some(p2)) = (
                        lit[tri[0] as usize],
                        lit[tri[1] as usize],
                        lit[tri[2] as usize],
                    ) else {
                        continue;
                    };
                    let s0 = [(p0.x * 0.5 + 0.5) * w, (0.5 - p0.y * 0.5) * h, p0.z];
                    let s1 = [(p1.x * 0.5 + 0.5) * w, (0.5 - p1.y * 0.5) * h, p1.z];
                    let s2 = [(p2.x * 0.5 + 0.5) * w, (0.5 - p2.y * 0.5) * h, p2.z];
                    let min_x = s0[0].min(s1[0]).min(s2[0]).floor().max(0.0) as u32;
                    let max_x = s0[0].max(s1[0]).max(s2[0]).ceil().min(w - 1.0) as u32;
                    let min_y = s0[1].min(s1[1]).min(s2[1]).floor().max(0.0) as u32;
                    let max_y = s0[1].max(s1[1]).max(s2[1]).ceil().min(h - 1.0) as u32;
                    if min_x > max_x || min_y > max_y {
                        continue;
                    }
                    let area =
                        (s1[0] - s0[0]) * (s2[1] - s0[1]) - (s2[0] - s0[0]) * (s1[1] - s0[1]);
                    if area.abs() < 1e-6 {
                        continue;
                    }
                    let inv_area = 1.0 / area;
                    // A pixel of the map stands for a square of the surface, and depth differs
                    // within it. Push it back by what a tilted surface gains on the way to the
                    // farthest corner that `sample_cascade` compares with.
                    let (e1, e2) = (
                        [s1[0] - s0[0], s1[1] - s0[1], s1[2] - s0[2]],
                        [s2[0] - s0[0], s2[1] - s0[1], s2[2] - s0[2]],
                    );
                    let slope_x = (e1[2] * e2[1] - e2[2] * e1[1]) * inv_area;
                    let slope_y = (e2[2] * e1[0] - e1[2] * e2[0]) * inv_area;
                    let push = 1.5 * (slope_x.abs() + slope_y.abs());
                    let uvs = [
                        draw.mesh.vertices()[tri[0] as usize].uv,
                        draw.mesh.vertices()[tri[1] as usize].uv,
                        draw.mesh.vertices()[tri[2] as usize].uv,
                    ];
                    // Orthographic shadow maps interpolate authored vertex
                    // alpha with the same affine triangle weights as UV.
                    // Ordinary opaque triangles need no alpha work.
                    let mask = draw.material.alpha_cutoff.map(|cutoff| {
                        let colors = draw.mesh.colors();
                        let alphas = tri.map(|i| colors.map_or(1.0, |c| c[i as usize][3]));
                        let [a, b, c] = alphas;
                        (cutoff, alphas, (a == b && b == c).then_some(a))
                    });
                    for y in min_y..=max_y {
                        for x in min_x..=max_x {
                            let px = x as f32 + 0.5;
                            let py = y as f32 + 0.5;
                            let w0 = ((s1[0] - px) * (s2[1] - py) - (s2[0] - px) * (s1[1] - py))
                                * inv_area;
                            let w1 = ((s2[0] - px) * (s0[1] - py) - (s0[0] - px) * (s2[1] - py))
                                * inv_area;
                            let w2 = 1.0 - w0 - w1;
                            if w0 >= 0.0 && w1 >= 0.0 && w2 >= 0.0 {
                                let z = w0 * s0[2] + w1 * s1[2] + w2 * s2[2];
                                if !(0.0..=1.0).contains(&z) {
                                    continue;
                                }
                                if let Some((cutoff, alphas, constant_alpha)) = mask {
                                    let uv = [
                                        w0 * uvs[0][0] + w1 * uvs[1][0] + w2 * uvs[2][0],
                                        w0 * uvs[0][1] + w1 * uvs[1][1] + w2 * uvs[2][1],
                                    ];
                                    let uv = draw.material.base_color_uv.apply(uv);
                                    let tex_a = draw
                                        .material
                                        .texture
                                        .as_ref()
                                        .map_or(1.0, |t| t.sample(uv)[3]);
                                    // Keep an authored constant exact at the
                                    // strict MASK boundary, not an epsilon.
                                    let vertex_alpha = constant_alpha.unwrap_or_else(|| {
                                        w0 * alphas[0] + w1 * alphas[1] + w2 * alphas[2]
                                    });
                                    if (draw.material.base_color[3] * vertex_alpha) * tex_a < cutoff
                                    {
                                        continue;
                                    }
                                }
                                let z = (z + push).min(1.0);
                                let idx = (y as usize) * (res_u as usize) + (x as usize);
                                if z < cascade.depth[idx] {
                                    cascade.depth[idx] = z;
                                }
                            }
                        }
                    }
                }
            }
        });

        Self {
            cascades,
            caster_fit,
            depth_bias: cfg.depth_bias,
            normal_bias: cfg.normal_bias,
        }
    }

    fn sample_cascade(
        &self,
        cascade_idx: usize,
        world_pos: Vec3,
        normal: Vec3,
        n_dot_l: f32,
    ) -> f32 {
        let c = &self.cascades[cascade_idx];
        let biased = world_pos + normal * (self.normal_bias * (1.0 - n_dot_l).max(0.25));
        let Some(ndc) = c.light_vp.transform_point(biased) else {
            return 1.0;
        };
        if ndc.x < -1.0
            || ndc.x > 1.0
            || ndc.y < -1.0
            || ndc.y > 1.0
            || ndc.z < 0.0
            || (ndc.z > 1.0 && !self.caster_fit)
        {
            return 1.0;
        }
        let cx = ((ndc.x * 0.5 + 0.5) * c.resolution as f32) as i32;
        let cy = ((0.5 - ndc.y * 0.5) * c.resolution as f32) as i32;
        let bias = self.depth_bias + (1.0 - n_dot_l) * (c.texel_size * 0.05).min(0.004);
        // For a caster-fit directional map, a receiver beyond its far plane
        // is behind every stored caster. Test at depth 1: actual caster
        // depths occlude it while clear depth 1 remains unoccluded. Keep
        // camera-slice cascades strictly bounded and do not stretch the map.
        let cmp_depth = if ndc.z > 1.0 { 1.0 } else { ndc.z - bias };
        let mut lit = 0.0_f32;
        for oy in -1..=1 {
            for ox in -1..=1 {
                let sx = (cx + ox).clamp(0, c.resolution as i32 - 1) as usize;
                let sy = (cy + oy).clamp(0, c.resolution as i32 - 1) as usize;
                if cmp_depth <= c.depth[sy * c.resolution as usize + sx] {
                    lit += 1.0;
                }
            }
        }
        lit / 9.0
    }

    fn visibility(&self, frame: &Frame, world_pos: Vec3, normal: Vec3, n_dot_l: f32) -> f32 {
        if self.cascades.is_empty() {
            return 1.0;
        }
        let view_depth = frame
            .view
            .transform_point(world_pos)
            .map_or(0.0, |v| (-v.z).max(0.0));
        let mut idx = self.cascades.len() - 1;
        for (i, c) in self.cascades.iter().enumerate() {
            if view_depth <= c.split_far {
                idx = i;
                break;
            }
        }
        let v0 = self.sample_cascade(idx, world_pos, normal, n_dot_l);
        if idx + 1 < self.cascades.len() {
            let far = self.cascades[idx].split_far;
            let blend_zone = (far * 0.1).max(0.05);
            if view_depth > far - blend_zone {
                let t = ((view_depth - (far - blend_zone)) / blend_zone).clamp(0.0, 1.0);
                let v1 = self.sample_cascade(idx + 1, world_pos, normal, n_dot_l);
                return v0 * (1.0 - t) + v1 * t;
            }
        }
        v0
    }
}

// Inverse transpose of the represented blended linear block, not the
// blend of per-joint inverses. Keep the old forward transform for
// similarity, unsupported or numerically unsafe cases. The caller checks
// the active source affine rows, since the represented normalized weight
// sum need not be exactly one and is not a projective transformation.
fn skin_inverse_transpose(matrix: Mat4, normal: Vec3) -> Option<Vec3> {
    let e = matrix.elements;
    let [a, b, c] = [0, 4, 8].map(|i| Vec3::new(e[i], e[i + 1], e[i + 2]));
    if !a.is_finite() || !b.is_finite() || !c.is_finite() {
        return None;
    }
    let scale = [a, b, c]
        .into_iter()
        .flat_map(Vec3::to_array)
        .map(f32::abs)
        .fold(0.0_f32, f32::max);
    if scale == 0.0 {
        return None;
    }
    let (a, b, c) = (a / scale, b / scale, c / scale);
    let aa = a.dot(a);
    let bb = b.dot(b);
    let cc = c.dot(c);
    let relative = 32.0 * f32::EPSILON;
    let tolerance = relative * aa.max(bb).max(cc);
    // Preserve ordinary rotations, translations and uniform scales
    // without introducing a new per-vertex length or rounding change.
    if (aa - bb).abs() <= tolerance
        && (aa - cc).abs() <= tolerance
        && (bb - cc).abs() <= tolerance
        && a.dot(b).abs() <= tolerance
        && a.dot(c).abs() <= tolerance
        && b.dot(c).abs() <= tolerance
    {
        return None;
    }
    let cofactor_a = b.cross(c);
    let cofactor_b = c.cross(a);
    let cofactor_c = a.cross(b);
    let determinant = a.dot(cofactor_a);
    let volume = (aa * bb * cc).sqrt();
    // Admit either orientation at the existing relative-volume threshold.
    // Retain the signed determinant in the inverse transpose below.
    if volume == 0.0 || determinant.abs() <= relative * volume {
        return None;
    }
    let candidate = ((cofactor_a * normal.x + cofactor_b * normal.y + cofactor_c * normal.z)
        / determinant)
        / scale;
    let squared = candidate.length_squared();
    // Match the GPU's existing normalizable range, falling back rather
    // than introducing an underflowed or non-finite normal.
    (squared >= 1e-20 && squared.is_finite()).then_some(candidate)
}

// Orientation of the represented blended affine linear block. Scaling
// avoids spurious determinant overflow; the relative-volume guard leaves
// nearly dependent, zero or unsafe blocks on the old handedness path.
// This does not change the separate inverse-transpose normal calculation.
fn skin_reverses_orientation(matrix: Mat4) -> bool {
    let e = matrix.elements;
    let [a, b, c] = [0, 4, 8].map(|i| Vec3::new(e[i], e[i + 1], e[i + 2]));
    if !a.is_finite() || !b.is_finite() || !c.is_finite() {
        return false;
    }
    let scale = [a, b, c]
        .into_iter()
        .flat_map(Vec3::to_array)
        .map(f32::abs)
        .fold(0.0_f32, f32::max);
    if scale == 0.0 {
        return false;
    }
    let (a, b, c) = (a / scale, b / scale, c / scale);
    let volume = (a.dot(a) * b.dot(b) * c.dot(c)).sqrt();
    volume > 0.0 && a.dot(b.cross(c)) < -(32.0 * f32::EPSILON) * volume
}

pub(crate) fn deform_vertices(frame: &Frame, draw: &Draw) -> Vec<(Vec3, Vec3, [f32; 4])> {
    let verts = draw.mesh.vertices();
    let tangents = draw.mesh.tangents();
    let joints = draw.mesh.joints();
    let weights = draw.mesh.weights();
    let morphs = draw.mesh.morph_targets();
    let skin = draw
        .skin_index
        .and_then(|idx| frame.skin_palettes.get(idx as usize));

    let mut out = Vec::with_capacity(verts.len());
    for (vi, v) in verts.iter().enumerate() {
        let mut pos = v.position;
        let mut norm = v.normal;
        let mut tang = tangents.map_or([0.0, 0.0, 0.0, 0.0], |ts| ts[vi]);

        // Morph target blending
        for (ti, &w) in draw.morph_weights.iter().enumerate() {
            // Bounds and GPU deformation include every nonzero weight.
            // A small weight can still have a large authored delta.
            if w == 0.0 {
                continue;
            }
            let Some(mt) = morphs.get(ti) else { break };
            if let Some(&dp) = mt.position_deltas.get(vi) {
                pos += Vec3::new(dp[0], dp[1], dp[2]) * w;
            }
            if let Some(&dn) = mt.normal_deltas.get(vi) {
                norm += Vec3::new(dn[0], dn[1], dn[2]) * w;
            }
            if let Some(&dt) = mt.tangent_deltas.get(vi) {
                tang[0] += dt[0] * w;
                tang[1] += dt[1] * w;
                tang[2] += dt[2] * w;
            }
        }

        // Skeletal linear blend skinning
        if let (Some(pal), Some(js), Some(ws)) = (skin, joints, weights)
            && !pal.matrices.is_empty()
        {
            let j = js[vi];
            let w = ws[vi];
            let w_sum = w[0] + w[1] + w[2] + w[3];
            if w_sum > 1e-5 {
                let mut m = [0.0_f32; 16];
                let mut source_affine = true;
                let max_j = pal.matrices.len() - 1;
                for k in 0..4 {
                    let wk = w[k] / w_sum;
                    if wk == 0.0 {
                        continue;
                    }
                    let jm = pal.matrices[(j[k] as usize).min(max_j)].elements;
                    source_affine &= jm[3] == 0.0 && jm[7] == 0.0 && jm[11] == 0.0 && jm[15] == 1.0;
                    for e in 0..16 {
                        m[e] += jm[e] * wk;
                    }
                }
                let skin_mat = Mat4::from_cols(m);
                pos = skin_mat.transform_point(pos).unwrap_or(pos);
                let legacy = skin_mat.transform_vector(norm);
                norm = if source_affine {
                    skin_inverse_transpose(skin_mat, norm).unwrap_or(legacy)
                } else {
                    legacy
                };
                let tv = Vec3::new(tang[0], tang[1], tang[2]);
                if tv.length_squared() > 0.25 {
                    let st = skin_mat.transform_vector(tv);
                    let mut hand = tang[3];
                    if source_affine && hand != 0.0 {
                        let squared = st.length_squared();
                        if squared.is_finite()
                            && squared >= 1e-20
                            && skin_reverses_orientation(skin_mat)
                        {
                            hand = -hand;
                        }
                    }
                    tang = [st.x, st.y, st.z, hand];
                }
            }
        }

        out.push((pos, norm, tang));
    }
    out
}

// A bound palette or a represented morph slot keeps the existing
// deformation path. Rest geometry and unbound streams are static, as
// in the GPU draw record's skin/morph counts.
fn static_tangent_inverse_transpose<'a>(frame: &Frame, draw: &'a Draw) -> Option<&'a Mat4> {
    if draw.mesh.tangents().is_none()
        || (!draw.morph_weights.is_empty() && !draw.mesh.morph_targets().is_empty())
    {
        return None;
    }
    let has_skin = draw.mesh.joints().is_some()
        && draw.mesh.weights().is_some()
        && draw
            .skin_index
            .and_then(|index| frame.skin_palettes.get(index as usize))
            .is_some_and(|palette| !palette.matrices.is_empty());
    // Recover the pre-model tangent from the cached inverse-transpose,
    // only in the low-world-magnitude branch. No extra per-vertex
    // storage, transformed high-branch interpolation or pick data.
    (!has_skin).then_some(&draw.normal)
}

/// Texture coordinates of a triangle against its edges `a` and `b`. Nothing is unit length.
#[derive(Clone, Copy)]
struct UvSlope<'a> {
    // `b * du(a) - a * du(b)`, a quarter turn from the direction in which U grows.
    u: Vec3,
    v: Vec3,
    // `a cross b`.
    winding: Vec3,
    static_tangent_inverse_transpose: Option<&'a Mat4>,
}

/// Axes of a surface for a normal map: growing U and falling V, across `n`.
///
/// A mesh tangent gives unit axes. Without one they follow the texture coordinates of the
/// triangle, and one factor scales both so that the longer has unit length, as in three.js.
/// Bumps are then weaker along the axis that stretches the texture more.
fn surface_tangents(n: Vec3, tangent: [f32; 4], slope: &UvSlope<'_>) -> Option<[Vec3; 2]> {
    surface_tangents_with_authored_orientation(n, tangent, slope, false)
}

// For the admitted double-sided normal-map rear face, N has already
// been flipped. Its cross with the original T gives the corresponding
// signed B. Reverse only T after that cross (never the UV-derived basis).
fn surface_tangents_with_authored_orientation(
    n: Vec3,
    tangent: [f32; 4],
    slope: &UvSlope<'_>,
    reverse_authored_x: bool,
) -> Option<[Vec3; 2]> {
    let authored = Vec3::new(tangent[0], tangent[1], tangent[2]);
    if authored.length_squared() > 0.25 {
        let along = (authored - n * n.dot(authored)).try_normalize()?;
        let across = n.cross(along);
        let along = if reverse_authored_x { -along } else { along };
        return Some([along, if tangent[3] < 0.0 { -across } else { across }]);
    }
    // Model contraction must not turn a meaningful static authored
    // tangent into the derivative-only basis. Recover its interpolated
    // source units through the existing linear inverse, not by globally
    // lowering the world threshold or normalizing each vertex. Real
    // source cancellation and degenerate projected axes still fall back.
    if authored != Vec3::ZERO
        && let Some(inverse_transpose) = slope.static_tangent_inverse_transpose
        && inverse_transpose.elements.iter().all(|v| v.is_finite())
    {
        let source = inverse_transpose.transpose().transform_vector(authored);
        let source_sq = source.length_squared();
        let orthogonal = authored - n * n.dot(authored);
        let orthogonal_sq = orthogonal.length_squared();
        if source_sq.is_finite()
            && source_sq > 0.25
            && orthogonal_sq.is_finite()
            && orthogonal_sq >= 1e-20
            && let Some(along) = orthogonal.try_normalize()
        {
            let across = n.cross(along);
            let along = if reverse_authored_x { -along } else { along };
            return Some([along, if tangent[3] < 0.0 { -across } else { across }]);
        }
    }
    let (along, up) = (slope.u.cross(n), n.cross(slope.v));
    let longest = along.length_squared().max(up.length_squared());
    let facing = if n.dot(slope.winding) < 0.0 {
        -1.0
    } else {
        1.0
    };
    let scale = facing / longest.sqrt();
    (longest > 0.0 && scale.is_finite()).then(|| [along * scale, up * scale])
}

// Screen-space derivatives of interpolated (untransformed) UVs: the
// first row is one pixel in X, the second one pixel in Y.
type UvGradient = [[f64; 2]; 2];

#[derive(Clone, Copy)]
struct SurfaceGradient {
    primary: UvGradient,
    secondary: UvGradient,
}

struct UvGradientChannel {
    // Anchor at vertex zero so large shared UV offsets cancel before
    // forming the quotient derivative, not after two large sums.
    delta: [[f64; 2]; 2],
    numerator_steps: UvGradient,
}

impl UvGradientChannel {
    fn new(uv: [[f32; 2]; 3], weighted_steps: [[f64; 3]; 2]) -> Self {
        let delta =
            [1, 2].map(|i| std::array::from_fn(|k| f64::from(uv[i][k]) - f64::from(uv[0][k])));
        let numerator_steps = weighted_steps
            .map(|step| std::array::from_fn(|k| step[1] * delta[0][k] + step[2] * delta[1][k]));
        Self {
            delta,
            numerator_steps,
        }
    }

    fn at(&self, weights: [f64; 3], inv_sum: f64, sum_steps: [f64; 2]) -> UvGradient {
        let relative: [f64; 2] = std::array::from_fn(|k| {
            (weights[1] * self.delta[0][k] + weights[2] * self.delta[1][k]) * inv_sum
        });
        std::array::from_fn(|axis| {
            std::array::from_fn(|k| {
                (self.numerator_steps[axis][k] - relative[k] * sum_steps[axis]) * inv_sum
            })
        })
    }
}

// Build the two linear numerator/denominator derivative planes once per
// clipped triangle, only if a material actually requests decoded CPU mips.
// Use the exact raster edge steps (including the subpixel grid) and the
// represented homogeneous W. The quotient rule is local at each accepted
// pixel, not a single affine LOD for a varying-W triangle.
struct SurfaceMipPlane {
    inv_w: [f64; 3],
    sum_steps: [f64; 2],
    primary: UvGradientChannel,
    secondary: Option<UvGradientChannel>,
}

impl SurfaceMipPlane {
    fn new(tri: [Corner; 3], pairs: [(Point, Point); 3], secondary: bool) -> Self {
        let inv_w = tri.map(|v| 1.0 / f64::from(v.clip[3]));
        let x = std::array::from_fn(|i| {
            let (a, b) = pairs[i];
            ((a[1] - b[1]) * SUBPIXEL) as f64 * inv_w[i]
        });
        let y = std::array::from_fn(|i| {
            let (a, b) = pairs[i];
            ((b[0] - a[0]) * SUBPIXEL) as f64 * inv_w[i]
        });
        let weighted_steps = [x, y];
        Self {
            inv_w,
            sum_steps: weighted_steps.map(|step| step.iter().sum()),
            primary: UvGradientChannel::new(tri.map(|v| v.uv), weighted_steps),
            secondary: secondary
                .then(|| UvGradientChannel::new(tri.map(|v| v.secondary_uv), weighted_steps)),
        }
    }

    fn at(&self, edges: [i64; 3]) -> Option<SurfaceGradient> {
        let weights = std::array::from_fn(|i| edges[i] as f64 * self.inv_w[i]);
        let sum = weights.iter().sum::<f64>();
        if !sum.is_finite() || sum <= 0.0 {
            return None;
        }
        let inv_sum = 1.0 / sum;
        let primary = self.primary.at(weights, inv_sum, self.sum_steps);
        let secondary = self.secondary.as_ref().map_or(primary, |channel| {
            channel.at(weights, inv_sum, self.sum_steps)
        });
        Some(SurfaceGradient { primary, secondary })
    }
}

// An independent three-sample perspective plane for explicit scalar height.
// Anchor world and UV offsets at corner zero. Shared large world coordinates
// cancel before interpolation, and the normal stencil evaluates the actual
// neighboring screen samples rather than an affine triangle-wide UV slope.
// This plane is only constructed in the bound BUMP_MAP specialization.
struct SurfaceBumpPlane<'a> {
    binding: PreparedBumpMap<'a>,
    inv_w: [f64; 3],
    steps: [[f64; 3]; 2],
    world_delta: [[f64; 3]; 2],
    uv_anchor: [f64; 2],
    uv_delta: [[f64; 2]; 2],
}

struct BumpPlaneSample {
    relative_world: [f64; 3],
    uv: [f64; 2],
}

impl<'a> SurfaceBumpPlane<'a> {
    fn new(tri: [Corner; 3], pairs: [(Point, Point); 3], binding: PreparedBumpMap<'a>) -> Self {
        let inv_w = tri.map(|v| 1.0 / f64::from(v.clip[3]));
        let x = std::array::from_fn(|i| {
            let (a, b) = pairs[i];
            ((a[1] - b[1]) * SUBPIXEL) as f64 * inv_w[i]
        });
        let y = std::array::from_fn(|i| {
            let (a, b) = pairs[i];
            ((b[0] - a[0]) * SUBPIXEL) as f64 * inv_w[i]
        });
        let world = tri.map(|v| v.world.to_array().map(f64::from));
        let uv = tri.map(|v| {
            let uv = if binding.needs_complementary() {
                v.secondary_uv
            } else {
                v.uv
            };
            uv.map(f64::from)
        });
        Self {
            binding,
            inv_w,
            steps: [x, y],
            world_delta: [1, 2].map(|i| std::array::from_fn(|k| world[i][k] - world[0][k])),
            uv_anchor: uv[0],
            uv_delta: [1, 2].map(|i| std::array::from_fn(|k| uv[i][k] - uv[0][k])),
        }
    }

    fn sample(&self, weights: [f64; 3]) -> Option<BumpPlaneSample> {
        let sum = weights.iter().sum::<f64>();
        if !sum.is_finite() || sum <= 0.0 {
            return None;
        }
        let [_, b, c] = weights.map(|w| w / sum);
        let relative_world =
            std::array::from_fn(|k| b * self.world_delta[0][k] + c * self.world_delta[1][k]);
        let uv = std::array::from_fn(|k| {
            self.uv_anchor[k] + b * self.uv_delta[0][k] + c * self.uv_delta[1][k]
        });
        if !relative_world.iter().chain(&uv).all(|v| v.is_finite()) {
            return None;
        }
        Some(BumpPlaneSample { relative_world, uv })
    }

    fn at(&self, edges: [i64; 3]) -> Option<BumpStencil> {
        let weights = std::array::from_fn(|i| edges[i] as f64 * self.inv_w[i]);
        let here = self.sample(weights)?;
        let right = self.sample(std::array::from_fn(|i| weights[i] + self.steps[0][i]))?;
        let down = self.sample(std::array::from_fn(|i| weights[i] + self.steps[1][i]))?;
        let center_height = self.binding.height(here.uv)?;
        let height = [
            (self.binding.height(right.uv)? - center_height) * self.binding.scale(),
            (self.binding.height(down.uv)? - center_height) * self.binding.scale(),
        ];
        BumpStencil::new(
            std::array::from_fn(|k| right.relative_world[k] - here.relative_world[k]),
            std::array::from_fn(|k| down.relative_world[k] - here.relative_world[k]),
            height,
        )
    }
}

fn needs_surface_mip_sampling(m: &Material) -> bool {
    let requested = |texture: Option<&Texture>| {
        texture.is_some_and(|t| t.cpu_mip_sampling() || t.cpu_nearest_mip_sampling())
    };
    // Leave base alpha masks on the existing main/shadow level-zero path.
    let base = m.alpha_cutoff.is_none() && requested(m.texture.as_deref());
    base || (!m.is_unlit()
        && ((m.normal_scale != 0.0 && requested(m.normal_texture.as_deref()))
            || requested(m.metallic_roughness_texture.as_deref())
            || requested(m.occlusion_texture.as_deref())
            || requested(m.emissive_texture.as_deref())))
}

fn sample_surface_texture(
    texture: &Texture,
    transform: TextureTransform,
    uv: [f32; 2],
    gradient: Option<UvGradient>,
) -> [f32; 4] {
    let uv = transform.apply(uv);
    let Some(gradient) = gradient else {
        return texture.sample(uv);
    };
    let nearest = texture.cpu_nearest_mip_sampling();
    if !nearest && !texture.cpu_mip_sampling() {
        return texture.sample(uv);
    }
    // The transform offset does not change a derivative. Apply represented
    // scale and rotation separately to both UV derivative directions,
    // convert to texels, and choose isotropic max-axis log2 footprint.
    let (s, c) = transform.rotation.sin_cos();
    let (s, c) = (f64::from(s), f64::from(c));
    let sizes = (f64::from(texture.width()), f64::from(texture.height()));
    let lengths = gradient.map(|d| {
        let u = d[0] * f64::from(transform.scale[0]);
        let v = d[1] * f64::from(transform.scale[1]);
        ((u * c - v * s) * sizes.0).hypot((u * s + v * c) * sizes.1)
    });
    if lengths.iter().any(|v| !v.is_finite()) {
        return texture.sample(uv);
    }
    let rho = lengths[0].max(lengths[1]);
    if rho <= 1.0 {
        return texture.sample(uv);
    }
    if nearest {
        texture.sample_cpu_nearest_mip(uv, rho.log2())
    } else {
        texture.sample_lod(uv, rho.log2() as f32)
    }
}

// Test-only operation counters are compiled out of timed and public routes.
#[cfg(test)]
std::thread_local! {
    static R53_LIGHT_WORK: std::cell::Cell<[u64; 3]> = const { std::cell::Cell::new([0; 3]) };
}

#[inline(always)]
fn count_local_light_work<const TRACK: bool>(slot: usize) {
    #[cfg(test)]
    if TRACK {
        R53_LIGHT_WORK.with(|work| {
            let mut row = work.get();
            row[slot] += 1;
            work.set(row);
        });
    }
    #[cfg(not(test))]
    let _ = slot;
}

#[allow(clippy::too_many_arguments)]
fn shade<
    const OPT_LOCAL: bool,
    const TRACK_LOCAL: bool,
    const SCREEN_REFRACTION: bool,
    const BUMP_MAP: bool,
    const OBJECT_NORMAL_MAP: bool,
    const TOON_GRADIENT: bool,
    const CLEARCOAT_MAPS: bool,
    const SPECULAR_MAPS: bool,
    const SHEEN_MAPS: bool,
    const ANISOTROPY_MAP: bool,
    const CLEARCOAT_NORMAL_MAP: bool,
    const IRIDESCENCE_MAPS: bool,
    const DIFFUSE_ROUGHNESS: bool,
    const IBL_OCCLUSION: bool,
    const CLASSIC_DIRECT: bool,
    const VIEW_DEPTH_FOG: bool,
    const FLAT_SHADING: bool,
    const PUNCTUAL_LIGHTING: bool,
    const LOCAL_LISTS: bool,
>(
    light: &Lighting<'_>,
    draw: &Draw,
    pos: Vec3,
    normal: Vec3,
    tangent: [f32; 4],
    slope: &UvSlope<'_>,
    uv: [f32; 2],
    secondary_uv: [f32; 2],
    gradient: Option<SurfaceGradient>,
    vertex_color: [f32; 4],
    screen: Option<(&OpaqueSnapshot, [usize; 2], f32)>,
    baked: Option<PreparedLightmap<'_>>,
    opacity: Option<PreparedOpacityMask<'_>>,
    bump: Option<BumpStencil>,
    object_normal_map: Option<&PreparedObjectNormalMap<'_>>,
    toon_gradient: Option<PreparedToonGradient<'_>>,
    clearcoat_maps: Option<PreparedClearcoatMaps<'_>>,
    specular_maps: Option<PreparedSpecularMaps<'_>>,
    sheen_maps: Option<PreparedSheenMaps<'_>>,
    anisotropy_map: Option<PreparedAnisotropyMap<'_>>,
    clearcoat_normal_map: Option<PreparedClearcoatNormalMap<'_>>,
    iridescence_maps: Option<PreparedIridescenceMaps<'_>>,
    diffuse_roughness: Option<PreparedDiffuseRoughness<'_>>,
    classic_direct: Option<PreparedClassicDirect>,
    view_depth_fog: Option<&PreparedViewDepthFog>,
    authored_backface: bool,
    local_candidates: Option<&LocalLightCandidates>,
    local_work: Option<&BandWork>,
) -> Option<[f32; 4]> {
    let Lighting {
        frame,
        sun: sun_dir,
        csm,
        inline_reinhard,
        orthographic_view,
        hemisphere,
        sky,
        ref local,
        ref rects,
        ref spot_cones,
        punctual_lighting,
        ref directionals,
        ref environment,
    } = *light;
    let m = &draw.material;
    let csm = csm.filter(|_| draw.shadows.receive);
    let local = local.as_ref().filter(|_| draw.shadows.receive);
    let primary_gradient = gradient.map(|g| g.primary);
    let mut base = m.base_color;
    for (c, vc) in base.iter_mut().zip(vertex_color) {
        *c *= vc;
    }
    if let Some(tex) = &m.texture {
        let gradient = if m.alpha_cutoff.is_none() {
            primary_gradient
        } else {
            None
        };
        for (c, t) in
            base.iter_mut()
                .zip(sample_surface_texture(tex, m.base_color_uv, uv, gradient))
        {
            *c *= t;
        }
    }
    if let Some(cutoff) = m.alpha_cutoff {
        if let Some(mask) = opacity {
            base[3] *= mask.sample(uv, secondary_uv)?;
            if !base[3].is_finite() {
                return None;
            }
        }
        if base[3] < cutoff {
            return None;
        }
        base[3] = 1.0;
    } else if m.transmission > 0.0 && !m.alpha_blended() {
        // Optical transmission is sorted like alpha blending, but an
        // OPAQUE surface still ignores coverage alpha.
        base[3] = 1.0;
    }
    if m.is_unlit() {
        if VIEW_DEPTH_FOG && let Some(fog) = view_depth_fog {
            let [r, g, b] = fog.apply([base[0], base[1], base[2]], pos);
            return Some([r, g, b, base[3]]);
        }
        return Some(base);
    }

    let view =
        orthographic_view.unwrap_or_else(|| (frame.eye - pos).try_normalize().unwrap_or(Vec3::Z));
    let cam_dist = (frame.eye - pos).length();
    // Seen from behind when the normal and the side of the triangle that shows disagree. The
    // normal alone cannot tell: at the rim of a round shape it points away from the eye.
    let normal_side = normal.dot(slope.winding);
    let view_side = view.dot(slope.winding);
    let behind = !FLAT_SHADING && normal_side * view_side < 0.0;
    let mut n = if behind { -normal } else { normal };

    // Explicit classic direct lighting reuses the ordinary authored basis,
    // but replaces the selected surface's direct GGX equation. The other
    // specializations compile out this branch.
    if CLASSIC_DIRECT && let Some(binding) = classic_direct {
        return Some(
            binding.shade(
                base,
                n,
                view,
                frame
                    .lights
                    .sun
                    .is_some()
                    .then_some((sun_dir, frame.sun.color)),
                directionals,
            ),
        );
    }

    // A validated standalone Toon ramp uses the same face-oriented normal,
    // base color and direct light ordering, but not the old cosine-band/GGX
    // path. Every other specialization compiles out this branch.
    if TOON_GRADIENT && let Some(ramp) = toon_gradient {
        return Some(
            ramp.shade(
                base,
                n,
                frame
                    .lights
                    .sun
                    .is_some()
                    .then_some((sun_dir, frame.sun.color)),
                directionals,
            ),
        );
    }

    // The explicit coat map has its own normal in the original authored
    // face-oriented basis, before the independent ordinary base map.
    let mapped_coat_normal = if CLEARCOAT_NORMAL_MAP && m.clearcoat > 0.0 {
        clearcoat_normal_map.and_then(|map| map.normal(n, tangent, uv, secondary_uv))
    } else {
        None
    };

    // Tangent-space normal map perturbation
    if let Some(ntex) = &m.normal_texture
        && m.normal_scale != 0.0
    {
        let (sample_uv, sample_gradient) = if ntex.uses_secondary_uv() {
            (secondary_uv, gradient.map(|g| g.secondary))
        } else {
            (uv, primary_gradient)
        };
        let ns = sample_surface_texture(ntex, m.normal_uv, sample_uv, sample_gradient);
        let map_n = Vec3::new(
            (ns[0] * 2.0 - 1.0) * m.normal_scale,
            (ns[1] * 2.0 - 1.0) * m.normal_scale,
            ns[2] * 2.0 - 1.0,
        );
        // This is the ordinary outward-authored rear face, not a
        // front face with inverted normals or an uncertain winding.
        let reverse_authored_x = authored_backface
            && behind
            && normal_side.is_finite()
            && view_side.is_finite()
            && normal_side > 0.0
            && view_side < 0.0;
        if let Some([t_ortho, b_vec]) =
            surface_tangents_with_authored_orientation(n, tangent, slope, reverse_authored_x)
            && let Some(perturbed) =
                (t_ortho * map_n.x + b_vec * map_n.y + n * map_n.z).try_normalize()
        {
            n = perturbed;
        }
    }

    // Standalone height bindings are admitted only without a normal map.
    // Perturb the existing face-oriented normal before either Normal
    // diagnostics or ordinary Standard lighting. Legacy instances compile
    // this branch out completely.
    if BUMP_MAP && let Some(stencil) = bump {
        n = stencil.perturb(n);
    }

    // The standalone object-space binding supplies a world-space direction,
    // not a tangent perturbation. Keep coverage and the original geometric
    // face policy; replace only the shading normal. The old specializations
    // compile this branch out altogether.
    if OBJECT_NORMAL_MAP
        && let Some(replacement) = object_normal_map.and_then(|map| map.normal(uv, secondary_uv))
    {
        n = replacement;
    }

    let toon = match m.effective_shading_model() {
        ShadingModel::Toon { steps } => Some(steps),
        ShadingModel::Matcap | ShadingModel::Normal | ShadingModel::Depth => {
            let color = view_shading(frame, m, base, pos, n, view);
            return color.map(|[r, g, b]| [r, g, b, base[3]]);
        }
        _ => None,
    };
    // A toon surface keeps the diffuse lobe alone. `pack_material` in `tria-wgpu` agrees.
    let lobes = if toon.is_some() { 0.0 } else { 1.0 };

    // Sample MR / Occlusion / Emissive maps
    let mut metallic = m.metallic * lobes;
    let mut roughness = m.roughness;
    if let Some(mr_tex) = &m.metallic_roughness_texture {
        let (sample_uv, sample_gradient) = if mr_tex.uses_secondary_uv() {
            (secondary_uv, gradient.map(|g| g.secondary))
        } else {
            (uv, primary_gradient)
        };
        let mr =
            sample_surface_texture(mr_tex, m.metallic_roughness_uv, sample_uv, sample_gradient);
        roughness *= mr[1];
        metallic *= mr[2];
    }
    metallic = metallic.clamp(0.0, 1.0);
    roughness = roughness.clamp(0.045, 1.0);

    let ao = if let Some(ao_tex) = &m.occlusion_texture {
        let (sample_uv, sample_gradient) = if ao_tex.uses_secondary_uv() {
            (secondary_uv, gradient.map(|g| g.secondary))
        } else {
            (uv, primary_gradient)
        };
        let r = sample_surface_texture(ao_tex, m.occlusion_uv, sample_uv, sample_gradient)[0];
        1.0 + m.occlusion_strength * (r - 1.0)
    } else {
        1.0
    };

    let mut emissive = [
        m.emissive[0] * m.emissive_strength,
        m.emissive[1] * m.emissive_strength,
        m.emissive[2] * m.emissive_strength,
    ];
    if let Some(em_tex) = &m.emissive_texture {
        let (sample_uv, sample_gradient) = if em_tex.uses_secondary_uv() {
            (secondary_uv, gradient.map(|g| g.secondary))
        } else {
            (uv, primary_gradient)
        };
        let e = sample_surface_texture(em_tex, m.emissive_uv, sample_uv, sample_gradient);
        for k in 0..3 {
            emissive[k] *= e[k];
        }
    }

    let albedo = [base[0], base[1], base[2]];
    let ior = m.effective_ior();
    // Map only the represented dielectric strength and tint. The existing
    // F0 clamp-before-strength and grazing term retain their original order.
    let (specular_strength, specular_color) = if SPECULAR_MAPS && let Some(maps) = specular_maps {
        maps.factors(m.specular, m.specular_color, uv, secondary_uv)
    } else {
        (m.specular, m.specular_color)
    };
    let f0_d = dielectric_f0(ior, specular_strength * lobes, specular_color);
    let f0 = [
        f0_d[0] * (1.0 - metallic) + albedo[0] * metallic,
        f0_d[1] * (1.0 - metallic) + albedo[1] * metallic,
        f0_d[2] * (1.0 - metallic) + albedo[2] * metallic,
    ];
    let f90 = grazing_reflectance(specular_strength * lobes, metallic);
    let use_eon = matches!(m.effective_shading_model(), ShadingModel::Physical);
    let explicit_diffuse = if DIFFUSE_ROUGHNESS {
        diffuse_roughness.map(|binding| binding.factor(uv, secondary_uv))
    } else {
        None
    };
    // Explicit mapped sheen changes only the two authored cloth factors.
    // Keep the existing Charlie floor, base lobe and light accumulation.
    let (sheen_roughness, sheen_color) = if SHEEN_MAPS && let Some(maps) = sheen_maps {
        maps.factors(m.sheen_roughness, m.sheen_color, uv, secondary_uv)
    } else {
        (m.sheen_roughness, m.sheen_color)
    };
    let has_sheen = toon.is_none() && sheen_color.iter().any(|c| *c > 0.0);
    let sheen_inv_r = 1.0 / sheen_roughness.clamp(0.04, 1.0);
    let transmission = m.transmission.clamp(0.0, 1.0) * lobes;
    let (coat_amount, coat_roughness) = if CLEARCOAT_MAPS && let Some(maps) = clearcoat_maps {
        maps.factors(m.clearcoat, m.clearcoat_roughness, uv, secondary_uv)
    } else {
        (m.clearcoat, m.clearcoat_roughness)
    };
    let clearcoat = coat_amount.clamp(0.0, 1.0) * lobes;
    let cc_rough = coat_roughness.clamp(0.045, 1.0);
    // Only an explicit mapped draw changes the authored film factors.
    let (iridescence, iridescence_thickness) =
        if IRIDESCENCE_MAPS && let Some(maps) = iridescence_maps {
            maps.factors(m.iridescence, m.iridescence_thickness, uv, secondary_uv)
        } else {
            (m.iridescence, m.iridescence_thickness)
        };
    let irid = iridescence.clamp(0.0, 1.0) * lobes;
    let anisotropy = if ANISOTROPY_MAP && let Some(map) = anisotropy_map {
        map.factors(
            m.anisotropy * lobes,
            m.anisotropy_rotation,
            uv,
            secondary_uv,
        )
        .and_then(|(strength, rotation)| {
            anisotropy_map::mapped_axes(n, tangent)
                .map(|axes| Anisotropy::new(strength, rotation, roughness, n, axes))
        })
    } else {
        (m.anisotropy * lobes > 0.0)
            .then(|| surface_tangents(n, tangent, slope))
            .flatten()
            .map(|axes| Anisotropy::new(m.anisotropy, m.anisotropy_rotation, roughness, n, axes))
    };
    let nv = n.dot(view).max(0.0001);
    let screen_behind = if SCREEN_REFRACTION {
        screen.and_then(|(snapshot, pixel, depth)| snapshot.behind(pixel, depth, pos, n, view, ior))
    } else {
        None
    };
    let a2 = roughness.powi(4);
    let k_geom = (roughness + 1.0).powi(2) / 8.0;
    let geom = |x: f32| x / (x * (1.0 - k_geom) + k_geom);

    let mut linear = emissive;

    // Ambient / IBL term
    if let Some(environment) = environment {
        let surface = EnvironmentSurface {
            material: m,
            normal: n,
            mirror: anisotropy.map_or(n, |a| a.reflection_normal(n, view)),
            view,
            albedo,
            metallic,
            roughness,
            f0,
            f90,
            clearcoat,
            transmission,
        };
        if IBL_OCCLUSION && ao != 1.0 {
            let ibl_rgb = environment.shade_occluded(&surface, ao);
            for c in 0..3 {
                linear[c] += ibl_rgb[c];
            }
        } else {
            let ibl_rgb = if screen_behind.is_some() {
                environment.shade_without_through(&surface)
            } else {
                environment.shade(&surface)
            };
            for c in 0..3 {
                linear[c] += ibl_rgb[c] * ao;
            }
        }
    } else {
        for c in 0..3 {
            let diffuse = frame.ambient[c] * albedo[c] * ao;
            linear[c] += if screen_behind.is_some() {
                diffuse * (1. - transmission)
            } else {
                diffuse
            };
        }
        if let Some(hemi) = hemisphere {
            let h = hemi.evaluate(n);
            for c in 0..3 {
                let diffuse = h[c] * albedo[c] * (1.0 - metallic * 0.5) * ao;
                linear[c] += if screen_behind.is_some() {
                    diffuse * (1. - transmission)
                } else {
                    diffuse
                };
            }
        }
        if let Some(env) = sky {
            let irr = env.evaluate_irradiance(n);
            for c in 0..3 {
                let diffuse = irr[c] * albedo[c] * (1.0 - metallic * 0.5) * ao;
                linear[c] += if screen_behind.is_some() {
                    diffuse * (1. - transmission)
                } else {
                    diffuse
                };
            }
        }
    }

    if let Some(baked) = baked {
        baked.add_diffuse(&mut linear, uv, secondary_uv, albedo, metallic, ao);
    }

    let mapped_coat_normal = mapped_coat_normal.filter(|coat| *coat != n);
    let mut eval_light = |l_dir: Vec3, radiance: [f32; 3]| {
        let nl = n.dot(l_dir).clamp(0.0, 1.0);
        if nl <= 0.0 {
            // A base-normal horizon must not extinguish an independently
            // lit coat. This is the same scalar direct coat lobe with its
            // own N·L and N·H, not the base diffuse/specular calculation.
            if CLEARCOAT_NORMAL_MAP && let Some(coat) = mapped_coat_normal {
                let coat_nl = coat.dot(l_dir).clamp(0.0, 1.0);
                if coat_nl > 0.0 {
                    let h = (view + l_dir).try_normalize().unwrap_or(n);
                    let vh = view.dot(h).clamp(0.0, 1.0);
                    let cc = clearcoat_normal_map::direct_specular(
                        clearcoat,
                        cc_rough,
                        coat.dot(h).clamp(0.0, 1.0),
                        (1.0 - vh).powi(5),
                    );
                    for c in 0..3 {
                        linear[c] += cc * radiance[c] * coat_nl;
                    }
                }
            }
            return;
        }
        let received = toon.map_or(nl, |steps| toon_band(nl, steps));
        let h = (view + l_dir).try_normalize().unwrap_or(n);
        let nh = n.dot(h).clamp(0.0, 1.0);
        let vh = view.dot(h).clamp(0.0, 1.0);
        let d = a2 / (PI * (nh * nh * (a2 - 1.0) + 1.0).powi(2));
        let g = geom(nl) * geom(nv);
        let spec_scalar = match &anisotropy {
            Some(a) => a.reflect([nl, nv, nh], [l_dir, view, h]),
            None => (d * g) / (4.0 * nl * nv).max(0.0001),
        };
        let f_pow = (1.0 - vh).powi(5);

        let eon_diff = if DIFFUSE_ROUGHNESS && let Some(r) = explicit_diffuse {
            if r > diffuse_roughness::LAMBERT_THRESHOLD {
                diffuse_roughness::direct_eon(albedo, r, n, l_dir, view)
            } else {
                [0.0; 3]
            }
        } else if use_eon {
            evaluate_eon_diffuse(albedo, roughness, n, l_dir, view)
        } else {
            [0.0; 3]
        };

        let cc_spec = if CLEARCOAT_NORMAL_MAP && let Some(coat) = mapped_coat_normal {
            clearcoat_normal_map::direct_specular(
                clearcoat,
                cc_rough,
                coat.dot(h).clamp(0.0, 1.0),
                f_pow,
            )
        } else if clearcoat > 0.0 {
            let ca2 = cc_rough.powi(4);
            let cd = nh * nh * (ca2 - 1.0) + 1.0;
            let d_cc = ca2 / (PI * cd * cd).max(1e-5);
            let f_cc = 0.04 + 0.96 * f_pow;
            clearcoat * d_cc * f_cc * 0.25
        } else {
            0.0
        };
        let coat_atten = 1.0 - clearcoat * (0.04 + 0.96 * f_pow);

        let d_sheen = if has_sheen {
            let sin2h = (1.0 - nh * nh).max(1e-4);
            (2.0 + sheen_inv_r) * sin2h.powf(sheen_inv_r * 0.5) / (2.0 * PI)
        } else {
            0.0
        };

        let irid_rgb = if irid > 0.0 {
            let opd = 2.0 * m.iridescence_ior.max(1.0) * iridescence_thickness * vh;
            [
                0.5 + 0.5 * (opd * 0.0098).cos(),
                0.5 + 0.5 * (opd * 0.0114).cos(),
                0.5 + 0.5 * (opd * 0.0135).cos(),
            ]
        } else {
            [1.0; 3]
        };

        for c in 0..3 {
            let mut f = f0[c] + (f90 - f0[c]) * f_pow;
            if irid > 0.0 {
                f = f * (1.0 - irid) + irid_rgb[c] * irid;
            }
            let diff = if DIFFUSE_ROUGHNESS && let Some(r) = explicit_diffuse {
                if r > diffuse_roughness::LAMBERT_THRESHOLD {
                    eon_diff[c] * (1.0 - metallic) * (1.0 - transmission) * (1.0 - f)
                } else {
                    (1.0 - f) * (1.0 - metallic) * (1.0 - transmission) * albedo[c] / PI
                }
            } else if use_eon {
                eon_diff[c] * (1.0 - metallic) * (1.0 - transmission)
            } else {
                (1.0 - f) * (1.0 - metallic) * (1.0 - transmission) * albedo[c] / PI
            };
            let spec = spec_scalar * f;
            let sheen = if has_sheen {
                sheen_color[c] * d_sheen * 0.25
            } else {
                0.0
            };
            if CLEARCOAT_NORMAL_MAP && let Some(coat) = mapped_coat_normal {
                let coat_nl = coat.dot(l_dir).clamp(0.0, 1.0);
                linear[c] += ((diff + spec + sheen) * coat_atten * received + cc_spec * coat_nl)
                    * radiance[c];
            } else {
                linear[c] +=
                    ((diff + spec + sheen) * coat_atten + cc_spec) * radiance[c] * received;
            }
        }
    };

    // Primary directional sun + optional CSM visibility
    if frame.lights.sun.is_some() {
        let nl = n.dot(sun_dir).clamp(0.0, 1.0);
        let vis = csm.map_or(1.0, |c| c.visibility(frame, pos, n, nl));
        if vis > 0.0 {
            eval_light(
                sun_dir,
                [
                    frame.sun.color[0] * vis,
                    frame.sun.color[1] * vis,
                    frame.sun.color[2] * vis,
                ],
            );
        }
    }

    for (direction, radiance) in directionals {
        eval_light(*direction, *radiance);
    }

    // Dynamic point lights
    for (i, pt) in local_light_lists::slots::<_, LOCAL_LISTS>(
        &frame.lights.points,
        local_candidates.map(LocalLightCandidates::points),
    ) {
        if PUNCTUAL_LIGHTING
            && let Some(profile) = punctual_lighting
            && let Some(prepared) = profile.point(i)
        {
            if let Some((direction, radiance)) = prepared.incident(pos) {
                eval_light(direction, radiance);
            }
            // A selected zero contribution is not an ordinary-light fallback.
            continue;
        }
        #[cfg(test)]
        if TRACK_LOCAL {
            r99_local_light_list_tests::visit(0);
        }
        if LOCAL_LISTS && let Some(work) = local_work {
            work.visit_point();
        }
        let to_l = pt.position - pos;
        let dist = to_l.length();
        if OPT_LOCAL && outside_local_range(dist, pt.range) {
            continue;
        }
        count_local_light_work::<TRACK_LOCAL>(0);
        if let Some(l_dir) = to_l.try_normalize() {
            let mut att = pt.attenuation(dist) * pt.intensity;
            if let Some(local) = local
                && att > 0.0
            {
                att *= local.point(i, pt.position, &receiver(pos, n, l_dir, dist));
            }
            if att > 0.0 {
                eval_light(
                    l_dir,
                    [pt.color[0] * att, pt.color[1] * att, pt.color[2] * att],
                );
            }
        }
    }

    // Dynamic spot lights
    for (i, sp) in local_light_lists::slots::<_, LOCAL_LISTS>(
        &frame.lights.spots,
        local_candidates.map(LocalLightCandidates::spots),
    ) {
        if PUNCTUAL_LIGHTING
            && let Some(profile) = punctual_lighting
            && let Some(prepared) = profile.spot(i)
        {
            if let Some((direction, radiance)) = prepared.incident(pos) {
                eval_light(direction, radiance);
            }
            continue;
        }
        #[cfg(test)]
        if TRACK_LOCAL {
            r99_local_light_list_tests::visit(1);
        }
        if LOCAL_LISTS && let Some(work) = local_work {
            work.visit_spot();
        }
        let prepared = if OPT_LOCAL {
            spot_cones[i].and_then(|cone| {
                // Use the original attenuation_at subtraction, not a
                // differently associated or approximate distance.
                #[cfg(test)]
                if TRACK_LOCAL {
                    r99_local_light_list_tests::visit(2);
                }
                if LOCAL_LISTS && let Some(work) = local_work {
                    work.prepared_spot();
                }
                let to_frag = pos - sp.position;
                let dist = to_frag.length();
                dist.is_finite().then_some((cone, to_frag, dist))
            })
        } else {
            None
        };
        if prepared.is_some_and(|(_, _, dist)| outside_local_range(dist, sp.range)) {
            continue;
        }
        let to_l = sp.position - pos;
        count_local_light_work::<TRACK_LOCAL>(1);
        if let Some(l_dir) = to_l.try_normalize() {
            let attenuation = if let Some((cone, to_frag, dist)) = prepared {
                cone.attenuation(to_frag, dist, sp.range)
            } else {
                count_local_light_work::<TRACK_LOCAL>(2);
                sp.attenuation_at(pos)
            };
            let mut att = attenuation * sp.intensity;
            if let Some(local) = local
                && att > 0.0
            {
                att *= local.spot(i, &receiver(pos, n, l_dir, to_l.length()));
            }
            if att > 0.0 {
                eval_light(
                    l_dir,
                    [sp.color[0] * att, sp.color[1] * att, sp.color[2] * att],
                );
            }
        }
    }

    // Rectangular area lights
    for rect in rects {
        let surface = RectSurface {
            material: m,
            position: pos,
            normal: n,
            view,
            albedo,
            metallic,
            roughness,
            f0,
            f90,
        };
        for (sum, light) in linear.iter_mut().zip(rect_light(rect, &surface)) {
            *sum += light;
        }
    }

    // The opt-in clear dielectric takes transmitted radiance from the
    // captured scene, not from an additional environment-through term.
    // Retain the surface reflection and scale only transmitted light.
    if let Some(behind) = screen_behind {
        let grazing = (1. - nv.min(1.)).powi(5);
        for c in 0..3 {
            let f = (f0[c] + (f90 - f0[c]) * grazing).clamp(0., 1.);
            linear[c] += behind[c] * albedo[c] * transmission * (1. - f);
        }
    }

    // A selected explicit view-depth profile replaces the legacy radial
    // fog after ordinary lighting. Every old specialization retains it.
    if VIEW_DEPTH_FOG && let Some(fog) = view_depth_fog {
        linear = fog.apply(linear, pos);
    } else {
        linear = frame.lights.fog.apply(linear, cam_dist);
    }

    if inline_reinhard {
        for c in &mut linear {
            *c = *c / (1.0 + *c);
        }
    }

    let out_alpha = if screen_behind.is_some() {
        1.0
    } else if transmission > 0.0 {
        // Coverage zero means no surface, regardless of optical transmission.
        // Full coverage retains the same attenuation (at least 0.15).
        (base[3] * (1.0 - transmission * 0.85)).clamp(0.0, 1.0)
    } else {
        base[3]
    };
    Some([linear[0], linear[1], linear[2], out_alpha])
}

/// Color of a wide line or a sized point, `None` in a cut-out hole.
fn flat_color(m: &Material, uv: [f32; 2], mut color: [f32; 4]) -> Option<[f32; 4]> {
    if let Some(texture) = &m.texture {
        for (c, t) in color.iter_mut().zip(texture.sample(uv)) {
            *c *= t;
        }
    }
    if let Some(cutoff) = m.alpha_cutoff {
        if color[3] < cutoff {
            return None;
        }
        color[3] = 1.0;
    } else if m.transmission > 0.0 && !m.alpha_blended() {
        // Flat primitives do not model optical transmission. It cannot
        // enable coverage alpha by itself.
        color[3] = 1.0;
    }
    for (c, e) in color.iter_mut().zip(m.emissive) {
        *c += e * m.emissive_strength;
    }
    Some(color)
}

// Use exactly the legacy represented distance. For a finite positive
// range, its window is zero at or beyond this boundary. An uncertain
// distance or range retains the original attenuation/normalization path.
fn outside_local_range(distance: f32, range: f32) -> bool {
    distance >= range && distance.is_finite() && range.is_finite() && range > 0.0
}

fn receiver(position: Vec3, normal: Vec3, to_light: Vec3, distance: f32) -> Receiver {
    Receiver {
        position,
        normal,
        to_light,
        distance,
        facing: normal.dot(to_light).clamp(0.0, 1.0),
    }
}

/// Steps per pixel to which corners are rounded, about as fine as `f32` in an image. Whole
/// numbers make every test against an edge exact, so neighbours that share the edge can
/// neither both cover a pixel nor both miss it.
///
/// An image has at most `1 << 24` pixels, so a product of two distances in it needs 56 bits.
const SUBPIXEL: i64 = 1 << 16;

/// Image position in [`SUBPIXEL`] steps.
type Point = [i64; 2];

/// Twice the signed area of the triangle `a`, `b`, `p`.
fn edge(a: Point, b: Point, p: Point) -> i64 {
    (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
}

/// Whether pixels exactly on this edge belong to the triangle. The answer turns around with
/// the edge, so they belong to one of two neighbours.
fn inclusive(a: Point, b: Point) -> bool {
    a[1] > b[1] || (a[1] == b[1] && a[0] < b[0])
}

pub(crate) fn upper3_det(m: Mat4) -> f32 {
    let e = m.elements;
    e[0] * (e[5] * e[10] - e[9] * e[6]) - e[4] * (e[1] * e[10] - e[9] * e[2])
        + e[8] * (e[1] * e[6] - e[5] * e[2])
}

fn apply_post_process_hdr(
    (hdr, depth): (&[[f32; 4]], &[f32]),
    frame: &Frame,
    cfg: &PostProcessConfig,
    outline: Option<&Layer<2>>,
    [width, height]: [usize; 2],
    out_color: &mut [[u8; 4]],
    workers: usize,
) {
    let size = [width, height];
    let ao = cfg
        .ssao_enabled
        .then(|| ambient_occlusion(depth, size, frame.view_projection, cfg, workers));
    // The lens blurs an image with the occlusion in it, so that is not applied again below.
    let lens = cfg
        .dof_enabled
        .then(|| post::depth_of_field(hdr, depth, size, frame, ao.as_ref(), workers));
    let ao = ao.filter(|_| lens.is_none());
    let hdr = lens.as_deref().unwrap_or(hdr);
    let streaks = cfg
        .motion_blur_enabled
        .then(|| post::motion_blur(hdr, depth, size, frame, workers))
        .flatten();
    let hdr = streaks.as_deref().unwrap_or(hdr);
    let bloom = (cfg.bloom_enabled && cfg.bloom_intensity > 0.0)
        .then(|| bloom(hdr, size, cfg.bloom_threshold, workers))
        .flatten();

    let sample_hdr_channel = |u: f32, v: f32, ch: usize| -> f32 {
        let x = (u.clamp(0.0, 1.0) * (width.saturating_sub(1) as f32)).round() as usize;
        let y = (v.clamp(0.0, 1.0) * (height.saturating_sub(1) as f32)).round() as usize;
        hdr[y * width + x][ch]
    };

    let grain_seed = (frame.time * 24.0).floor() as i32 as u32;
    let ldr = Layer::new(width, height, workers, |x, y| {
        let i = y * width + x;
        let u = (x as f32 + 0.5) / width as f32;
        let v = (y as f32 + 0.5) / height as f32;
        let cx = u - 0.5;
        let cy = v - 0.5;
        let rgb_raw = if cfg.chromatic_aberration > 0.0 {
            let ca_x = cx * cfg.chromatic_aberration * 0.012;
            let ca_y = cy * cfg.chromatic_aberration * 0.012;
            [
                sample_hdr_channel(u + ca_x, v + ca_y, 0),
                hdr[i][1],
                sample_hdr_channel(u - ca_x, v - ca_y, 2),
            ]
        } else {
            [hdr[i][0], hdr[i][1], hdr[i][2]]
        };
        let glow = bloom.as_ref().map_or([0.0; 3], |b| b.sample(u, v));
        let open = ao.as_ref().map_or(1.0, |ao| ao.sample(u, v)[0]);
        let combined = [
            (rgb_raw[0] * open + glow[0] * cfg.bloom_intensity) * cfg.exposure,
            (rgb_raw[1] * open + glow[1] * cfg.bloom_intensity) * cfg.exposure,
            (rgb_raw[2] * open + glow[2] * cfg.bloom_intensity) * cfg.exposure,
        ];
        let mut col = apply_tone_map(combined, cfg.tone_map);
        let dist_sq = cx * cx + cy * cy;
        let vig = 1.0 - (dist_sq * cfg.vignette * 1.8).clamp(0.0, 0.85);
        col = [col[0] * vig, col[1] * vig, col[2] * vig];
        if cfg.film_grain > 0.0 {
            col = post::film_grain(col, x, y, grain_seed, cfg.film_grain);
        }
        if let Some(outline) = outline {
            col = post::draw_outline(col, outline.texel(x as i32, y as i32), cfg);
        }
        // Alpha comes from `hdr`, so the last lane can carry the edge filter's input.
        [col[0], col[1], col[2], luma(col).max(0.0).sqrt()]
    });

    for_rows(out_color, width, workers, |y, row| {
        for (x, out) in row.iter_mut().enumerate() {
            let i = y * width + x;
            let [r, g, b] = if cfg.fxaa_enabled {
                post::fxaa(&ldr, x, y)
            } else {
                let [r, g, b, _] = ldr.texel(x as i32, y as i32);
                [r, g, b]
            };
            let mut c = [r, g, b, hdr[i][3]];
            if let Some(outline) = outline {
                let [visible, hidden] = outline.texel(x as i32, y as i32);
                let line = visible * cfg.outline_color[3] + hidden * cfg.outline_hidden_color[3];
                c[3] += (1.0 - c[3]) * line;
            }
            *out = rgba(c);
        }
    });
}

// Explicit standalone per-render bindings all share the existing original
// draw ordinals; standalone environment orientations are per-render lookups.
// Keep the ordinary path empty and avoid adding positional options to every
// renderer call as new borrowed scopes are introduced.
#[derive(Default)]
struct DrawBindings<'a> {
    baked: &'a [PreparedLightmap<'a>],
    clip_planes: &'a [CpuDrawClipPlane],
    clip_volumes: &'a [CpuDrawClipVolume<'a>],
    opacity_masks: &'a [PreparedOpacityMask<'a>],
    depth_only: &'a [usize],
    depth_offsets: &'a [CpuDrawDepthOffset],
    additive_blend: &'a [usize],
    bump_maps: &'a [PreparedBumpMap<'a>],
    object_normal_maps: &'a [PreparedObjectNormalMap<'a>],
    toon_gradients: &'a [PreparedToonGradient<'a>],
    clearcoat_maps: &'a [PreparedClearcoatMaps<'a>],
    specular_maps: &'a [PreparedSpecularMaps<'a>],
    sheen_maps: &'a [PreparedSheenMaps<'a>],
    anisotropy_maps: &'a [PreparedAnisotropyMap<'a>],
    clearcoat_normal_maps: &'a [PreparedClearcoatNormalMap<'a>],
    iridescence_maps: &'a [PreparedIridescenceMaps<'a>],
    diffuse_roughness: &'a [PreparedDiffuseRoughness<'a>],
    ibl_occlusion: &'a [usize],
    classic_direct: &'a [PreparedClassicDirect],
    view_depth_fog: &'a [PreparedViewDepthFog],
    flat_shading: &'a [PreparedFlatShading],
    punctual_lighting: Option<&'a PreparedPunctualLighting>,
    static_frustum: Option<&'a mut CpuFrustumCullReport>,
    local_light_lists: Option<&'a mut CpuLocalLightCullReport>,
    scanline_spans: Option<&'a mut CpuScanlineSpanReport>,
    background_yaw: Option<YawLookup>,
    lighting_yaw: Option<YawLookup>,
}

impl SoftwareFramebuffer {
    /// Draw a complete frame using the CPU reference pipeline (multi-light physical PBR,
    /// TBN normal maps, MR/AO/emissive maps, CSM shadows, IBL, fog, skinning/morphs,
    /// LineList/PointList/DebugLines, Gaussian splats, particles, and HDR post-processing).
    pub fn render(&mut self, frame: &Frame) -> Result<(), FrameError> {
        let pixels = self.width() as usize * self.height() as usize;
        self.render_with_workers(frame, auto_workers(pixels))
    }

    /// [`Self::render`] with an explicit thread budget. Every count, including one,
    /// writes the same bytes. Use one when frames already render in parallel. Zero counts
    /// as one.
    pub fn render_with_workers(&mut self, frame: &Frame, workers: usize) -> Result<(), FrameError> {
        self.render_with_workers_impl::<true>(frame, workers)
    }

    /// Render the ordinary CPU frame with conservative whole-static-draw
    /// frustum admission and an actual successful preparation-work report.
    ///
    /// Only dense (at least 1024 original vertices), static, opaque indexed
    /// built-in triangle draws on a coherent, bounded camera are candidates.
    /// The proof uses the cached all-vertex local bounds and the actual
    /// represented two-stage affine/clip transform. Uncertain or unsupported
    /// draws retain the ordinary path, including original draw order and
    /// vertex-batch boundaries. Shadow/outline/jitter/overlay and other
    /// extended frame profiles fall back to ordinary preparation.
    ///
    /// Ordinary frame validation and deterministic transform error chronology
    /// are unchanged; skipped draws are never sent to ScreenMesh construction.
    /// Counts describe successful main-color work, not timings or unique
    /// geometry. Unrepresentable report counts return `FrameError::Size`.
    /// Allocation/resource-exhaustion outcomes need not be identical when
    /// work is removed. Worker zero still means one, as in the ordinary path.
    pub fn render_with_static_frustum_culling(
        &mut self,
        frame: &Frame,
        workers: usize,
    ) -> Result<CpuFrustumCullReport, FrameError> {
        frame.validate()?;
        let mut report = CpuFrustumCullReport::default();
        self.render_frame::<true, true, false, true, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                static_frustum: Some(&mut report),
                ..DrawBindings::default()
            },
        )?;
        Ok(report)
    }

    /// Render the ordinary CPU frame with conservative per-clipped-triangle/band
    /// candidate lists for the existing finite positive point/spot range test.
    ///
    /// Only bounded static opaque untextured Standard/Physical triangles on a
    /// coherent unjittered camera are candidates, with 16..=256 original local
    /// sources and a triangle/band bounding area of at least 256 pixels.
    /// Uncertain, dense, otherwise unsupported and exhausted lists retain
    /// ordinary traversal. A full classification attempt consumes a bounded
    /// 65,536-slot budget per original vertex batch/band; restricted lists
    /// must omit at least one quarter of original slots.
    ///
    /// The proof uses actual clipped world corners, snapped coverage and
    /// represented reciprocal W. Only a strict finite-range exclusion is
    /// certified. Original draw, light, vertex-batch, error and accumulation
    /// order, all ordinary lighting and output operations remain unchanged.
    /// Nonpositive, nonfinite or uncertain lights keep their old semantics.
    /// Worker zero means one. Counts are actual main-color occurrences, not
    /// elapsed time, unique assets or a general acceleration guarantee.
    pub fn render_with_conservative_local_light_lists(
        &mut self,
        frame: &Frame,
        workers: usize,
    ) -> Result<CpuLocalLightCullReport, FrameError> {
        frame.validate()?;
        let mut report = CpuLocalLightCullReport::default();
        self.render_frame::<true, true, false, false, true, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                local_light_lists: Some(&mut report),
                ..DrawBindings::default()
            },
        )?;
        Ok(report)
    }

    /// Render the ordinary CPU frame with exact integer scanline intervals
    /// for conservatively admitted sparse, clipped static unlit triangles.
    ///
    /// The half-open biased edge values define a contiguous run per row.
    /// Only finite in-viewport snapped triangles within a bounded viewport,
    /// at least 128 columns and 16 full rows, with signed doubled area no
    /// greater than one quarter of the pixel bounding area, are candidates.
    /// Dense, uncertain, masked, blended, textured, deformed and unsupported
    /// draw/frame profiles retain the ordinary traversal.
    ///
    /// Coverage, barycentric/depth interpolation, order and ordinary error
    /// behavior are unchanged. Counts report actual main-color triangle
    /// loop visits (including fallback) and classified rows/constraints;
    /// auxiliary passes and non-triangle sample loops are not counted.
    /// This standalone ordinary-color method does not compose a separate
    /// screen-refraction profile/pass. Worker zero means one. The ordinary
    /// entry points do not enable this option.
    pub fn render_with_conservative_scanline_spans(
        &mut self,
        frame: &Frame,
        workers: usize,
    ) -> Result<CpuScanlineSpanReport, FrameError> {
        frame.validate()?;
        let mut report = CpuScanlineSpanReport::default();
        self.render_frame::<true, true, false, false, false, true>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                scanline_spans: Some(&mut report),
                ..DrawBindings::default()
            },
        )?;
        Ok(report)
    }

    /// Render one ordinary CPU frame into a top-left, pixel-space rectangle.
    ///
    /// The frame's projection and aspect are the caller's responsibility. Rendering
    /// uses exactly the requested local dimensions, including clear, depth and
    /// supported image effects. On success both attachments replace the rectangle
    /// without blending or testing against destination depth. Every pixel outside
    /// it is left bit-for-bit unchanged, even when rectangles overlap.
    ///
    /// Zero dimensions, out-of-bounds rectangles (including coordinate overflow)
    /// and scratch attachment allocation failure return [`FrameError::Size`].
    /// Other returned errors follow the ordinary renderer. No returned error
    /// changes either destination attachment. The worker request is clamped to
    /// 1..=16 before entering the ordinary renderer. No persistent viewport state,
    /// cross-rectangle depth or image effects, or separate render bindings are used.
    pub fn render_viewport(
        &mut self,
        frame: &Frame,
        origin: [u32; 2],
        size: [u32; 2],
        workers: usize,
    ) -> Result<(), FrameError> {
        let [left, top] = origin;
        let [width, height] = size;
        if width == 0
            || height == 0
            || left
                .checked_add(width)
                .is_none_or(|right| right > self.width())
            || top
                .checked_add(height)
                .is_none_or(|bottom| bottom > self.height())
        {
            return Err(FrameError::Size);
        }

        // A contained rectangle is no larger than the existing bounded framebuffer.
        // Render independently first, so even errors after scratch writes are atomic
        // with respect to the destination.
        let mut scratch = Self::new(width, height).ok_or(FrameError::Size)?;
        scratch.render_with_workers(frame, workers.clamp(1, 16))?;

        let stride = self.width() as usize;
        let width = width as usize;
        for y in 0..height as usize {
            let src = y * width;
            let dst = (top as usize + y) * stride + left as usize;
            self.color[dst..dst + width].copy_from_slice(&scratch.color[src..src + width]);
            self.depth[dst..dst + width].copy_from_slice(&scratch.depth[src..src + width]);
        }
        Ok(())
    }

    /// Render explicit baked diffuse lightmaps on bounded standard CPU triangle draws.
    ///
    /// Resolve bindings against original draw ordinals. All binding errors and
    /// ordinary frame validation errors are returned before writing the target.
    /// Empty or valid zero-intensity bindings retain the ordinary rendering path.
    /// Later ordinary rendering errors have the same behavior as `render`.
    /// This standalone option does not compose native panorama/refraction profiles.
    pub fn render_with_baked_lightmaps(
        &mut self,
        frame: &Frame,
        requests: &[CpuBakedLightmap<'_>],
        workers: usize,
    ) -> Result<(), CpuBakedLightmapError> {
        frame.validate()?;
        let prepared = baked_lightmap::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                baked: &prepared,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render explicit world-space halfspaces on original CPU triangle draw ordinals.
    ///
    /// Every binding and the ordinary frame are validated before writing the target.
    /// A sample survives when its represented perspective-correct plane value is
    /// nonnegative. Retained samples use the ordinary color and depth arithmetic.
    /// Empty bindings use the ordinary render path. Selected-object masks follow
    /// the halfspace; shadow casters, geometric queries and other primitives do not.
    /// This standalone option does not compose panorama, refraction or baked lightmaps.
    pub fn render_with_world_clipping(
        &mut self,
        frame: &Frame,
        requests: &[CpuDrawClipPlane],
        workers: usize,
    ) -> Result<(), CpuWorldClipError> {
        frame.validate()?;
        let planes = world_clip::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                clip_planes: &planes,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render explicit closed world-space section volumes on original CPU triangle draws.
    ///
    /// Each request borrows one to six planes and chooses their intersection or
    /// union. At most 256 requests and one volume per original draw are admitted.
    /// Every request and the ordinary frame are validated before target writes.
    /// Empty bindings use the ordinary render path. Worker count is limited to
    /// 1 through 16 for this entry point. Retained samples keep the original
    /// perspective color/depth arithmetic and selected-object outline coverage.
    /// As with the single-plane API, no mesh caps, shadow or geometric-query
    /// clipping is performed. This standalone option does not compose other
    /// explicit per-render bindings or panorama/refraction profiles.
    pub fn render_with_world_clip_volumes(
        &mut self,
        frame: &Frame,
        requests: &[CpuDrawClipVolume<'_>],
        workers: usize,
    ) -> Result<(), CpuWorldClipVolumeError> {
        let workers = workers.clamp(1, 16);
        if requests.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let volumes = world_clip::prepare_volumes(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                clip_volumes: &volumes,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render explicit, independent green opacity masks on bounded CPU MASK triangles.
    ///
    /// The existing base factor, vertex alpha and base-map alpha are multiplied
    /// by the decoded linear green sample before the ordinary inclusive cutoff.
    /// Surviving samples are opaque and use the ordinary color and depth paths.
    /// All bindings and the ordinary frame are validated before target writes.
    /// Empty bindings retain ordinary rendering. The source is borrowed; the
    /// request never modifies a material or frame. Only ordinary static,
    /// noncaster, nonselected triangle draws are supported. Geometry-only
    /// queries and shadow rendering are unchanged. This standalone option does
    /// not compose the separate lightmap, cutaway or panorama/refraction profiles.
    pub fn render_with_opacity_masks(
        &mut self,
        frame: &Frame,
        requests: &[CpuDrawOpacityMask<'_>],
        workers: usize,
    ) -> Result<(), CpuOpacityMaskError> {
        frame.validate()?;
        let masks = opacity_mask::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                opacity_masks: &masks,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render specified original draw ordinals as invisible CPU depth occluders.
    ///
    /// At most 256 distinct static, noncaster, nonselected, plain unlit
    /// opaque untextured triangle draws may be bound. The existing
    /// visibility, clipping, winding, strictly nearer depth test and draw
    /// order are unchanged. A passing occluder writes only depth, preserving
    /// the preceding HDR color and alpha (or the clear). This is not a depth
    /// prepass: later draws still encounter the ordinary depth test.
    ///
    /// Nonempty requests require neutral Linear or default Reinhard post
    /// conversion, without active outlines, debug lines, particles or splats.
    /// The ordinary frame and every request are checked before target writes;
    /// later ordinary rendering failures retain the ordinary error behavior.
    /// Empty requests use the ordinary path. Workers are clamped to 1..=16.
    /// The frame remains unchanged; this standalone option neither composes
    /// other explicit render profiles nor changes shadow or geometry queries.
    pub fn render_with_depth_only_draws(
        &mut self,
        frame: &Frame,
        requests: &[usize],
        workers: usize,
    ) -> Result<(), CpuDepthOnlyError> {
        let workers = workers.clamp(1, 16);
        if requests.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let prepared = depth_only::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                depth_only: &prepared,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render explicit constant normalized depth offsets on original CPU triangle draws.
    ///
    /// Up to 256 distinct static plain unlit triangle ordinals may be bound.
    /// An eligible covered sample must first have represented geometric depth in
    /// `[0, 1)`. One finite signed offset in `[-1/16, 1/16]` is then added to
    /// that depth; the result takes the ordinary strict nearer-depth test and,
    /// if accepted, writes the ordinary color and adjusted depth without clamping.
    ///
    /// Nonempty requests require neutral Linear post-processing, no active
    /// outlines or overlays, and admitted nonselected, noncasting, unposed
    /// draws. Complete frame and request validation precede target writes,
    /// including hidden and zero-offset targets. Empty requests and validated
    /// all-zero offsets use ordinary rendering. Workers are clamped to 1..=16.
    /// This standalone native CPU option does not change geometry, picking,
    /// shadows, ordering or the frame, nor compose other render profiles.
    pub fn render_with_depth_offsets(
        &mut self,
        frame: &Frame,
        requests: &[CpuDrawDepthOffset],
        workers: usize,
    ) -> Result<(), CpuDepthOffsetError> {
        let workers = workers.clamp(1, 16);
        if requests.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let prepared = depth_offset::prepare(frame, requests)?;
        if prepared.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                depth_offsets: &prepared,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render explicit straight-alpha additive blending on original CPU triangle draws.
    ///
    /// Up to 256 distinct static built-in unlit blended triangle ordinals are
    /// supported, with unit vertex colors and optional decoded nearest single-level
    /// primary-UV base maps. Existing geometry, order, culling, clipping and the
    /// strictly nearer depth test are unchanged. A passing sample adds
    /// `src.rgb * src.a` to the preceding linear HDR RGB and adds `src.a` to
    /// destination alpha, with no depth write. Source alpha is bounded to the
    /// unit interval; the HDR sum is not clamped before ordinary display conversion.
    ///
    /// Nonempty requests require neutral Linear post-processing. Ordinary frame
    /// validation, unsupported profiles/draws and every ordinal are checked before
    /// writes. Later ordinary renderer failures retain ordinary error behavior.
    /// Empty requests use ordinary rendering; workers are clamped to 1..=16.
    /// This is a standalone per-call binding, unrelated to particle blending.
    pub fn render_with_additive_blended_draws(
        &mut self,
        frame: &Frame,
        requests: &[usize],
        workers: usize,
    ) -> Result<(), CpuAdditiveBlendError> {
        let workers = workers.clamp(1, 16);
        if requests.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let prepared = additive_blend::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                additive_blend: &prepared,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render explicit scalar height maps on original CPU triangle draw ordinals.
    ///
    /// Up to 256 distinct static, positive-affine, single-sided opaque
    /// Standard/Normal draws without material texture maps are admitted. The
    /// decoded linear nearest single-level red height uses the chosen primary or
    /// complementary chart, finite transform and signed scale in `[-1, 1]`.
    /// Perspective-correct forward screen differences perturb only the ordinary
    /// shading normal. Constant height, zero scale or an exceptional local
    /// stencil keeps the original normal. Coverage, culling, depth, order,
    /// geometry queries and shadow geometry are unchanged.
    ///
    /// Nonempty requests require a supported separate rigid unjittered camera
    /// and neutral Linear post-processing, without active shadows, fog,
    /// outlines or overlays. All binding and frame validation happens before
    /// target writes. Later ordinary renderer failures retain ordinary behavior.
    /// Empty requests use the ordinary renderer; workers are clamped to 1..=16.
    /// This standalone per-call option does not compose other explicit profiles.
    pub fn render_with_bump_maps(
        &mut self,
        frame: &Frame,
        requests: &[CpuDrawBumpMap<'_>],
        workers: usize,
    ) -> Result<(), CpuBumpMapError> {
        let workers = workers.clamp(1, 16);
        if requests.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let prepared = bump_map::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                bump_maps: &prepared,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render explicit object-space RGB normal maps on original CPU triangle draw ordinals.
    ///
    /// Up to 256 distinct static positive-affine single-sided opaque
    /// Standard/Normal surfaces without material texture maps are admitted.
    /// The decoded linear nearest single-level RGB sample uses the explicit
    /// perspective-correct primary or complementary chart and finite UV
    /// transform. Decode RGB to object-axis XYZ, map the direction through
    /// the represented model inverse transpose, then normalize. This
    /// replaces only the shading normal, independent of the tangent basis,
    /// material normal scale, texture alpha, or PBR UV-view flag. An exceptional
    /// local sample keeps the ordinary shade normal. Coverage, culling, depth,
    /// order, picking, geometry and shadow geometry remain unchanged.
    ///
    /// Nonempty requests require a supported separate rigid unjittered camera
    /// and neutral Linear post-processing without active shadows, fog, outlines
    /// or overlays. All binding and frame validation happens before target
    /// writes. Later ordinary renderer failures retain ordinary behavior.
    /// Empty requests use ordinary rendering; workers clamp to 1..=16.
    /// This standalone per-call option does not compose other explicit profiles.
    pub fn render_with_object_normal_maps(
        &mut self,
        frame: &Frame,
        requests: &[CpuDrawObjectNormalMap<'_>],
        workers: usize,
    ) -> Result<(), CpuObjectNormalMapError> {
        let workers = workers.clamp(1, 16);
        if requests.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let prepared = object_normal_map::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                object_normal_maps: &prepared,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render explicit authored Toon ramps on original CPU triangle draw ordinals.
    ///
    /// At most 256 distinct static positive-affine single-sided opaque Toon
    /// surfaces without material texture maps, emission or extra lobes.
    /// Each direct light samples the decoded linear nearest single row
    /// (1..=256 texels, clamp-to-edge both axes) at
    /// `u = 0.5 * dot(normal, light) + 0.5`, clamped to the row. The red
    /// channel multiplies base/vertex diffuse color and light radiance.
    /// The signed dot, including negative incidence, replaces the
    /// ordinary clamped cosine and quantized Toon bands only on bound draws.
    ///
    /// Nonempty requests require a supported separate unjittered camera,
    /// neutral Linear post-processing, zero ambient and no indirect, local
    /// or shadow lighting, fog, selection effects or overlays. Up to four
    /// directional lights and the active sun are admitted, each represented
    /// radiance channel in 0..=64. All request validation precedes writes,
    /// including hidden ordinals. Later ordinary renderer failures retain
    /// ordinary behavior. Coverage, culling, depth, order, geometry and
    /// picking are unchanged. Empty requests use ordinary rendering.
    /// Workers clamp to 1..=16; standalone, not combined with other profiles.
    pub fn render_with_toon_gradients(
        &mut self,
        frame: &Frame,
        requests: &[CpuDrawToonGradient<'_>],
        workers: usize,
    ) -> Result<(), CpuToonGradientError> {
        let workers = workers.clamp(1, 16);
        if requests.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let prepared = toon_gradient::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                toon_gradients: &prepared,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render independent borrowed clearcoat amount and roughness maps, on original CPU draw ordinals.
    ///
    /// Up to 256 static positive-affine single-sided opaque Standard/Physical
    /// surfaces without material texture maps, emission or competing extra
    /// lobes. Two optional decoded linear nearest single-level maps have
    /// independent explicit primary/complementary charts and bounded UV
    /// transforms. Red multiplies authored clearcoat amount; green multiplies
    /// authored roughness before its existing clamp. Alpha and texture-view
    /// UV metadata are ignored. Ordinary direct clearcoat shading and its
    /// attenuation of the base layer otherwise stay unchanged.
    ///
    /// Nonempty requests require a supported separate unjittered camera, neutral
    /// Linear post, zero ambient and no indirect, local or shadow lighting,
    /// fog, selection effects or overlays. At most four directional lights
    /// plus the active sun, each represented RGB radiance channel in [0, 64].
    /// Every request, including hidden and zero-amount draws, is validated
    /// before writes; subsequent ordinary renderer failures retain ordinary
    /// behavior. Coverage, culling, depth, draw order, geometry and picking
    /// are unchanged. Empty requests use ordinary rendering. Workers clamp
    /// to 1..=16. Standalone, not a persistent material slot or combined profile.
    pub fn render_with_clearcoat_maps(
        &mut self,
        frame: &Frame,
        requests: &[CpuDrawClearcoatMaps<'_>],
        workers: usize,
    ) -> Result<(), CpuClearcoatMapError> {
        let workers = workers.clamp(1, 16);
        if requests.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let prepared = clearcoat_map::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                clearcoat_maps: &prepared,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render independent borrowed dielectric specular intensity and color maps.
    ///
    /// Up to 256 original static positive-affine single-sided opaque
    /// Standard/Physical triangle draws without material maps, emission or
    /// competing extra lobes. Two optional decoded nearest single-level maps
    /// have independent explicit primary/complementary charts and bounded UV
    /// transforms. Linear intensity alpha multiplies authored specular
    /// strength; decoded linear or sRGB color RGB multiplies its authored tint.
    /// Color alpha, intensity RGB and texture-view UV metadata are ignored.
    /// The same dielectric F0 clamp-before-strength, grazing strength and
    /// metallic interpolation apply. Coverage, depth, geometry and picking
    /// are unchanged; the legacy zero IOR sentinel is not admitted.
    ///
    /// Nonempty requests require a supported separate unjittered camera, neutral
    /// Linear post, zero ambient and no indirect, local or shadow lighting,
    /// fog, selection effects or overlays. At most four directional lights
    /// plus the active sun, each represented RGB radiance channel in [0, 64].
    /// Every request, including hidden, zero-strength and full-metal draws,
    /// is validated before writes; subsequent ordinary renderer failures
    /// retain ordinary behavior. Empty requests use ordinary rendering.
    /// Workers clamp to 1..=16. Standalone, not a persistent material slot
    /// or combined sidecar profile.
    pub fn render_with_specular_maps(
        &mut self,
        frame: &Frame,
        requests: &[CpuDrawSpecularMaps<'_>],
        workers: usize,
    ) -> Result<(), CpuSpecularMapError> {
        let workers = workers.clamp(1, 16);
        if requests.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let prepared = specular_map::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                specular_maps: &prepared,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render independent borrowed sheen roughness and color maps.
    ///
    /// Up to 256 original static positive-affine single-sided opaque
    /// Standard/Physical triangle draws without ordinary material maps,
    /// emission or competing extra lobes. Two optional decoded nearest
    /// single-level maps have independent explicit primary/complementary
    /// charts and bounded UV transforms. Linear roughness alpha multiplies
    /// authored sheen roughness; decoded linear or sRGB color RGB multiplies
    /// authored sheen tint. Roughness RGB, color alpha and source-view UV
    /// metadata are ignored. The existing sheen roughness floor, direct
    /// light model, ordinary base layer and legacy IOR behavior are retained.
    /// Coverage, depth, geometry and picking are unchanged.
    ///
    /// Nonempty requests require a supported separate unjittered camera,
    /// neutral Linear post, zero ambient and no indirect, local or shadow
    /// lighting, fog, selection effects or overlays. At most four directional
    /// lights plus the active sun, each represented RGB radiance channel in
    /// [0, 64]. All requested ordinals, including hidden or zero-factor draws,
    /// are validated before writes; subsequent ordinary rendering failures
    /// retain ordinary behavior. Empty requests use ordinary rendering.
    /// Workers clamp to 1..=16. Standalone, not a persistent material slot or
    /// combined sidecar profile.
    pub fn render_with_sheen_maps(
        &mut self,
        frame: &Frame,
        requests: &[CpuDrawSheenMaps<'_>],
        workers: usize,
    ) -> Result<(), CpuSheenMapError> {
        let workers = workers.clamp(1, 16);
        if requests.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let prepared = sheen_map::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                sheen_maps: &prepared,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render a standalone borrowed anisotropy orientation/strength map.
    ///
    /// Static opaque Standard or Physical triangle draws, up to 256 original
    /// ordinals, each with a well-conditioned authored tangent basis and
    /// decoded linear nearest level-zero RGBA8. Signed RG selects the tangent
    /// direction, authored rotation rotates it, and blue multiplies authored
    /// strength. Alpha is ignored. Explicit primary/complementary UV charts
    /// and bounded transforms precede the existing direct reflection lobe;
    /// zero strength selects its ordinary isotropic alternative.
    ///
    /// Nonempty requests require the supported unjittered camera, neutral
    /// Linear post-processing, zero ambient and bounded directional-only
    /// lighting, without indirect, local or shadow lighting, fog or overlays.
    /// Every requested ordinal, including hidden and zero-factor draws, is
    /// validated before writes. Subsequent ordinary rendering errors retain
    /// ordinary behavior. Empty requests use ordinary rendering and workers
    /// clamp to 1..=16. No persistent material or combined sidecar profile.
    pub fn render_with_anisotropy_maps(
        &mut self,
        frame: &Frame,
        requests: &[CpuDrawAnisotropyMap<'_>],
        workers: usize,
    ) -> Result<(), CpuAnisotropyMapError> {
        let workers = workers.clamp(1, 16);
        if requests.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let prepared = anisotropy_map::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                anisotropy_maps: &prepared,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render an independent borrowed tangent-space clearcoat normal map.
    ///
    /// Static opaque Standard or Physical triangle draws, up to 256 original
    /// ordinals, with a conditioned authored tangent basis and decoded
    /// linear nearest single-level RGBA8. Signed RGB, independent bounded
    /// XY scale, and explicit primary/complementary chart and transform
    /// select only the coat's world-space shading normal. Alpha is ignored.
    /// An ordinary primary linear nearest base normal map may coexist.
    ///
    /// Retains the existing direct scalar coat BRDF and attenuation, with
    /// independent coat N·L/N·H rather than the perturbed base normal.
    /// Nonempty requests require the supported camera, neutral Linear post,
    /// zero ambient, directional-only bounded radiance and no fog, indirect
    /// lighting, shadows or overlays. All requested original ordinals,
    /// including hidden and zero-factor draws, are checked before writes.
    /// Empty requests use ordinary rendering and workers clamp to 1..=16.
    /// Subsequent ordinary render errors retain ordinary behavior.
    pub fn render_with_clearcoat_normal_maps(
        &mut self,
        frame: &Frame,
        requests: &[CpuDrawClearcoatNormalMap<'_>],
        workers: usize,
    ) -> Result<(), CpuClearcoatNormalMapError> {
        let workers = workers.clamp(1, 16);
        if requests.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let prepared = clearcoat_normal_map::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                clearcoat_normal_maps: &prepared,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render independent borrowed iridescence intensity and thickness maps.
    ///
    /// Up to 256 original static positive-affine single-sided opaque
    /// Standard/Physical triangle draws without ordinary material maps,
    /// emission or competing extra lobes. Both optional maps use decoded
    /// linear nearest single-level RGBA8, explicit primary/complementary
    /// charts and bounded UV transforms. Red multiplies authored intensity;
    /// green remaps film thickness over a finite ordered range in [0, 2000] nm.
    /// Authored film IOR is in [1, 4] and scalar thickness in [0, 2000] nm
    /// even with a thickness map. Effective zero thickness disables the film
    /// only on explicitly bound draws, including intensity-only bindings.
    ///
    /// The existing direct thin-film approximation, ordinary base lobe,
    /// geometry, coverage, depth, and unbound scalar paths remain unchanged.
    /// Nonempty requests require the supported unjittered camera, neutral
    /// Linear post, zero ambient and bounded directional-only lighting
    /// without indirect, local or shadow lighting, fog or overlays. All
    /// original ordinals, including hidden and zero-factor draws, are
    /// validated before writes. Subsequent ordinary render errors retain
    /// ordinary behavior. Empty requests use ordinary rendering; workers
    /// clamp to 1..=16. Standalone, not a persistent material slot or
    /// general sidecar composition.
    pub fn render_with_iridescence_maps(
        &mut self,
        frame: &Frame,
        requests: &[CpuDrawIridescenceMaps<'_>],
        workers: usize,
    ) -> Result<(), CpuIridescenceMapError> {
        let workers = workers.clamp(1, 16);
        if requests.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let prepared = iridescence_map::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                iridescence_maps: &prepared,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render explicit scalar and optional mapped diffuse roughness for direct Physical lighting.
    ///
    /// Nonempty requests bind original frame draw ordinals, including hidden draws.
    /// The independent finite scalar in [0, 1] is optionally multiplied by linear
    /// nearest red after selected chart interpolation and a bounded transform.
    /// At or below 1e-7, use the ordinary Lambert direct lobe; otherwise use
    /// directional and average-albedo EON compensation and the existing Fresnel
    /// diffuse share. GGX roughness, specular, coverage, depth and unbound draws
    /// retain their ordinary behavior.
    ///
    /// The standalone profile supports static opaque Physical triangle draws
    /// with positive models, no competing material maps or lobes, and a valid
    /// unjittered perspective or orthographic camera, neutral Linear post and
    /// bounded directional-only lighting (no ambient, IBL, shadows, local lights,
    /// fog or overlays). All requests are validated before target writes;
    /// subsequent ordinary rendering errors retain their ordinary behavior.
    /// Empty requests use ordinary rendering. Workers clamp to 1..=16.
    pub fn render_with_diffuse_roughness(
        &mut self,
        frame: &Frame,
        requests: &[CpuDrawDiffuseRoughness<'_>],
        workers: usize,
    ) -> Result<(), CpuDiffuseRoughnessError> {
        let workers = workers.clamp(1, 16);
        if requests.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let prepared = diffuse_roughness::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                diffuse_roughness: &prepared,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render selected original draw ordinals with independent indirect IBL visibility.
    ///
    /// Reuse the existing authored linear nearest level-zero AO texture, red,
    /// strength, transform and selected primary/complementary sampling chart.
    /// Multi-bounce color compensation separately attenuates indirect diffuse
    /// and view/roughness-dependent specular reflection. Ordinary direct light,
    /// emission, coverage, depth and all unbound draws are unchanged.
    ///
    /// This standalone profile admits bounded static opaque Standard/Physical
    /// triangles, bounded authored procedural or HDR IBL, compatible directional
    /// light and an unjittered camera with neutral Linear post-processing.
    /// It excludes competing maps/lobes, other indirect lighting and overlays.
    /// Every requested ordinal, including hidden and zero-strength draws, is
    /// validated before target writes. Empty requests use ordinary rendering.
    /// Workers clamp to 1..=16.
    pub fn render_with_ibl_occlusion(
        &mut self,
        frame: &Frame,
        draw_indices: &[usize],
        workers: usize,
    ) -> Result<(), CpuIblOcclusionError> {
        let workers = workers.clamp(1, 16);
        if draw_indices.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let prepared = ibl_occlusion::prepare(frame, draw_indices)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                ibl_occlusion: &prepared,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render selected original draw ordinals with classic direct lighting.
    ///
    /// Explicit Lambert or normalized Blinn–Phong replaces only the direct
    /// equation of admitted static opaque Standard triangles. The standalone
    /// profile requires an unjittered conventional camera, neutral Linear
    /// post-processing and bounded directional-only lighting. No ambient,
    /// IBL, shadows, competing selected material lobes/maps or overlays.
    /// Validate all requests, including layer-hidden draws, before target
    /// writes. Ordinary rendering errors after admission retain their
    /// behavior. Empty requests use ordinary rendering; workers clamp to 1..=16.
    pub fn render_with_classic_direct_lighting(
        &mut self,
        frame: &Frame,
        requests: &[CpuDrawClassicDirectLighting],
        workers: usize,
    ) -> Result<(), CpuClassicDirectError> {
        let workers = workers.clamp(1, 16);
        if requests.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let prepared = classic_direct::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                classic_direct: &prepared,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render with explicit view-depth fog on selected static opaque Unlit or
    /// Standard draws. Blend continuous default-sRGB output-domain RGB after
    /// ordinary shading, replacing (not adding to) legacy radial fog.
    /// Unbound draws retain ordinary shading and fog. Requires a coherent
    /// unjittered camera, neutral Linear post-processing and bounded
    /// directional-only lighting. Validate all requests, including hidden and
    /// neutral requests, before target writes. Ordinary rendering failures
    /// after admission retain their behavior. Empty requests use ordinary
    /// rendering; workers clamp to 1..=16.
    pub fn render_with_view_depth_fog(
        &mut self,
        frame: &Frame,
        requests: &[CpuDrawViewDepthFog],
        workers: usize,
    ) -> Result<(), CpuViewDepthFogError> {
        let workers = workers.clamp(1, 16);
        if requests.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let prepared = view_depth_fog::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                view_depth_fog: &prepared,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render selected original indexed triangle draws using one camera-facing
    /// geometric world-space normal per original face, not the authored
    /// smooth normals. Existing culling, coverage, depth, material sampling,
    /// vertex colors, lighting and frame queries remain ordinary.
    ///
    /// Requires bounded static opaque Standard or Normal draws, a positive
    /// affine model, reliable nondegenerate original faces, positive in-range
    /// view depth, a coherent unjittered camera, neutral Linear post and
    /// bounded directional-only lighting without fog, shadows or overlays.
    /// Optional base textures must be decoded opaque nearest single-level
    /// sources. Lateral clipping keeps the original face normal.
    ///
    /// All requested original ordinals, including hidden ones, are admitted
    /// before target writes. Caps are 256 draws, 1,048,576 vertex occurrences
    /// and 3,145,728 index occurrences, including shared meshes. Ordinary
    /// rendering failures after admission retain ordinary behavior. Empty
    /// requests use ordinary rendering; workers clamp to 1..=16.
    pub fn render_with_flat_shading(
        &mut self,
        frame: &Frame,
        requests: &[usize],
        workers: usize,
    ) -> Result<(), CpuFlatShadingError> {
        let workers = workers.clamp(1, 16);
        if requests.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let prepared = flat_shading::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                flat_shading: &prepared,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render with explicit inverse-square point and spot incident lighting.
    ///
    /// Selected original light ordinals use fixed decay two, denominator
    /// floor 0.01, a squared quartic positive-range window and smoothstep
    /// spot penumbra. Either signed zero range means no cutoff. Exactly
    /// coincident sources contribute nothing. Unselected sources keep the
    /// original attenuation and order; all material BRDF, geometry,
    /// coverage, depth, queries and plain Unlit shading remain ordinary.
    ///
    /// Requires a coherent unjittered camera, neutral Linear post-processing,
    /// bounded direct-only lighting and static opaque untextured Standard or
    /// Unlit triangles, positive affine models and bounded in-range geometry.
    /// All authored local sources and all original draws (including hidden
    /// ones) are validated before target writes. Caps: 64 requests and 64
    /// combined local sources, 256 draws, 1,048,576 vertex and 3,145,728 index
    /// occurrences. No fog, shadows, ambient/IBL, competing lobes/maps or
    /// overlays. Ordinary rendering failures after admission retain ordinary
    /// behavior. Empty requests delegate; workers clamp to 1..=16.
    pub fn render_with_punctual_lighting(
        &mut self,
        frame: &Frame,
        requests: &[CpuPunctualLight],
        workers: usize,
    ) -> Result<(), CpuPunctualLightingError> {
        let workers = workers.clamp(1, 16);
        if requests.is_empty() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        frame.validate()?;
        let prepared = punctual_lighting::prepare(frame, requests)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings {
                punctual_lighting: Some(&prepared),
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render independent explicit CPU HDR panorama and authored IBL yaw.
    ///
    /// Finite signed angles in `[-PI, PI]` rotate lookup directions about world
    /// +Y, not the camera, geometry, authored sources or direct lights.
    /// The visible panorama uses existing HDR background admission. Lighting
    /// requires an authored HDR IBL and separate rigid symmetric perspective
    /// or canonical orthographic camera. Rotated diffuse SH, sharp panorama
    /// reflection and filtered cube reflection use the original source data.
    /// Nonempty requests require the bounded static opaque Standard/Unlit
    /// triangle profile and neutral Linear post with opaque clear, no fog,
    /// active shadows, selection effects or overlays. Complete admission
    /// happens before framebuffer writes; later ordinary renderer failures
    /// retain ordinary behavior. Signed zeros are validated then keep the
    /// existing lookup; absent options use ordinary rendering. Workers clamp
    /// to 1..=16. This standalone option does not compose other profiles.
    pub fn render_with_environment_yaw(
        &mut self,
        frame: &Frame,
        options: CpuEnvironmentYaw<'_>,
        workers: usize,
    ) -> Result<(), CpuEnvironmentYawError> {
        let workers = workers.clamp(1, 16);
        if options.background.is_none() && options.lighting_yaw.is_none() {
            self.render_with_workers(frame, workers)?;
            return Ok(());
        }
        let prepared = environment_yaw::prepare(frame, options)?;
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            None,
            prepared.background,
            DrawBindings {
                background_yaw: prepared.background_yaw,
                lighting_yaw: prepared.lighting_yaw,
                ..Default::default()
            },
        )?;
        Ok(())
    }

    /// Render using the explicitly opted CPU smooth screen-transmission profile.
    ///
    /// Supported frames sample one immutable opaque scene color/depth snapshot.
    /// Other frames, settings, and materials use the unchanged legacy renderer
    /// and return an explicit fallback status. Existing calls do not opt in.
    pub fn render_with_screen_refraction(
        &mut self,
        frame: &Frame,
        settings: ScreenRefractionSettings,
        workers: usize,
    ) -> Result<ScreenRefractionStatus, FrameError> {
        self.render_with_profile(
            frame,
            NativeRenderProfile {
                screen_refraction: Some(settings),
                ..Default::default()
            },
            workers,
        )
        .map(|status| {
            status
                .screen_refraction
                .expect("explicit screen refraction")
        })
    }

    /// Render explicit smooth screen transmission with world-distance absorption.
    ///
    /// For finite nonnegative traveled ray length and a positive attenuation
    /// distance, the selected immutable linear scene RGB is multiplied by
    /// `attenuation_color^(ray_length / attenuation_distance)` per channel.
    /// Color components must be finite in [0, 1]. Zero traveled length or positive
    /// infinite attenuation distance is exactly neutral. Reflection, emission,
    /// diffuse reduction, output alpha, and opaque depth keep the existing route.
    ///
    /// Ordinary frame validation precedes validation of all options, including
    /// neutral media and unsupported or hidden optical draws, before any writes.
    /// Valid options preserve the existing smooth profile admission and fallback
    /// status. This standalone native CPU option does not compose other explicit
    /// profiles or provide authored volume thickness. Workers clamp to 1..=16.
    pub fn render_with_screen_refraction_absorption(
        &mut self,
        frame: &Frame,
        settings: ScreenRefractionSettings,
        attenuation_color: [f32; 3],
        attenuation_distance: f32,
        workers: usize,
    ) -> Result<ScreenRefractionStatus, ScreenRefractionAbsorptionError> {
        frame.validate()?;
        let factors = absorption_factors(settings, attenuation_color, attenuation_distance)?;
        let (screen, status) = match OpaqueSnapshot::prepare(
            frame,
            [self.width() as usize, self.height() as usize],
            settings,
        ) {
            Ok(snapshot) => {
                let status = ScreenRefractionStatus::Applied {
                    snapshot_bytes: snapshot.bytes,
                };
                (Some(snapshot.with_absorption(factors)), status)
            }
            Err(status) => (None, status),
        };
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers.clamp(1, 16),
            screen,
            None,
            DrawBindings::default(),
        )?;
        Ok(status)
    }

    /// Render explicit native profile options independently. The visible HDR
    /// panorama never replaces the lighting environment or writes geometry depth.
    pub fn render_with_profile(
        &mut self,
        frame: &Frame,
        profile: NativeRenderProfile<'_>,
        workers: usize,
    ) -> Result<NativeRenderProfileStatus, FrameError> {
        frame.validate()?;
        let (background, background_status) = match profile.environment_background {
            Some(request) => match background_admission(frame, request, None) {
                Ok(active) => (
                    Some(active),
                    Some(EnvironmentBackgroundStatus::Applied {
                        source_texels: active.source_info().texture_bytes() / 8,
                    }),
                ),
                Err(reason) => (
                    None,
                    Some(EnvironmentBackgroundStatus::LegacyFallback(reason)),
                ),
            },
            None => (None, None),
        };
        let (screen, screen_status) = match profile.screen_refraction {
            Some(settings) => match OpaqueSnapshot::prepare(
                frame,
                [self.width() as usize, self.height() as usize],
                settings,
            ) {
                Ok(snapshot) => {
                    let status = ScreenRefractionStatus::Applied {
                        snapshot_bytes: snapshot.bytes,
                    };
                    (Some(snapshot), Some(status))
                }
                Err(status) => (None, Some(status)),
            },
            None => (None, None),
        };
        self.render_frame::<true, true, false, false, false, false>(
            frame,
            workers,
            screen,
            background,
            DrawBindings::default(),
        )?;
        Ok(NativeRenderProfileStatus {
            environment_background: background_status,
            screen_refraction: screen_status,
        })
    }

    fn render_with_workers_impl<const SPECIALIZE_UNLIT: bool>(
        &mut self,
        frame: &Frame,
        workers: usize,
    ) -> Result<(), FrameError> {
        self.render_with_local_lights::<SPECIALIZE_UNLIT, true, false>(frame, workers)
    }

    // Independent local-light route: the R50 unlit-only comparison keeps
    // both of its routes on the same ordinary local-light implementation.
    fn render_with_local_lights<
        const SPECIALIZE_UNLIT: bool,
        const OPT_LOCAL: bool,
        const TRACK_LOCAL: bool,
    >(
        &mut self,
        frame: &Frame,
        workers: usize,
    ) -> Result<(), FrameError> {
        frame.validate()?;
        self.render_frame::<SPECIALIZE_UNLIT, OPT_LOCAL, TRACK_LOCAL, false, false, false>(
            frame,
            workers,
            None,
            None,
            DrawBindings::default(),
        )
    }

    fn render_frame<
        const SPECIALIZE_UNLIT: bool,
        const OPT_LOCAL: bool,
        const TRACK_LOCAL: bool,
        const STATIC_FRUSTUM: bool,
        const LOCAL_LISTS: bool,
        const SCANLINE_SPANS: bool,
    >(
        &mut self,
        frame: &Frame,
        workers: usize,
        mut screen: Option<OpaqueSnapshot>,
        background: Option<BackgroundAdmission<'_>>,
        bindings: DrawBindings<'_>,
    ) -> Result<(), FrameError> {
        let DrawBindings {
            baked,
            clip_planes,
            clip_volumes,
            opacity_masks,
            depth_only,
            depth_offsets,
            additive_blend,
            bump_maps,
            object_normal_maps,
            toon_gradients,
            clearcoat_maps,
            specular_maps,
            sheen_maps,
            anisotropy_maps,
            clearcoat_normal_maps,
            iridescence_maps,
            diffuse_roughness,
            ibl_occlusion,
            classic_direct,
            view_depth_fog,
            flat_shading,
            punctual_lighting,
            mut static_frustum,
            mut local_light_lists,
            mut scanline_spans,
            background_yaw,
            lighting_yaw,
        } = bindings;
        let workers = workers.max(1);
        let (width, height) = (self.width() as usize, self.height() as usize);
        let len = width * height;
        let mut hdr = Vec::new();
        hdr.try_reserve_exact(len).map_err(|_| FrameError::Size)?;
        hdr.resize(len, frame.clear);
        self.depth.fill(1.0);
        if let Some(active) = background {
            if let Some(yaw) = background_yaw {
                for_rows(&mut hdr, width, workers, |y, row| {
                    for (x, pixel) in row.iter_mut().enumerate() {
                        *pixel = active.sample_yawed(x, y, width, height, yaw);
                    }
                });
            } else {
                for_rows(&mut hdr, width, workers, |y, row| {
                    for (x, pixel) in row.iter_mut().enumerate() {
                        *pixel = active.sample(x, y, width, height);
                    }
                });
            }
        }

        let sun_dir = frame
            .sun
            .direction
            .try_normalize()
            .expect("frame validation rejects a zero sun direction");
        let cpu_vp = frame.unjittered_view_projection();
        let frustum_enabled = STATIC_FRUSTUM && frustum_culling::frame_eligible(frame, cpu_vp);
        let local_list_enabled = LOCAL_LISTS
            && OPT_LOCAL
            && local_light_lists::frame_eligible(frame, cpu_vp, [width, height]);
        let span_enabled =
            SCANLINE_SPANS && scanline_spans::frame_eligible(frame, cpu_vp, [width, height]);
        let csm = frame
            .csm
            .map(|cfg| CpuCsm::build(frame, cfg, sun_dir, workers));
        let inline_reinhard = is_neutral_post(&frame.post_process);
        let (rig, default_rig) = (&frame.lights, LightingRig::default());
        let unset = (
            default_rig.hemisphere.as_ref(),
            default_rig.environment.as_ref(),
        );
        let light = Lighting {
            frame,
            sun: sun_dir,
            csm: csm.as_ref(),
            inline_reinhard,
            orthographic_view: frame.orthographic_mesh_view_direction(),
            hemisphere: rig.hemisphere.as_ref().filter(|h| Some(*h) != unset.0),
            sky: rig.environment.as_ref().filter(|e| Some(*e) != unset.1),
            local: LocalShadows::build(frame, workers, |draw| {
                deform_vertices(frame, draw)
                    .into_iter()
                    .map(|(position, _, _)| position)
                    .collect()
            }),
            rects: frame.lights.rects.iter().map(RectEmitter::new).collect(),
            spot_cones: if OPT_LOCAL {
                frame
                    .lights
                    .spots
                    .iter()
                    .map(|spot| {
                        let cone = SpotCone::prepare(spot);
                        if cone.is_some() {
                            count_local_light_work::<TRACK_LOCAL>(2);
                        }
                        cone
                    })
                    .collect()
            } else {
                Vec::new()
            },
            punctual_lighting,
            directionals: directions(&frame.lights.directionals),
            environment: frame
                .environment
                .as_ref()
                .map(|ibl| Environment::new(ibl, workers, lighting_yaw)),
        };

        // Transform a bounded number of vertices, then let every strip draw them all in
        // order. Blending order per pixel matches a single-threaded pass.
        let visible = |d: &&Draw| {
            (d.layer_mask & frame.layer_mask) != 0
                && !d.mesh.indices().is_empty()
                && !d.material.fully_masked()
        };
        // With an eligible screen-transmission draw, prepare every earlier
        // visible opaque draw in its original order. The plan proves that
        // no other visible draw follows the optical surface.
        let opaque_end = screen.as_ref().map_or(frame.draws.len(), |s| s.draw_index);
        let mut draws = frame.draws[..opaque_end]
            .iter()
            .enumerate()
            .filter(|(_, draw)| visible(draw))
            .peekable();
        while draws.peek().is_some() {
            let mut batch = Vec::new();
            let mut vertices = 0;
            while let Some((draw_index, draw)) = draws.next_if(|_| vertices < VERTEX_BATCH) {
                // Preserve the original VERTEX_BATCH partition, even when a
                // certified draw omits its actual ScreenMesh allocation.
                // Filtering before this accounting could move a later
                // Transform error into an earlier depth-writing batch.
                vertices += draw.mesh.vertices().len();
                if STATIC_FRUSTUM {
                    let culled = frustum_enabled && frustum_culling::discard(draw, cpu_vp);
                    if let Some(report) = static_frustum.as_deref_mut() {
                        report.considered(draw, culled)?;
                    }
                    if culled {
                        continue;
                    }
                }
                let binding = baked
                    .binary_search_by_key(&draw_index, |b| b.draw_index)
                    .ok()
                    .map(|i| baked[i]);
                let plane = world_clip::for_draw(clip_planes, draw_index);
                let volume = world_clip::volume_for_draw(clip_volumes, draw_index);
                let opacity = opacity_mask::for_draw(opacity_masks, draw_index);
                let depth_only = depth_only.binary_search(&draw_index).is_ok();
                let depth_offset = depth_offset::for_draw(depth_offsets, draw_index);
                let additive_blend = additive_blend.binary_search(&draw_index).is_ok();
                let bump = bump_map::for_draw(bump_maps, draw_index);
                let object_normal = object_normal_map::for_draw(object_normal_maps, draw_index);
                let toon_gradient = toon_gradient::for_draw(toon_gradients, draw_index);
                let clearcoat = clearcoat_map::for_draw(clearcoat_maps, draw_index);
                let specular = specular_map::for_draw(specular_maps, draw_index);
                let sheen = sheen_map::for_draw(sheen_maps, draw_index);
                let anisotropy = anisotropy_map::for_draw(anisotropy_maps, draw_index);
                let coat_normal = clearcoat_normal_map::for_draw(clearcoat_normal_maps, draw_index);
                let iridescence = iridescence_map::for_draw(iridescence_maps, draw_index);
                let diffuse = diffuse_roughness::for_draw(diffuse_roughness, draw_index);
                let ibl_occluded = ibl_occlusion.binary_search(&draw_index).is_ok();
                let classic = classic_direct::for_draw(classic_direct, draw_index);
                let fog = view_depth_fog::for_draw(view_depth_fog, draw_index);
                let flat_normals = flat_shading::for_draw(flat_shading, draw_index);
                batch.push((
                    draw,
                    binding,
                    plane,
                    volume,
                    opacity,
                    depth_only,
                    depth_offset,
                    additive_blend,
                    bump,
                    object_normal,
                    toon_gradient,
                    clearcoat,
                    specular,
                    sheen,
                    anisotropy,
                    coat_normal,
                    iridescence,
                    diffuse,
                    ibl_occluded,
                    classic,
                    fog,
                    flat_normals,
                    Ok(ScreenMesh::default()),
                ));
            }
            if STATIC_FRUSTUM && batch.is_empty() {
                // The original partition may consist entirely of certified
                // offscreen draws. Continue to its next original batch.
                continue;
            }
            let size = batch.len().div_ceil(workers * 4).max(1);
            for_each(batch.chunks_mut(size).collect(), workers, |chunk| {
                for (
                    draw,
                    binding,
                    _,
                    _,
                    opacity,
                    _,
                    _,
                    _,
                    bump,
                    object_normal,
                    _,
                    clearcoat,
                    specular,
                    sheen,
                    anisotropy,
                    coat_normal,
                    iridescence,
                    diffuse,
                    _,
                    _,
                    _,
                    _,
                    mesh,
                ) in chunk
                {
                    *mesh = ScreenMesh::new_main_with_complementary(
                        frame,
                        draw,
                        cpu_vp,
                        [width, height],
                        binding.is_some_and(PreparedLightmap::needs_complementary)
                            || opacity.is_some_and(PreparedOpacityMask::needs_complementary)
                            || bump.is_some_and(PreparedBumpMap::needs_complementary)
                            || object_normal
                                .is_some_and(PreparedObjectNormalMap::needs_complementary)
                            || clearcoat.is_some_and(PreparedClearcoatMaps::needs_complementary)
                            || specular.is_some_and(PreparedSpecularMaps::needs_complementary)
                            || sheen.is_some_and(PreparedSheenMaps::needs_complementary)
                            || anisotropy.is_some_and(PreparedAnisotropyMap::needs_complementary)
                            || coat_normal
                                .is_some_and(PreparedClearcoatNormalMap::needs_complementary)
                            || iridescence
                                .is_some_and(PreparedIridescenceMaps::needs_complementary)
                            || diffuse.is_some_and(PreparedDiffuseRoughness::needs_complementary),
                    );
                    #[cfg(test)]
                    if let Ok(prepared) = mesh {
                        r101_static_rest_stream_tests::prepared(
                            draw,
                            prepared.corners.len(),
                            prepared.flat,
                        );
                    }
                    #[cfg(test)]
                    if let Ok(prepared) = mesh {
                        r110_raw_point_rest_stream_tests::prepared(
                            draw,
                            prepared.corners.len(),
                            prepared.flat,
                        );
                    }
                }
            });
            let mut batch = batch
                .into_iter()
                .map(
                    |(
                        draw,
                        binding,
                        plane,
                        volume,
                        opacity,
                        depth_only,
                        depth_offset,
                        additive_blend,
                        bump,
                        object_normal,
                        toon_gradient,
                        clearcoat,
                        specular,
                        sheen,
                        anisotropy,
                        coat_normal,
                        iridescence,
                        diffuse,
                        ibl_occluded,
                        classic,
                        fog,
                        flat_normals,
                        mesh,
                    )| {
                        mesh.map(|mesh| {
                            (
                                draw,
                                binding,
                                plane,
                                volume,
                                opacity,
                                depth_only,
                                depth_offset,
                                additive_blend,
                                bump,
                                object_normal,
                                toon_gradient,
                                clearcoat,
                                specular,
                                sheen,
                                anisotropy,
                                coat_normal,
                                iridescence,
                                diffuse,
                                ibl_occluded,
                                classic,
                                fog,
                                flat_normals,
                                mesh,
                            )
                        })
                    },
                )
                .collect::<Result<Vec<_>, _>>()?;
            let mut index_budget = BandIndexBudget::new();
            for (draw, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, mesh) in
                &mut batch
            {
                if STATIC_FRUSTUM && let Some(report) = static_frustum.as_deref_mut() {
                    // Only successful actual constructors contribute. In
                    // particular styled flat meshes can return a different
                    // number of corners than their original input vertices.
                    report.prepared(draw, mesh.corners.len())?;
                }
                mesh.prepare_band_triangles(draw, [width, height], workers, &mut index_budget);
            }
            let bands = split(width, height, workers, &mut self.depth, &mut hdr);
            // Local counters and the classification budget are owned by the
            // actual original batch/band; only the completed band folds once.
            let batch_work =
                LOCAL_LISTS.then(|| std::sync::Mutex::new(CpuLocalLightCullReport::default()));
            let batch_spans =
                SCANLINE_SPANS.then(|| std::sync::Mutex::new(CpuScanlineSpanReport::default()));
            for_each(bands, workers, |mut band| {
                let local_work = LOCAL_LISTS.then(BandWork::default);
                let span_work = SCANLINE_SPANS.then(SpanWork::default);
                for (
                    draw,
                    binding,
                    plane,
                    volume,
                    opacity,
                    depth_only,
                    depth_offset,
                    additive_blend,
                    bump,
                    object_normal,
                    toon_gradient,
                    clearcoat,
                    specular,
                    sheen,
                    anisotropy,
                    coat_normal,
                    iridescence,
                    diffuse,
                    ibl_occluded,
                    classic,
                    fog,
                    flat_normals,
                    mesh,
                ) in &batch
                {
                    if mesh.rows.start < band.bottom() && mesh.rows.end > band.top {
                        band.draw_mesh::<SPECIALIZE_UNLIT, OPT_LOCAL, TRACK_LOCAL, false, LOCAL_LISTS, SCANLINE_SPANS>(
                            &light,
                            draw,
                            mesh,
                            TriangleContext {
                                baked: *binding,
                                clip_plane: *plane,
                                clip_volume: *volume,
                                opacity: *opacity,
                                depth_only: *depth_only,
                                depth_offset: *depth_offset,
                                additive_blend: *additive_blend,
                                bump_map: *bump,
                                object_normal_map: *object_normal,
                                toon_gradient: *toon_gradient,
                                clearcoat_maps: *clearcoat,
                                specular_maps: *specular,
                                sheen_maps: *sheen,
                                anisotropy_map: *anisotropy,
                                clearcoat_normal_map: *coat_normal,
                                iridescence_maps: *iridescence,
                                diffuse_roughness: *diffuse,
                                ibl_occlusion: *ibl_occluded,
                                classic_direct: *classic,
                                view_depth_fog: *fog,
                                flat_normals: *flat_normals,
                                local_work: local_work.as_ref(),
                                local_list_eligible: local_list_enabled && local_light_lists::draw_eligible(draw),
                                span_work: span_work.as_ref(),
                                span_eligible: span_enabled && scanline_spans::draw_eligible(draw),
                                ..Default::default()
                            },
                        );
                    }
                }
                if let (Some(batch_work), Some(work)) = (&batch_work, local_work) {
                    batch_work
                        .lock()
                        .expect("local band report mutex")
                        .accumulate(work.report());
                }
                if let (Some(batch_spans), Some(work)) = (&batch_spans, span_work) {
                    batch_spans
                        .lock()
                        .expect("scanline band report mutex")
                        .accumulate(work.report());
                }
            });
            if let (Some(batch_spans), Some(report)) = (batch_spans, scanline_spans.as_deref_mut())
            {
                report.accumulate(
                    batch_spans
                        .into_inner()
                        .expect("scanline batch report mutex"),
                );
            }
            if let (Some(batch_work), Some(report)) = (batch_work, local_light_lists.as_deref_mut())
            {
                report.accumulate(batch_work.into_inner().expect("local batch report mutex"));
            }
        }

        if let Some(snapshot) = &mut screen {
            snapshot.capture(&hdr, &self.depth);
            let draw = &frame.draws[snapshot.draw_index];
            let mut mesh = ScreenMesh::new(frame, draw, cpu_vp, [width, height])?;
            mesh.prepare_band_triangles(
                draw,
                [width, height],
                workers,
                &mut BandIndexBudget::new(),
            );
            let bands = split(width, height, workers, &mut self.depth, &mut hdr);
            let snapshot = &*snapshot;
            for_each(bands, workers, |mut band| {
                if mesh.rows.start < band.bottom() && mesh.rows.end > band.top {
                    band.draw_mesh::<false, OPT_LOCAL, TRACK_LOCAL, true, false, false>(
                        &light,
                        draw,
                        &mesh,
                        TriangleContext {
                            screen: Some(snapshot),
                            ..Default::default()
                        },
                    );
                }
            });
        }

        let overlays = !frame.splat_batches.is_empty()
            || !frame.particle_batches.is_empty()
            || !frame.debug_lines.is_empty();
        if overlays {
            // Gaussian splats (reference EWA alpha compositing), instanced billboard
            // particles (additive or alpha) and debug lines, all depth-tested in order.
            let splats = project_splats(frame, width, height);
            #[cfg(test)]
            r105_splat_band_tests::register(frame, &splats);
            let splat_index = SplatBandIndex::prepare(&splats, width, height, workers);
            let particles = ParticleBandIndex::prepare(frame, width, height, workers);
            let bands = split(width, height, workers, &mut self.depth, &mut hdr);
            for_each(bands, workers, |mut band| {
                if let Some(index) = &splat_index {
                    band.draw_indexed_splats(&splats, index);
                } else {
                    band.draw_splats(&splats);
                }
                if let Some(particles) = &particles {
                    band.draw_indexed_particles(particles);
                } else {
                    band.draw_particles(frame);
                }
                band.draw_debug_lines(frame, cpu_vp);
            });
            #[cfg(test)]
            r105_splat_band_tests::unregister(frame);
        }

        let outline = frame.has_outline().then(|| {
            let mask = selection_mask::<OPT_LOCAL>(
                &light,
                cpu_vp,
                &self.depth,
                [width, height],
                workers,
                clip_planes,
                clip_volumes,
            )?;
            let size = [width, height];
            Ok(post::outline(
                &mask,
                size,
                frame.post_process.outline_width,
                workers,
            ))
        });
        let outline = outline.transpose()?;

        #[cfg(test)]
        r107_raw_line_primitive_tests::hdr(frame, &hdr);

        // Finalize HDR -> sRGB RGBA8
        if inline_reinhard && outline.is_none() {
            for_rows(&mut self.color, width, workers, |y, row| {
                for (dst, src) in row.iter_mut().zip(&hdr[y * width..]) {
                    *dst = rgba(*src);
                }
            });
        } else {
            // Every surface already has its tone, so that an outline changes nothing else.
            let toned = PostProcessConfig {
                tone_map: ToneMapMode::Linear,
                ..frame.post_process
            };
            apply_post_process_hdr(
                (&hdr, &self.depth),
                frame,
                if inline_reinhard {
                    &toned
                } else {
                    &frame.post_process
                },
                outline.as_ref(),
                [width, height],
                &mut self.color,
                workers,
            );
        }
        Ok(())
    }

    /// Flatten the current sRGB target for an image encoder or canvas.
    pub fn rgba8(&self) -> &[u8] {
        self.pixels().as_flattened()
    }
}

/// Draws the selected objects alone and compares their depth with that of the whole image.
fn selection_mask<const OPT_LOCAL: bool>(
    light: &Lighting<'_>,
    vp: Mat4,
    depth: &[f32],
    [width, height]: [usize; 2],
    workers: usize,
    clip_planes: &[CpuDrawClipPlane],
    clip_volumes: &[CpuDrawClipVolume<'_>],
) -> Result<Vec<Selection>, FrameError> {
    let frame = light.frame;
    // An opaque material without light writes depth wherever the original one shows.
    let solid = |draw: &Draw| Draw {
        material: std::sync::Arc::new(Material {
            unlit: true,
            blend: false,
            transmission: 0.0,
            alpha_cutoff: draw.material.alpha_cutoff.or(Some(0.0)),
            ..(*draw.material).clone()
        }),
        ..draw.clone()
    };
    let selected = frame
        .draws
        .iter()
        .enumerate()
        .filter(|(_, draw)| frame.outlines(draw));
    let mut meshes = Vec::new();
    for (draw_index, draw) in selected {
        let draw = solid(draw);
        let mesh = ScreenMesh::new(frame, &draw, vp, [width, height])?;
        meshes.push((
            draw,
            world_clip::for_draw(clip_planes, draw_index),
            world_clip::volume_for_draw(clip_volumes, draw_index),
            mesh,
        ));
    }
    let mut index_budget = BandIndexBudget::new();
    for (draw, _, _, mesh) in &mut meshes {
        mesh.prepare_band_triangles(draw, [width, height], workers, &mut index_budget);
    }
    let mut nearest = vec![1.0; depth.len()];
    let mut hdr = vec![[0.0; 4]; depth.len()];
    let bands = split(width, height, workers, &mut nearest, &mut hdr);
    for_each(bands, workers, |mut band| {
        for (draw, plane, volume, mesh) in &meshes {
            if mesh.rows.start < band.bottom() && mesh.rows.end > band.top {
                band.draw_mesh::<false, OPT_LOCAL, false, false, false, false>(
                    light,
                    draw,
                    mesh,
                    TriangleContext {
                        clip_plane: *plane,
                        clip_volume: *volume,
                        ..Default::default()
                    },
                );
            }
        }
    });
    Ok(nearest
        .iter()
        .zip(depth)
        .map(|(&own, &front)| {
            if own >= 1.0 {
                Selection::None
            } else if own <= front + 1e-6 {
                Selection::Visible
            } else {
                Selection::Hidden
            }
        })
        .collect())
}

/// Vertices transformed at once. Bounds memory while keeping strips busy.
const VERTEX_BATCH: usize = 1 << 17;

/// What every shaded pixel of a frame has in common.
struct Lighting<'a> {
    frame: &'a Frame,
    sun: Vec3,
    csm: Option<&'a CpuCsm>,
    inline_reinhard: bool,
    // Valid standard orthographic mesh view ray, shared for the whole frame.
    orthographic_view: Option<Vec3>,
    // Ambient light that was set. The defaults of the rig stand for `Frame::ambient`.
    hemisphere: Option<&'a HemisphereLight>,
    sky: Option<&'a EnvironmentLighting>,
    local: Option<LocalShadows>,
    rects: Vec<RectEmitter>,
    // Source-index-aligned, frame-owned spot cones; never reorder lights.
    spot_cones: Vec<Option<SpotCone>>,
    // Prepared optional point/spot source-index-aligned profile.
    punctual_lighting: Option<&'a PreparedPunctualLighting>,
    // Unit direction towards the light and its radiance.
    directionals: Vec<(Vec3, [f32; 3])>,
    environment: Option<Environment<'a>>,
}

fn directions(lights: &[DirectionalLight]) -> Vec<(Vec3, [f32; 3])> {
    let unit = |l: &DirectionalLight| Some((l.direction.try_normalize()?, l.radiance()));
    lights.iter().filter_map(unit).collect()
}

/// One draw after morphing, skinning and projection.
#[derive(Default)]
struct ScreenMesh {
    corners: Vec<Corner>,
    // Image rows the draw can touch, so a strip skips draws that lie elsewhere.
    rows: std::ops::Range<usize>,
    // Three corners for each triangle of wide lines or sized points, in place of the indices.
    flat: bool,
    // Optional screen-row index. Picking does not build this index.
    band_triangles: Option<BandTriangleIndex>,
    // Optional stable occurrence stream for ordinary unstyled points.
    band_points: Option<BandPointIndex>,
    // Optional stable source-segment occurrence stream for unstyled lines.
    band_lines: Option<BandLineIndex>,
}

impl ScreenMesh {
    fn new(frame: &Frame, draw: &Draw, vp: Mat4, size: [usize; 2]) -> Result<Self, FrameError> {
        Self::new_with_complementary(frame, draw, vp, size, false)
    }

    fn new_with_complementary(
        frame: &Frame,
        draw: &Draw,
        vp: Mat4,
        size: [usize; 2],
        explicit_complementary: bool,
    ) -> Result<Self, FrameError> {
        Self::new_impl::<false>(frame, draw, vp, size, explicit_complementary)
    }

    // Ordinary main-color preparation alone may borrow a certified static
    // rest stream. Auxiliary constructors retain their legacy path.
    fn new_main_with_complementary(
        frame: &Frame,
        draw: &Draw,
        vp: Mat4,
        size: [usize; 2],
        explicit_complementary: bool,
    ) -> Result<Self, FrameError> {
        Self::new_impl::<true>(frame, draw, vp, size, explicit_complementary)
    }

    fn new_impl<const MAIN_REST_STREAM: bool>(
        frame: &Frame,
        draw: &Draw,
        vp: Mat4,
        [width, height]: [usize; 2],
        explicit_complementary: bool,
    ) -> Result<Self, FrameError> {
        if let Some(flat) = frame.flat_triangles(draw, vp, [width as u32, height as u32]) {
            let corner = |v: FlatVertex| Corner {
                clip: v.clip,
                uv: v.uv,
                color: v.color,
                ..Corner::default()
            };
            let corners: Vec<_> = flat.into_iter().map(corner).collect();
            let (mut low, mut high) = (f32::INFINITY, f32::NEG_INFINITY);
            for corner in &corners {
                let y = corner.clip[1] / corner.clip[3];
                low = low.min(y);
                high = high.max(y);
            }
            return Ok(Self {
                corners,
                rows: rows_between(low, high, height),
                flat: true,
                band_triangles: None,
                band_points: None,
                band_lines: None,
            });
        }
        let vertices = draw.mesh.vertices();
        let mut corners = Vec::new();
        corners
            .try_reserve_exact(vertices.len())
            .map_err(|_| FrameError::Size)?;
        // Admit plain triangle and unstyled point rest geometry: dormant
        // or unbound deformation data retains the original complete path.
        // The borrowed iterator reproduces the undeformed tuple exactly,
        // including the authored tangent hand and signed zeros.
        if MAIN_REST_STREAM
            && (draw.mesh.topology() == Topology::TriangleList
                || (draw.mesh.topology() == Topology::PointList && draw.material.point.is_none()))
            && draw.skin_index.is_none()
            && draw.mesh.joints().is_none()
            && draw.mesh.weights().is_none()
            && draw.morph_weights.is_empty()
            && draw.mesh.morph_targets().is_empty()
        {
            let tangents = draw.mesh.tangents();
            let rest = vertices.iter().enumerate().map(|(vi, v)| {
                (
                    v.position,
                    v.normal,
                    tangents.map_or([0.0, 0.0, 0.0, 0.0], |ts| ts[vi]),
                )
            });
            return Self::project_corners(draw, vp, height, explicit_complementary, corners, rest);
        }

        let deformed = deform_vertices(frame, draw);
        #[cfg(test)]
        r114_raw_point_picker_tests::temporary(draw, deformed.len(), deformed.capacity());
        #[cfg(test)]
        r110_raw_point_rest_stream_tests::temporary(draw, deformed.len(), deformed.capacity());
        #[cfg(test)]
        r101_static_rest_stream_tests::temporary(
            draw,
            deformed.len(),
            deformed.capacity(),
            vertices.len(),
        );
        Self::project_corners(draw, vp, height, explicit_complementary, corners, deformed)
    }

    // Both streams share the exact original per-corner projection and row
    // accounting. The generic iterator requires no scratch allocation or
    // per-vertex admission branch.
    fn project_corners(
        draw: &Draw,
        vp: Mat4,
        height: usize,
        explicit_complementary: bool,
        mut corners: Vec<Corner>,
        deformed: impl IntoIterator<Item = (Vec3, Vec3, [f32; 4])>,
    ) -> Result<Self, FrameError> {
        let vertices = draw.mesh.vertices();
        let colors = draw.mesh.colors();
        let secondary_uvs = if explicit_complementary || draw.material.uses_secondary_pbr_uv() {
            draw.mesh.secondary_sampling_uv()
        } else {
            None
        };
        // An orientation-reversing model changes the authored tangent
        // frame's hand. Leave deformation and missing/zero hands alone.
        let reflected_tangent = draw.mesh.tangents().is_some() && upper3_det(draw.model) < 0.0;
        let (mut low, mut high) = (f32::INFINITY, f32::NEG_INFINITY);
        let mut in_front = true;
        for (vi, (v, (pos, norm, tang))) in vertices.iter().zip(deformed).enumerate() {
            let p = draw
                .model
                .transform_point(pos)
                .ok_or(FrameError::Transform(draw.node))?;
            let clip = vp.transform_vec4([p.x, p.y, p.z, 1.0]);
            if clip.iter().any(|x| !x.is_finite()) {
                return Err(FrameError::Transform(draw.node));
            }
            let world_t = draw
                .model
                .transform_vector(Vec3::new(tang[0], tang[1], tang[2]));
            let tangent_w = if reflected_tangent && tang[3] != 0.0 {
                -tang[3]
            } else {
                tang[3]
            };
            in_front &= clip[3] > 0.0;
            let y = clip[1] / clip[3];
            low = low.min(y);
            high = high.max(y);
            corners.push(Corner {
                world: p,
                normal: draw.normal.transform_vector(norm),
                tangent: [world_t.x, world_t.y, world_t.z, tangent_w],
                clip,
                uv: v.uv,
                secondary_uv: secondary_uvs.map_or(v.uv, |uvs| uvs[vi]),
                color: colors.map_or([1.0; 4], |cs| cs[vi]),
            });
        }
        #[cfg(test)]
        r114_raw_point_picker_tests::projection(
            draw,
            corners.len(),
            corners.capacity(),
            std::mem::size_of::<Corner>(),
        );
        // Behind the eye the projected range means nothing.
        let rows = if in_front {
            rows_between(low, high, height)
        } else {
            0..height
        };
        Ok(Self {
            corners,
            rows,
            flat: false,
            band_triangles: None,
            band_points: None,
            band_lines: None,
        })
    }

    fn triangle_count(&self, draw: &Draw) -> usize {
        if self.flat {
            self.corners.len() / 3
        } else if draw.mesh.topology() == Topology::TriangleList {
            draw.mesh.triangle_count()
        } else {
            0
        }
    }

    fn triangle(&self, draw: &Draw, i: usize) -> [Corner; 3] {
        if self.flat {
            self.corners.as_chunks::<3>().0[i]
        } else {
            draw.mesh.indices().as_chunks::<3>().0[i].map(|id| self.corners[id as usize])
        }
    }

    fn prepare_band_triangles(
        &mut self,
        draw: &Draw,
        size: [usize; 2],
        workers: usize,
        budget: &mut BandIndexBudget,
    ) {
        if workers <= 1 {
            return;
        }
        if !self.flat && draw.mesh.topology() == Topology::PointList {
            if let Some(index) = BandPointIndex::new(self, draw, size, workers, budget) {
                #[cfg(test)]
                r103_raw_point_band_index_tests::attached(
                    draw,
                    index.cells.len(),
                    index.reference_count,
                );
                budget.references -= index.reference_count;
                budget.cells -= index.cells.len();
                self.band_points = Some(index);
            }
            return;
        }
        if !self.flat && draw.mesh.topology() == Topology::LineList {
            if let Some(index) = BandLineIndex::new(self, draw, size, workers, budget) {
                #[cfg(test)]
                r107_raw_line_primitive_tests::attached(
                    draw,
                    index.cells.len(),
                    index.reference_count,
                );
                budget.references -= index.reference_count;
                budget.cells -= index.cells.len();
                self.band_lines = Some(index);
            }
            return;
        }
        if let Some(index) = BandTriangleIndex::new(self, draw, size, workers, budget) {
            #[cfg(test)]
            r102_medium_band_index_tests::attached(draw, &index);
            budget.references -= index.reference_count;
            budget.cells -= index.cells.len();
            self.band_triangles = Some(index);
        }
    }
}

// Band indices are an optional acceleration structure, never required to
// render a draw. Limit their logical memory use across a vertex batch (or a
// selection-mask pass), and fall back to original traversal if allocation or
// the work-reduction criterion fails. Ordinary small and single-strip draws
// do not spend time preparing indices.
const BAND_INDEX_MIN_TRIANGLES: usize = 1024;
const BAND_INDEX_MIN_BANDS: usize = 4;
// Moderate input is worth a bounded construction pass only when the
// existing raster would revisit it across many active row bands.
const BAND_INDEX_MEDIUM_MIN_TRIANGLES: usize = 128;
const BAND_INDEX_MEDIUM_MIN_BANDS: usize = 16;
const BAND_INDEX_MEDIUM_MIN_WORK: u64 = 8192;
const BAND_INDEX_MAX_REFS_PER_TRIANGLE: usize = 8;
const BAND_INDEX_REF_BUDGET: usize = 1 << 20;
const BAND_INDEX_CELL_BUDGET: usize = 1 << 14;

struct BandIndexBudget {
    references: usize,
    cells: usize,
}

impl BandIndexBudget {
    const fn new() -> Self {
        Self {
            references: BAND_INDEX_REF_BUDGET,
            cells: BAND_INDEX_CELL_BUDGET,
        }
    }
}

struct BandTriangleIndex {
    band_height: usize,
    first_band: usize,
    cells: Vec<Vec<u32>>,
    // Large, screen-spanning primitives are represented once and visited
    // in each overlapping draw band instead of being replicated there.
    fallback: Vec<u32>,
    reference_count: usize,
}

impl BandTriangleIndex {
    fn new(
        mesh: &ScreenMesh,
        draw: &Draw,
        [width, height]: [usize; 2],
        workers: usize,
        budget: &BandIndexBudget,
    ) -> Option<Self> {
        let count = mesh.triangle_count(draw);
        if count < BAND_INDEX_MEDIUM_MIN_TRIANGLES || u32::try_from(count).is_err() {
            return None;
        }
        let band_height = band_rows(height, workers);
        let start = mesh.rows.start.min(height);
        let end = mesh.rows.end.min(height);
        if start >= end {
            return None;
        }
        let first_band = start / band_height;
        let last_band = (end - 1) / band_height;
        let band_count = last_band - first_band + 1;
        if band_count < BAND_INDEX_MIN_BANDS || band_count > budget.cells {
            return None;
        }
        if count < BAND_INDEX_MIN_TRIANGLES
            && (band_count < BAND_INDEX_MEDIUM_MIN_BANDS
                || (count as u64 * band_count as u64) < BAND_INDEX_MEDIUM_MIN_WORK)
        {
            return None;
        }
        let mut cells = Vec::new();
        cells.try_reserve_exact(band_count).ok()?;
        cells.resize_with(band_count, Vec::new);
        let mut index = Self {
            band_height,
            first_band,
            cells,
            fallback: Vec::new(),
            reference_count: 0,
        };
        let face_cull = triangle_face_cull(draw, mesh.flat);
        let mut visits: u64 = 0;
        for id in 0..count {
            #[cfg(test)]
            r102_medium_band_index_tests::build_visit(draw);
            // Derive the row span from the *actual* clipped and snapped
            // raster triangles (not approximate projected source bounds).
            // This also catches backfaces and triangles clipped beyond the
            // image. It is conservative even through the eye plane and
            // for a primitive clipped to several triangles. Store only the
            // input primitive ID; band rasterization itself still runs the
            // original clipping, coverage, depth, material and paint code.
            let mut low = end;
            let mut high = start;
            visit_clipped_triangle(mesh.triangle(draw, id), |clipped| {
                if let Some(t) = PixelTriangle::new(clipped, [width, height], face_cull) {
                    let [columns, rows] = raster_bounds(t.points, [width, height]);
                    if !columns.is_empty() && !rows.is_empty() {
                        low = low.min(rows.start.max(start));
                        high = high.max(rows.end.min(end));
                    }
                }
            });
            if low >= high {
                continue;
            }
            let first = low / band_height - first_band;
            let last = (high - 1) / band_height - first_band;
            let refs = last - first + 1;
            let id = id as u32;
            if refs > BAND_INDEX_MAX_REFS_PER_TRIANGLE || refs == band_count {
                if index.reference_count == budget.references {
                    return None;
                }
                index.fallback.try_reserve(1).ok()?;
                index.fallback.push(id);
                index.reference_count += 1;
                visits += band_count as u64;
            } else {
                if refs > budget.references - index.reference_count {
                    return None;
                }
                for bin in &mut index.cells[first..=last] {
                    bin.try_reserve(1).ok()?;
                    bin.push(id);
                }
                index.reference_count += refs;
                visits += refs as u64;
            }
        }
        // Include the single index-construction traversal. If the input
        // mostly spans entire bands, a direct scan is preferable.
        let original = count as u64 * band_count as u64;
        let with_index = count as u64 + visits;
        (with_index * 4 <= original * 3).then_some(index)
    }

    fn visit(&self, top: usize, mut emit: impl FnMut(usize)) {
        let band = top / self.band_height - self.first_band;
        let cell = &self.cells[band];
        // Merge two disjoint sorted lists in the original primitive order.
        // In particular, a translucent full-screen triangle must remain
        // between its small neighbours, never appended at the end.
        let (mut a, mut b) = (0, 0);
        while a < cell.len() && b < self.fallback.len() {
            if cell[a] < self.fallback[b] {
                emit(cell[a] as usize);
                a += 1;
            } else {
                emit(self.fallback[b] as usize);
                b += 1;
            }
        }
        for &id in &cell[a..] {
            emit(id as usize);
        }
        for &id in &self.fallback[b..] {
            emit(id as usize);
        }
    }
}

// Raw unstyled points touch at most one pixel, so one bounded classification
// pass can route index occurrences to their owning bands. Store the original
// vertex index for every occurrence, including repeats, in encounter order.
// No material, mask, depth or blending decision is cached.
const BAND_POINT_MIN_OCCURRENCES: usize = 1024;
struct BandPointIndex {
    band_height: usize,
    first_band: usize,
    cells: Vec<Vec<u32>>,
    reference_count: usize,
}

impl BandPointIndex {
    fn new(
        mesh: &ScreenMesh,
        draw: &Draw,
        [width, height]: [usize; 2],
        workers: usize,
        budget: &BandIndexBudget,
    ) -> Option<Self> {
        let ids = draw.mesh.indices();
        if mesh.flat
            || draw.mesh.topology() != Topology::PointList
            || workers <= 1
            || ids.len() < BAND_POINT_MIN_OCCURRENCES
            || ids.len() > budget.references
        {
            return None;
        }
        let band_height = band_rows(height, workers);
        let start = mesh.rows.start.min(height);
        let end = mesh.rows.end.min(height);
        if start >= end {
            return None;
        }
        let first_band = start / band_height;
        let last_band = (end - 1) / band_height;
        let band_count = last_band - first_band + 1;
        if band_count < BAND_INDEX_MIN_BANDS || band_count > budget.cells {
            return None;
        }
        let mut cells = Vec::new();
        cells.try_reserve_exact(band_count).ok()?;
        cells.resize_with(band_count, Vec::new);
        let mut reference_count = 0;
        for &idx in ids {
            #[cfg(test)]
            r103_raw_point_band_index_tests::build_visit(draw);
            let c = mesh.corners[idx as usize];
            // Exactly the raw point path's homogeneous clip and NDC guards,
            // then its shared f32 floor transform. Do not substitute rounded
            // geometry, a bounding box or approximate screen coordinates.
            if c.clip[3] <= 0.0 || !c.distances().iter().all(|&d| d >= 0.0) {
                continue;
            }
            let [x, y, z] = std::array::from_fn(|i| c.clip[i] / c.clip[3]);
            if !x.is_finite() || !y.is_finite() || !(0.0..=1.0).contains(&z) {
                continue;
            }
            let [sx, sy] = raw_point_raster_pixel(x, y, [width, height]);
            if sx < 0 || sx as usize >= width || sy < 0 || sy as usize >= height {
                continue;
            }
            let band = sy as usize / band_height;
            // Preserve the original draw-level band admission even if row
            // bounds are more conservative than the exact pixel.
            if !(first_band..=last_band).contains(&band) {
                continue;
            }
            let cell = &mut cells[band - first_band];
            cell.try_reserve(1).ok()?;
            cell.push(idx);
            reference_count += 1;
        }
        // At most one reference per input occurrence; the preflight above
        // bounds construction and shared memory even for repeated indices.
        Some(Self {
            band_height,
            first_band,
            cells,
            reference_count,
        })
    }

    fn indices(&self, top: usize) -> Option<&[u32]> {
        self.cells
            .get((top / self.band_height).checked_sub(self.first_band)?)
            .map(Vec::as_slice)
    }
}

// Raw LineList primitive occurrences are classified once before band work.
// Re-run the original clip/paint/raster path only in admitted cells, retaining
// source order, including duplicates. No sample, mask or depth is cached.
const BAND_LINE_MIN_OCCURRENCES: usize = 1024;

struct BandLineIndex {
    band_height: usize,
    first_band: usize,
    cells: Vec<Vec<u32>>,
    reference_count: usize,
}

impl BandLineIndex {
    fn new(
        mesh: &ScreenMesh,
        draw: &Draw,
        [width, height]: [usize; 2],
        workers: usize,
        budget: &BandIndexBudget,
    ) -> Option<Self> {
        let ids = draw.mesh.indices().as_chunks::<2>().0;
        let count = ids.len();
        if mesh.flat
            || draw.mesh.topology() != Topology::LineList
            || workers <= 1
            || count < BAND_LINE_MIN_OCCURRENCES
            || count > budget.references
            || u32::try_from(count).is_err()
        {
            return None;
        }
        let band_height = band_rows(height, workers);
        let start = mesh.rows.start.min(height);
        let end = mesh.rows.end.min(height);
        if start >= end {
            return None;
        }
        let first_band = start / band_height;
        let last_band = (end - 1) / band_height;
        let band_count = last_band - first_band + 1;
        if band_count < BAND_INDEX_MIN_BANDS || band_count > budget.cells {
            return None;
        }
        let mut cells = Vec::new();
        cells.try_reserve_exact(band_count).ok()?;
        cells.resize_with(band_count, Vec::new);
        let mut reference_count = 0;
        for (id, pair) in ids.iter().enumerate() {
            #[cfg(test)]
            r107_raw_line_primitive_tests::build_visit(draw);
            let a = mesh.corners[pair[0] as usize];
            let b = mesh.corners[pair[1] as usize];
            let Some((a, b)) = clip_segment(a, b) else {
                continue;
            };
            let [columns, rows] = raw_line_pixel_bounds(a, b, [width, height])?;
            if columns.is_empty() || rows.is_empty() {
                continue;
            }
            // The old draw-level gate admits complete boundary bands, not
            // just the rows within mesh.rows. Intersect band ordinals only.
            let first = (rows.start / band_height).max(first_band);
            let last = ((rows.end - 1) / band_height).min(last_band);
            if first > last {
                continue;
            }
            let first = first - first_band;
            let last = last - first_band;
            let refs = last - first + 1;
            if refs > budget.references - reference_count {
                return None;
            }
            for cell in &mut cells[first..=last] {
                cell.try_reserve(1).ok()?;
                cell.push(id as u32);
            }
            reference_count += refs;
        }
        // Account for all preparation clips plus remaining raster clips.
        // A wide or dense-overlap workload can retain the old traversal.
        let original = (count as u64).checked_mul(band_count as u64)?;
        let indexed = (count as u64).checked_add(reference_count as u64)?;
        if indexed.checked_mul(4)? > original.checked_mul(3)? {
            return None;
        }
        Some(Self {
            band_height,
            first_band,
            cells,
            reference_count,
        })
    }

    fn indices(&self, top: usize) -> Option<&[u32]> {
        self.cells
            .get((top / self.band_height).checked_sub(self.first_band)?)
            .map(Vec::as_slice)
    }
}

// The exact represented DDA axis is monotone between its t=0 and t=1
// expressions, not necessarily between the two projected endpoints: f32
// subtraction/addition can perturb the last sample. Retain the same
// projection, delta, floor and saturating cast. Any uncertain arithmetic
// abandons the entire optional index before rasterization.
fn raw_line_pixel_bounds(
    a: Corner,
    b: Corner,
    [width, height]: [usize; 2],
) -> Option<[std::ops::Range<usize>; 2]> {
    if a.clip.iter().chain(&b.clip).any(|v| !v.is_finite()) || a.clip[3] <= 0.0 || b.clip[3] <= 0.0
    {
        return None;
    }
    let ax = (a.clip[0] / a.clip[3] * 0.5 + 0.5) * width as f32;
    let ay = (0.5 - a.clip[1] / a.clip[3] * 0.5) * height as f32;
    let bx = (b.clip[0] / b.clip[3] * 0.5 + 0.5) * width as f32;
    let by = (0.5 - b.clip[1] / b.clip[3] * 0.5) * height as f32;
    let dx = bx - ax;
    let dy = by - ay;
    if [ax, ay, bx, by, dx, dy].iter().any(|v| !v.is_finite()) {
        return None;
    }
    let steps = dx.abs().max(dy.abs()).ceil().max(1.0) as usize;
    if steps > (1 << 24) {
        return None;
    }
    let axis = |a: f32, delta: f32, extent: usize| {
        let first = a + delta * 0.0;
        let last = a + delta * 1.0;
        if !first.is_finite() || !last.is_finite() {
            return None;
        }
        let extent = isize::try_from(extent).ok()?;
        let low = first.min(last).floor() as isize;
        let high = first.max(last).floor() as isize;
        let start = low.clamp(0, extent) as usize;
        let end = high.saturating_add(1).clamp(0, extent) as usize;
        Some(start..end)
    };
    Some([axis(ax, dx, width)?, axis(ay, dy, height)?])
}

/// Rows of the image between two heights from -1 to 1. The spare rows absorb rounding.
fn rows_between(low: f32, high: f32, height: usize) -> std::ops::Range<usize> {
    if !low.is_finite() || !high.is_finite() {
        return 0..height;
    }
    let row = |y: f32| (0.5 - y * 0.5) * height as f32;
    (row(high) - 2.0).max(0.0) as usize..(row(low) + 2.0).max(0.0) as usize
}

// The rasterizer and pixel picker use identical snapped edge geometry. The
// triangles must already have been clipped against the view volume.
struct PixelTriangle {
    points: [Point; 3],
    corners: [Corner; 3],
    area: i64,
    // Original represented screen winding before canonical corner order.
    back_facing: bool,
}

// Preserve exactly constant projected depths (especially the far plane and
// coplanar geometry). Otherwise retain the existing linear edge interpolation.
#[derive(Clone, Copy)]
enum RasterDepth {
    Constant(f32),
    Linear([f32; 3]),
}

impl RasterDepth {
    fn new(clip: [[f32; 4]; 3], area: i64) -> Self {
        let z = clip.map(|v| v[2] / v[3]);
        if z[0] == z[1] && z[1] == z[2] {
            Self::Constant(z[0])
        } else {
            let per_area = 1.0 / area as f32;
            Self::Linear(z.map(|v| v * per_area))
        }
    }

    #[inline]
    fn at(self, e: [f32; 3]) -> f32 {
        match self {
            Self::Constant(z) => z,
            Self::Linear(z) => e[0] * z[0] + e[1] * z[1] + e[2] * z[2],
        }
    }
}

enum PickPosition {
    World(Vec3),
    Clip([f64; 4]),
}

struct PixelSample {
    depth: f32,
    uv: [f32; 2],
    position: PickPosition,
}

// The expanded line/sprite corners already have homogeneous positions, so
// recover world coordinates using three independent homogeneous equations,
// not a divide followed by inversion of quantized NDC depth. For perspective
// cameras the x/y/w equations preserve view depth; affine cameras use x/y/z.
// Working in f64 avoids cancellation of large translations in this one-off
// query. Alternate independent row triples cover other projective matrices.
fn flat_world_position(vp: Mat4, clip: [f64; 4]) -> Option<Vec3> {
    let e = vp.elements.map(f64::from);
    let row = |i: usize| [e[i], e[i + 4], e[i + 8]];
    let cross = |a: [f64; 3], b: [f64; 3]| {
        [
            a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0],
        ]
    };
    let dot = |a: [f64; 3], b: [f64; 3]| a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    for ids in [[0, 1, 3], [0, 1, 2], [0, 2, 3], [1, 2, 3]] {
        let [a, b, c] = ids.map(row);
        let axes = [cross(b, c), cross(c, a), cross(a, b)];
        let det = dot(a, axes[0]);
        let scale = (dot(a, a) * dot(b, b) * dot(c, c)).sqrt();
        if det.abs() <= 32.0 * f64::EPSILON * scale {
            continue;
        }
        let rhs = ids.map(|i| clip[i] - e[12 + i]);
        let p: [f32; 3] = std::array::from_fn(|i| {
            ((rhs[0] * axes[0][i] + rhs[1] * axes[1][i] + rhs[2] * axes[2][i]) / det) as f32
        });
        let p = Vec3::new(p[0], p[1], p[2]);
        return p.is_finite().then_some(p);
    }
    None
}

#[derive(Clone, Copy)]
enum TriangleFaceCull {
    Ccw,
    Cw,
    Both,
}

fn triangle_face_cull(draw: &Draw, flat: bool) -> TriangleFaceCull {
    if flat || draw.material.double_sided {
        TriangleFaceCull::Both
    } else if upper3_det(draw.model) < 0.0 {
        if draw.uses_reflected_static_color_culling() {
            TriangleFaceCull::Cw
        } else {
            TriangleFaceCull::Both
        }
    } else {
        TriangleFaceCull::Ccw
    }
}

impl PixelTriangle {
    fn new(
        mut tri: [Corner; 3],
        [width, height]: [usize; 2],
        cull: TriangleFaceCull,
    ) -> Option<Self> {
        if tri
            .iter()
            .any(|p| p.clip[3] <= 0.0 || !p.clip.iter().all(|v| v.is_finite()))
        {
            return None;
        }
        let snap = |v: f32, size: usize| (v * 0.5 * size as f32 * SUBPIXEL as f32 + 0.5) as i64;
        let mut p = tri.map(|v| {
            [
                snap(v.clip[0] / v.clip[3] + 1.0, width),
                snap(1.0 - v.clip[1] / v.clip[3], height),
            ]
        });
        let raw_area = edge(p[0], p[1], p[2]);
        // Screen Y points down, so authored CCW projects to negative
        // signed area. Only the face test changes; interpolation still
        // canonicalizes to the same positive snapped area below.
        if raw_area == 0
            || matches!(cull, TriangleFaceCull::Ccw) && raw_area > 0
            || matches!(cull, TriangleFaceCull::Cw) && raw_area < 0
        {
            return None;
        }
        if raw_area < 0 {
            p.swap(1, 2);
            tri.swap(1, 2);
        }
        Some(Self {
            points: p,
            corners: tri,
            area: raw_area.abs(),
            back_facing: raw_area > 0,
        })
    }

    fn for_pick(&self) -> PickTriangle {
        PickTriangle {
            points: self.points,
            area: self.area,
            corners: self.corners.map(|v| PickCorner {
                clip: v.clip,
                world: v.world,
                uv: v.uv,
            }),
        }
    }
}

// Picking does not need the color renderer's normals, tangents and colors.
// Keep the identical clipped positions and UVs without retaining that payload
// in each prepared triangle.
#[derive(Clone, Copy)]
struct PickCorner {
    clip: [f32; 4],
    world: Vec3,
    uv: [f32; 2],
}

struct PickTriangle {
    points: [Point; 3],
    corners: [PickCorner; 3],
    area: i64,
}

impl PickTriangle {
    fn sample(&self, point: Point, flat: bool) -> Option<PixelSample> {
        let p = self.points;
        let tri = self.corners;
        let pairs = [(p[1], p[2]), (p[2], p[0]), (p[0], p[1])];
        let edges = pairs.map(|(a, b)| edge(a, b, point));
        if pairs
            .iter()
            .zip(edges)
            .any(|(&(a, b), e)| e < i64::from(!inclusive(a, b)))
        {
            return None;
        }
        let e = edges.map(|v| v as f32);
        let depth = RasterDepth::new(tri.map(|v| v.clip), self.area).at(e);
        if !(0.0..1.0).contains(&depth) {
            return None;
        }
        let iw = tri.map(|v| 1.0 / v.clip[3]);
        let w = std::array::from_fn::<_, 3, _>(|i| e[i] * iw[i]);
        let sum = w.iter().sum::<f32>();
        if !sum.is_finite() || sum <= 0.0 {
            return None;
        }
        let [a, b, c] = w.map(|v| v / sum);
        let uv = std::array::from_fn(|k| tri[0].uv[k] * a + tri[1].uv[k] * b + tri[2].uv[k] * c);
        let precise: [f64; 3] =
            std::array::from_fn(|i| edges[i] as f64 / f64::from(tri[i].clip[3]));
        let sum = precise.iter().sum::<f64>();
        let mix = |values: [f32; 3]| {
            let [a, b, c] = values.map(f64::from);
            a + (precise[1] * (b - a) + precise[2] * (c - a)) / sum
        };
        let position = if flat {
            PickPosition::Clip(std::array::from_fn(|k| mix(tri.map(|v| v.clip[k]))))
        } else {
            PickPosition::World(Vec3::new(
                mix(tri.map(|v| v.world.x)) as f32,
                mix(tri.map(|v| v.world.y)) as f32,
                mix(tri.map(|v| v.world.z)) as f32,
            ))
        };
        Some(PixelSample {
            depth,
            uv,
            position,
        })
    }
}

fn validate_pixel_query(frame: &Frame, [width, height]: [u32; 2]) -> Result<Mat4, FrameError> {
    if width == 0 || height == 0 || u64::from(width) * u64::from(height) > 16_777_216 {
        return Err(FrameError::Size);
    }
    frame.validate()?;
    let vp = frame.unjittered_view_projection();
    vp.inverse().ok_or(FrameError::InvalidCamera)?;
    Ok(vp)
}

// The same floor operation as the native raw point color pass. The callers
// guard finite NDC and perform their own viewport/band and depth tests.
fn raw_point_raster_pixel(x: f32, y: f32, [width, height]: [usize; 2]) -> [isize; 2] {
    [
        ((x * 0.5 + 0.5) * width as f32).floor() as isize,
        ((0.5 - y * 0.5) * height as f32).floor() as isize,
    ]
}

// A raw-point geometric query needs only the projected position and world
// position. The immutable authored UV is fetched by the original vertex
// index; normals, tangents, secondary UVs and colors are not sampled.
struct RawPointProjection {
    world: Vec3,
    clip: [f32; 4],
}

impl RawPointProjection {
    fn prepare(
        draw: &Draw,
        vp: Mat4,
        height: usize,
    ) -> Result<(Vec<Self>, std::ops::Range<usize>), FrameError> {
        let vertices = draw.mesh.vertices();
        let mut projected = Vec::new();
        projected
            .try_reserve_exact(vertices.len())
            .map_err(|_| FrameError::Size)?;
        let (mut low, mut high) = (f32::INFINITY, f32::NEG_INFINITY);
        let mut in_front = true;
        // Preserve ScreenMesh's transform validation and row accounting for
        // every authored vertex, including vertices absent from the indices.
        for vertex in vertices {
            let world = draw
                .model
                .transform_point(vertex.position)
                .ok_or(FrameError::Transform(draw.node))?;
            let clip = vp.transform_vec4([world.x, world.y, world.z, 1.0]);
            if clip.iter().any(|x| !x.is_finite()) {
                return Err(FrameError::Transform(draw.node));
            }
            in_front &= clip[3] > 0.0;
            let y = clip[1] / clip[3];
            low = low.min(y);
            high = high.max(y);
            projected.push(Self { world, clip });
        }
        let rows = if in_front {
            rows_between(low, high, height)
        } else {
            0..height
        };
        #[cfg(test)]
        r114_raw_point_picker_tests::projection(
            draw,
            projected.len(),
            projected.capacity(),
            std::mem::size_of::<Self>(),
        );
        Ok((projected, rows))
    }
}

fn pickable_draw(frame: &Frame, draw: &Draw) -> bool {
    draw.layer_mask & frame.layer_mask != 0
        && !draw.mesh.indices().is_empty()
        && (draw.mesh.topology() == Topology::TriangleList || draw.spread().is_some())
}

// Both viewport query paths must see exactly the same clipped polygons,
// face-culling decisions and primitive traversal order.
fn visit_pixel_triangles(
    draw: &Draw,
    mesh: &ScreenMesh,
    size: [usize; 2],
    mut emit: impl FnMut(PickPrimitive, PickTriangle) -> Result<(), FrameError>,
) -> Result<(), FrameError> {
    let face_cull = triangle_face_cull(draw, mesh.flat);
    let mut visit = |primitive, tri| {
        let mut result = Ok(());
        visit_clipped_triangle(tri, |clipped| {
            if result.is_ok()
                && let Some(t) = PixelTriangle::new(clipped, size, face_cull)
            {
                result = emit(primitive, t.for_pick());
            }
        });
        result
    };
    if mesh.flat {
        for (i, tri) in mesh.corners.as_chunks::<3>().0.iter().enumerate() {
            visit(PickPrimitive::FlatTriangle(i), *tri)?;
        }
    } else {
        for (i, ids) in draw.mesh.indices().as_chunks::<3>().0.iter().enumerate() {
            visit(
                PickPrimitive::Triangle(i),
                ids.map(|id| mesh.corners[id as usize]),
            )?;
        }
    }
    Ok(())
}

fn finish_pixel_pick(
    frame: &Frame,
    vp: Mat4,
    draw: usize,
    primitive: PickPrimitive,
    hit: PixelSample,
) -> Result<PixelPick, FrameError> {
    let position = match hit.position {
        PickPosition::World(world) => world,
        PickPosition::Clip(clip) => {
            flat_world_position(vp, clip).ok_or(FrameError::InvalidCamera)?
        }
    };
    Ok(PixelPick {
        node: frame.draws[draw].node,
        draw,
        primitive,
        position,
        depth: hit.depth,
        uv: hit.uv,
    })
}

impl Frame {
    /// One-off viewport geometric query, with pixel indices from the top left.
    /// Samples the center of `pixel` using the same unjittered camera, clipped
    /// triangle expansion and half-open subpixel coverage as the CPU renderer.
    ///
    /// Supports posed mesh triangles, styled lines (including joins and dash
    /// gaps), and styled points/sprites. Respects the frame's layer mask and
    /// triangle face culling. Returns the nearest covered primitive by depth;
    /// equal depths prefer the earlier draw, then primitive. Material/texture
    /// alpha, transparency compositing, custom shader displacement, unstyled
    /// native lines/points, particles, splats and debug lines are not tested.
    /// Use [`Self::pixel_picker`] for repeated queries at one viewport size,
    /// [`Self::pick_raw_point_pixel`] for separate native unstyled point
    /// queries, or [`Self::picker`] for repeated world-space triangle ray queries.
    ///
    /// Zero dimensions or more than 16 Mi pixels return [`FrameError::Size`].
    /// A pixel outside the viewport returns `Ok(None)`. Invalid frame inputs
    /// are reported rather than picked.
    pub fn pick_pixel(
        &self,
        pixel: [u32; 2],
        size: [u32; 2],
    ) -> Result<Option<PixelPick>, FrameError> {
        let vp = validate_pixel_query(self, size)?;
        if pixel[0] >= size[0] || pixel[1] >= size[1] {
            return Ok(None);
        }
        let size = size.map(|v| v as usize);
        let center = pixel.map(|v| i64::from(v) * SUBPIXEL + SUBPIXEL / 2);
        let mut best: Option<(usize, PickPrimitive, PixelSample)> = None;
        for (index, draw) in self.draws.iter().enumerate() {
            if !pickable_draw(self, draw) {
                continue;
            }
            let mesh = ScreenMesh::new(self, draw, vp, size)?;
            if !mesh.rows.contains(&(pixel[1] as usize)) {
                continue;
            }
            visit_pixel_triangles(draw, &mesh, size, |primitive, tri| {
                if let Some(hit) = tri.sample(center, mesh.flat)
                    && best
                        .as_ref()
                        .is_none_or(|(_, _, current)| hit.depth < current.depth)
                {
                    best = Some((index, primitive, hit));
                }
                Ok(())
            })?;
        }
        best.map(|(draw, primitive, hit)| finish_pixel_pick(self, vp, draw, primitive, hit))
            .transpose()
    }

    /// One-off native geometric query of unstyled indexed point draws only.
    ///
    /// Projects the frame's posed points with the unjittered camera and uses
    /// the raw CPU point raster floor convention, positive homogeneous W and
    /// six clip planes. Respects the frame layer mask. Returns the nearest
    /// point at the requested pixel with depth in `[0, 1)`; equal depth
    /// retains the first draw, then the first original index occurrence.
    ///
    /// This is a separate point-only geometric query, not framebuffer
    /// visibility: triangles, styled primitives, alpha/masking, compositing,
    /// custom shader displacement, particles and splats are not evaluated.
    /// The result preserves the source vertex UV and the point's own posed
    /// world position. It does not extend the existing prepared pixel picker.
    ///
    /// Zero dimensions or more than 16 Mi pixels return [`FrameError::Size`].
    /// An out-of-viewport pixel returns `Ok(None)` after input validation.
    pub fn pick_raw_point_pixel(
        &self,
        pixel: [u32; 2],
        size: [u32; 2],
    ) -> Result<Option<RawPointPixelPick>, FrameError> {
        let vp = validate_pixel_query(self, size)?;
        if pixel[0] >= size[0] || pixel[1] >= size[1] {
            return Ok(None);
        }
        let size = size.map(|v| v as usize);
        let raster_pixel = pixel.map(|v| v as isize);
        let mut best: Option<RawPointPixelPick> = None;
        for (draw_index, draw) in self.draws.iter().enumerate() {
            if draw.layer_mask & self.layer_mask == 0
                || draw.mesh.indices().is_empty()
                || draw.mesh.topology() != Topology::PointList
                || draw.spread().is_some()
            {
                continue;
            }
            // Both paths retain original index occurrence order and exactly
            // the same geometric coverage/depth test. No per-pixel visibility
            // or material semantics are added to this point-only query.
            let mut consider =
                |occurrence: usize, vertex: u32, world: Vec3, clip: [f32; 4], uv: [f32; 2]| {
                    let [x, y, z, w] = clip;
                    let distances = [w + x, w - x, w + y, w - y, z, w - z];
                    if !(w > 0.0 && distances.iter().all(|&d| d >= 0.0)) {
                        return;
                    }
                    let (x, y, depth) = (x / w, y / w, z / w);
                    if !x.is_finite()
                        || !y.is_finite()
                        || !(0.0..1.0).contains(&depth)
                        || raw_point_raster_pixel(x, y, size) != raster_pixel
                        || best.as_ref().is_some_and(|current| depth >= current.depth)
                    {
                        return;
                    }
                    best = Some(RawPointPixelPick {
                        node: draw.node,
                        draw: draw_index,
                        occurrence,
                        vertex,
                        position: world,
                        depth,
                        uv,
                    });
                };
            // Like main-color rest-stream admission, require the complete
            // absence of deformation data; even dormant streams keep the
            // full legacy projection. Styled or other topology was excluded
            // above.
            if draw.skin_index.is_none()
                && draw.mesh.joints().is_none()
                && draw.mesh.weights().is_none()
                && draw.morph_weights.is_empty()
                && draw.mesh.morph_targets().is_empty()
            {
                let (projected, rows) = RawPointProjection::prepare(draw, vp, size[1])?;
                if !rows.contains(&(pixel[1] as usize)) {
                    continue;
                }
                let vertices = draw.mesh.vertices();
                for (occurrence, &vertex) in draw.mesh.indices().iter().enumerate() {
                    let p = &projected[vertex as usize];
                    consider(
                        occurrence,
                        vertex,
                        p.world,
                        p.clip,
                        vertices[vertex as usize].uv,
                    );
                }
            } else {
                let mesh = ScreenMesh::new(self, draw, vp, size)?;
                if !mesh.rows.contains(&(pixel[1] as usize)) {
                    continue;
                }
                for (occurrence, &vertex) in draw.mesh.indices().iter().enumerate() {
                    let corner = mesh.corners[vertex as usize];
                    consider(occurrence, vertex, corner.world, corner.clip, corner.uv);
                }
            }
        }
        Ok(best)
    }

    /// One-off native particle-only coverage query, using top-left pixel indices.
    ///
    /// Samples the same unjittered CPU billboard footprint and level-zero
    /// texture or procedural coverage as native particle color rendering.
    /// Coverage alpha must exceed `1e-4`, and center depth must be in `[0, 1)`.
    /// Returns the nearest locally covered particle; equal depths retain the
    /// earlier batch, then the earlier original instance. Nonfinite projected
    /// footprints or sampled coverage are not selectable.
    ///
    /// This is not framebuffer ownership or visibility: mesh depth, other
    /// topology, compositing, post-processing and GPU coverage are not evaluated.
    /// The existing mesh and prepared pixel pickers remain unchanged.
    /// Zero dimensions or more than 16 Mi pixels return [`FrameError::Size`];
    /// out-of-viewport pixels return `Ok(None)` after frame validation.
    pub fn pick_particle_pixel(
        &self,
        pixel: [u32; 2],
        size: [u32; 2],
    ) -> Result<Option<ParticlePixelPick>, FrameError> {
        validate_pixel_query(self, size)?;
        if pixel[0] >= size[0] || pixel[1] >= size[1] {
            return Ok(None);
        }
        let [x, y] = pixel.map(|v| v as usize);
        let basis = ParticleProjectionBasis::new(self, size[0] as usize, size[1] as usize);
        let mut best: Option<ParticlePixelPick> = None;
        for (batch_index, batch) in self.particle_batches.iter().enumerate() {
            for (instance, particle) in batch.instances.iter().enumerate() {
                let Some(projected) = basis.project(batch, particle, self) else {
                    continue;
                };
                let [cx, cy, rx, ry] = projected.center_radius;
                if !(0.0..1.0).contains(&projected.depth)
                    || ![cx - rx, cx + rx, cy - ry, cy + ry, 2.0 * rx, 2.0 * ry]
                        .iter()
                        .all(|v| v.is_finite())
                    || !projected.columns.contains(&x)
                    || !projected.rows.contains(&y)
                    || best
                        .as_ref()
                        .is_some_and(|hit| projected.depth >= hit.depth)
                {
                    continue;
                }
                let sample = projected.sample(batch, particle, x, y);
                if !sample.alpha.is_finite()
                    || sample.alpha <= 1e-4
                    || !sample.uv.iter().all(|v| v.is_finite())
                {
                    continue;
                }
                best = Some(ParticlePixelPick {
                    batch: batch_index,
                    instance,
                    position: Vec3::new(
                        particle.position_size[0],
                        particle.position_size[1],
                        particle.position_size[2],
                    ),
                    depth: projected.depth,
                    uv: sample.uv,
                    coverage_alpha: sample.alpha,
                });
            }
        }
        Ok(best)
    }

    /// Builds a reusable viewport pixel picker for this immutable frame and
    /// size. See [`FramePixelPicker`] for the supported geometry and limits.
    pub fn pixel_picker(&self, size: [u32; 2]) -> Result<FramePixelPicker<'_>, FrameError> {
        FramePixelPicker::new(self, size)
    }
}

// Conservative pixel-center bounds after clipping and subpixel snapping.
struct PixelBounds {
    min: [u32; 2],
    // Exclusive, including the original one-off draw row range.
    end: [u32; 2],
}

impl PixelBounds {
    fn new(points: [Point; 3], size: [u32; 2], rows: &std::ops::Range<usize>) -> Option<Self> {
        let mut min: [u32; 2] = std::array::from_fn(|k| {
            let v = points.iter().map(|p| p[k]).min().unwrap();
            // Round down (one extra pixel is conservative).
            (v.saturating_sub(SUBPIXEL / 2).div_euclid(SUBPIXEL)).clamp(0, i64::from(size[k]))
                as u32
        });
        let mut end = std::array::from_fn(|k| {
            let v = points.iter().map(|p| p[k]).max().unwrap();
            (v.saturating_sub(SUBPIXEL / 2).div_euclid(SUBPIXEL) + 1).clamp(0, i64::from(size[k]))
                as u32
        });
        min[1] = min[1].max(rows.start.min(size[1] as usize) as u32);
        end[1] = end[1].min(rows.end.min(size[1] as usize) as u32);
        (min[0] < end[0] && min[1] < end[1]).then_some(Self { min, end })
    }

    fn contains(&self, p: [u32; 2]) -> bool {
        (self.min[0]..self.end[0]).contains(&p[0]) && (self.min[1]..self.end[1]).contains(&p[1])
    }
}

struct PreparedPixelTriangle {
    draw: usize,
    primitive: PickPrimitive,
    bounds: PixelBounds,
    tri: PickTriangle,
}

const PIXEL_TILE_BASE: u32 = 32;
const PIXEL_TILE_LIMIT: u32 = 16_384;
const PIXEL_REFS_PER_TRIANGLE: u32 = 16;

/// Allocation-free repeated geometric queries at one viewport size.
///
/// The index prepares posed triangles and viewport-expanded strokes/sprites
/// using the same unjittered projection, clipping, face culling, layer filtering,
/// depth interpolation and half-open raster rules as [`Frame::pick_pixel`].
/// Alpha and transparency compositing, custom shader displacement, native
/// one-pixel lines/points, particles, splats and debug lines remain excluded.
///
/// The index borrows the frame, so edits or viewport changes require a new
/// picker. Clipping and projection happen once and the query visits a screen
/// tile plus a fallback list of large primitives. No per-query allocation is
/// needed. The auxiliary index has at most 16,384 cells and 16 references per
/// indexed clipped triangle; very large primitives use one fallback reference
/// instead of being replicated across the entire viewport.
///
/// ```
/// use tria_render::Frame;
/// use tria_math::{Mat4, Vec3};
/// # fn main() -> Result<(), tria_render::FrameError> {
/// let frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
/// let picker = frame.pixel_picker([640, 480])?;
/// let first = picker.pick_pixel([320, 240])?;
/// assert_eq!(first, frame.pick_pixel([320, 240], [640, 480])?);
/// # Ok(())
/// # }
/// ```
///
/// ```compile_fail
/// use tria_render::Frame;
/// use tria_math::{Mat4, Vec3};
/// let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
/// let picker = frame.pixel_picker([640, 480]).unwrap();
/// frame.layer_mask = 0; // Cannot mutate a borrowed snapshot.
/// let _ = picker.pick_pixel([320, 240]);
/// ```
pub struct FramePixelPicker<'a> {
    frame: &'a Frame,
    vp: Mat4,
    size: [u32; 2],
    tile_side: u32,
    columns: u32,
    cells: Vec<Vec<u32>>,
    fallback: Vec<u32>,
    triangles: Vec<PreparedPixelTriangle>,
    references: usize,
}

impl std::fmt::Debug for FramePixelPicker<'_> {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("FramePixelPicker")
            .field("size", &self.size)
            .field("tile_side", &self.tile_side)
            .field("triangles", &self.triangles.len())
            .field("references", &self.references)
            .field("fallback", &self.fallback.len())
            .finish()
    }
}

fn pixel_push<T>(list: &mut Vec<T>, value: T) -> Result<(), FrameError> {
    list.try_reserve(1).map_err(|_| FrameError::Size)?;
    list.push(value);
    Ok(())
}

impl<'a> FramePixelPicker<'a> {
    /// Validates the snapshot and prepares a bounded index of clipped
    /// triangles at the given viewport size. Returns the same size/validation
    /// errors as [`Frame::pick_pixel`]; invalid projected geometry is detected
    /// eagerly at construction rather than during a query.
    pub fn new(frame: &'a Frame, size: [u32; 2]) -> Result<Self, FrameError> {
        let vp = validate_pixel_query(frame, size)?;
        let mut tile_side = PIXEL_TILE_BASE;
        let (columns, rows) = loop {
            let [columns, rows] = size.map(|d| d.div_ceil(tile_side));
            if columns * rows <= PIXEL_TILE_LIMIT {
                break (columns, rows);
            }
            tile_side *= 2;
        };
        let count = (columns * rows) as usize;
        let mut cells = Vec::new();
        cells
            .try_reserve_exact(count)
            .map_err(|_| FrameError::Size)?;
        cells.resize_with(count, Vec::new);
        let mut picker = Self {
            frame,
            vp,
            size,
            tile_side,
            columns,
            cells,
            fallback: Vec::new(),
            triangles: Vec::new(),
            references: 0,
        };
        let raster_size = size.map(|v| v as usize);
        for (index, draw) in frame.draws.iter().enumerate() {
            if !pickable_draw(frame, draw) {
                continue;
            }
            let mesh = ScreenMesh::new(frame, draw, vp, raster_size)?;
            if mesh.rows.is_empty() {
                continue;
            }
            visit_pixel_triangles(draw, &mesh, raster_size, |primitive, tri| {
                if let Some(bounds) = PixelBounds::new(tri.points, size, &mesh.rows) {
                    picker.insert(PreparedPixelTriangle {
                        draw: index,
                        primitive,
                        bounds,
                        tri,
                    })?;
                }
                Ok(())
            })?;
        }
        Ok(picker)
    }

    fn insert(&mut self, tri: PreparedPixelTriangle) -> Result<(), FrameError> {
        // IDs preserve the original draw/primitive/clipped-fan emission order.
        let id = u32::try_from(self.triangles.len()).map_err(|_| FrameError::Size)?;
        let first = tri.bounds.min.map(|p| p / self.tile_side);
        let last = tri.bounds.end.map(|p| (p - 1) / self.tile_side);
        let count = (last[0] - first[0] + 1) * (last[1] - first[1] + 1);
        pixel_push(&mut self.triangles, tri)?;
        if count > PIXEL_REFS_PER_TRIANGLE {
            pixel_push(&mut self.fallback, id)?;
            self.references = self.references.checked_add(1).ok_or(FrameError::Size)?;
        } else {
            for y in first[1]..=last[1] {
                for x in first[0]..=last[0] {
                    pixel_push(&mut self.cells[(y * self.columns + x) as usize], id)?;
                }
            }
            self.references = self
                .references
                .checked_add(count as usize)
                .ok_or(FrameError::Size)?;
        }
        Ok(())
    }

    /// Viewport size in pixels.
    #[must_use]
    pub const fn size(&self) -> [u32; 2] {
        self.size
    }

    /// Number of clipped, nondegenerate triangles with possible pixel coverage.
    #[must_use]
    pub fn triangle_count(&self) -> usize {
        self.triangles.len()
    }

    /// Number of auxiliary tile and fallback references, bounded by 16 per triangle.
    #[must_use]
    pub const fn index_reference_count(&self) -> usize {
        self.references
    }

    /// Triangles represented once in the large-primitive fallback list.
    #[must_use]
    pub fn fallback_triangle_count(&self) -> usize {
        self.fallback.len()
    }

    /// Nearest covered primitive at a top-left-origin pixel. Out-of-viewport
    /// coordinates return `Ok(None)`. Results and equal-depth tie ordering
    /// match [`Frame::pick_pixel`] for this frame and size.
    pub fn pick_pixel(&self, pixel: [u32; 2]) -> Result<Option<PixelPick>, FrameError> {
        if pixel[0] >= self.size[0] || pixel[1] >= self.size[1] {
            return Ok(None);
        }
        let [x, y] = pixel.map(|p| p / self.tile_side);
        let cell = &self.cells[(y * self.columns + x) as usize];
        let point = pixel.map(|v| i64::from(v) * SUBPIXEL + SUBPIXEL / 2);
        let mut best: Option<(u32, PixelSample)> = None;
        for &id in cell.iter().chain(&self.fallback) {
            let t = &self.triangles[id as usize];
            if !t.bounds.contains(pixel) {
                continue;
            }
            if let Some(hit) = t
                .tri
                .sample(point, matches!(t.primitive, PickPrimitive::FlatTriangle(_)))
                && best.as_ref().is_none_or(|(earlier, current)| {
                    hit.depth < current.depth || (hit.depth == current.depth && id < *earlier)
                })
            {
                best = Some((id, hit));
            }
        }
        best.map(|(id, hit)| {
            let t = &self.triangles[id as usize];
            finish_pixel_pick(self.frame, self.vp, t.draw, t.primitive, hit)
        })
        .transpose()
    }
}

fn visit_clipped_triangle(tri: [Corner; 3], mut emit: impl FnMut([Corner; 3])) {
    if tri.iter().all(|p| p.distances().iter().all(|d| *d >= 0.0)) {
        emit(tri);
    } else {
        clip_triangle(tri, emit);
    }
}

// The rasterizer and its optional band index use the same integer bounds.
// The upper bound rounds up, retaining exactly the original raster rows.
fn raster_bounds(p: [Point; 3], [width, height]: [usize; 2]) -> [std::ops::Range<usize>; 2] {
    let low = |k: usize| (p[0][k].min(p[1][k]).min(p[2][k]) / SUBPIXEL) as usize;
    let high = |k: usize| ((p[0][k].max(p[1][k]).max(p[2][k]) + SUBPIXEL - 1) / SUBPIXEL) as usize;
    [low(0)..high(0).min(width), low(1)..high(1).min(height)]
}

// Pixel centers of a finite represented textured billboard rectangle use
// the same half-open convention as triangles: include top/left, exclude
// bottom/right. Subtract half a pixel in f64 so large odd f32 coordinates
// and values immediately adjacent to a half-pixel boundary round correctly.
fn textured_particle_center_range(lo: f32, hi: f32, extent: usize) -> std::ops::Range<usize> {
    let bound = |edge: f32| (f64::from(edge) - 0.5).ceil().clamp(0.0, extent as f64) as usize;
    bound(lo)..bound(hi)
}

/// Ordinary geometry tests strict scene depth. Opaque and accepted MASK
/// coverage write depth, but BLEND and diagnostic overlays never do.
#[derive(Clone, Copy)]
enum LineDepth {
    MeshOpaque,
    MeshBlend,
    DebugScene,
    DebugOverlay,
}

impl LineDepth {
    fn passes(self, candidate: f32, stored: f32) -> bool {
        match self {
            Self::MeshOpaque | Self::MeshBlend => candidate < stored,
            Self::DebugScene => candidate <= stored,
            Self::DebugOverlay => true,
        }
    }

    fn writes(self) -> bool {
        matches!(self, Self::MeshOpaque)
    }
}

/// A single accepted DDA sample. For a non-writing line, the existing
/// traversal may visit one pixel more than once; defer its source-over operation
/// until the run of samples at that pixel ends.
#[derive(Clone, Copy)]
struct LineSample {
    index: usize,
    screen: [f32; 2],
    depth: f32,
    color: [f32; 4],
}

impl LineSample {
    /// Select one of the accepted represented samples, not a newly
    /// interpolated point. Rank by nearest pixel center, then spatial
    /// coordinates, nearer depth, and RGBA for exactly coincident ties.
    fn preferred_to(&self, other: &Self, pixel: [isize; 2]) -> bool {
        let distance = |sample: &Self| {
            let dx = f64::from(sample.screen[0]) - (pixel[0] as f64 + 0.5);
            let dy = f64::from(sample.screen[1]) - (pixel[1] as f64 + 0.5);
            dx * dx + dy * dy
        };
        distance(self)
            .total_cmp(&distance(other))
            .then_with(|| self.screen[0].total_cmp(&other.screen[0]))
            .then_with(|| self.screen[1].total_cmp(&other.screen[1]))
            .then_with(|| self.depth.total_cmp(&other.depth))
            .then_with(|| {
                self.color
                    .into_iter()
                    .zip(other.color)
                    .map(|(a, b)| a.total_cmp(&b))
                    .find(|order| !order.is_eq())
                    .unwrap_or(std::cmp::Ordering::Equal)
            })
            .is_lt()
    }
}

/// Explicit MASK coverage for an unstyled line or point. The raw primitive
/// path has no texture sample; its authored coverage is tint times vertex alpha.
#[derive(Clone, Copy)]
struct RawMask {
    factor: f32,
    cutoff: f32,
}

impl RawMask {
    fn rejects(self, vertex_alpha: f32) -> bool {
        self.factor * vertex_alpha < self.cutoff
    }
}

// Exact represented DDA row ownership. The old t, multiply/add and floor
// are the predicate: no geometric intersection or new interpolation origin.
// Finite arithmetic is monotone in the integer index, including equal rounded
// rows. Bound the optimization and retain the complete old traversal otherwise.
fn line_band_step_range(
    ay: f32,
    by: f32,
    steps: usize,
    top: usize,
    bottom: usize,
    height: usize,
) -> Option<std::ops::Range<usize>> {
    if top == 0 && bottom == height || steps == 0 || steps > (1 << 24) {
        return None;
    }
    let n = steps.checked_add(1)?;
    let top = isize::try_from(top).ok()?;
    let bottom = isize::try_from(bottom).ok()?;
    let delta = by - ay;
    if !ay.is_finite() || !by.is_finite() || !delta.is_finite() || !(ay + delta).is_finite() {
        return None;
    }
    let row = |s: usize| {
        #[cfg(test)]
        r106_line_band_tests::probe();
        let t = s as f32 / steps as f32;
        (ay + delta * t).floor() as isize
    };
    let first = row(0);
    if delta == 0.0 {
        return Some(if (top..bottom).contains(&first) {
            0..n
        } else {
            0..0
        });
    }
    let last = row(steps);
    let lower_bound = |predicate: &dyn Fn(isize) -> bool| {
        let (mut lo, mut hi) = (0, n);
        while lo < hi {
            let mid = lo + (hi - lo) / 2;
            if predicate(row(mid)) {
                hi = mid;
            } else {
                lo = mid + 1;
            }
        }
        lo
    };
    if first <= last {
        if last < top || first >= bottom {
            return Some(0..0);
        }
        let start = if first >= top {
            0
        } else {
            lower_bound(&|y| y >= top)
        };
        let end = if last < bottom {
            n
        } else {
            lower_bound(&|y| y >= bottom)
        };
        Some(start..end)
    } else {
        if first < top || last >= bottom {
            return Some(0..0);
        }
        let start = if first < bottom {
            0
        } else {
            lower_bound(&|y| y < bottom)
        };
        let end = if last >= top {
            n
        } else {
            lower_bound(&|y| y < top)
        };
        Some(start..end)
    }
}

/// Perspective-correct RGBA at the existing screen-space DDA sample. The
/// homogeneous cross-products stay finite in f64 for positive finite f32 W,
/// even where a reciprocal would overflow or underflow in f32.
fn line_color(a: Corner, b: Corner, t: f32) -> Option<[f32; 4]> {
    let (wa, wb) = (a.clip[3], b.clip[3]);
    if !(0.0..=1.0).contains(&t) || !wa.is_finite() || !wb.is_finite() || wa <= 0.0 || wb <= 0.0 {
        return None;
    }
    // Preserve the existing affine arithmetic bit-for-bit at equal W.
    if wa == wb {
        return Some(std::array::from_fn(|k| {
            a.color[k] * (1.0 - t) + b.color[k] * t
        }));
    }
    let t = f64::from(t);
    let qa = (1.0 - t) * f64::from(wb);
    let qb = t * f64::from(wa);
    let sum = qa + qb;
    Some(std::array::from_fn(|k| {
        if a.color[k] == b.color[k] {
            a.color[k]
        } else {
            ((qa * f64::from(a.color[k]) + qb * f64::from(b.color[k])) / sum) as f32
        }
    }))
}

/// Only the opaque, untextured built-in unlit triangle path may skip
/// shading-only interpolation. Explicit MASK(0), optical transmission,
/// all texture slots and flat/other geometry retain the generic path.
pub(crate) fn plain_unlit_triangle(draw: &Draw) -> bool {
    let m = &draw.material;
    draw.mesh.topology() == Topology::TriangleList
        && m.is_unlit()
        && m.alpha_cutoff.is_none()
        && !m.transparent()
        && m.texture.is_none()
        && m.normal_texture.is_none()
        && m.metallic_roughness_texture.is_none()
        && m.occlusion_texture.is_none()
        && m.emissive_texture.is_none()
        && m.matcap_texture.is_none()
}

#[derive(Clone, Copy, Default)]
struct TriangleContext<'a> {
    screen: Option<&'a OpaqueSnapshot>,
    baked: Option<PreparedLightmap<'a>>,
    clip_plane: Option<&'a CpuDrawClipPlane>,
    clip_volume: Option<CpuDrawClipVolume<'a>>,
    opacity: Option<PreparedOpacityMask<'a>>,
    depth_only: bool,
    depth_offset: f32,
    additive_blend: bool,
    bump_map: Option<PreparedBumpMap<'a>>,
    object_normal_map: Option<&'a PreparedObjectNormalMap<'a>>,
    toon_gradient: Option<PreparedToonGradient<'a>>,
    clearcoat_maps: Option<PreparedClearcoatMaps<'a>>,
    specular_maps: Option<PreparedSpecularMaps<'a>>,
    sheen_maps: Option<PreparedSheenMaps<'a>>,
    anisotropy_map: Option<PreparedAnisotropyMap<'a>>,
    clearcoat_normal_map: Option<PreparedClearcoatNormalMap<'a>>,
    iridescence_maps: Option<PreparedIridescenceMaps<'a>>,
    diffuse_roughness: Option<PreparedDiffuseRoughness<'a>>,
    ibl_occlusion: bool,
    classic_direct: Option<PreparedClassicDirect>,
    view_depth_fog: Option<&'a PreparedViewDepthFog>,
    flat_normals: Option<&'a [Vec3]>,
    face_normal: Option<Vec3>,
    local_work: Option<&'a BandWork>,
    local_list_eligible: bool,
    span_work: Option<&'a SpanWork>,
    span_eligible: bool,
}

// The initial authored rear-normal-map correction is conservative. Admit
// only an ordinary static positive model, a rigid separate RH camera and
// ordinary opaque Standard/Normal surfaces without special raster profiles.
// Other material routes, deformation, reflection and uncertain parity retain
// their existing convention. Check once for an eligible draw/band.
fn authored_backface_admitted(
    light: &Lighting<'_>,
    draw: &Draw,
    context: TriangleContext<'_>,
) -> bool {
    let m = &draw.material;
    if !m.double_sided
        || !matches!(
            m.effective_shading_model(),
            ShadingModel::Standard | ShadingModel::Normal
        )
        || m.transparent()
        || m.alpha_cutoff.is_some()
        || m.transmission != 0.0
        || m.anisotropy != 0.0
        || m.normal_scale <= 0.0
        || !m.normal_texture.as_ref().is_some_and(|texture| {
            texture.color_space() == crate::ColorSpace::Linear
                && texture.compressed_data().is_none()
        })
        || draw.mesh.topology() != Topology::TriangleList
        || draw.mesh.tangents().is_none()
        || draw.skin_index.is_some()
        || draw.mesh.joints().is_some()
        || draw.mesh.weights().is_some()
        || !draw.morph_weights.is_empty()
        || !draw.mesh.morph_targets().is_empty()
        || draw.selected
        || context.screen.is_some()
        || context.baked.is_some()
        || context.clip_plane.is_some()
        || context.clip_volume.is_some()
        || context.opacity.is_some()
        || light.csm.is_some()
        || light.local.is_some()
        || !draw.model.is_affine()
        || draw.model.inverse_transpose_affine() != Some(draw.normal)
    {
        return false;
    }
    // Mirror the existing static culling parity proof with positive sign.
    // Do not extend to old f32 overflow, zero or uncertain determinant.
    let legacy = upper3_det(draw.model);
    if !legacy.is_finite() || legacy <= 0.0 {
        return false;
    }
    let e = draw.model.elements.map(f64::from);
    let terms = [
        e[0] * e[5] * e[10],
        e[4] * e[9] * e[2],
        e[8] * e[1] * e[6],
        -e[8] * e[5] * e[2],
        -e[4] * e[1] * e[10],
        -e[0] * e[9] * e[6],
    ];
    let determinant: f64 = terms.iter().sum();
    let magnitude: f64 = terms.iter().map(|term| term.abs()).sum();
    let projection = light.frame.unjittered_projection_matrix().elements;
    determinant > 16.0 * f64::EPSILON * magnitude
        && projection[0] > 0.0
        && projection[5] > 0.0
        && crate::refraction::canonical_camera(light.frame)
}

impl Band<'_> {
    fn draw_mesh<
        const SPECIALIZE_UNLIT: bool,
        const OPT_LOCAL: bool,
        const TRACK_LOCAL: bool,
        const SCREEN_REFRACTION: bool,
        const LOCAL_LISTS: bool,
        const SCANLINE_SPANS: bool,
    >(
        &mut self,
        light: &Lighting<'_>,
        draw: &Draw,
        mesh: &ScreenMesh,
        context: TriangleContext<'_>,
    ) {
        let corners = &mesh.corners;
        let top = self.top;
        if let Some(normals) = context.flat_normals {
            // The prepared direction is indexed by the original triangle,
            // before clipping or canonical screen winding. All emitted fan
            // pieces use the same direction. The ordinary draw loop below
            // remains unchanged, with a separate const-false sample route.
            let mut triangle = |id| {
                #[cfg(test)]
                r102_medium_band_index_tests::raster_visit(draw);
                let context = TriangleContext {
                    face_normal: Some(normals[id]),
                    ..context
                };
                visit_clipped_triangle(mesh.triangle(draw, id), |t| {
                    self.raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, true, false, false, false>(
                        light, draw, t, false, context, false,
                    );
                });
            };
            if let Some(index) = &mesh.band_triangles {
                index.visit(top, triangle);
            } else {
                for id in 0..mesh.triangle_count(draw) {
                    triangle(id);
                }
            }
            return;
        }
        // Look at sampling metadata once per draw/band, not once for
        // every ordinary default-policy triangle.
        let mip_sampling = draw.mesh.topology() == Topology::TriangleList
            && needs_surface_mip_sampling(&draw.material);
        let specialize = SPECIALIZE_UNLIT && plain_unlit_triangle(draw);
        let orient_authored_backface =
            !specialize && authored_backface_admitted(light, draw, context);
        let clipped = context.clip_plane.is_some();
        let volume = context.clip_volume.is_some();
        let plain_context = TriangleContext {
            clip_plane: context.clip_plane,
            clip_volume: context.clip_volume,
            span_work: context.span_work,
            span_eligible: context.span_eligible,
            ..Default::default()
        };
        let mut triangle = |tri| {
            #[cfg(test)]
            r102_medium_band_index_tests::raster_visit(draw);
            visit_clipped_triangle(tri, |t| {
                // Separate ordinary, one-plane and section-volume sample
                // loops. Unbound triangles (including plain unlit) do not
                // pay a per-pixel plane test.
                if context.view_depth_fog.is_some() {
                    // Explicit fog needs the perspective-correct world
                    // position even for the otherwise plain unlit route.
                    self.raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, true, false, false, false, false>(
                        light, draw, t, false, context, false,
                    );
                } else if !specialize && light.punctual_lighting.is_some() {
                    // Only the standalone admitted lit profile changes selected
                    // incident transport; the ordinary interpolation stays.
                    self.raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, true, false, false>(
                        light, draw, t, false, context, false,
                    );
                } else if context.depth_only {
                    // Only the new validated standalone binding can reach
                    // this sample loop; no ordinary per-pixel color mask.
                    self.raster_triangle::<true, OPT_LOCAL, TRACK_LOCAL, false, false, false, true, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false>(
                        light,
                        draw,
                        t,
                        false,
                        plain_context,
                        false,
                    );
                } else if context.depth_offset != 0.0 {
                    // Only a separately validated nonzero offset can enter this
                    // plain-unlit loop. Ordinary triangles keep their old test.
                    self.raster_triangle::<true, OPT_LOCAL, TRACK_LOCAL, false, false, false, false, false, false, true, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false>(
                        light, draw, t, false, context, false,
                    );
                } else if context.additive_blend {
                    // Standalone validated ordinary unlit blend, without
                    // changing any old specialized sample loop.
                    self.raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, false, false, false, false, true, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false>(
                        light,
                        draw,
                        t,
                        false,
                        context,
                        false,
                    );
                } else if context.bump_map.is_some() {
                    // Only a separately admitted ordinary static surface can
                    // enter the new scalar stencil specialization.
                    self.raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, false, false, false, false, false, true, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false>(
                        light, draw, t, false, context, false,
                    );
                } else if context.object_normal_map.is_some() {
                    // Admitted object-space maps only; keep every ordinary
                    // interpolation and depth test in the generic sample loop.
                    self.raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, false, false, false, false, false, false, false, true, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false>(
                        light, draw, t, false, context, false,
                    );
                } else if context.toon_gradient.is_some() {
                    // A bound static Toon chart alone enters this shading
                    // specialization; ordinary raster coverage and depth stay.
                    self.raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, false, false, false, false, false, false, false, false, true, false, false, false, false, false, false, false, false, false, false, false, false, false, false>(
                        light, draw, t, false, context, false,
                    );
                } else if context.clearcoat_maps.is_some() {
                    // A standalone admitted mapped clearcoat uses the same
                    // coverage, shading normal and depth as the ordinary loop.
                    self.raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, false, false, false, false, false, false, false, false, false, true, false, false, false, false, false, false, false, false, false, false, false, false, false>(
                        light, draw, t, false, context, false,
                    );
                } else if context.specular_maps.is_some() {
                    // Explicitly admitted mapped dielectric specular only.
                    // Ordinary coverage, interpolation and depth are unchanged.
                    self.raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, false, false, false, false, false, false, false, false, false, false, true, false, false, false, false, false, false, false, false, false, false, false, false>(
                        light, draw, t, false, context, false,
                    );
                } else if context.sheen_maps.is_some() {
                    // Only separately admitted mapped cloth factors enter this
                    // shading route; ordinary coverage and depth are unchanged.
                    self.raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, false, false, false, false, false, false, false, false, false, false, false, true, false, false, false, false, false, false, false, false, false, false, false>(
                        light, draw, t, false, context, false,
                    );
                } else if context.anisotropy_map.is_some() {
                    // Separately admitted mapped anisotropy changes only the
                    // existing reflection lobe, not coverage or depth.
                    self.raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, false, false, false, false, false, false, false, false, false, false, false, false, true, false, false, false, false, false, false, false, false, false, false>(
                        light, draw, t, false, context, false,
                    );
                } else if context.clearcoat_normal_map.is_some() {
                    // The admitted independent coat normal changes only its
                    // direct lobe, never ordinary coverage or the depth test.
                    self.raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, false, false, false, false, false, false, false, false, false, false, false, false, false, true, false, false, false, false, false, false, false, false, false>(
                        light, draw, t, false, context, false,
                    );
                } else if context.iridescence_maps.is_some() {
                    // Explicitly bound film maps alone use the ordinary
                    // coverage and depth loop with mapped direct factors.
                    self.raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, false, false, false, false, false, false, false, false, false, false, false, false, false, false, true, false, false, false, false, false, false, false, false>(
                        light, draw, t, false, context, false,
                    );
                } else if context.diffuse_roughness.is_some() {
                    // Only the separately admitted direct diffuse lobe changes;
                    // coverage, depth and existing specular remain ordinary.
                    self.raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, true, false, false, false, false, false, false, false>(
                        light, draw, t, false, context, false,
                    );
                } else if context.ibl_occlusion {
                    // The admitted authored AO affects only the independent
                    // indirect visibility split; the ordinary raster is retained.
                    self.raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, true, false, false, false, false, false, false>(
                        light, draw, t, false, context, false,
                    );
                } else if context.classic_direct.is_some() {
                    // Only the admitted classic binding takes this direct
                    // light specialization; coverage and depth stay ordinary.
                    self.raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, true, false, false, false, false, false>(
                        light, draw, t, false, context, false,
                    );
                } else if volume {
                    if specialize {
                        self.raster_triangle::<true, OPT_LOCAL, TRACK_LOCAL, false, false, true, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false>(
                            light,
                            draw,
                            t,
                            false,
                            plain_context,
                            false,
                        );
                    } else {
                        self.raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, SCREEN_REFRACTION, false, true, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false>(
                                light, draw, t, mip_sampling, context, orient_authored_backface,
                            );
                    }
                } else if LOCAL_LISTS && !specialize && !clipped {
                    self.raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, SCREEN_REFRACTION, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, true, false>(
                        light, draw, t, mip_sampling, context, orient_authored_backface,
                    );
                } else {
                    match (specialize, clipped) {
                            (true, false) => self
                                .raster_triangle::<true, OPT_LOCAL, TRACK_LOCAL, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, SCANLINE_SPANS>(
                                    light, draw, t, false, plain_context, false,
                                ),
                            (true, true) => self
                                .raster_triangle::<true, OPT_LOCAL, TRACK_LOCAL, false, true, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false>(
                                    light, draw, t, false, plain_context, false,
                                ),
                            (false, false) => self
                                .raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, SCREEN_REFRACTION, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, SCANLINE_SPANS>(
                                    light, draw, t, mip_sampling, context, orient_authored_backface,
                                ),
                            (false, true) => self
                                .raster_triangle::<false, OPT_LOCAL, TRACK_LOCAL, SCREEN_REFRACTION, true, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false>(
                                    light, draw, t, mip_sampling, context, orient_authored_backface,
                                ),
                        }
                }
            })
        };
        if let Some(index) = &mesh.band_triangles {
            index.visit(top, |id| triangle(mesh.triangle(draw, id)));
            return;
        }
        if mesh.flat {
            for tri in corners.as_chunks::<3>().0 {
                triangle(*tri);
            }
            return;
        }
        let m = &draw.material;
        let glow = m.emissive.map(|e| e * m.emissive_strength);
        let mask = m.alpha_cutoff.map(|cutoff| RawMask {
            factor: m.base_color[3],
            cutoff,
        });
        let primitive_depth = if m.alpha_blended() {
            LineDepth::MeshBlend
        } else {
            LineDepth::MeshOpaque
        };
        // What `fs_primitive` in `clustered_pbr_v5.wgsl` writes. A MASK
        // keeps authored vertex alpha until the per-sample cutoff decision.
        let paint = |color: [f32; 4]| {
            let [r, g, b, a] = std::array::from_fn(|k| color[k] * m.base_color[k]);
            let alpha = if mask.is_some() {
                color[3]
            } else if m.alpha_blended() {
                a
            } else {
                1.0
            };
            [r + glow[0], g + glow[1], b + glow[2], alpha]
        };
        match draw.mesh.topology() {
            Topology::TriangleList => {
                for ids in draw.mesh.indices().as_chunks::<3>().0 {
                    triangle(ids.map(|i| corners[i as usize]));
                }
            }
            Topology::LineList => {
                let pairs = draw.mesh.indices().as_chunks::<2>().0;
                let mut line = |ids: &[u32; 2]| {
                    #[cfg(test)]
                    r107_raw_line_primitive_tests::raster_visit(draw);
                    let a = corners[ids[0] as usize];
                    let b = corners[ids[1] as usize];
                    if let Some((mut ca, mut cb)) = clip_segment(a, b) {
                        ca.color = paint(ca.color);
                        cb.color = paint(cb.color);
                        self.raster_line(ca, cb, primitive_depth, mask);
                    }
                };
                if let Some(ids) = mesh
                    .band_lines
                    .as_ref()
                    .and_then(|index| index.indices(top))
                {
                    for &id in ids {
                        line(&pairs[id as usize]);
                    }
                } else {
                    for ids in pairs {
                        line(ids);
                    }
                }
            }
            Topology::PointList => {
                let ids = mesh
                    .band_points
                    .as_ref()
                    .and_then(|index| index.indices(top))
                    .unwrap_or_else(|| draw.mesh.indices());
                for &idx in ids {
                    #[cfg(test)]
                    r103_raw_point_band_index_tests::raster_visit(draw);
                    let c = corners[idx as usize];
                    if c.clip[3] > 0.0 && c.distances().iter().all(|&d| d >= 0.0) {
                        let mut color = paint(c.color);
                        if let Some(mask) = mask {
                            if mask.rejects(color[3]) {
                                continue;
                            }
                            color[3] = 1.0;
                        }
                        self.plot_ndc(
                            c.clip[0] / c.clip[3],
                            c.clip[1] / c.clip[3],
                            c.clip[2] / c.clip[3],
                            color,
                            primitive_depth,
                        );
                    }
                }
            }
        }
    }

    fn draw_debug_lines(&mut self, frame: &Frame, cpu_vp: Mat4) {
        for batch in &frame.debug_lines {
            for seg in batch.vertices.as_chunks::<2>().0 {
                let make_corner = |p: [f32; 3], col: [f32; 4]| {
                    let clip = cpu_vp.transform_vec4([p[0], p[1], p[2], 1.0]);
                    Corner {
                        clip,
                        world: Vec3::new(p[0], p[1], p[2]),
                        color: col,
                        ..Corner::default()
                    }
                };
                let a = make_corner(seg[0].position, seg[0].color);
                let b = make_corner(seg[1].position, seg[1].color);
                if let Some((ca, cb)) = clip_segment(a, b) {
                    let depth = if batch.depth_test {
                        LineDepth::DebugScene
                    } else {
                        LineDepth::DebugOverlay
                    };
                    self.raster_line(ca, cb, depth, None);
                }
            }
        }
    }

    fn raster_triangle<
        const PLAIN_UNLIT: bool,
        const OPT_LOCAL: bool,
        const TRACK_LOCAL: bool,
        const SCREEN_REFRACTION: bool,
        const WORLD_CLIP: bool,
        const WORLD_VOLUME: bool,
        const DEPTH_ONLY: bool,
        const ADDITIVE_BLEND: bool,
        const BUMP_MAP: bool,
        const DEPTH_OFFSET: bool,
        const OBJECT_NORMAL_MAP: bool,
        const TOON_GRADIENT: bool,
        const CLEARCOAT_MAPS: bool,
        const SPECULAR_MAPS: bool,
        const SHEEN_MAPS: bool,
        const ANISOTROPY_MAP: bool,
        const CLEARCOAT_NORMAL_MAP: bool,
        const IRIDESCENCE_MAPS: bool,
        const DIFFUSE_ROUGHNESS: bool,
        const IBL_OCCLUSION: bool,
        const CLASSIC_DIRECT: bool,
        const VIEW_DEPTH_FOG: bool,
        const FLAT_SHADING: bool,
        const PUNCTUAL_LIGHTING: bool,
        const LOCAL_LISTS: bool,
        const SCANLINE_SPANS: bool,
    >(
        &mut self,
        light: &Lighting<'_>,
        draw: &Draw,
        tri: [Corner; 3],
        mip_sampling: bool,
        context: TriangleContext<'_>,
        orient_authored_backface: bool,
    ) {
        let TriangleContext {
            screen,
            baked,
            clip_plane,
            clip_volume,
            opacity,
            depth_only: _,
            depth_offset,
            additive_blend: _,
            bump_map,
            object_normal_map,
            toon_gradient,
            clearcoat_maps,
            specular_maps,
            sheen_maps,
            anisotropy_map,
            clearcoat_normal_map,
            iridescence_maps,
            diffuse_roughness,
            ibl_occlusion: _,
            classic_direct,
            view_depth_fog,
            flat_normals: _,
            face_normal,
            local_work,
            local_list_eligible,
            span_work,
            span_eligible,
        } = context;
        let flat_normal = if FLAT_SHADING {
            face_normal.expect("admitted flat triangle direction")
        } else {
            Vec3::ZERO
        };
        let (width, height) = (self.width, self.height);
        let flat = draw.mesh.topology() != Topology::TriangleList;
        let surface_secondary = draw.material.uses_secondary_pbr_uv();
        let secondary = surface_secondary
            || baked.is_some_and(PreparedLightmap::needs_complementary)
            || opacity.is_some_and(PreparedOpacityMask::needs_complementary)
            || (OBJECT_NORMAL_MAP
                && object_normal_map.is_some_and(PreparedObjectNormalMap::needs_complementary))
            || (CLEARCOAT_MAPS
                && clearcoat_maps.is_some_and(PreparedClearcoatMaps::needs_complementary))
            || (SPECULAR_MAPS
                && specular_maps.is_some_and(PreparedSpecularMaps::needs_complementary))
            || (SHEEN_MAPS && sheen_maps.is_some_and(PreparedSheenMaps::needs_complementary))
            || (ANISOTROPY_MAP
                && anisotropy_map.is_some_and(PreparedAnisotropyMap::needs_complementary))
            || (CLEARCOAT_NORMAL_MAP
                && clearcoat_normal_map
                    .is_some_and(PreparedClearcoatNormalMap::needs_complementary))
            || (IRIDESCENCE_MAPS
                && iridescence_maps.is_some_and(PreparedIridescenceMaps::needs_complementary))
            || (DIFFUSE_ROUGHNESS
                && diffuse_roughness.is_some_and(PreparedDiffuseRoughness::needs_complementary));
        let face_cull = triangle_face_cull(draw, flat);
        let Some(PixelTriangle {
            points: p,
            corners: tri,
            area,
            back_facing,
        }) = PixelTriangle::new(tri, [width, height], face_cull)
        else {
            return;
        };
        let [columns, rows] = raster_bounds(p, [width, height]);
        // Admission uses the complete clipped triangle bounds, not a
        // worker-dependent band intersection. The original bounds remain
        // available to every other raster preparation and shading policy.
        let use_spans = SCANLINE_SPANS
            && PLAIN_UNLIT
            && span_eligible
            && scanline_spans::triangle_eligible(
                p,
                area,
                [width, height],
                [columns.len(), rows.len()],
            );
        let rows = rows.start.max(self.top)..rows.end.min(self.bottom());
        if rows.is_empty() || columns.is_empty() {
            return;
        }
        let plane_distances = if WORLD_CLIP {
            let Some(distances) = clip_plane
                .expect("world-clipped triangle has a plane")
                .distances(tri.map(|v| v.world))
            else {
                return;
            };
            distances
        } else {
            [0.0; 3]
        };
        let volume_distances = if WORLD_VOLUME {
            let Some(distances) = clip_volume
                .expect("world section-volume triangle has a volume")
                .distances(tri.map(|v| v.world))
            else {
                return;
            };
            Some(distances)
        } else {
            None
        };
        let slope = (!PLAIN_UNLIT).then(|| {
            let e1 = tri[1].world - tri[0].world;
            let e2 = tri[2].world - tri[0].world;
            // The derivative tangent frame must follow the same transformed
            // UV domain as the normal map, even for a constant normal texel.
            // Authored tangent axes still take precedence in surface_tangents.
            let normal_uses_secondary = draw
                .material
                .normal_texture
                .as_ref()
                .is_some_and(|tex| tex.uses_secondary_uv());
            let uv = tri.map(|v| {
                draw.material.normal_uv.apply(if normal_uses_secondary {
                    v.secondary_uv
                } else {
                    v.uv
                })
            });
            let [[du1, dv1], [du2, dv2]] =
                [1, 2].map(|i| [uv[i][0] - uv[0][0], uv[i][1] - uv[0][1]]);
            UvSlope {
                u: e2 * du1 - e1 * du2,
                v: e2 * dv1 - e1 * dv2,
                winding: e1.cross(e2),
                static_tangent_inverse_transpose: static_tangent_inverse_transpose(
                    light.frame,
                    draw,
                ),
            }
        });
        // A represented rear triangle must have consistent authored handedness
        // and outward corner normals. The unchanged derivative fallback can
        // still be selected if the interpolated authored tangent cancels.
        let authored_backface = orient_authored_backface
            && back_facing
            && slope.as_ref().is_some_and(|basis| {
                let hand = tri[0].tangent[3];
                (hand == 1.0 || hand == -1.0)
                    && tri.iter().all(|corner| {
                        let aligned = corner.normal.dot(basis.winding);
                        corner.tangent[3] == hand && aligned.is_finite() && aligned > 0.0
                    })
            });

        // One less on an edge whose pixels belong to the neighbour, so the sign decides.
        let pairs = [(p[1], p[2]), (p[2], p[0]), (p[0], p[1])];
        let mip_plane = (!PLAIN_UNLIT && mip_sampling)
            .then(|| SurfaceMipPlane::new(tri, pairs, surface_secondary));
        let bump_plane = BUMP_MAP.then(|| {
            SurfaceBumpPlane::new(
                tri,
                pairs,
                bump_map.expect("admitted bump triangle binding"),
            )
        });
        let excluded = pairs.map(|(a, b)| i64::from(!inclusive(a, b)));
        let step = pairs.map(|(a, b)| (a[1] - b[1]) * SUBPIXEL);
        let iw = tri.map(|v| 1.0 / v.clip[3]);
        let local_bounds = if LOCAL_LISTS && OPT_LOCAL && local_list_eligible && !flat {
            LocalLightBounds::new(
                tri.map(|v| v.world),
                iw,
                p,
                [width, height],
                columns.len().saturating_mul(rows.len()),
            )
        } else {
            None
        };
        // None = no attempt yet; Some(None) = complete ordinary fallback.
        // Do not classify occluded triangles/bands or prepare twice.
        let mut local_lists = None;
        let depth_plane = RasterDepth::new(tri.map(|v| v.clip), area);
        // Normalizing the three perspective weights independently need not
        // produce an f32 sum of exactly one. Preserve a constant alpha
        // without changing RGB, UVs or the interpolation of varying alpha.
        let [alpha0, alpha1, alpha2] = tri.map(|v| v.color[3]);
        let constant_alpha = (alpha0 == alpha1 && alpha1 == alpha2).then_some(alpha0);
        let center = |pixel: usize| pixel as i64 * SUBPIXEL + SUBPIXEL / 2;
        for y in rows {
            let first = [center(columns.start), center(y)];
            let mut inside: [i64; 3] =
                std::array::from_fn(|i| edge(pairs[i].0, pairs[i].1, first) - excluded[i]);
            let mut row_columns = columns.clone();
            if use_spans {
                let (span, constraints) = scanline_spans::interval(inside, step, columns.len());
                if let Some(work) = span_work {
                    work.classify(constraints);
                }
                if span.is_empty() {
                    continue;
                }
                if let Some(initial) = scanline_spans::advance(inside, step, span.start) {
                    inside = initial;
                    row_columns = columns.start + span.start..columns.start + span.end;
                }
                // Unrepresentable initialization retains the original row.
            }
            // Coverage along a row is one run of pixels, so stop where it ends.
            let mut covered = false;
            for x in row_columns {
                if SCANLINE_SPANS && let Some(work) = span_work {
                    work.candidate();
                }
                let here = inside;
                for (value, step) in inside.iter_mut().zip(step) {
                    *value += step;
                }
                if here[0] | here[1] | here[2] < 0 {
                    if covered {
                        break;
                    }
                    continue;
                }
                covered = true;
                if SCANLINE_SPANS && let Some(work) = span_work {
                    work.covered();
                }
                let e: [f32; 3] = std::array::from_fn(|i| (here[i] + excluded[i]) as f32);
                let depth = depth_plane.at(e);
                let i = self.index(x, y);
                let depth = if DEPTH_OFFSET {
                    // An offset cannot resurrect samples outside the original
                    // half-open geometric depth interval. Test the adjusted
                    // value, not the unadjusted one, against stored depth.
                    if !(0.0..1.0).contains(&depth) {
                        continue;
                    }
                    depth + depth_offset
                } else {
                    depth
                };
                if !(0.0..self.depth[i]).contains(&depth) {
                    continue;
                }
                let w = [e[0] * iw[0], e[1] * iw[1], e[2] * iw[2]];
                let sum = w.iter().sum::<f32>();
                if !sum.is_finite() || sum <= 0.0 {
                    continue;
                }
                if WORLD_CLIP && !world_clip::keeps(plane_distances, w) {
                    continue;
                }
                if WORLD_VOLUME
                    && !volume_distances
                        .as_ref()
                        .expect("world section-volume distances")
                        .keeps(w)
                {
                    continue;
                }
                if DEPTH_ONLY {
                    // Identical coverage and depth admission as plain unlit;
                    // keep every previous HDR lane, including alpha.
                    self.depth[i] = depth;
                    continue;
                }
                let [a, b, c] = w.map(|v| v / sum);
                if PLAIN_UNLIT {
                    // Preserve the original perspective RGB interpolation and
                    // factor multiplication, including signed finite colors.
                    // Opaque, unmasked unlit triangles always write alpha one.
                    let rgb = std::array::from_fn::<_, 3, _>(|k| {
                        let color = tri[0].color[k] * a + tri[1].color[k] * b + tri[2].color[k] * c;
                        draw.material.base_color[k] * color
                    });
                    self.hdr[i] = [rgb[0], rgb[1], rgb[2], 1.0];
                    self.depth[i] = depth;
                    continue;
                }
                let slope = slope
                    .as_ref()
                    .expect("generic triangle has a shading basis");
                let pos = tri[0].world * a + tri[1].world * b + tri[2].world * c;
                let n = if FLAT_SHADING {
                    flat_normal
                } else {
                    tri[0].normal * a + tri[1].normal * b + tri[2].normal * c
                };
                let tang = std::array::from_fn(|k| {
                    tri[0].tangent[k] * a + tri[1].tangent[k] * b + tri[2].tangent[k] * c
                });
                let uv =
                    std::array::from_fn(|k| tri[0].uv[k] * a + tri[1].uv[k] * b + tri[2].uv[k] * c);
                let secondary_uv = if secondary {
                    std::array::from_fn(|k| {
                        tri[0].secondary_uv[k] * a
                            + tri[1].secondary_uv[k] * b
                            + tri[2].secondary_uv[k] * c
                    })
                } else {
                    uv
                };
                let mut vcol = std::array::from_fn(|k| {
                    tri[0].color[k] * a + tri[1].color[k] * b + tri[2].color[k] * c
                });
                if let Some(alpha) = constant_alpha {
                    vcol[3] = alpha;
                }
                let color = if flat {
                    flat_color(&draw.material, uv, vcol)
                } else {
                    let authored_normal = if FLAT_SHADING {
                        Some(n)
                    } else {
                        n.try_normalize()
                    };
                    let local_candidates = if LOCAL_LISTS
                        && let (Some(work), Some(bounds)) = (local_work, local_bounds.as_ref())
                    {
                        local_lists
                            .get_or_insert_with(|| {
                                work.prepare(light.frame, &light.spot_cones, bounds)
                            })
                            .as_ref()
                    } else {
                        None
                    };
                    shade::<
                        OPT_LOCAL,
                        TRACK_LOCAL,
                        SCREEN_REFRACTION,
                        BUMP_MAP,
                        OBJECT_NORMAL_MAP,
                        TOON_GRADIENT,
                        CLEARCOAT_MAPS,
                        SPECULAR_MAPS,
                        SHEEN_MAPS,
                        ANISOTROPY_MAP,
                        CLEARCOAT_NORMAL_MAP,
                        IRIDESCENCE_MAPS,
                        DIFFUSE_ROUGHNESS,
                        IBL_OCCLUSION,
                        CLASSIC_DIRECT,
                        VIEW_DEPTH_FOG,
                        FLAT_SHADING,
                        PUNCTUAL_LIGHTING,
                        LOCAL_LISTS,
                    >(
                        light,
                        draw,
                        pos,
                        authored_normal
                            .or_else(|| slope.winding.try_normalize())
                            .unwrap_or(Vec3::Y),
                        tang,
                        slope,
                        uv,
                        secondary_uv,
                        mip_plane.as_ref().and_then(|plane| {
                            plane.at(std::array::from_fn(|i| here[i] + excluded[i]))
                        }),
                        vcol,
                        screen.map(|snapshot| (snapshot, [x, y], depth)),
                        baked,
                        opacity,
                        bump_plane.as_ref().and_then(|plane| {
                            plane.at(std::array::from_fn(|i| here[i] + excluded[i]))
                        }),
                        object_normal_map,
                        toon_gradient,
                        clearcoat_maps,
                        specular_maps,
                        sheen_maps,
                        anisotropy_map,
                        clearcoat_normal_map,
                        iridescence_maps,
                        diffuse_roughness,
                        classic_direct,
                        view_depth_fog,
                        authored_backface && authored_normal.is_some(),
                        local_candidates,
                        local_work,
                    )
                };
                let Some(mut src) = color else {
                    continue;
                };
                if ADDITIVE_BLEND {
                    // Existing straight RGB and coverage, with no intermediate
                    // HDR clamp and no depth write. A zero-alpha sample is a
                    // complete no-op. The ordinary source-over loop is unchanged.
                    let alpha = src[3].clamp(0.0, 1.0);
                    if alpha == 0.0 {
                        continue;
                    }
                    let dst = self.hdr[i];
                    for k in 0..3 {
                        src[k] = dst[k] + src[k] * alpha;
                    }
                    src[3] = dst[3] + alpha;
                } else if draw.material.transparent() {
                    let alpha = src[3];
                    let dst = self.hdr[i];
                    for k in 0..3 {
                        src[k] = src[k] * alpha + dst[k] * (1.0 - alpha);
                    }
                    src[3] = alpha + dst[3] * (1.0 - alpha);
                } else {
                    // The image of an opaque surface may have holes, the surface has none.
                    src[3] = 1.0;
                    self.depth[i] = depth;
                }
                self.hdr[i] = src;
            }
        }
    }

    fn plot_ndc(&mut self, ndc_x: f32, ndc_y: f32, ndc_z: f32, color: [f32; 4], depth: LineDepth) {
        if !ndc_x.is_finite() || !ndc_y.is_finite() || !(0.0..=1.0).contains(&ndc_z) {
            return;
        }
        let (width, height) = (self.width, self.height);
        let [sx, sy] = raw_point_raster_pixel(ndc_x, ndc_y, [width, height]);
        if sx < 0 || sx as usize >= width || !self.owns(sy) {
            return;
        }
        let idx = self.index(sx as usize, sy as usize);
        if !depth.passes(ndc_z, self.depth[idx]) {
            return;
        }
        let a = color[3].clamp(0.0, 1.0);
        let dst = self.hdr[idx];
        self.hdr[idx] = [
            color[0] * a + dst[0] * (1.0 - a),
            color[1] * a + dst[1] * (1.0 - a),
            color[2] * a + dst[2] * (1.0 - a),
            a + dst[3] * (1.0 - a),
        ];
        if depth.writes() {
            self.depth[idx] = ndc_z;
        }
    }

    fn raster_line(&mut self, a: Corner, b: Corner, depth: LineDepth, mask: Option<RawMask>) {
        let (width, height) = (self.width as f32, self.height as f32);
        let ax = (a.clip[0] / a.clip[3] * 0.5 + 0.5) * width;
        let ay = (0.5 - a.clip[1] / a.clip[3] * 0.5) * height;
        let az = a.clip[2] / a.clip[3];
        let bx = (b.clip[0] / b.clip[3] * 0.5 + 0.5) * width;
        let by = (0.5 - b.clip[1] / b.clip[3] * 0.5) * height;
        let bz = b.clip[2] / b.clip[3];

        let steps = (bx - ax).abs().max((by - ay).abs()).ceil().max(1.0) as usize;
        let (first, last) =
            match line_band_step_range(ay, by, steps, self.top, self.bottom(), self.height) {
                Some(range) if range.is_empty() => return,
                Some(range) => (range.start, range.end - 1),
                None => (0, steps),
            };
        let mut pending: Option<LineSample> = None;
        for s in first..=last {
            #[cfg(test)]
            r106_line_band_tests::visit();
            let t = s as f32 / steps as f32;
            let sx = ax + (bx - ax) * t;
            let sy = ay + (by - ay) * t;
            let px = sx.floor() as isize;
            let py = sy.floor() as isize;
            let pz = az + (bz - az) * t;
            if px < 0 || px as usize >= self.width || !self.owns(py) {
                continue;
            }
            if !(0.0..=1.0).contains(&pz) {
                continue;
            }
            let idx = self.index(px as usize, py as usize);
            if !depth.passes(pz, self.depth[idx]) {
                continue;
            }
            let Some(mut col) = line_color(a, b, t) else {
                continue;
            };
            if let Some(mask) = mask {
                // Keep constant alpha exact even in the equal-W affine
                // path, without changing R27 RGB or varying-alpha arithmetic.
                let vertex_alpha = if a.color[3] == b.color[3] {
                    a.color[3]
                } else {
                    col[3]
                };
                if mask.rejects(vertex_alpha) {
                    continue;
                }
                col[3] = 1.0;
            }
            let sample = LineSample {
                index: idx,
                screen: [sx, sy],
                depth: pz,
                color: col,
            };
            if depth.writes() {
                // Preserve immediate opaque/MASK depth and color writes.
                self.composite_line_sample(sample, depth);
            } else {
                // Finite straight-line DDA samples are monotone in each
                // coordinate, so visits to a pixel are contiguous. Only
                // consider samples that already passed depth and clipping.
                // The pending sample is local to this source segment.
                match pending {
                    Some(previous) if previous.index == idx => {
                        if sample.preferred_to(&previous, [px, py]) {
                            pending = Some(sample);
                        }
                    }
                    Some(previous) => {
                        self.composite_line_sample(previous, depth);
                        pending = Some(sample);
                    }
                    None => pending = Some(sample),
                }
            }
        }
        if let Some(sample) = pending {
            self.composite_line_sample(sample, depth);
        }
    }

    fn composite_line_sample(&mut self, sample: LineSample, depth: LineDepth) {
        let LineSample {
            index: idx,
            depth: pz,
            color: col,
            ..
        } = sample;
        let alpha = col[3].clamp(0.0, 1.0);
        let dst = self.hdr[idx];
        self.hdr[idx] = [
            col[0] * alpha + dst[0] * (1.0 - alpha),
            col[1] * alpha + dst[1] * (1.0 - alpha),
            col[2] * alpha + dst[2] * (1.0 - alpha),
            alpha + dst[3] * (1.0 - alpha),
        ];
        if depth.writes() {
            self.depth[idx] = pz;
        }
    }

    fn draw_splats(&mut self, splats: &[DrawSplat]) {
        let (w, h) = (self.width as f32, self.height as f32);
        for s in splats {
            #[cfg(test)]
            r105_splat_band_tests::visit(s);
            self.draw_splat(s, &SplatFootprint::new(s, w, h));
        }
    }

    fn draw_indexed_splats(&mut self, splats: &[DrawSplat], index: &SplatBandIndex) {
        for &i in &index.bands[self.top / index.band_height] {
            #[cfg(test)]
            r105_splat_band_tests::visit(&splats[i]);
            self.draw_splat(&splats[i], &index.footprints[i]);
        }
    }

    fn draw_splat(&mut self, s: &DrawSplat, footprint: &SplatFootprint) {
        let SplatFootprint {
            cx,
            cy,
            min_x,
            max_x,
            min_y,
            max_y,
        } = *footprint;
        for y in min_y.max(self.top)..max_y.min(self.bottom()) {
            for x in min_x..max_x.min(self.width) {
                let idx = self.index(x, y);
                if s.ndc_z >= self.depth[idx] {
                    continue;
                }
                let dx = (x as f32 + 0.5) - cx;
                let dy = (y as f32 + 0.5) - cy;
                let power = -0.5
                    * (s.conic[0] * dx * dx + 2.0 * s.conic[1] * dx * dy + s.conic[2] * dy * dy);
                if power > 0.0 {
                    continue;
                }
                let alpha = (s.rgba[3] * power.exp()).min(0.99);
                if alpha < 0.004 {
                    continue;
                }
                let dst = self.hdr[idx];
                self.hdr[idx] = [
                    s.rgba[0] * alpha + dst[0] * (1.0 - alpha),
                    s.rgba[1] * alpha + dst[1] * (1.0 - alpha),
                    s.rgba[2] * alpha + dst[2] * (1.0 - alpha),
                    alpha + dst[3] * (1.0 - alpha),
                ];
            }
        }
    }

    fn draw_particles(&mut self, frame: &Frame) {
        let basis = ParticleProjectionBasis::new(frame, self.width, self.height);
        for batch in &frame.particle_batches {
            for p in &batch.instances {
                #[cfg(test)]
                r104_particle_band_tests::visit(frame);
                if let Some(projected) = basis.project(batch, p, frame) {
                    #[cfg(test)]
                    if projected.rows.start.max(self.top) < projected.rows.end.min(self.bottom())
                        && projected.columns.start < projected.columns.end.min(self.width)
                    {
                        r104_particle_band_tests::nonempty(frame);
                    }
                    self.draw_particle(batch, p, &projected);
                }
            }
        }
    }

    fn draw_indexed_particles(&mut self, particles: &ParticleBandIndex<'_>) {
        for &index in &particles.bands[self.top / particles.band_height] {
            let item = &particles.entries[index];
            #[cfg(test)]
            r104_particle_band_tests::visit(particles.frame);
            #[cfg(test)]
            if item.projected.rows.start.max(self.top) < item.projected.rows.end.min(self.bottom())
                && item.projected.columns.start < item.projected.columns.end.min(self.width)
            {
                r104_particle_band_tests::nonempty(particles.frame);
            }
            self.draw_particle(item.batch, item.particle, &item.projected);
        }
    }

    fn draw_particle(
        &mut self,
        batch: &ParticleBatch,
        p: &ParticleInstance,
        projected: &ParticleProjection,
    ) {
        let columns = &projected.columns;
        let rows = &projected.rows;
        let w_u = self.width;
        for y in rows.start.max(self.top)..rows.end.min(self.bottom()) {
            for x in columns.start..columns.end.min(w_u) {
                let idx = self.index(x, y);
                if projected.depth >= self.depth[idx] {
                    continue;
                }
                let ParticleSample { rgb, alpha, .. } = projected.sample(batch, p, x, y);
                if alpha <= 1e-4 {
                    continue;
                }
                let dst = self.hdr[idx];
                if batch.additive {
                    self.hdr[idx] = [
                        dst[0] + rgb[0] * alpha,
                        dst[1] + rgb[1] * alpha,
                        dst[2] + rgb[2] * alpha,
                        dst[3],
                    ];
                } else {
                    self.hdr[idx] = [
                        rgb[0] * alpha + dst[0] * (1.0 - alpha),
                        rgb[1] * alpha + dst[1] * (1.0 - alpha),
                        rgb[2] * alpha + dst[2] * (1.0 - alpha),
                        alpha + dst[3] * (1.0 - alpha),
                    ];
                }
            }
        }
    }
}

struct ParticleProjectionBasis {
    right: Vec3,
    up: Vec3,
    cpu_vp: Mat4,
    width: usize,
    height: usize,
}

impl ParticleProjectionBasis {
    fn new(frame: &Frame, width: usize, height: usize) -> Self {
        let ve = frame.view.elements;
        let has_view = frame.view != Mat4::IDENTITY;
        let right = if has_view {
            Vec3::new(ve[0], ve[4], ve[8])
                .try_normalize()
                .unwrap_or(Vec3::X)
        } else {
            Vec3::X
        };
        let up = if has_view {
            Vec3::new(ve[1], ve[5], ve[9])
                .try_normalize()
                .unwrap_or(Vec3::Y)
        } else {
            Vec3::Y
        };
        let cpu_vp = frame.unjittered_view_projection();
        Self {
            right,
            up,
            cpu_vp,
            width,
            height,
        }
    }

    fn project(
        &self,
        batch: &ParticleBatch,
        p: &ParticleInstance,
        _frame: &Frame,
    ) -> Option<ParticleProjection> {
        let (right, up, cpu_vp) = (self.right, self.up, self.cpu_vp);
        let (w_u, h_u) = (self.width, self.height);
        let (w_f, h_f) = (w_u as f32, h_u as f32);
        let center = Vec3::new(p.position_size[0], p.position_size[1], p.position_size[2]);
        let size = p.position_size[3];
        if size <= 0.0 {
            return None;
        }
        #[cfg(test)]
        r104_particle_band_tests::transform(_frame);
        let ndc_c = cpu_vp.transform_point(center)?;
        if !(0.0..=1.0).contains(&ndc_c.z) {
            return None;
        }
        #[cfg(test)]
        r104_particle_band_tests::transform(_frame);
        let ndc_r = cpu_vp.transform_point(center + right * size)?;
        #[cfg(test)]
        r104_particle_band_tests::transform(_frame);
        let ndc_u = cpu_vp.transform_point(center + up * size)?;
        let cx = (ndc_c.x * 0.5 + 0.5) * w_f;
        let cy = (0.5 - ndc_c.y * 0.5) * h_f;
        let rx = (((ndc_r.x - ndc_c.x) * 0.5 * w_f).abs()).max(1.0);
        let ry = (((ndc_u.y - ndc_c.y) * 0.5 * h_f).abs()).max(1.0);
        let [left, right, top, bottom] = [cx - rx, cx + rx, cy - ry, cy + ry];
        let [columns, rows] = if batch.texture.is_some()
            && [left, right, top, bottom].iter().all(|v| v.is_finite())
        {
            // The old floor/ceil candidate bounds can include centers
            // outside the billboard. Clamping their UVs would extend
            // a textured quad into those exterior pixels.
            [
                textured_particle_center_range(left, right, w_u),
                textured_particle_center_range(top, bottom, h_u),
            ]
        } else {
            // Preserve the prior radial procedural path and legacy
            // nonfinite footprint behavior.
            [
                (left.floor().max(0.0) as usize)..(right.ceil().min(w_f) as usize),
                (top.floor().max(0.0) as usize)..(bottom.ceil().min(h_f) as usize),
            ]
        };
        Some(ParticleProjection {
            center_radius: [cx, cy, rx, ry],
            depth: ndc_c.z,
            columns,
            rows,
        })
    }
}

struct ParticleProjection {
    center_radius: [f32; 4],
    depth: f32,
    columns: std::ops::Range<usize>,
    rows: std::ops::Range<usize>,
}

struct ParticleSample {
    uv: [f32; 2],
    rgb: [f32; 3],
    alpha: f32,
}

impl ParticleProjection {
    #[inline]
    fn sample(
        &self,
        batch: &ParticleBatch,
        p: &ParticleInstance,
        x: usize,
        y: usize,
    ) -> ParticleSample {
        let [cx, cy, rx, ry] = self.center_radius;
        let u = ((x as f32 + 0.5 - (cx - rx)) / (2.0 * rx)).clamp(0.0, 1.0);
        let v = ((y as f32 + 0.5 - (cy - ry)) / (2.0 * ry)).clamp(0.0, 1.0);
        let (rgb, alpha) = if let Some(tex) = &batch.texture {
            let s = tex.sample([u, v]);
            (
                [p.color[0] * s[0], p.color[1] * s[1], p.color[2] * s[2]],
                p.color[3] * s[3],
            )
        } else {
            let dx = u - 0.5;
            let dy = v - 0.5;
            let falloff = (1.0 - (dx * dx + dy * dy) * 4.0).clamp(0.0, 1.0);
            (
                [p.color[0], p.color[1], p.color[2]],
                falloff * falloff * p.color[3],
            )
        };
        ParticleSample {
            uv: [u, v],
            rgb,
            alpha,
        }
    }
}

struct PreparedParticle<'a> {
    batch: &'a ParticleBatch,
    particle: &'a ParticleInstance,
    projected: ParticleProjection,
}

struct ParticleBandIndex<'a> {
    #[cfg(test)]
    frame: &'a Frame,
    entries: Vec<PreparedParticle<'a>>,
    bands: Vec<Vec<usize>>,
    band_height: usize,
}

impl<'a> ParticleBandIndex<'a> {
    // Bound both the projection store and the possibly larger row membership
    // list. Sparse/single-worker, excessively dense or wide-footprint scenes
    // retain the full ordinary path; allocation failure cannot lose pixels.
    const MIN_PARTICLES: usize = 1024;
    const MAX_PARTICLES: usize = 65_536;
    const MAX_BANDS: usize = 4096;
    const MAX_REFERENCES: usize = 262_144;

    fn prepare(frame: &'a Frame, width: usize, height: usize, workers: usize) -> Option<Self> {
        if workers <= 1 {
            return None;
        }
        let n = frame
            .particle_batches
            .iter()
            .try_fold(0usize, |n, batch| n.checked_add(batch.instances.len()))?;
        if !(Self::MIN_PARTICLES..=Self::MAX_PARTICLES).contains(&n) {
            return None;
        }
        let band_height = band_rows(height, workers);
        let count = height.div_ceil(band_height);
        if count <= 1 || count > Self::MAX_BANDS {
            return None;
        }
        let mut entries = Vec::new();
        entries.try_reserve_exact(n).ok()?;
        let mut bands: Vec<Vec<usize>> = Vec::new();
        bands.try_reserve_exact(count).ok()?;
        bands.resize_with(count, Vec::new);
        let basis = ParticleProjectionBasis::new(frame, width, height);
        let mut references = 0usize;
        for batch in &frame.particle_batches {
            for particle in &batch.instances {
                #[cfg(test)]
                r104_particle_band_tests::build(frame);
                let Some(projected) = basis.project(batch, particle, frame) else {
                    continue;
                };
                // Keep unusual nonfinite represented footprints on the
                // unmodified direct path instead of interpreting them here.
                let [cx, cy, rx, ry] = projected.center_radius;
                if ![cx, cy, rx, ry, cx - rx, cx + rx, cy - ry, cy + ry]
                    .iter()
                    .all(|v| v.is_finite())
                {
                    return None;
                }
                let last = projected.rows.end.min(height);
                if projected.columns.start >= projected.columns.end.min(width)
                    || projected.rows.start >= last
                {
                    continue;
                }
                let first_band = projected.rows.start / band_height;
                let last_band = (last - 1) / band_height;
                references = references.checked_add(last_band - first_band + 1)?;
                if references > Self::MAX_REFERENCES {
                    return None;
                }
                let index = entries.len();
                entries.push(PreparedParticle {
                    batch,
                    particle,
                    projected,
                });
                for cell in &mut bands[first_band..=last_band] {
                    cell.try_reserve(1).ok()?;
                    cell.push(index);
                }
            }
        }
        #[cfg(test)]
        r104_particle_band_tests::references(frame, references);
        Some(Self {
            #[cfg(test)]
            frame,
            entries,
            bands,
            band_height,
        })
    }
}

struct DrawSplat {
    ndc_x: f32,
    ndc_y: f32,
    ndc_z: f32,
    sort_depth: f32,
    conic: [f32; 3],
    radius_px: f32,
    rgba: [f32; 4],
}

// Derive the exact previous integer half-open footprint once. The direct
// renderer uses this same arithmetic, including all existing float casts.
#[derive(Clone, Copy)]
struct SplatFootprint {
    cx: f32,
    cy: f32,
    min_x: usize,
    max_x: usize,
    min_y: usize,
    max_y: usize,
}

impl SplatFootprint {
    fn new(s: &DrawSplat, w: f32, h: f32) -> Self {
        let cx = (s.ndc_x * 0.5 + 0.5) * w;
        let cy = (0.5 - s.ndc_y * 0.5) * h;
        Self {
            cx,
            cy,
            min_x: (cx - s.radius_px).floor().max(0.0) as usize,
            max_x: (cx + s.radius_px).ceil().min(w) as usize,
            min_y: (cy - s.radius_px).floor().max(0.0) as usize,
            max_y: (cy + s.radius_px).ceil().min(h) as usize,
        }
    }
}

struct SplatBandIndex {
    footprints: Vec<SplatFootprint>,
    bands: Vec<Vec<usize>>,
    band_height: usize,
}

impl SplatBandIndex {
    const MIN_SPLATS: usize = 1024;
    const MAX_SPLATS: usize = 65_536;
    const MAX_BANDS: usize = 4096;
    const MAX_REFERENCES: usize = 262_144;

    // Only a complete, bounded index may replace the direct renderer. Keep
    // source order (including equal painter-depth ties) within every band.
    fn prepare(splats: &[DrawSplat], width: usize, height: usize, workers: usize) -> Option<Self> {
        if width == 0
            || height == 0
            || workers <= 1
            || !(Self::MIN_SPLATS..=Self::MAX_SPLATS).contains(&splats.len())
        {
            return None;
        }
        let band_height = band_rows(height, workers);
        let count = height.div_ceil(band_height);
        if count <= 1 || count > Self::MAX_BANDS {
            return None;
        }
        let mut footprints = Vec::new();
        footprints.try_reserve_exact(splats.len()).ok()?;
        let mut bands: Vec<Vec<usize>> = Vec::new();
        bands.try_reserve_exact(count).ok()?;
        bands.resize_with(count, Vec::new);
        let (w, h) = (width as f32, height as f32);
        let mut references = 0usize;
        for (i, s) in splats.iter().enumerate() {
            #[cfg(test)]
            r105_splat_band_tests::classify(s);
            let footprint = SplatFootprint::new(s, w, h);
            let (cx, cy, radius) = (footprint.cx, footprint.cy, s.radius_px);
            // Retain original cast/loop behavior for unusual represented
            // nonfinite bounds instead of assuming a finite row footprint.
            if ![
                cx,
                cy,
                radius,
                cx - radius,
                cx + radius,
                cy - radius,
                cy + radius,
            ]
            .iter()
            .all(|x| x.is_finite())
            {
                return None;
            }
            footprints.push(footprint);
            let last = footprint.max_y.min(height);
            if footprint.min_x >= footprint.max_x.min(width) || footprint.min_y >= last {
                continue;
            }
            let first_band = footprint.min_y / band_height;
            let last_band = (last - 1) / band_height;
            references = references.checked_add(last_band - first_band + 1)?;
            if references > Self::MAX_REFERENCES {
                return None;
            }
            for cell in &mut bands[first_band..=last_band] {
                cell.try_reserve(1).ok()?;
                cell.push(i);
                #[cfg(test)]
                r105_splat_band_tests::reference(s);
            }
        }
        Some(Self {
            footprints,
            bands,
            band_height,
        })
    }
}

/// Projects every splat to a screen-space ellipse, sorted back to front.
fn project_splats(frame: &Frame, width: usize, height: usize) -> Vec<DrawSplat> {
    let w = width as f32;
    let h = height as f32;
    let cpu_proj = frame.unjittered_projection_matrix();
    let cpu_vp = frame.unjittered_view_projection();
    let is_persp = extract_perspective(cpu_proj).is_some();
    let ortho_scales = if is_persp {
        None
    } else {
        frame.raw_splat_orthographic_scales()
    };
    let fx = if is_persp {
        cpu_proj.elements[0] * w * 0.5
    } else {
        w * 0.5
    };
    let fy = if is_persp {
        cpu_proj.elements[5] * h * 0.5
    } else {
        h * 0.5
    };
    let mut projected = Vec::new();
    for batch in &frame.splat_batches {
        for s in &batch.splats {
            if s.opacity < 0.004 {
                continue;
            }
            if batch.projected {
                let ndc_z = if is_persp && s.position[2] > 1e-4 {
                    let d = s.position[2];
                    ((-d * cpu_proj.elements[10] + cpu_proj.elements[14]) / d).clamp(0.0, 1.0)
                } else {
                    s.position[2].clamp(0.0, 1.0)
                };
                projected.push(DrawSplat {
                    ndc_x: s.position[0],
                    ndc_y: s.position[1],
                    ndc_z,
                    sort_depth: s.position[2],
                    // Projected conics are Y-up; this raster walks pixel Y downward.
                    // Reflect only the xy term, leaving the raw fallback unchanged.
                    conic: [
                        s.scale_or_conic[0],
                        -s.scale_or_conic[1],
                        s.scale_or_conic[2],
                    ],
                    radius_px: s.radius_px.clamp(1.0, w.max(h)),
                    rgba: [s.color[0], s.color[1], s.color[2], s.opacity],
                });
            } else {
                let local_pos = Vec3::new(s.position[0], s.position[1], s.position[2]);
                let world_pos = batch.model.transform_point(local_pos).unwrap_or(local_pos);
                let Some(ndc) = cpu_vp.transform_point(world_pos) else {
                    continue;
                };
                if !(0.0..=1.0).contains(&ndc.z) {
                    continue;
                }
                // Keep legacy guard-band admission unchanged. Beyond it, the
                // existing capped footprint, not the center alone, can intersect.
                let outside_guard = ndc.x.abs() > 1.3 || ndc.y.abs() > 1.3;
                let intersects = |radius: f32| {
                    // Match SplatFootprint's represented pixel centers. Include
                    // touching bounds conservatively; the raster clips half-open.
                    let cx = (ndc.x * 0.5 + 0.5) * w;
                    let cy = (0.5 - ndc.y * 0.5) * h;
                    radius.is_finite()
                        && cx.is_finite()
                        && cy.is_finite()
                        && cx + radius >= 0.0
                        && cx - radius <= w
                        && cy + radius >= 0.0
                        && cy - radius <= h
                };
                if outside_guard && !intersects(w.max(h)) {
                    continue;
                }
                let view_depth = if is_persp {
                    frame.view.transform_point(world_pos).map_or(1.0, |v| -v.z)
                } else {
                    1.0
                };
                // Keep the existing radius clamp, but not in the painter
                // order: raw perspective and projected splats must compare
                // the same true view-space depths.
                let radius_depth = view_depth.max(0.05);
                let _rot = Quat::new(s.rotation[0], s.rotation[1], s.rotation[2], s.rotation[3]);
                let max_scale = s.scale_or_conic[0]
                    .max(s.scale_or_conic[1])
                    .max(s.scale_or_conic[2])
                    .max(1e-4);
                let (conic, radius_px) = ortho_scales
                    .and_then(|scales| {
                        Frame::raw_splat_orthographic_footprint(
                            scales,
                            [
                                (fx * max_scale) / radius_depth,
                                (fy * max_scale) / radius_depth,
                            ],
                            w.max(h),
                        )
                    })
                    .unwrap_or_else(|| {
                        let var_x = ((fx * max_scale) / radius_depth).powi(2) + 0.3;
                        let var_y = ((fy * max_scale) / radius_depth).powi(2) + 0.3;
                        let det = (var_x * var_y).max(1e-6);
                        let conic = [var_y / det, 0.0, var_x / det];
                        let radius_px = (3.0 * var_x.max(var_y).sqrt()).clamp(1.0, w.max(h));
                        (conic, radius_px)
                    });
                if outside_guard
                    && (!intersects(radius_px)
                        || !conic.iter().all(|v| v.is_finite())
                        || conic[0] <= 0.0
                        || conic[2] <= 0.0)
                {
                    continue;
                }
                projected.push(DrawSplat {
                    ndc_x: ndc.x,
                    ndc_y: ndc.y,
                    ndc_z: ndc.z,
                    sort_depth: if is_persp { view_depth } else { ndc.z },
                    conic,
                    radius_px,
                    rgba: [s.color[0], s.color[1], s.color[2], s.opacity],
                });
            }
        }
    }
    // Back-to-front sort (farther depth first)
    projected.sort_by(|a, b| b.sort_depth.total_cmp(&a.sort_depth));
    projected
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::Arc;
    use tria_geometry::{MeshData, Vertex};
    use tria_scene::{Node, Scene};

    #[test]
    fn perspective_mip_gradient_uses_local_quotient_and_relatives() {
        // Screen triangle (0,0),(32,0),(0,32); at (8,8) barycentric
        // weights are (1/2,1/4,1/4) and clip W=(1,2,4).
        // Analytically, denominator 11/16 and dQ/dx=-1/64,
        // dQ/dy=-3/128 give these four rational quotient derivatives.
        let p = [[0, 0], [32 * SUBPIXEL, 0], [0, 32 * SUBPIXEL]];
        let pairs = [(p[1], p[2]), (p[2], p[0]), (p[0], p[1])];
        let point = [8 * SUBPIXEL; 2];
        let edges = pairs.map(|(a, b)| edge(a, b, point));
        let make = |w, uv, secondary_uv| Corner {
            clip: [0.0, 0.0, 0.0, w],
            uv,
            secondary_uv,
            ..Corner::default()
        };
        let tri = [
            make(1.0, [0.0, 0.0], [1000.0, -500.0]),
            make(2.0, [1.0, 0.0], [1000.0, -498.0]),
            make(4.0, [0.0, 1.0], [997.0, -500.0]),
        ];
        let actual = SurfaceMipPlane::new(tri, pairs, true).at(edges).unwrap();
        let expected = [[13.0 / 484.0, 1.0 / 484.0], [3.0 / 484.0, 7.0 / 484.0]];
        for (g, expected) in actual.primary.into_iter().zip(expected) {
            for (g, expected) in g.into_iter().zip(expected) {
                assert!((g - expected).abs() < 1e-14, "{g} != {expected}");
            }
        }
        for (g, [u, v]) in actual.secondary.into_iter().zip(expected) {
            assert!((g[0] + 3.0 * v).abs() < 1e-14);
            assert!((g[1] - 2.0 * u).abs() < 1e-14);
        }
        let constant = tri.map(|mut v| {
            v.uv = [1e20, -1e20];
            v
        });
        let actual = SurfaceMipPlane::new(constant, pairs, false)
            .at(edges)
            .unwrap();
        assert_eq!(actual.primary, [[0.0; 2]; 2]);
        assert_eq!(actual.secondary, actual.primary);
    }

    #[test]
    fn skinned_inverse_transpose_bounds_and_similarity_fallback() {
        let normal = Vec3::new(1.0, 2.0, 3.0);
        let diagonal = Mat4::from_scale(Vec3::new(2.0, 1.0, 0.5));
        assert_eq!(
            skin_inverse_transpose(diagonal, normal),
            Some(Vec3::new(0.5, 2.0, 6.0))
        );
        // Reflected nonuniform affine block: A^T n' = n, including its sign.
        let reflected = Mat4::from_scale(Vec3::new(-2.0, 1.0, 0.5));
        assert_eq!(
            skin_inverse_transpose(reflected, normal),
            Some(Vec3::new(-0.5, 2.0, 6.0))
        );
        // Independent triangular linear block: A^T n' = n.
        let mut shear = diagonal;
        shear.elements[4] = 1.0;
        assert_eq!(
            skin_inverse_transpose(shear, normal),
            Some(Vec3::new(0.5, 1.5, 6.0))
        );
        let rotation = Mat4::from_cols([
            0.6, 0.8, 0.0, 0.0, -0.8, 0.6, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0,
        ]);
        let mut near_singular = Mat4::IDENTITY;
        near_singular.elements[4] = 1.0;
        near_singular.elements[5] = f32::EPSILON;
        for matrix in [
            Mat4::IDENTITY,
            Mat4::from_scale(Vec3::splat(2.0)),
            Mat4::from_scale(Vec3::new(1.0 + f32::EPSILON, 1.0, 1.0)),
            Mat4::from_translation(Vec3::new(2.0, 3.0, 4.0)),
            rotation,
            Mat4::from_scale(Vec3::new(-2.0, 2.0, 2.0)),
            Mat4::from_scale(Vec3::new(2.0, 1.0, 0.0)),
            near_singular,
            Mat4::from_scale(Vec3::new(f32::INFINITY, 1.0, 0.5)),
            Mat4::from_scale(Vec3::new(f32::MIN_POSITIVE, 2.0, 1.0)),
            Mat4::from_scale(Vec3::new(1e20, 2e20, 4e20)),
        ] {
            assert_eq!(skin_inverse_transpose(matrix, normal), None);
        }
        assert_eq!(skin_inverse_transpose(diagonal, Vec3::ZERO), None);
    }

    #[test]
    fn skinned_tangent_handedness_requires_safe_active_affine_orientation() {
        let reflect = Mat4::from_scale(Vec3::new(-1.0, 1.0, 1.0));
        let mixed_positive = Mat4::from_scale(Vec3::new(-1.0, -1.0, 1.0));
        let mut near_singular = Mat4::IDENTITY;
        near_singular.elements[4] = 1.0;
        near_singular.elements[5] = -f32::EPSILON;
        let mut nonfinite = reflect;
        nonfinite.elements[4] = f32::NAN;
        assert!(skin_reverses_orientation(reflect));
        assert!(skin_reverses_orientation(Mat4::from_scale(Vec3::new(
            -2.0, 1.0, 0.5,
        ))));
        for matrix in [
            Mat4::IDENTITY,
            mixed_positive,
            Mat4::from_scale(Vec3::new(-1.0, 1.0, 0.0)),
            Mat4::from_scale(Vec3::ZERO),
            near_singular,
            nonfinite,
            Mat4::from_scale(Vec3::new(f32::NEG_INFINITY, 1.0, 1.0)),
        ] {
            assert!(!skin_reverses_orientation(matrix));
        }

        // The normalized weights deliberately need not sum to exactly one.
        // The fourth projective source is inactive; activating it must
        // preserve legacy hand, not just inspect the blended matrix's XYZ.
        let mut projective = reflect;
        projective.elements[3] = 0.25;
        let node = Scene::new()
            .add_root(Node::new("skin tangent handedness eligibility"))
            .unwrap();
        let mesh = MeshData::plane(1.0, 1.0).unwrap();
        let count = mesh.vertices().len();
        for (matrix, tangent, expected_hand) in [
            (reflect, [1.0, 0.0, 0.0, 1.0], -1.0_f32),
            (reflect, [1.0, 0.0, 0.0, -1.0], 1.0),
            (reflect, [1.0, 0.0, 0.0, 0.0], 0.0),
            (reflect, [1.0, 0.0, 0.0, -0.0], -0.0),
            (reflect, [0.125, 0.0, 0.0, 1.0], 1.0),
            (projective, [1.0, 0.0, 0.0, 1.0], 1.0),
            (
                Mat4::from_scale(Vec3::new(-1e-12, 1e-12, 1e-12)),
                [1.0, 0.0, 0.0, 1.0],
                1.0,
            ),
            (
                Mat4::from_scale(Vec3::new(-1e20, 1e20, 1e20)),
                [1.0, 0.0, 0.0, 1.0],
                1.0,
            ),
        ] {
            let mesh = Arc::new(
                mesh.clone()
                    .with_tangents(vec![tangent; count])
                    .unwrap()
                    .with_skinning(vec![[0, 1, 2, 3]; count], vec![[2.0, 4.0, 1.0, 0.0]; count])
                    .unwrap(),
            );
            let draw = Draw::new(node, mesh, Arc::new(Material::default()), Mat4::IDENTITY)
                .unwrap()
                .with_skin(0);
            let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
            frame.skin_palettes = vec![crate::SkinPalette::new(vec![
                matrix, matrix, matrix, projective,
            ])];
            for (_, _, tangent) in deform_vertices(&frame, &draw) {
                assert_eq!(tangent[3].to_bits(), expected_hand.to_bits());
            }
        }
    }

    #[test]
    fn skinned_inverse_transpose_uses_active_source_affine_rows() {
        let node = Scene::new()
            .add_root(Node::new("skin affine source"))
            .unwrap();
        let mesh = MeshData::plane(1.0, 1.0).unwrap();
        let count = mesh.vertices().len();
        let mesh = Arc::new(
            mesh.with_tangents(vec![[1.0, 0.0, 0.0, -1.0]; count])
                .unwrap()
                .with_skinning(vec![[0, 1, 2, 3]; count], vec![[2.0, 4.0, 1.0, 0.0]; count])
                .unwrap(),
        );
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
        let affine = Mat4::from_scale(Vec3::new(2.0, 1.0, 0.5));
        let mut projective = affine;
        projective.elements[3] = 0.25;
        let draw = Draw::new(
            node,
            mesh.clone(),
            Arc::new(Material::default()),
            Mat4::IDENTITY,
        )
        .unwrap()
        .with_skin(0);
        let sum = (2.0_f32 / 7.0 + 4.0_f32 / 7.0) + 1.0_f32 / 7.0;
        assert_ne!(sum, 1.0);
        for (matrix, corrected) in [(affine, true), (projective, false)] {
            // The fourth projective slot is inactive. The valid active
            // affine blend must not fail an exact blended-W==1 test.
            frame.skin_palettes = vec![crate::SkinPalette::new(vec![
                matrix, matrix, matrix, projective,
            ])];
            let blended = Mat4::from_cols(matrix.elements.map(|x| x * sum));
            for ((position, normal, tangent), source) in deform_vertices(&frame, &draw)
                .into_iter()
                .zip(mesh.vertices())
            {
                assert_eq!(
                    position,
                    blended
                        .transform_point(source.position)
                        .unwrap_or(source.position)
                );
                assert_eq!(tangent, [2.0 * sum, 0.0, 0.0, -1.0]);
                if corrected {
                    let expected = Vec3::new(
                        source.normal.x / (2.0 * sum),
                        source.normal.y / sum,
                        source.normal.z / (0.5 * sum),
                    );
                    assert!((normal - expected).length() <= 4.0 * f32::EPSILON);
                    assert_ne!(normal, blended.transform_vector(source.normal));
                } else {
                    assert_eq!(normal, blended.transform_vector(source.normal));
                }
            }
        }
    }

    #[test]
    fn mirrored_model_flips_nonzero_tangent_hand_and_preserves_zero_bits() {
        let node = Scene::new().add_root(Node::new("tangent hand")).unwrap();
        let frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.0);
        for (sx, sy, reflected) in [
            (1.0, 1.0, false),
            (-1.0, 1.0, true),
            (1.0, -1.0, true),
            (-1.0, -1.0, false),
        ] {
            let model = Mat4::from_translation(Vec3::Z * 0.25)
                .mul_mat4(Mat4::from_scale(Vec3::new(sx, sy, 1.0)));
            for hand in [1.0_f32, -1.0, 0.25, -0.25, 0.0, -0.0] {
                let mut mesh = MeshData::plane(1.0, 1.0).unwrap();
                let count = mesh.vertices().len();
                mesh.set_tangents(Some(vec![[1.0, 0.0, 0.0, hand]; count]))
                    .unwrap();
                let draw =
                    Draw::new(node, Arc::new(mesh), Arc::new(Material::default()), model).unwrap();
                let screen = ScreenMesh::new(&frame, &draw, Mat4::IDENTITY, [64, 64]).unwrap();
                let expected = if reflected && hand != 0.0 {
                    -hand
                } else {
                    hand
                };
                assert!(screen.corners.iter().all(|c| {
                    c.tangent[..3] == [sx, 0.0, 0.0]
                        && c.tangent[3].to_bits() == expected.to_bits()
                        && c.normal == Vec3::Z
                }));
            }
            let mesh = MeshData::plane(1.0, 1.0).unwrap();
            assert!(mesh.tangents().is_none());
            let draw =
                Draw::new(node, Arc::new(mesh), Arc::new(Material::default()), model).unwrap();
            let screen = ScreenMesh::new(&frame, &draw, Mat4::IDENTITY, [64, 64]).unwrap();
            assert!(screen.corners.iter().all(|c| c.tangent[3].to_bits() == 0));
        }
    }

    #[test]
    fn textured_particle_center_range_preserves_exact_half_open_edges() {
        let half = 0.5_f32;
        assert_eq!(textured_particle_center_range(30.5, 34.5, 64), 30..34);
        assert_eq!(
            textured_particle_center_range(half, half.next_up(), 64),
            0..1
        );
        assert_eq!(
            textured_particle_center_range(half.next_up(), 1.5, 64),
            1..1
        );
        assert_eq!(
            textured_particle_center_range(half.next_down(), half, 64),
            0..0
        );
        assert_eq!(textured_particle_center_range(-1.75, 2.25, 64), 0..2);
        assert_eq!(textured_particle_center_range(61.75, 65.75, 64), 62..64);

        // Independent small-grid oracle: enumerate half-integer pixel centers
        // against each finite quarter-step rectangle, including clipped edges.
        for lower in -8..=32 {
            for upper in lower..=36 {
                let lo = lower as f32 * 0.25;
                let hi = upper as f32 * 0.25;
                let expected: Vec<_> = (0..8)
                    .filter(|&x| {
                        let center = f64::from(x) + 0.5;
                        f64::from(lo) <= center && center < f64::from(hi)
                    })
                    .map(|x| x as usize)
                    .collect();
                let actual: Vec<_> = textured_particle_center_range(lo, hi, 8).collect();
                assert_eq!(actual, expected, "{lo}..{hi}");
            }
        }
    }

    #[test]
    fn textured_particle_center_range_clips_large_finite_bounds() {
        let extent = 1 << 24;
        // Both endpoint integers are odd; subtracting 0.5 in f32 would
        // round down to adjacent even integers at this magnitude.
        assert_eq!(
            textured_particle_center_range((extent - 3) as f32, (extent - 1) as f32, extent,),
            extent - 3..extent - 1
        );
        assert_eq!(
            textured_particle_center_range(-f32::MAX, f32::MAX, 64),
            0..64
        );
        assert_eq!(textured_particle_center_range(-f32::MAX, -1.0, 64), 0..0);
        assert_eq!(
            textured_particle_center_range(f32::MAX, f32::MAX, 64),
            64..64
        );
    }

    #[test]
    fn line_color_preserves_equal_w_bits_and_constant_channels() {
        let make = |w, color| Corner {
            clip: [0., 0., 0., w],
            color,
            ..Corner::default()
        };
        let a = [0.13, 0., 1., 0.4];
        let b = [0.87, 1., 1., 0.8];
        for t in [0_f32, 0.13, 0.5, 0.7, 1.] {
            let old: [f32; 4] = std::array::from_fn(|k| a[k] * (1.0 - t) + b[k] * t);
            let actual = line_color(make(3., a), make(3., b), t).unwrap();
            assert_eq!(actual.map(f32::to_bits), old.map(f32::to_bits));
            let actual = line_color(make(1., a), make(4., b), t).unwrap();
            assert_eq!(actual[2].to_bits(), a[2].to_bits());
        }
        let a = make(f32::from_bits(1), [1., 0., 0.5, 1.]);
        let b = make(f32::MAX, [0., 1., 0.5, 1.]);
        assert_eq!(line_color(a, b, 0.5), Some(a.color));
        assert_eq!(line_color(b, a, 0.5), Some(a.color));
        assert_eq!(line_color(a, b, 0.), Some(a.color));
        assert_eq!(line_color(a, b, 1.), Some(b.color));
        assert!(line_color(make(0., a.color), b, 0.5).is_none());
        assert!(line_color(a, make(f32::INFINITY, b.color), 0.5).is_none());
        assert!(line_color(a, b, f32::NAN).is_none());
    }

    #[test]
    fn raw_mesh_and_debug_line_perspective_rgba_matches_constant_sample() {
        // Actual output routes: ordinary mesh LineList, scene-tested debug, and
        // always-on-top debug. For a unique DDA-covered interior pixel, an
        // independently computed homogeneous color must equal a constant-color
        // line rendered at identical geometry and depth. Include near-only
        // clipping, endpoint reversal, varying alpha, constant, and equal W.
        const SIZE: u32 = 128;
        let eye = Vec3::ZERO;
        let projection = Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1., 1., 16.).unwrap();
        let node = Scene::new().add_root(Node::new("raw line")).unwrap();
        for mode in 0..3 {
            for near_clip in [false, true] {
                for reverse in [false, true] {
                    for varying_alpha in [false, true] {
                        let mut endpoints = if near_clip {
                            [Vec3::new(-0.45, 0., -0.5), Vec3::new(1.6, 0., -4.)]
                        } else {
                            [Vec3::new(-0.6, 0., -1.5), Vec3::new(2.4, 0., -4.)]
                        };
                        let mut colors = [
                            [1., 0., 0.25, if varying_alpha { 0.25 } else { 1. }],
                            [0., 1., 0.25, if varying_alpha { 0.75 } else { 1. }],
                        ];
                        if reverse {
                            endpoints.reverse();
                            colors.reverse();
                        }
                        let render = |ends: [Vec3; 2], colors: [[f32; 4]; 2]| {
                            let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, eye);
                            frame.clear = [0., 0., 0., 1.];
                            frame.post_process.tone_map = ToneMapMode::Linear;
                            if mode == 0 {
                                let vertices = ends.map(|position| Vertex {
                                    position,
                                    normal: Vec3::Z,
                                    uv: [0., 0.],
                                });
                                let mesh = MeshData::from_lines(vertices.to_vec(), vec![0, 1])
                                    .unwrap()
                                    .with_colors(colors.to_vec())
                                    .unwrap();
                                let material = Material {
                                    base_color: [1.; 4],
                                    unlit: true,
                                    blend: varying_alpha,
                                    ..Default::default()
                                };
                                frame.draws.push(
                                    Draw::new(
                                        node,
                                        Arc::new(mesh),
                                        Arc::new(material),
                                        Mat4::IDENTITY,
                                    )
                                    .unwrap(),
                                );
                            } else {
                                frame.debug_lines.push(crate::DebugLineBatch {
                                    vertices: ends
                                        .into_iter()
                                        .zip(colors)
                                        .map(|(position, color)| crate::DebugLineVertex {
                                            position: position.to_array(),
                                            color,
                                        })
                                        .collect(),
                                    depth_test: mode == 1,
                                });
                            }
                            let mut image = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
                            image.render_with_workers(&frame, 1).unwrap();
                            image
                        };
                        let corners = std::array::from_fn(|i| Corner {
                            clip: projection.transform_vec4([
                                endpoints[i].x,
                                endpoints[i].y,
                                endpoints[i].z,
                                1.,
                            ]),
                            color: colors[i],
                            ..Corner::default()
                        });
                        let [a, b] = corners;
                        let (a, b) = clip_segment(a, b).expect("visible near-only segment");
                        let sx = |c: Corner| (c.clip[0] / c.clip[3] * 0.5 + 0.5) * SIZE as f32;
                        let (ax, bx) = (sx(a), sx(b));
                        let steps = (bx - ax).abs().ceil().max(1.) as usize;
                        let px = |s: usize| {
                            (ax + (bx - ax) * (s as f32 / steps as f32)).floor() as usize
                        };
                        // Choose a unique sample near the middle, not a pixel
                        // with two DDA visits (which matters for alpha blending).
                        let step = (steps / 3..2 * steps / 3)
                            .find(|&s| (0..=steps).filter(|&i| px(i) == px(s)).count() == 1)
                            .unwrap();
                        let t = f64::from(step as f32 / steps as f32);
                        let qa = (1. - t) / f64::from(a.clip[3]);
                        let qb = t / f64::from(b.clip[3]);
                        let expected: [f32; 4] = std::array::from_fn(|i| {
                            ((f64::from(a.color[i]) * qa + f64::from(b.color[i]) * qb) / (qa + qb))
                                as f32
                        });
                        let actual = render(endpoints, colors);
                        let control = render(endpoints, [expected; 2]);
                        let index = (SIZE as usize / 2) * SIZE as usize + px(step);
                        assert_eq!(
                            actual.pixels()[index],
                            control.pixels()[index],
                            "mode={mode}, clipped={near_clip}, reversed={reverse}, alpha={varying_alpha}"
                        );
                        assert!(
                            actual
                                .depth()
                                .iter()
                                .zip(control.depth())
                                .all(|(a, b)| a.to_bits() == b.to_bits())
                        );
                    }
                }
            }
        }
    }

    #[test]
    fn perspective_splat_sort_depth_is_not_the_radius_clamp() {
        let projection = Mat4::perspective_rh_zo(1., 1., 0.001, 1.).unwrap();
        let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
        let record = |d: f32| crate::SplatRecord {
            position: [0., 0., -d],
            opacity: 0.5,
            scale_or_conic: [0.001; 3],
            radius_px: 1.0,
            rotation: [0., 0., 0., 1.],
            color: [1., 0., 0., 0.5],
        };
        frame.splat_batches.push(crate::SplatBatch {
            splats: vec![record(0.02), record(0.04)].into(),
            projected: false,
            model: Mat4::IDENTITY,
        });
        let splats = project_splats(&frame, 64, 64);
        assert_eq!(splats.len(), 2);
        assert_eq!(splats[0].sort_depth, 0.04);
        assert_eq!(splats[1].sort_depth, 0.02);
        // Both still use the original .05 radius stabilization.
        assert_eq!(splats[0].radius_px, splats[1].radius_px);
        assert!(splats[0].ndc_z > splats[1].ndc_z);
    }

    #[test]
    fn only_caster_fit_shadow_maps_test_receivers_beyond_far_plane() {
        let mut csm = CpuCsm {
            cascades: vec![CpuCascade {
                split_far: 10.0,
                light_vp: Mat4::IDENTITY,
                texel_size: 0.01,
                resolution: 4,
                depth: vec![0.5; 16],
            }],
            caster_fit: false,
            depth_bias: 0.001,
            normal_bias: 0.0,
        };
        let sample = |csm: &CpuCsm, z: f32| csm.sample_cascade(0, Vec3::Z * z, Vec3::Z, 1.0);
        // True perspective/camera-slice bounds remain strict.
        assert_eq!(sample(&csm, 1.25), 1.0);
        assert_eq!(sample(&csm, 0.75), 0.0);
        csm.caster_fit = true;
        assert_eq!(sample(&csm, 1.25), 0.0);
        assert_eq!(sample(&csm, -0.25), 1.0);
        csm.cascades[0].depth.fill(1.0);
        assert_eq!(sample(&csm, 1.25), 1.0);
    }

    #[test]
    fn small_nonzero_morph_weights_deform_position_normal_and_tangent() {
        let mesh = MeshData::plane(1., 1.).unwrap();
        let count = mesh.vertices().len();
        let mesh = Arc::new(
            mesh.with_tangents(vec![[1., 0., 0., -1.]; count])
                .unwrap()
                .with_morph_targets(vec![tria_geometry::MorphTarget {
                    position_deltas: vec![[4e6, 0., 0.]; count],
                    normal_deltas: vec![[1e6, 0., -1e6]; count],
                    tangent_deltas: vec![[-1e6, 1e6, 0.]; count],
                    ..Default::default()
                }])
                .unwrap(),
        );
        let node = Scene::new().add_root(Node::new("morph streams")).unwrap();
        let frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
        for w in [0., -0., 5e-7, -5e-7, 1e-6, -1e-6, 0.5] {
            let draw = Draw::new(
                node,
                mesh.clone(),
                Arc::new(Material::default()),
                Mat4::IDENTITY,
            )
            .unwrap()
            .with_morph_weights(vec![w]);
            for ((pos, norm, tangent), source) in deform_vertices(&frame, &draw)
                .into_iter()
                .zip(mesh.vertices())
            {
                assert_eq!(pos, source.position + Vec3::new(4e6, 0., 0.) * w);
                assert_eq!(norm, source.normal + Vec3::new(1e6, 0., -1e6) * w);
                assert_eq!(tangent, [1. - 1e6 * w, 1e6 * w, 0., -1.]);
            }
        }
    }

    fn band_grid(n: u32, extent: f32, z: impl Fn(f32, f32) -> f32) -> (Vec<Vertex>, Vec<u32>) {
        let mut vertices = Vec::new();
        let mut indices = Vec::new();
        for j in 0..=n {
            for i in 0..=n {
                let x = (i as f32 / n as f32 * 2. - 1.) * extent;
                let y = (j as f32 / n as f32 * 2. - 1.) * extent;
                vertices.push(Vertex {
                    position: Vec3::new(x, y, z(x, y)),
                    normal: Vec3::Z,
                    uv: [i as f32 / n as f32, j as f32 / n as f32],
                });
            }
        }
        for j in 0..n {
            for i in 0..n {
                let a = j * (n + 1) + i;
                indices.extend([a, a + 1, a + n + 2, a, a + n + 2, a + n + 1]);
            }
        }
        (vertices, indices)
    }

    fn band_draw(frame: &mut Frame, mesh: MeshData, material: Material, selected: bool) {
        let node = Scene::new()
            .add_root(Node::new("band-index fixture"))
            .unwrap();
        frame.draws.push(
            Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY)
                .unwrap()
                .with_selected(selected),
        );
    }

    fn make_band_index(
        frame: &Frame,
        draw: usize,
        size: [usize; 2],
        workers: usize,
        budget: &BandIndexBudget,
    ) -> Option<BandTriangleIndex> {
        let vp = frame.unjittered_view_projection();
        let draw = &frame.draws[draw];
        let mesh = ScreenMesh::new(frame, draw, vp, size).unwrap();
        BandTriangleIndex::new(&mesh, draw, size, workers, budget)
    }

    fn check_worker_parity(frame: &Frame, size: [u32; 2]) {
        let mut oracle = SoftwareFramebuffer::new(size[0], size[1]).unwrap();
        oracle.render_with_workers(frame, 1).unwrap();
        for workers in [0, 2, 4, 8, 17] {
            let mut actual = SoftwareFramebuffer::new(size[0], size[1]).unwrap();
            actual.render_with_workers(frame, workers).unwrap();
            assert_eq!(
                actual.rgba8(),
                oracle.rgba8(),
                "color: size {size:?}, workers {workers}"
            );
            assert!(
                actual
                    .depth()
                    .iter()
                    .zip(oracle.depth())
                    .all(|(a, b)| a.to_bits() == b.to_bits()),
                "depth: size {size:?}, workers {workers}"
            );
        }
    }

    #[test]
    fn row_index_merges_large_fallback_with_small_triangles_in_paint_order() {
        let (mut vertices, mut indices) = band_grid(28, 1., |_, _| 0.5);
        let mut colors = vec![[0.05, 0.8, 0.15, 1.]; vertices.len()];
        // Three large overlapping translucent triangles, interleaved with the
        // grid rather than placed at its beginning/end. Full-screen fallback
        // candidates must be merged by the original primitive ordinal.
        for (i, color) in [[1., 0., 0., 1.], [0., 0., 1., 1.], [1., 1., 0., 1.]]
            .into_iter()
            .enumerate()
        {
            let a = vertices.len() as u32;
            for (x, y) in [(-5., -4.), (5., -4.), (0., 5.)] {
                vertices.push(Vertex {
                    position: Vec3::new(x, y, 0.5),
                    normal: Vec3::Z,
                    uv: [x, y],
                });
                colors.push(color);
            }
            let at = (indices.len() / 3) * (i + 1) / 4 * 3;
            indices.splice(at..at, [a, a + 1, a + 2]);
        }
        let mesh = MeshData::from_vertices(vertices, indices)
            .unwrap()
            .with_colors(colors)
            .unwrap();
        let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
        f.clear = [0., 0., 0., 1.];
        band_draw(
            &mut f,
            mesh,
            Material {
                unlit: true,
                blend: true,
                base_color: [1., 1., 1., 0.35],
                ..Default::default()
            },
            false,
        );
        let size = [79, 129];
        let budget = BandIndexBudget::new();
        let index = make_band_index(&f, 0, size, 8, &budget).expect("dense mixed index");
        assert_eq!(index.fallback.len(), 3);
        let triangles = f.draws[0].mesh.triangle_count();
        assert!(index.reference_count <= BAND_INDEX_MAX_REFS_PER_TRIANGLE * triangles);
        assert!(index.reference_count <= budget.references && index.cells.len() <= budget.cells);
        for i in 0..index.cells.len() {
            let mut visits = Vec::new();
            index.visit((index.first_band + i) * index.band_height, |id| {
                visits.push(id)
            });
            assert!(visits.windows(2).all(|ids| ids[0] < ids[1]));
            for &id in &index.fallback {
                assert!(visits.contains(&(id as usize)));
            }
        }
        let no_refs = BandIndexBudget {
            references: 0,
            cells: budget.cells,
        };
        assert!(make_band_index(&f, 0, size, 8, &no_refs).is_none());
        let no_cells = BandIndexBudget {
            references: budget.references,
            cells: 0,
        };
        assert!(make_band_index(&f, 0, size, 8, &no_cells).is_none());
        assert!(make_band_index(&f, 0, size, 1, &budget).is_none());
        check_worker_parity(&f, size.map(|v| v as u32));
        check_worker_parity(&f, [1, 129]); // odd very thin target
        check_worker_parity(&f, [129, 1]); // one-band bypass
    }

    #[test]
    fn row_index_uses_exact_perspective_clipping_and_selection_geometry() {
        let size = [113, 97];
        let eye = Vec3::Z * 2.;
        let camera =
            tria_camera::PerspectiveCamera::new(eye, Vec3::ZERO, Vec3::Y, 1., 113. / 97., 0.1, 8.)
                .unwrap();
        let mut f = Frame::new_with_camera(
            camera.view_matrix().unwrap(),
            camera.projection_matrix().unwrap(),
            eye,
        );
        // Cross the eye and near planes and extend off both image sides.
        let (vertices, indices) = band_grid(40, 1.2, |x, _| 1.9 + x * 0.5);
        let mesh = MeshData::from_vertices(vertices, indices).unwrap();
        f.post_process.outline_width = 3.;
        let texture = crate::Texture::new(
            2,
            2,
            vec![
                255, 0, 0, 255, 0, 255, 0, 0, 0, 0, 255, 255, 255, 255, 255, 255,
            ],
        )
        .unwrap();
        band_draw(
            &mut f,
            mesh,
            Material {
                unlit: true,
                double_sided: true,
                texture: Some(Arc::new(texture)),
                alpha_cutoff: Some(0.5),
                ..Default::default()
            },
            true,
        );
        assert!(make_band_index(&f, 0, size, 8, &BandIndexBudget::new()).is_some());
        check_worker_parity(&f, size.map(|v| v as u32));
    }

    #[test]
    fn row_index_covers_large_styled_sprite_and_dash_batches() {
        let size = [97, 129];
        let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
        let mut dots = Vec::new();
        let mut colors = Vec::new();
        for y in 0..32 {
            for x in 0..32 {
                dots.push(Vertex {
                    position: Vec3::new(x as f32 / 15.5 - 1., y as f32 / 15.5 - 1., 0.5),
                    normal: Vec3::Z,
                    uv: [0., 0.],
                });
                colors.push([x as f32 / 31., 1. - y as f32 / 31., 0.65, 0.6]);
            }
        }
        let ids = (0..dots.len() as u32).collect();
        let mesh = MeshData::from_points(dots, ids)
            .unwrap()
            .with_colors(colors)
            .unwrap();
        band_draw(
            &mut f,
            mesh,
            Material {
                blend: true,
                point: Some(crate::PointStyle {
                    size: [9., 6.],
                    rotation: 0.3,
                    anchor: [0.1, 0.7],
                    units: crate::SizeUnit::Pixels,
                }),
                ..Default::default()
            },
            false,
        );
        let mut verts = Vec::new();
        let mut ids = Vec::new();
        for i in 0..48 {
            let y = i as f32 / 23.5 - 1.;
            let a = verts.len() as u32;
            verts.push(Vertex {
                position: Vec3::new(-1., y, 0.35),
                normal: Vec3::Z,
                uv: [0., 0.],
            });
            verts.push(Vertex {
                position: Vec3::new(1., y + 0.03, 0.35),
                normal: Vec3::Z,
                uv: [1., 0.],
            });
            ids.extend([a, a + 1]);
        }
        band_draw(
            &mut f,
            MeshData::from_lines(verts, ids).unwrap(),
            Material {
                base_color: [0.9, 0.1, 0.8, 0.5],
                blend: true,
                line: Some(crate::LineStyle {
                    width: 4.0,
                    dash: 0.09,
                    gap: 0.04,
                    ..Default::default()
                }),
                ..Default::default()
            },
            false,
        );
        for i in 0..2 {
            assert!(
                make_band_index(&f, i, size, 8, &BandIndexBudget::new()).is_some(),
                "style {i}"
            );
        }
        check_worker_parity(&f, size.map(|v| v as u32));
    }

    #[test]
    fn row_index_declines_low_poly_and_all_fullscreen_geometry() {
        let size = [256, 256];
        let (vertices, _) = band_grid(1, 1., |_, _| 0.5);
        let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
        let mesh = MeshData::from_vertices(vertices.clone(), vec![0, 1, 3, 0, 3, 2]).unwrap();
        band_draw(&mut f, mesh, Material::default(), false);
        let ids = (0..1280).flat_map(|_| [0, 1, 3]).collect();
        band_draw(
            &mut f,
            MeshData::from_vertices(vertices, ids).unwrap(),
            Material::default(),
            false,
        );
        for i in 0..2 {
            assert!(make_band_index(&f, i, size, 8, &BandIndexBudget::new()).is_none());
        }
    }

    #[test]
    fn row_index_counts_for_release_workloads() {
        // Deterministic work counts of the actual index used by the timing
        // harness; not instrumentation in the hot raster path.
        let size = [512, 512];
        for (name, extent, slope) in [("dense", 1., 0.), ("clipped", 1.4, 0.75)] {
            let (vertices, indices) = band_grid(256, extent, |x, _| 0.5 + slope * x);
            let mesh = MeshData::from_vertices(vertices, indices).unwrap();
            let n = mesh.triangle_count();
            let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.);
            band_draw(
                &mut f,
                mesh,
                Material {
                    unlit: true,
                    ..Default::default()
                },
                false,
            );
            for workers in [2, 4, 8] {
                let ix = make_band_index(&f, 0, size, workers, &BandIndexBudget::new()).unwrap();
                let raster_visits = ix.cells.iter().map(Vec::len).sum::<usize>()
                    + ix.fallback.len() * ix.cells.len();
                let old = n * ix.cells.len();
                let new = n + raster_visits;
                assert!(new * 4 < old || workers == 2);
                assert!(new * 2 < old);
                println!(
                    "{name} workers={workers} bands={} old_scans={old} build_scans={n} indexed_scans={raster_visits} total_scans={new} refs={} fallback={}",
                    ix.cells.len(),
                    ix.reference_count,
                    ix.fallback.len()
                );
            }
        }
    }

    #[test]
    fn stereo_cpu_cascades_contain_actual_frustum_edges() {
        let center =
            tria_camera::PerspectiveCamera::new(Vec3::ZERO, -Vec3::Z, Vec3::Y, 1., 2., 0.1, 20.)
                .unwrap();
        let cfg = CsmSettings {
            max_distance: 20.,
            resolution: 64,
            ..Default::default()
        };
        for convergence in [None, Some(0.16), Some(4.0)] {
            let stereo = tria_camera::StereoCamera::new(center, 0.064, convergence).unwrap();
            for eye in stereo.views() {
                let f =
                    Frame::new_with_camera(eye.view_matrix(), eye.projection_matrix(), eye.eye());
                let csm = CpuCsm::build(&f, cfg, -Vec3::Y, 1);
                for (i, c) in csm.cascades.iter().enumerate() {
                    for x in [-0.99, 0.99] {
                        for y in [-0.99, 0., 0.99] {
                            let r = eye.ray_from_ndc(x, y).unwrap();
                            let z = -0.995 * c.split_far;
                            let world = r.at((z - r.origin().z) / r.direction().z);
                            let light = c.light_vp.transform_point(world).unwrap();
                            assert!(
                                light.x.abs() <= 1.
                                    && light.y.abs() <= 1.
                                    && (0.0..=1.).contains(&light.z),
                                "eye {:?}, convergence {convergence:?}, split {i}, x {x} y {y}: {light:?}",
                                eye.eye()
                            );
                        }
                    }
                }
            }
        }
    }

    #[test]
    fn srgb_table_equals_the_curve() {
        // Every threshold with its neighbours, then a dense walk over all magnitudes.
        let table = EncodeTable::new();
        for first in table.first {
            for bits in first.to_bits().saturating_sub(2)..first.to_bits() + 3 {
                let c = f32::from_bits(bits);
                assert_eq!(encode(c), encode_reference(c), "{c:e}");
            }
        }
        for bits in (0..=1.5_f32.to_bits()).step_by(4099) {
            let c = f32::from_bits(bits);
            assert_eq!(encode(c), encode_reference(c), "{c:e}");
        }
        for c in [-1.0, -0.0, f32::NAN, f32::INFINITY, f32::NEG_INFINITY] {
            assert_eq!(encode(c), encode_reference(c), "{c}");
        }
    }

    #[test]
    fn shared_edges_leave_no_hole_and_no_double_coverage() {
        const SIZE: usize = 61;
        let mut state = 0x6C07_8965_u32;
        let mut unit = || {
            state ^= state << 13;
            state ^= state >> 17;
            state ^= state << 5;
            state as f32 / u32::MAX as f32
        };
        // Half of the blended color on black.
        let glass = Arc::new(Material {
            base_color: [1.0, 1.0, 1.0, 0.5],
            unlit: true,
            double_sided: true,
            ..Default::default()
        });
        let node = Scene::new().add_root(Node::new("sheet")).unwrap();
        for round in 0..400 {
            // A sheet that reaches over the image on all sides, cut again and again at random
            // points. Some corners lie on pixel centers and their grid.
            let mut corners: Vec<[f32; 2]> =
                vec![[-9.0, -9.0], [9.0, -9.0], [9.0, 9.0], [-9.0, 9.0]];
            let mut triangles = vec![[0, 1, 2], [0, 2, 3]];
            for cut in 0..60 {
                let pick = (unit() * 0.999 * triangles.len() as f32) as usize;
                let [a, b, c] = triangles[pick];
                let mut weights = [unit(), unit(), unit()].map(|w| w + 0.2);
                let sum: f32 = weights.iter().sum();
                weights = weights.map(|w| w / sum);
                let mut point = [0, 1].map(|k| {
                    let [a, b, c] = [a, b, c].map(|i| corners[i as usize][k]);
                    a * weights[0] + b * weights[1] + c * weights[2]
                });
                if cut < 4 {
                    // Close to the middle of the image at first.
                    point = [0, 1].map(|_| ((unit() - 0.5) * SIZE as f32).round());
                    point = point.map(|v| v * 2.0 / SIZE as f32);
                    let turn = |i: u32, j: u32| {
                        let [i, j] = [i, j].map(|i| corners[i as usize]);
                        (j[0] - i[0]) * (point[1] - i[1]) - (j[1] - i[1]) * (point[0] - i[0])
                    };
                    if turn(a, b) <= 1e-3 || turn(b, c) <= 1e-3 || turn(c, a) <= 1e-3 {
                        continue;
                    }
                }
                let new = corners.len() as u32;
                corners.push(point);
                triangles[pick] = [a, b, new];
                triangles.extend([[b, c, new], [c, a, new]]);
            }
            let vertices = corners.iter().map(|&[x, y]| Vertex {
                position: Vec3::new(x, y, 0.0),
                normal: Vec3::Z,
                uv: [x, y],
            });
            let indices = triangles.into_iter().flatten().collect();
            let mesh = MeshData::from_vertices(vertices.collect(), indices).unwrap();
            // Flat on the image, or tilted so that the image border and the planes cut it.
            let eye = Vec3::Z * 3.0;
            let (projection, tilt) = if round % 4 == 0 {
                let flat = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.1, 100.0);
                (flat, Quat::IDENTITY)
            } else {
                let axis = Vec3::new(unit() - 0.5, unit() - 0.5, unit() - 0.5);
                let tilt = Quat::from_axis_angle(axis, unit() * 0.9 - 0.45).unwrap();
                (Mat4::perspective_rh_zo(0.7, 1.0, 0.1, 100.0), tilt)
            };
            let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
            let mut frame = Frame::new_with_camera(view, projection.unwrap(), eye);
            frame.clear = [0.0, 0.0, 0.0, 1.0];
            let model = Mat4::from_quat(tilt).unwrap();
            frame.draws = vec![Draw::new(node, Arc::new(mesh), glass.clone(), model).unwrap()];
            let mut image = SoftwareFramebuffer::new(SIZE as u32, SIZE as u32).unwrap();
            image.render_with_workers(&frame, 1).unwrap();
            // Half of white is 188 in sRGB. A hole is 0 and two layers are 225.
            for (i, pixel) in image.pixels().iter().enumerate() {
                let at = (i % SIZE, i / SIZE);
                assert_eq!(pixel[0], 188, "sheet {round}, pixel {at:?}");
            }
        }
    }

    #[test]
    fn bumps_without_tangents_keep_the_proportions_of_the_texture() {
        // U runs twice as fast as V over this triangle.
        let (a, b) = (Vec3::X, Vec3::Y);
        let slope = |du: [f32; 2], dv: [f32; 2]| UvSlope {
            u: b * du[0] - a * du[1],
            v: b * dv[0] - a * dv[1],
            winding: a.cross(b),
            static_tangent_inverse_transpose: None,
        };
        let close = |axes: Option<[Vec3; 2]>, expected: [Vec3; 2]| {
            let axes = axes.unwrap();
            for (axis, expected) in axes.iter().zip(expected) {
                assert!((*axis - expected).length() < 1e-6, "{axes:?}");
            }
        };
        let none = [0.0; 4];
        let stretched = slope([2.0, 0.0], [0.0, -1.0]);
        close(
            surface_tangents(Vec3::Z, none, &stretched),
            [Vec3::X, Vec3::Y * 0.5],
        );
        // The size of the triangle does not matter, mirrored coordinates turn an axis around.
        let tiny = slope([-2e-6, 0.0], [0.0, -1e-6]);
        close(
            surface_tangents(Vec3::Z, none, &tiny),
            [-Vec3::X, Vec3::Y * 0.5],
        );
        // Seen from the back, the normal faces the eye and the axes stay.
        close(
            surface_tangents(-Vec3::Z, none, &stretched),
            [Vec3::X, Vec3::Y * 0.5],
        );
        let missing = slope([0.0; 2], [0.0; 2]);
        assert!(surface_tangents(Vec3::Z, none, &missing).is_none());
        // Tangents of the mesh are unit axes.
        close(
            surface_tangents(Vec3::Z, [3.0, 0.0, 0.0, -1.0], &stretched),
            [Vec3::X, -Vec3::Y],
        );
    }

    #[test]
    fn contracted_static_tangent_restoration_preserves_cancellation_and_degeneracy() {
        let inverse = Mat4::from_scale(Vec3::new(4.0, 0.5, 4.0));
        let legacy = UvSlope {
            u: Vec3::Y * 0.25,
            v: -Vec3::X,
            winding: Vec3::Z,
            static_tangent_inverse_transpose: None,
        };
        let restored = UvSlope {
            static_tangent_inverse_transpose: Some(&inverse),
            ..legacy
        };
        let fallback = surface_tangents(Vec3::Z, [0.0; 4], &legacy).unwrap();
        assert_eq!(fallback, [Vec3::X * 0.25, -Vec3::Y]);
        assert_eq!(
            surface_tangents(Vec3::Z, [0.25, 0.0, 0.0, 1.0], &restored),
            Some([Vec3::X, Vec3::Y])
        );
        assert_eq!(
            surface_tangents(Vec3::Z, [0.25, 0.0, 0.0, -1.0], &restored),
            Some([Vec3::X, -Vec3::Y])
        );
        // Local cancellation at/below the existing strict threshold,
        // an explicit zero tangent and a parallel-to-normal axis.
        for tangent in [
            [0.125, 0.0, 0.0, 1.0],
            [0.0625, 0.0, 0.0, 1.0],
            [0.0, 0.0, 0.0, 1.0],
            [0.0, 0.4, 0.0, 1.0],
            [0.0, 0.0, 0.25, 1.0],
        ] {
            assert_eq!(
                surface_tangents(Vec3::Z, tangent, &restored),
                Some(fallback)
            );
        }
        // Previously accepted high-world branch remains exact even
        // when its source magnitude is smaller than the old threshold.
        let high = [0.0, 0.75, 0.0, -1.0];
        assert_eq!(
            surface_tangents(Vec3::Z, high, &restored),
            surface_tangents(Vec3::Z, high, &legacy)
        );
        let invalid = Mat4::from_scale(Vec3::new(f32::NAN, 1.0, 1.0));
        let huge_inverse = Mat4::from_scale(Vec3::new(1e12, 1.0, 1.0));
        for (matrix, tangent) in [
            (&invalid, [0.25, 0.0, 0.0, 1.0]),
            (&huge_inverse, [1e-11, 0.0, 0.0, 1.0]),
        ] {
            let slope = UvSlope {
                static_tangent_inverse_transpose: Some(matrix),
                ..legacy
            };
            assert_eq!(surface_tangents(Vec3::Z, tangent, &slope), Some(fallback));
        }
    }

    #[test]
    fn unit_to_byte_rounds_like_the_library() {
        for i in 0..=100_000 {
            let v = i as f32 / 99_000.0 - 0.005;
            let expected = (v.clamp(0.0, 1.0) * 255.0).round() as u8;
            assert_eq!(unit_to_byte(v), expected, "{v}");
        }
        assert_eq!(unit_to_byte(f32::NAN), 0);
    }
}

#[cfg(test)]
#[path = "r50_cpu_unlit_tests.rs"]
mod r50_cpu_unlit_tests;

#[cfg(test)]
#[path = "r53_local_light_tests.rs"]
mod r53_local_light_tests;

#[cfg(test)]
#[path = "r98_static_frustum_tests.rs"]
mod r98_static_frustum_tests;

#[cfg(test)]
#[path = "r99_local_light_list_tests.rs"]
mod r99_local_light_list_tests;

#[cfg(test)]
#[path = "r101_static_rest_stream_tests.rs"]
mod r101_static_rest_stream_tests;

#[cfg(test)]
#[path = "r102_medium_band_index_tests.rs"]
mod r102_medium_band_index_tests;

#[cfg(test)]
#[path = "r103_raw_point_band_index_tests.rs"]
mod r103_raw_point_band_index_tests;

#[cfg(test)]
#[path = "r103_point_band_index_safety_tests.rs"]
mod r103_point_band_index_safety_tests;

#[cfg(test)]
#[path = "r104_particle_band_tests.rs"]
mod r104_particle_band_tests;

#[cfg(test)]
#[path = "r104_particle_band_safety_tests.rs"]
mod r104_particle_band_safety_tests;

#[cfg(test)]
#[path = "r105_splat_band_tests.rs"]
mod r105_splat_band_tests;

#[cfg(test)]
#[path = "r105_splat_band_safety_tests.rs"]
mod r105_splat_band_safety_tests;

#[cfg(test)]
#[path = "r106_line_band_tests.rs"]
mod r106_line_band_tests;

#[cfg(test)]
#[path = "r106_line_band_safety_tests.rs"]
mod r106_line_band_safety_tests;

#[cfg(test)]
#[path = "r107_raw_line_primitive_tests.rs"]
mod r107_raw_line_primitive_tests;

#[cfg(test)]
#[path = "r107_raw_line_primitive_safety_tests.rs"]
mod r107_raw_line_primitive_safety_tests;

#[cfg(test)]
#[path = "r110_raw_point_rest_stream_tests.rs"]
mod r110_raw_point_rest_stream_tests;

#[cfg(test)]
#[path = "r111_csm_rest_stream_tests.rs"]
mod r111_csm_rest_stream_tests;

#[cfg(test)]
#[path = "r112_line_clip_tests.rs"]
mod r112_line_clip_tests;

#[cfg(all(test, not(target_arch = "wasm32")))]
#[path = "r113_splat_footprint_tests.rs"]
mod r113_splat_footprint_tests;

#[cfg(test)]
#[path = "r114_raw_point_picker_tests.rs"]
mod r114_raw_point_picker_tests;
