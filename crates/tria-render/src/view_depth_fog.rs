//! Explicit selected native CPU output-domain fog at positive view depth.
use std::fmt;

use tria_geometry::Topology;
use tria_math::Vec3;

use crate::{Draw, Fog, Frame, FrameError, ShadingModel, ToneMapMode, bump_map, refraction};

const MAX_REQUESTS: usize = 256;
const MAX_VERTICES: usize = 1_048_576;
const MAX_INDICES: usize = 3_145_728;
const MAX_COORDINATE: f32 = 65_536.0;
const MAX_DENSITY: f32 = 16.0;

/// Standalone view-depth fog for a selected native CPU surface.
///
/// Both profiles blend the continuous default sRGB drawing-buffer RGB,
/// after the selected surface's ordinary shading and before final byte encoding.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum CpuViewDepthFogProfile {
    /// Smoothstep from no fog at `near` to full fog at `far`.
    Smoothstep {
        /// Finite unit linear RGB fog color.
        color: [f32; 3],
        /// Finite nonnegative view-space distance less than `far`.
        near: f32,
        /// Finite distance no greater than 65,536.
        far: f32,
    },
    /// Exponential-squared falloff based on positive view-space depth.
    Exp2 {
        /// Finite unit linear RGB fog color.
        color: [f32; 3],
        /// Finite density in [0, 16]; either signed zero disables fog.
        density: f32,
    },
}

/// Explicit fog binding to an original draw ordinal, before layer filtering.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CpuDrawViewDepthFog {
    /// Original index in the frame's draw list.
    pub draw_index: usize,
    /// Fog formula replacing the legacy radial fog for this draw only.
    pub profile: CpuViewDepthFogProfile,
}

/// Rejected explicit fog request, surface, frame or ordinary render failure.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuViewDepthFogError {
    /// More than 256 requests.
    TooManyDraws {
        /// Requested count.
        count: usize,
    },
    /// The original draw ordinal does not exist.
    InvalidDraw {
        /// Affected ordinal.
        draw_index: usize,
    },
    /// More than one request targets the same original draw.
    DuplicateDraw {
        /// Repeated ordinal.
        draw_index: usize,
    },
    /// Fog color is outside finite unit linear RGB.
    InvalidColor {
        /// Affected ordinal.
        draw_index: usize,
    },
    /// Smoothstep endpoints are outside the finite ordered profile.
    InvalidRange {
        /// Affected ordinal.
        draw_index: usize,
    },
    /// Exponential-squared density is outside the finite profile.
    InvalidDensity {
        /// Affected ordinal.
        draw_index: usize,
    },
    /// The draw or its selected geometry exceeds the supported surface profile.
    UnsupportedSurface {
        /// Affected ordinal.
        draw_index: usize,
    },
    /// An original vertex has unsupported view depth or represented clip position.
    InvalidDepth {
        /// Affected original ordinal.
        draw_index: usize,
        /// Original mesh vertex index, including unreferenced vertices.
        vertex_index: usize,
    },
    /// The frame is outside the camera, lighting or display profile.
    UnsupportedFrame,
    /// Ordinary frame validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuViewDepthFogError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooManyDraws { count } => write!(f, "view-depth fog supports at most 256 draws, got {count}"),
            Self::InvalidDraw { draw_index } => write!(f, "view-depth fog draw {draw_index} is outside the frame"),
            Self::DuplicateDraw { draw_index } => write!(f, "duplicate view-depth fog for draw {draw_index}"),
            Self::InvalidColor { draw_index } => write!(f, "view-depth fog draw {draw_index} requires finite unit linear RGB"),
            Self::InvalidRange { draw_index } => write!(f, "view-depth fog draw {draw_index} requires finite 0 <= near < far <= 65536"),
            Self::InvalidDensity { draw_index } => write!(f, "view-depth fog draw {draw_index} requires finite density from 0 to 16"),
            Self::UnsupportedSurface { draw_index } => write!(f, "view-depth fog draw {draw_index} requires a bounded static opaque Unlit or Standard triangle surface"),
            Self::InvalidDepth { draw_index, vertex_index } => write!(f, "view-depth fog draw {draw_index} vertex {vertex_index} requires bounded positive in-range view depth and clip coordinates"),
            Self::UnsupportedFrame => f.write_str("view-depth fog requires a coherent unjittered camera, neutral Linear post-processing and bounded directional-only lighting without ambient, shadows or overlays"),
            Self::Frame(source) => write!(f, "view-depth fog: {source}"),
        }
    }
}

impl std::error::Error for CpuViewDepthFogError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuViewDepthFogError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

#[derive(Clone, Copy)]
enum Falloff {
    Smoothstep { near: f64, span: f64 },
    Exp2 { density: f64 },
}

pub(crate) struct PreparedViewDepthFog {
    draw_index: usize,
    color: [f32; 3],
    encoded_color: [f64; 3],
    falloff: Falloff,
    negative_view_z: [f64; 4],
}

// The continuous transfer functions are deliberately not the byte lookup:
// fog mixes display-domain RGB before the ordinary final quantization.
fn srgb_encode(v: f64) -> f64 {
    if v <= 0.003_130_8 {
        12.92 * v
    } else {
        1.055 * v.powf(1.0 / 2.4) - 0.055
    }
}

fn srgb_decode(v: f64) -> f64 {
    if v <= 0.040_45 {
        v / 12.92
    } else {
        ((v + 0.055) / 1.055).powf(2.4)
    }
}

fn view_depth(row: [f64; 4], world: Vec3) -> f64 {
    row[0] * f64::from(world.x) + row[1] * f64::from(world.y) + row[2] * f64::from(world.z) + row[3]
}

impl PreparedViewDepthFog {
    pub(crate) fn apply(&self, surface: [f32; 3], world: Vec3) -> [f32; 3] {
        let factor = match self.falloff {
            Falloff::Smoothstep { near, span } => {
                let depth = view_depth(self.negative_view_z, world);
                let t = ((depth - near) / span).clamp(0.0, 1.0);
                t * t * (3.0 - 2.0 * t)
            }
            Falloff::Exp2 { density } => {
                if density == 0.0 {
                    return surface;
                }
                let depth = view_depth(self.negative_view_z, world);
                -(-(density * depth).powi(2)).exp_m1()
            }
        };
        // Neutral and saturated factors take literal linear endpoints.
        // In particular, a selected zero density does not fall back to
        // the frame's separate legacy radial fog.
        if factor == 0.0 {
            return surface;
        }
        if factor == 1.0 {
            return self.color;
        }
        std::array::from_fn(|i| {
            let encoded = srgb_encode(f64::from(surface[i]));
            // Never clamp HDR surface radiance before the display-domain mix.
            srgb_decode(encoded * (1.0 - factor) + self.encoded_color[i] * factor) as f32
        })
    }
}

fn unit_color(color: [f32; 3]) -> bool {
    color.into_iter().all(|v| (0.0..=1.0).contains(&v))
}

fn valid_range(near: f32, far: f32) -> bool {
    (0.0..=MAX_COORDINATE).contains(&near) && (0.0..=MAX_COORDINATE).contains(&far) && near < far
}

fn valid_density(density: f32) -> bool {
    (0.0..=MAX_DENSITY).contains(&density)
}

fn valid_global_fog(fog: Fog) -> bool {
    match fog {
        Fog::None => true,
        Fog::Linear { color, near, far } => unit_color(color) && valid_range(near, far),
        Fog::Exp { color, density } | Fog::Exp2 { color, density } => {
            unit_color(color) && valid_density(density)
        }
    }
}

fn bounded(v: f32) -> bool {
    (-MAX_COORDINATE..=MAX_COORDINATE).contains(&v)
}

fn bounded_vec(v: Vec3) -> bool {
    [v.x, v.y, v.z].into_iter().all(bounded)
}

fn bounded_radiance(rgb: [f32; 3]) -> bool {
    rgb.into_iter().all(|v| (0.0..=64.0).contains(&v))
}

fn supported_frame(frame: &Frame) -> bool {
    let p = &frame.post_process;
    let projection = frame.unjittered_projection_matrix().elements;
    refraction::canonical_camera(frame)
        && projection[0] > 0.0
        && projection[5] > 0.0
        && projection.into_iter().all(bounded)
        && frame.view.elements.into_iter().all(bounded)
        && bounded_vec(frame.eye)
        && p.tone_map == ToneMapMode::Linear
        && p.exposure == 1.0
        && !p.bloom_enabled
        && !p.ssao_enabled
        && !p.taa_enabled
        && !p.ssr_enabled
        && !p.volumetric_fog_enabled
        && !p.dof_enabled
        && !p.motion_blur_enabled
        && !p.fxaa_enabled
        && p.vignette == 0.0
        && p.chromatic_aberration == 0.0
        && p.film_grain == 0.0
        && !frame.has_outline()
        && frame.clear[3] == 1.0
        && frame.csm.is_none()
        && frame.lights.spot_shadows.is_empty()
        && frame.lights.point_shadows.is_empty()
        && frame.shadow_casters.is_empty()
        && frame.debug_lines.is_empty()
        && frame.particle_batches.is_empty()
        && frame.splat_batches.is_empty()
        && frame.ambient == [0.0; 3]
        && frame.lights.hemisphere.is_none()
        && frame.lights.environment.is_none()
        && frame.environment.is_none()
        && frame.lights.points.is_empty()
        && frame.lights.spots.is_empty()
        && frame.lights.rects.is_empty()
        && frame.lights.directionals.len() <= 4
        && frame
            .lights
            .directionals
            .iter()
            .all(|light| bounded_radiance(light.radiance()))
        // Presence activates the actual ordinary CPU sun fields.
        && (frame.lights.sun.is_none() || bounded_radiance(frame.sun.color))
        && valid_global_fog(frame.lights.fog)
}

fn supported_surface(draw: &Draw) -> bool {
    let m = &draw.material;
    draw.mesh.topology() == Topology::TriangleList
        && matches!(
            m.effective_shading_model(),
            ShadingModel::Unlit | ShadingModel::Standard
        )
        && !m.transparent()
        && m.base_color[3] == 1.0
        && m.alpha_cutoff.is_none()
        && !m.double_sided
        && m.transmission == 0.0
        && m.anisotropy == 0.0
        && m.clearcoat == 0.0
        && m.sheen_color == [0.0; 3]
        && m.iridescence == 0.0
        && m.effective_ior() <= 4.0
        && unit_color(m.specular_color)
        && bounded_radiance(m.emissive.map(|v| v * m.emissive_strength))
        && m.texture.is_none()
        && m.normal_texture.is_none()
        && m.metallic_roughness_texture.is_none()
        && m.occlusion_texture.is_none()
        && m.emissive_texture.is_none()
        && m.matcap_texture.is_none()
        && !draw.selected
        && !draw.shadows.cast
        && draw.skin_index.is_none()
        && draw.mesh.joints().is_none()
        && draw.mesh.weights().is_none()
        && draw.morph_weights.is_empty()
        && draw.mesh.morph_targets().is_empty()
        && draw.mesh.colors().is_none_or(|colors| {
            colors
                .iter()
                .all(|c| c[3] == 1.0 && c[..3].iter().all(|v| (0.0..=1.0).contains(v)))
        })
        && bump_map::positive_static_model(draw)
        && draw.model.elements.into_iter().all(bounded)
        && draw.normal.elements.into_iter().all(bounded)
}

fn represented_normal(draw: &Draw, source: Vec3) -> Option<Vec3> {
    let n = draw.normal.transform_vector(source);
    if !(1.0e-12..=1.0e12).contains(&n.length_squared()) {
        return None;
    }
    n.try_normalize()
}

fn validate_chart(
    frame: &Frame,
    draw: &Draw,
    draw_index: usize,
    row: [f64; 4],
) -> Result<(), CpuViewDepthFogError> {
    use CpuViewDepthFogError as Error;
    let vertices = draw.mesh.vertices();
    let vp = frame.unjittered_view_projection();
    let lit = !draw.material.is_unlit();
    // The generic raster basis evaluates the normal-UV transform even when
    // no texture samples it. Bound this ordinary intermediate too.
    let uv_transform = draw.material.normal_uv;
    if !uv_transform
        .scale
        .into_iter()
        .chain(uv_transform.offset)
        .all(bounded)
    {
        return Err(Error::UnsupportedSurface { draw_index });
    }
    for (vertex_index, v) in vertices.iter().enumerate() {
        if !bounded_vec(v.position)
            || !bounded_vec(v.normal)
            || !bounded_vec(draw.normal.transform_vector(v.normal))
            || (lit && represented_normal(draw, v.normal).is_none())
            || !v.uv.into_iter().all(bounded)
            || !uv_transform.apply(v.uv).into_iter().all(bounded)
        {
            return Err(Error::UnsupportedSurface { draw_index });
        }
        if let Some(tangents) = draw.mesh.tangents() {
            let t = tangents[vertex_index];
            if !t.into_iter().all(bounded)
                || !bounded_vec(draw.model.transform_vector(Vec3::new(t[0], t[1], t[2])))
            {
                return Err(Error::UnsupportedSurface { draw_index });
            }
        }
        let invalid_depth = Error::InvalidDepth {
            draw_index,
            vertex_index,
        };
        let Some(p) = draw.model.transform_point(v.position) else {
            return Err(invalid_depth);
        };
        let depth = view_depth(row, p);
        let clip = vp.transform_vec4([p.x, p.y, p.z, 1.0]);
        if !bounded_vec(p)
            || !depth.is_finite()
            || depth <= 0.0
            || depth > f64::from(MAX_COORDINATE)
            || !clip.into_iter().all(bounded)
            || clip[3] < 1.0e-6
            || !(0.0..=clip[3]).contains(&clip[2])
        {
            return Err(invalid_depth);
        }
    }
    if lit {
        // Preserve the ordinary authored interpolation without a competing
        // normal fallback on a cancelling chart.
        for tri in draw.mesh.indices().as_chunks::<3>().0 {
            let [Some(a), Some(b), Some(c)] =
                tri.map(|i| represented_normal(draw, vertices[i as usize].normal))
            else {
                return Err(Error::UnsupportedSurface { draw_index });
            };
            if [a.dot(b), a.dot(c), b.dot(c)]
                .into_iter()
                .any(|v| v <= 1.0 / 1024.0)
            {
                return Err(Error::UnsupportedSurface { draw_index });
            }
        }
    }
    Ok(())
}

pub(crate) fn prepare(
    frame: &Frame,
    requests: &[CpuDrawViewDepthFog],
) -> Result<Vec<PreparedViewDepthFog>, CpuViewDepthFogError> {
    use CpuViewDepthFogError as Error;
    if requests.len() > MAX_REQUESTS {
        return Err(Error::TooManyDraws {
            count: requests.len(),
        });
    }
    if !supported_frame(frame) {
        return Err(Error::UnsupportedFrame);
    }
    let view = frame.view.elements;
    let row = [view[2], view[6], view[10], view[14]].map(|v| -f64::from(v));
    let mut prepared = Vec::new();
    prepared
        .try_reserve_exact(requests.len())
        .map_err(|_| FrameError::Size)?;
    let mut vertices = 0_usize;
    let mut indices = 0_usize;
    // Original ordinals, including layer-hidden and neutral requests, all
    // complete admission before the existing framebuffer begins rendering.
    for &request in requests {
        let draw_index = request.draw_index;
        let draw = frame
            .draws
            .get(draw_index)
            .ok_or(Error::InvalidDraw { draw_index })?;
        let (color, falloff) = match request.profile {
            CpuViewDepthFogProfile::Smoothstep { color, near, far } => {
                if !unit_color(color) {
                    return Err(Error::InvalidColor { draw_index });
                }
                if !valid_range(near, far) {
                    return Err(Error::InvalidRange { draw_index });
                }
                (
                    color,
                    Falloff::Smoothstep {
                        near: f64::from(near),
                        span: f64::from(far) - f64::from(near),
                    },
                )
            }
            CpuViewDepthFogProfile::Exp2 { color, density } => {
                if !unit_color(color) {
                    return Err(Error::InvalidColor { draw_index });
                }
                if !valid_density(density) {
                    return Err(Error::InvalidDensity { draw_index });
                }
                (
                    color,
                    Falloff::Exp2 {
                        density: f64::from(density),
                    },
                )
            }
        };
        vertices = vertices
            .checked_add(draw.mesh.vertices().len())
            .ok_or(FrameError::Size)?;
        indices = indices
            .checked_add(draw.mesh.indices().len())
            .ok_or(FrameError::Size)?;
        if vertices > MAX_VERTICES || indices > MAX_INDICES || !supported_surface(draw) {
            return Err(Error::UnsupportedSurface { draw_index });
        }
        validate_chart(frame, draw, draw_index, row)?;
        prepared.push(PreparedViewDepthFog {
            draw_index,
            color,
            encoded_color: color.map(|v| srgb_encode(f64::from(v))),
            falloff,
            negative_view_z: row,
        });
    }
    prepared.sort_unstable_by_key(|binding| binding.draw_index);
    if let Some(pair) = prepared
        .windows(2)
        .find(|p| p[0].draw_index == p[1].draw_index)
    {
        return Err(Error::DuplicateDraw {
            draw_index: pair[0].draw_index,
        });
    }
    Ok(prepared)
}

pub(crate) fn for_draw(
    prepared: &[PreparedViewDepthFog],
    draw_index: usize,
) -> Option<&PreparedViewDepthFog> {
    prepared
        .binary_search_by_key(&draw_index, |binding| binding.draw_index)
        .ok()
        .map(|i| &prepared[i])
}
