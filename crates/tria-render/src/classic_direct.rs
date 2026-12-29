//! Explicit Lambert and normalized Blinn–Phong for bounded native CPU direct lighting.
use std::{f64::consts::PI, fmt};

use tria_geometry::Topology;
use tria_math::Vec3;

use crate::{Draw, Frame, FrameError, ShadingModel, bump_map};

/// Classic direct-lighting equation for a selected ordinary authored surface.
///
/// This is a standalone CPU render option, not a persisted material model.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum CpuClassicDirectProfile {
    /// Lambert diffuse, without a specular lobe.
    Lambert,
    /// Lambert diffuse plus normalized Blinn–Phong specular.
    BlinnPhong {
        /// Linear RGB specular F0, each channel in [0, 1].
        specular_color: [f32; 3],
        /// Finite highlight exponent in [1, 128].
        shininess: f32,
        /// Finite specular multiplier in [0, 1]; signed zero is Lambert.
        specular_strength: f32,
    },
}

/// Explicit classic direct-lighting request for one original CPU draw ordinal.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CpuDrawClassicDirectLighting {
    /// Original index in the frame's draw list, before filtering or batching.
    pub draw_index: usize,
    /// Standalone direct-lighting equation.
    pub profile: CpuClassicDirectProfile,
}

/// Rejected classic direct-lighting request, surface, frame or rendering failure.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuClassicDirectError {
    /// More than 256 requests.
    TooManyDraws {
        /// Requested ordinal count.
        count: usize,
    },
    /// An ordinal does not exist in the original frame.
    InvalidDraw {
        /// Rejected ordinal.
        draw_index: usize,
    },
    /// Multiple requests refer to the same original draw.
    DuplicateDraw {
        /// Repeated ordinal.
        draw_index: usize,
    },
    /// Specular F0 is not finite unit linear RGB.
    InvalidSpecularColor {
        /// Affected original ordinal.
        draw_index: usize,
    },
    /// Specular strength is outside the finite unit interval.
    InvalidSpecularStrength {
        /// Affected original ordinal.
        draw_index: usize,
    },
    /// Shininess is outside the finite interval [1, 128].
    InvalidShininess {
        /// Affected original ordinal.
        draw_index: usize,
    },
    /// The requested surface is outside the supported static opaque profile.
    UnsupportedSurface {
        /// Affected original ordinal.
        draw_index: usize,
    },
    /// An original vertex normal cannot provide a bounded represented direction.
    InvalidNormal {
        /// Affected original ordinal.
        draw_index: usize,
        /// Original mesh vertex index, including unreferenced vertices.
        vertex_index: usize,
    },
    /// The frame is outside the supported directional-only lighting profile.
    UnsupportedFrame,
    /// Ordinary frame validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuClassicDirectError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooManyDraws { count } => write!(f, "classic direct lighting supports at most 256 draws, got {count}"),
            Self::InvalidDraw { draw_index } => write!(f, "classic direct-lighting draw {draw_index} is outside the frame"),
            Self::DuplicateDraw { draw_index } => write!(f, "duplicate classic direct lighting for draw {draw_index}"),
            Self::InvalidSpecularColor { draw_index } => write!(f, "classic direct-lighting draw {draw_index} requires finite unit linear RGB specular color"),
            Self::InvalidSpecularStrength { draw_index } => write!(f, "classic direct-lighting draw {draw_index} requires finite specular strength from 0 to 1"),
            Self::InvalidShininess { draw_index } => write!(f, "classic direct-lighting draw {draw_index} requires finite shininess from 1 to 128"),
            Self::UnsupportedSurface { draw_index } => write!(f, "classic direct-lighting draw {draw_index} requires a supported static opaque Standard triangle surface and normal chart"),
            Self::InvalidNormal { draw_index, vertex_index } => write!(f, "classic direct-lighting draw {draw_index} vertex {vertex_index} requires a bounded nonzero normal"),
            Self::UnsupportedFrame => f.write_str("classic direct lighting requires an unjittered camera, neutral Linear post-processing and bounded directional-only lighting without ambient, shadows or overlays"),
            Self::Frame(source) => write!(f, "classic direct lighting: {source}"),
        }
    }
}

impl std::error::Error for CpuClassicDirectError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuClassicDirectError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

#[derive(Clone, Copy)]
pub(crate) struct PreparedClassicDirect(CpuDrawClassicDirectLighting);

fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a.into_iter().zip(b).map(|(a, b)| a * b).sum()
}

// Inputs from the ordinary fragment normal, view ray and prepared directional
// lights are finite unit vectors. Widen and normalize their represented values
// before evaluating the classic equations; this does not change the raster basis.
fn wide_unit(v: Vec3) -> [f64; 3] {
    let a = [v.x, v.y, v.z].map(f64::from);
    let length = dot(a, a).sqrt();
    a.map(|x| x / length)
}

impl PreparedClassicDirect {
    fn draw_index(self) -> usize {
        self.0.draw_index
    }

    pub(crate) fn shade(
        self,
        base: [f32; 4],
        normal: Vec3,
        view: Vec3,
        sun: Option<(Vec3, [f32; 3])>,
        directionals: &[(Vec3, [f32; 3])],
    ) -> [f32; 4] {
        let n = wide_unit(normal);
        let v = wide_unit(view);
        let diffuse = [base[0], base[1], base[2]].map(|x| f64::from(x) / PI);
        let mut linear = [0.0; 3];
        let mut add_light = |direction: Vec3, radiance: [f32; 3]| {
            let l = wide_unit(direction);
            let nl = dot(n, l).clamp(0.0, 1.0);
            if nl == 0.0 {
                return;
            }
            // Classic Lambert diffuse has no PBR Fresnel-reduction factor.
            let mut brdf = diffuse;
            if let CpuClassicDirectProfile::BlinnPhong {
                specular_color,
                shininess,
                specular_strength,
            } = self.0.profile
                && specular_strength != 0.0
            {
                let half = std::array::from_fn(|i| l[i] + v[i]);
                let length = dot(half, half).sqrt();
                // An exactly undefined half direction contributes no
                // highlight; the valid Lambert part remains.
                if length > 0.0 {
                    let h = half.map(|x| x / length);
                    let nh = dot(n, h).clamp(0.0, 1.0);
                    let vh = dot(v, h).clamp(0.0, 1.0);
                    let exponent = f64::from(shininess);
                    let fresnel = ((-5.55473 * vh - 6.98316) * vh).exp2();
                    let distribution = (exponent * 0.5 + 1.0) * nh.powf(exponent) / PI;
                    // r188 classic Schlick F90=1 and implicit G=1/4.
                    for (b, color) in brdf.iter_mut().zip(specular_color) {
                        let f = f64::from(color) * (1.0 - fresnel) + fresnel;
                        *b += f64::from(specular_strength) * f * 0.25 * distribution;
                    }
                }
            }
            for ((out, radiance), brdf) in linear.iter_mut().zip(radiance).zip(brdf) {
                *out += f64::from(radiance) * nl * brdf;
            }
        };
        if let Some((direction, radiance)) = sun {
            add_light(direction, radiance);
        }
        for &(direction, radiance) in directionals {
            add_light(direction, radiance);
        }
        [
            linear[0] as f32,
            linear[1] as f32,
            linear[2] as f32,
            base[3],
        ]
    }
}

fn bounded_radiance(rgb: [f32; 3]) -> bool {
    rgb.into_iter().all(|v| (0.0..=64.0).contains(&v))
}

fn supported_frame(frame: &Frame) -> bool {
    bump_map::supported_frame(frame)
        && frame.ambient == [0.0; 3]
        && frame.lights.hemisphere.is_none()
        && frame.lights.environment.is_none()
        && frame.environment.is_none()
        && frame.lights.points.is_empty()
        && frame.lights.spots.is_empty()
        && frame.lights.rects.is_empty()
        && frame.shadow_casters.is_empty()
        && frame.lights.directionals.len() <= 4
        && frame
            .lights
            .directionals
            .iter()
            .all(|light| bounded_radiance(light.radiance()))
        // Presence activates the ordinary CPU sun; its actual fields are
        // frame.sun rather than the optional rig's stored value.
        && (frame.lights.sun.is_none() || bounded_radiance(frame.sun.color))
}

fn supported_surface(draw: &Draw) -> bool {
    let m = &draw.material;
    draw.mesh.topology() == Topology::TriangleList
        && !m.unlit
        && m.shading_model == ShadingModel::Standard
        && !m.transparent()
        && m.base_color[3] == 1.0
        && m.alpha_cutoff.is_none()
        && !m.double_sided
        && m.metallic == 0.0
        && m.transmission == 0.0
        && m.anisotropy == 0.0
        && m.clearcoat == 0.0
        && m.sheen_color == [0.0; 3]
        && m.iridescence == 0.0
        && m.emissive == [0.0; 3]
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
}

fn represented_normal(draw: &Draw, source: Vec3) -> Option<Vec3> {
    if !source.is_finite() || source == Vec3::ZERO {
        return None;
    }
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
) -> Result<(), CpuClassicDirectError> {
    use CpuClassicDirectError as Error;
    let vertices = draw.mesh.vertices();
    let vp = frame.unjittered_view_projection();
    for (vertex_index, v) in vertices.iter().enumerate() {
        if represented_normal(draw, v.normal).is_none() {
            return Err(Error::InvalidNormal {
                draw_index,
                vertex_index,
            });
        }
        // Preflight exactly the represented static world/clip values used
        // by ScreenMesh, including hidden and unreferenced vertices.
        let Some(p) = draw.model.transform_point(v.position) else {
            return Err(Error::UnsupportedSurface { draw_index });
        };
        if !vp
            .transform_vec4([p.x, p.y, p.z, 1.0])
            .into_iter()
            .all(f32::is_finite)
        {
            return Err(Error::UnsupportedSurface { draw_index });
        }
    }
    // Positive clipping and perspective weights preserve a common normal
    // hemisphere. Reject opposed charts rather than using the winding as a
    // substitute for cancelled authored normals.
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
    Ok(())
}

pub(crate) fn prepare(
    frame: &Frame,
    requests: &[CpuDrawClassicDirectLighting],
) -> Result<Vec<PreparedClassicDirect>, CpuClassicDirectError> {
    use CpuClassicDirectError as Error;
    if requests.len() > 256 {
        return Err(Error::TooManyDraws {
            count: requests.len(),
        });
    }
    if !supported_frame(frame) {
        return Err(Error::UnsupportedFrame);
    }
    let mut prepared = Vec::new();
    prepared
        .try_reserve_exact(requests.len())
        .map_err(|_| FrameError::Size)?;
    // Validate each original ordinal even if layer-filtered, or its specular
    // strength is signed zero. Never mutate the caller's frame or material.
    for &request in requests {
        let draw_index = request.draw_index;
        let draw = frame
            .draws
            .get(draw_index)
            .ok_or(Error::InvalidDraw { draw_index })?;
        if let CpuClassicDirectProfile::BlinnPhong {
            specular_color,
            shininess,
            specular_strength,
        } = request.profile
        {
            if !specular_color.into_iter().all(|v| (0.0..=1.0).contains(&v)) {
                return Err(Error::InvalidSpecularColor { draw_index });
            }
            if !(0.0..=1.0).contains(&specular_strength) {
                return Err(Error::InvalidSpecularStrength { draw_index });
            }
            if !(1.0..=128.0).contains(&shininess) {
                return Err(Error::InvalidShininess { draw_index });
            }
        }
        if !supported_surface(draw) {
            return Err(Error::UnsupportedSurface { draw_index });
        }
        validate_chart(frame, draw, draw_index)?;
        prepared.push(PreparedClassicDirect(request));
    }
    prepared.sort_unstable_by_key(|binding| binding.draw_index());
    if let Some(pair) = prepared
        .windows(2)
        .find(|p| p[0].draw_index() == p[1].draw_index())
    {
        return Err(Error::DuplicateDraw {
            draw_index: pair[0].draw_index(),
        });
    }
    Ok(prepared)
}

pub(crate) fn for_draw(
    prepared: &[PreparedClassicDirect],
    draw_index: usize,
) -> Option<PreparedClassicDirect> {
    prepared
        .binary_search_by_key(&draw_index, |binding| binding.draw_index())
        .ok()
        .map(|i| prepared[i])
}
