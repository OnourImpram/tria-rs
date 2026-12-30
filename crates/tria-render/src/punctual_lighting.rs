//! Explicit native CPU punctual incident-light profile, independent of the material BRDF.
use std::fmt;

use tria_geometry::Topology;
use tria_math::Vec3;

use crate::{Draw, Frame, FrameError, ShadingModel, bump_map};

const MAX_LIGHTS: usize = 64;
const MAX_DRAWS: usize = 256;
const MAX_VERTICES: usize = 1_048_576;
const MAX_INDICES: usize = 3_145_728;
const MAX_COORDINATE: f32 = 65_536.0;

/// Select one original point or spot light ordinal, before any visibility filtering.
///
/// Point and spot indices are separate namespaces. This is a standalone native
/// CPU profile; it does not change the authored rig or the ordinary light helpers.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CpuPunctualLight {
    /// Original ordinal in the frame's point-light list.
    Point(usize),
    /// Original ordinal in the frame's spot-light list.
    Spot(usize),
}

/// Rejected explicit punctual-light selection, unsupported profile or ordinary render failure.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuPunctualLightingError {
    /// More than 64 requests.
    TooManyRequests {
        /// Requested count.
        count: usize,
    },
    /// More than 64 authored point and spot lights combined.
    TooManyLights {
        /// Authored count, including unselected sources.
        count: usize,
    },
    /// The original source ordinal does not exist.
    InvalidLight {
        /// Affected source.
        light: CpuPunctualLight,
    },
    /// More than one request refers to the same source.
    DuplicateLight {
        /// Repeated source.
        light: CpuPunctualLight,
    },
    /// A point or spot range is outside the finite nonnegative bound.
    InvalidRange {
        /// Affected source.
        light: CpuPunctualLight,
    },
    /// A point or spot position is outside the bounded finite world profile.
    InvalidLightPosition {
        /// Affected source.
        light: CpuPunctualLight,
    },
    /// Authored color, intensity or their product is outside the supported radiance profile.
    InvalidLightRadiance {
        /// Affected source.
        light: CpuPunctualLight,
    },
    /// A spot direction is zero or outside the finite bound.
    InvalidSpotDirection {
        /// Affected spot source.
        light: CpuPunctualLight,
    },
    /// Spot cone angles are invalid or their cosines are insufficiently separated.
    InvalidSpotCone {
        /// Affected spot source.
        light: CpuPunctualLight,
    },
    /// More than 256 original draws.
    TooManyDraws {
        /// Original draw count, including hidden draws.
        count: usize,
    },
    /// More than 1,048,576 original vertex occurrences.
    TooManyVertices {
        /// Aggregate count, including shared meshes and hidden draws.
        count: usize,
    },
    /// More than 3,145,728 original index occurrences.
    TooManyIndices {
        /// Aggregate count, including shared meshes and hidden draws.
        count: usize,
    },
    /// An original draw is outside the supported static opaque Standard/Unlit profile.
    UnsupportedSurface {
        /// Affected original draw ordinal.
        draw_index: usize,
    },
    /// An original vertex has unsupported position, normal, tangent or clip coordinates.
    InvalidVertex {
        /// Affected original draw ordinal.
        draw_index: usize,
        /// Original vertex index, including unreferenced vertices.
        vertex_index: usize,
    },
    /// The frame is outside the supported camera, lighting or display profile.
    UnsupportedFrame,
    /// Ordinary validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuPunctualLightingError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooManyRequests { count } => write!(f, "punctual lighting supports at most 64 requests, got {count}"),
            Self::TooManyLights { count } => write!(f, "punctual lighting supports at most 64 local sources, got {count}"),
            Self::InvalidLight { light } => write!(f, "punctual light {light:?} is outside the rig"),
            Self::DuplicateLight { light } => write!(f, "duplicate punctual light {light:?}"),
            Self::InvalidRange { light } => write!(f, "punctual light {light:?} requires finite range from 0 to 65536"),
            Self::InvalidLightPosition { light } => write!(f, "punctual light {light:?} requires bounded finite position"),
            Self::InvalidLightRadiance { light } => write!(f, "punctual light {light:?} requires finite nonnegative color and intensity with per-channel radiance at most 64"),
            Self::InvalidSpotDirection { light } => write!(f, "punctual spot {light:?} requires a bounded finite nonzero direction"),
            Self::InvalidSpotCone { light } => write!(f, "punctual spot {light:?} requires ordered finite cone angles and a cosine interval of at least 1/1024"),
            Self::TooManyDraws { count } => write!(f, "punctual lighting supports at most 256 draws, got {count}"),
            Self::TooManyVertices { count } => write!(f, "punctual lighting supports at most 1048576 vertex occurrences, got {count}"),
            Self::TooManyIndices { count } => write!(f, "punctual lighting supports at most 3145728 index occurrences, got {count}"),
            Self::UnsupportedSurface { draw_index } => write!(f, "punctual lighting draw {draw_index} requires a bounded static opaque untextured Standard or Unlit triangle surface"),
            Self::InvalidVertex { draw_index, vertex_index } => write!(f, "punctual lighting draw {draw_index} vertex {vertex_index} requires bounded finite geometry, reliable normals and positive in-range clip depth"),
            Self::UnsupportedFrame => f.write_str("punctual lighting requires a coherent unjittered camera, neutral Linear post-processing and bounded direct-only lighting without ambient, shadows or overlays"),
            Self::Frame(source) => write!(f, "punctual lighting: {source}"),
        }
    }
}

impl std::error::Error for CpuPunctualLightingError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuPunctualLightingError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

#[derive(Clone, Copy)]
struct Cone {
    axis: [f64; 3],
    outer: f64,
    inner: f64,
}

/// Prepared selected source. All expensive cone preparation and source
/// admission happen before rasterization; world position remains per-fragment.
#[derive(Clone, Copy)]
pub(crate) struct PreparedLight {
    position: [f64; 3],
    range: f64,
    radiance: [f64; 3],
    cone: Option<Cone>,
}

pub(crate) struct PreparedPunctualLighting {
    points: Vec<Option<PreparedLight>>,
    spots: Vec<Option<PreparedLight>>,
}

fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a.into_iter().zip(b).map(|(x, y)| x * y).sum()
}

fn radial(distance: f64, distance_sq: f64, range: f64) -> f64 {
    if range > 0.0 {
        if distance >= range {
            return 0.0;
        }
        // Positive cutoff only, with the exact zero endpoint. The ratio is
        // bounded by one, even when the authored positive range is tiny.
        let ratio_sq = (distance / range).powi(2);
        let window = 1.0 - ratio_sq * ratio_sq;
        window * window / distance_sq.max(0.01)
    } else {
        // Both signed zeros explicitly mean an unbounded inverse-square source.
        1.0 / distance_sq.max(0.01)
    }
}

impl PreparedLight {
    pub(crate) fn incident(self, world: Vec3) -> Option<(Vec3, [f32; 3])> {
        if self.radiance == [0.0; 3] {
            return None;
        }
        let world = world.to_array().map(f64::from);
        let toward = std::array::from_fn(|i| self.position[i] - world[i]);
        let distance_sq = dot(toward, toward);
        // Represented bounded input components cannot overflow or underflow
        // f64 squared lengths. An exactly coincident source has no direction.
        if distance_sq == 0.0 || !distance_sq.is_finite() {
            return None;
        }
        let length = distance_sq.sqrt();
        let radial = radial(length, distance_sq, self.range);
        if radial == 0.0 {
            return None;
        }
        let unit = toward.map(|v| v / length);
        let angular = self.cone.map_or(1.0, |cone| {
            // The stored direction points from the light towards its receiver.
            let cosine = -dot(unit, cone.axis);
            if cosine <= cone.outer {
                0.0
            } else if cosine >= cone.inner {
                1.0
            } else {
                let t = (cosine - cone.outer) / (cone.inner - cone.outer);
                t * t * (3.0 - 2.0 * t)
            }
        });
        if angular == 0.0 {
            return None;
        }
        let radiance = self.radiance.map(|v| (v * radial * angular) as f32);
        Some((Vec3::from_array(unit.map(|v| v as f32)), radiance))
    }
}

impl PreparedPunctualLighting {
    pub(crate) fn point(&self, index: usize) -> Option<PreparedLight> {
        self.points[index]
    }

    pub(crate) fn spot(&self, index: usize) -> Option<PreparedLight> {
        self.spots[index]
    }
}

fn bounded(v: f32) -> bool {
    (-MAX_COORDINATE..=MAX_COORDINATE).contains(&v)
}

fn bounded_vec(v: Vec3) -> bool {
    v.to_array().into_iter().all(bounded)
}

fn bounded_radiance(rgb: [f32; 3]) -> bool {
    rgb.into_iter().all(|v| (0.0..=64.0).contains(&v))
}

fn finite_nonnegative(v: f32) -> bool {
    v.is_finite() && v >= 0.0
}

fn prepare_light(
    light: CpuPunctualLight,
    position: Vec3,
    range: f32,
    color: [f32; 3],
    intensity: f32,
) -> Result<PreparedLight, CpuPunctualLightingError> {
    use CpuPunctualLightingError as Error;
    if !bounded_vec(position) {
        return Err(Error::InvalidLightPosition { light });
    }
    if !(0.0..=MAX_COORDINATE).contains(&range) {
        return Err(Error::InvalidRange { light });
    }
    let radiance = color.map(|v| f64::from(v) * f64::from(intensity));
    if !finite_nonnegative(intensity)
        || !color.into_iter().all(finite_nonnegative)
        || !radiance.into_iter().all(|v| (0.0..=64.0).contains(&v))
    {
        return Err(Error::InvalidLightRadiance { light });
    }
    Ok(PreparedLight {
        position: position.to_array().map(f64::from),
        range: f64::from(range),
        radiance,
        cone: None,
    })
}

fn prepare_cone(
    light: CpuPunctualLight,
    direction: Vec3,
    inner: f32,
    outer: f32,
) -> Result<Cone, CpuPunctualLightingError> {
    use CpuPunctualLightingError as Error;
    if !bounded_vec(direction) || direction == Vec3::ZERO {
        return Err(Error::InvalidSpotDirection { light });
    }
    if !(0.0..=std::f32::consts::FRAC_PI_2).contains(&inner)
        || !(0.0..=std::f32::consts::FRAC_PI_2).contains(&outer)
        || inner >= outer
    {
        return Err(Error::InvalidSpotCone { light });
    }
    let inner = f64::from(inner).cos();
    let outer = f64::from(outer).cos();
    if inner - outer < 1.0 / 1024.0 {
        return Err(Error::InvalidSpotCone { light });
    }
    let axis = direction.to_array().map(f64::from);
    let length = dot(axis, axis).sqrt();
    Ok(Cone {
        axis: axis.map(|v| v / length),
        outer,
        inner,
    })
}

fn supported_frame(frame: &Frame) -> bool {
    bump_map::supported_frame(frame)
        && frame
            .unjittered_projection_matrix()
            .elements
            .into_iter()
            .all(bounded)
        && frame.view.elements.into_iter().all(bounded)
        && frame
            .unjittered_view_projection()
            .elements
            .into_iter()
            .all(bounded)
        && bounded_vec(frame.eye)
        && frame.clear[3] == 1.0
        && frame.ambient == [0.0; 3]
        && frame.lights.hemisphere.is_none()
        && frame.lights.environment.is_none()
        && frame.environment.is_none()
        && frame.lights.rects.is_empty()
        && frame.shadow_casters.is_empty()
        && frame.skin_palettes.is_empty()
        && frame.custom_shaders.is_empty()
        && frame.lights.directionals.len() <= 4
        && frame
            .lights
            .directionals
            .iter()
            .all(|l| bounded_radiance(l.radiance()))
        && (frame.lights.sun.is_none() || bounded_radiance(frame.sun.color))
}

fn supported_surface(draw: &Draw) -> bool {
    let m = &draw.material;
    draw.mesh.topology() == Topology::TriangleList
        && matches!(
            m.effective_shading_model(),
            ShadingModel::Standard | ShadingModel::Unlit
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
        && m.specular_color
            .into_iter()
            .all(|v| (0.0..=1.0).contains(&v))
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

fn validate_draw(
    frame: &Frame,
    draw: &Draw,
    draw_index: usize,
) -> Result<(), CpuPunctualLightingError> {
    use CpuPunctualLightingError as Error;
    if !supported_surface(draw) {
        return Err(Error::UnsupportedSurface { draw_index });
    }
    let vertices = draw.mesh.vertices();
    let vp = frame.unjittered_view_projection();
    let view = frame.view.elements;
    let row = [view[2], view[6], view[10], view[14]].map(|v| -f64::from(v));
    let lit = !draw.material.is_unlit();
    let uv = draw.material.normal_uv;
    if !uv
        .scale
        .into_iter()
        .chain(uv.offset)
        .chain([uv.rotation])
        .all(bounded)
    {
        return Err(Error::UnsupportedSurface { draw_index });
    }
    for (vertex_index, v) in vertices.iter().enumerate() {
        let invalid = Error::InvalidVertex {
            draw_index,
            vertex_index,
        };
        if !bounded_vec(v.position)
            || !bounded_vec(v.normal)
            || !bounded_vec(draw.normal.transform_vector(v.normal))
            || (lit && represented_normal(draw, v.normal).is_none())
            || !v.uv.into_iter().all(bounded)
            || !uv.apply(v.uv).into_iter().all(bounded)
        {
            return Err(invalid);
        }
        if let Some(tangents) = draw.mesh.tangents() {
            let t = tangents[vertex_index];
            if !t.into_iter().all(bounded)
                || !bounded_vec(draw.model.transform_vector(Vec3::new(t[0], t[1], t[2])))
            {
                return Err(invalid);
            }
        }
        let Some(p) = draw.model.transform_point(v.position) else {
            return Err(invalid);
        };
        let depth = dot([row[0], row[1], row[2]], p.to_array().map(f64::from)) + row[3];
        let clip = vp.transform_vec4([p.x, p.y, p.z, 1.0]);
        if !bounded_vec(p)
            || !(0.0 < depth && depth <= f64::from(MAX_COORDINATE))
            || !clip.into_iter().all(bounded)
            || clip[3] < 1.0e-6
            || !(0.0..=clip[3]).contains(&clip[2])
        {
            return Err(invalid);
        }
    }
    if lit {
        // A common normal hemisphere excludes cancellation of the ordinary
        // authored interpolation, without replacing its basis or winding rule.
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
    requests: &[CpuPunctualLight],
) -> Result<PreparedPunctualLighting, CpuPunctualLightingError> {
    use CpuPunctualLightingError as Error;
    if requests.len() > MAX_LIGHTS {
        return Err(Error::TooManyRequests {
            count: requests.len(),
        });
    }
    let rig = &frame.lights;
    let count = rig
        .points
        .len()
        .checked_add(rig.spots.len())
        .ok_or(FrameError::Size)?;
    if count > MAX_LIGHTS {
        return Err(Error::TooManyLights { count });
    }
    let mut points_selected = [false; MAX_LIGHTS];
    let mut spots_selected = [false; MAX_LIGHTS];
    for &light in requests {
        let selected = match light {
            CpuPunctualLight::Point(i) if i < rig.points.len() => &mut points_selected[i],
            CpuPunctualLight::Spot(i) if i < rig.spots.len() => &mut spots_selected[i],
            _ => return Err(Error::InvalidLight { light }),
        };
        if *selected {
            return Err(Error::DuplicateLight { light });
        }
        *selected = true;
    }
    if !supported_frame(frame) {
        return Err(Error::UnsupportedFrame);
    }

    // Validate even unselected authored sources: they will still use the
    // ordinary evaluator, and malformed local inputs are not portable Frame checks.
    let mut points = Vec::new();
    let mut spots = Vec::new();
    points
        .try_reserve_exact(rig.points.len())
        .map_err(|_| FrameError::Size)?;
    spots
        .try_reserve_exact(rig.spots.len())
        .map_err(|_| FrameError::Size)?;
    for (i, p) in rig.points.iter().enumerate() {
        let light = prepare_light(
            CpuPunctualLight::Point(i),
            p.position,
            p.range,
            p.color,
            p.intensity,
        )?;
        points.push(points_selected[i].then_some(light));
    }
    for (i, s) in rig.spots.iter().enumerate() {
        let ordinal = CpuPunctualLight::Spot(i);
        let mut light = prepare_light(ordinal, s.position, s.range, s.color, s.intensity)?;
        light.cone = Some(prepare_cone(
            ordinal,
            s.direction,
            s.inner_angle,
            s.outer_angle,
        )?);
        spots.push(spots_selected[i].then_some(light));
    }

    // This frame-level selection changes incident lighting on every eligible
    // Standard triangle. All original draw and stream occurrences, including
    // hidden and shared meshes, are admitted before either target is touched.
    if frame.draws.len() > MAX_DRAWS {
        return Err(Error::TooManyDraws {
            count: frame.draws.len(),
        });
    }
    let mut vertices = 0_usize;
    let mut indices = 0_usize;
    for draw in &frame.draws {
        vertices = vertices
            .checked_add(draw.mesh.vertices().len())
            .ok_or(FrameError::Size)?;
        indices = indices
            .checked_add(draw.mesh.indices().len())
            .ok_or(FrameError::Size)?;
    }
    if vertices > MAX_VERTICES {
        return Err(Error::TooManyVertices { count: vertices });
    }
    if indices > MAX_INDICES {
        return Err(Error::TooManyIndices { count: indices });
    }
    for (draw_index, draw) in frame.draws.iter().enumerate() {
        validate_draw(frame, draw, draw_index)?;
    }
    Ok(PreparedPunctualLighting { points, spots })
}
