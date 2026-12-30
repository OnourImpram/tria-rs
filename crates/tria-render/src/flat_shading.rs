//! Explicit native CPU shading with one original geometric normal per indexed face.
use std::fmt;

use tria_geometry::Topology;
use tria_math::Vec3;

use crate::{Draw, Frame, FrameError, ShadingModel, TextureFilter, TextureTransform, bump_map};

const MAX_REQUESTS: usize = 256;
const MAX_VERTICES: usize = 1_048_576;
const MAX_INDICES: usize = 3_145_728;
const MAX_COORDINATE: f32 = 65_536.0;

/// Rejected indexed flat-shading selection, unsupported profile or ordinary render failure.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuFlatShadingError {
    /// More than 256 selected original draws.
    TooManyDraws {
        /// Requested count.
        count: usize,
    },
    /// More than 1,048,576 selected original vertex occurrences.
    TooManyVertices {
        /// Aggregate count, including repeated shared meshes and hidden draws.
        count: usize,
    },
    /// More than 3,145,728 selected original index occurrences.
    TooManyIndices {
        /// Aggregate count, including repeated shared meshes and hidden draws.
        count: usize,
    },
    /// The original draw ordinal does not exist.
    InvalidDraw {
        /// Affected original ordinal.
        draw_index: usize,
    },
    /// More than one request refers to the same original draw.
    DuplicateDraw {
        /// Repeated original ordinal.
        draw_index: usize,
    },
    /// The requested draw is outside the supported static opaque Standard/Normal profile.
    UnsupportedSurface {
        /// Affected original ordinal.
        draw_index: usize,
    },
    /// The base texture is not a decoded, opaque, nearest, single-level source.
    UnsupportedTexture {
        /// Affected original ordinal.
        draw_index: usize,
    },
    /// The represented primary UV chart or its transforms exceed the finite bound.
    InvalidTransform {
        /// Affected original ordinal.
        draw_index: usize,
    },
    /// An original vertex has unsupported position, normal, tangent or clip coordinates.
    InvalidVertex {
        /// Affected original ordinal.
        draw_index: usize,
        /// Original vertex index, including unreferenced vertices.
        vertex_index: usize,
    },
    /// The original geometric face is degenerate or lacks a reliable camera-facing direction.
    InvalidTriangle {
        /// Affected original ordinal.
        draw_index: usize,
        /// Original indexed triangle ordinal, before clipping.
        triangle_index: usize,
    },
    /// The frame is outside the supported camera, lighting or display profile.
    UnsupportedFrame,
    /// Ordinary validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuFlatShadingError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooManyDraws { count } => write!(f, "flat shading supports at most 256 draws, got {count}"),
            Self::TooManyVertices { count } => write!(f, "flat shading supports at most 1048576 vertex occurrences, got {count}"),
            Self::TooManyIndices { count } => write!(f, "flat shading supports at most 3145728 index occurrences, got {count}"),
            Self::InvalidDraw { draw_index } => write!(f, "flat shading draw {draw_index} is outside the frame"),
            Self::DuplicateDraw { draw_index } => write!(f, "duplicate flat shading for draw {draw_index}"),
            Self::UnsupportedSurface { draw_index } => write!(f, "flat shading draw {draw_index} requires a bounded static opaque Standard or Normal indexed surface"),
            Self::UnsupportedTexture { draw_index } => write!(f, "flat shading draw {draw_index} requires a decoded opaque nearest single-level base texture"),
            Self::InvalidTransform { draw_index } => write!(f, "flat shading draw {draw_index} requires a bounded finite primary UV chart and transforms"),
            Self::InvalidVertex { draw_index, vertex_index } => write!(f, "flat shading draw {draw_index} vertex {vertex_index} requires bounded finite geometry and positive in-range depth"),
            Self::InvalidTriangle { draw_index, triangle_index } => write!(f, "flat shading draw {draw_index} triangle {triangle_index} requires a nondegenerate geometric face with reliable camera-facing orientation"),
            Self::UnsupportedFrame => f.write_str("flat shading requires a coherent unjittered camera, neutral Linear post-processing and bounded directional-only lighting without ambient, fog, shadows or overlays"),
            Self::Frame(source) => write!(f, "flat shading: {source}"),
        }
    }
}

impl std::error::Error for CpuFlatShadingError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuFlatShadingError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

pub(crate) struct PreparedFlatShading {
    draw_index: usize,
    normals: Vec<Vec3>,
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
        && frame.shadow_casters.is_empty()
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
        && (frame.lights.sun.is_none() || bounded_radiance(frame.sun.color))
}

fn supported_surface(draw: &Draw) -> bool {
    let m = &draw.material;
    draw.mesh.topology() == Topology::TriangleList
        && !m.unlit
        && matches!(
            m.shading_model,
            ShadingModel::Standard | ShadingModel::Normal
        )
        && !m.transparent()
        && m.base_color[3] == 1.0
        && m.alpha_cutoff.is_none()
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

fn bounded_transform(transform: TextureTransform) -> bool {
    transform
        .scale
        .into_iter()
        .chain(transform.offset)
        .chain([transform.rotation])
        .all(bounded)
}

fn direction(frame: &Frame, p: [[f64; 3]; 3], orthographic: Option<Vec3>) -> Option<Vec3> {
    let edge = |i: usize| -> [f64; 3] { std::array::from_fn(|k| p[i][k] - p[0][k]) };
    let a = edge(1);
    let b = edge(2);
    let pairs = [(1, 2), (2, 0), (0, 1)];
    let products = pairs.map(|(i, j)| (a[i] * b[j], a[j] * b[i]));
    let cross = products.map(|(lhs, rhs)| lhs - rhs);
    // All inputs are bounded represented f32 positions, widened before
    // subtraction. Even their smallest nonzero products are normal f64.
    // Account for subtraction, product and final difference rounding;
    // reject uncertain degeneracy rather than normalize cancellation noise.
    let error = products.map(|(lhs, rhs)| 8.0 * f64::EPSILON * (lhs.abs() + rhs.abs()));
    let scale = cross.into_iter().map(f64::abs).fold(0.0_f64, f64::max);
    if scale == 0.0 || error.into_iter().sum::<f64>() > scale * 1.0e-8 {
        return None;
    }
    // A face has one facing sign: use its original plane, not the
    // interpolated authored normal or a reordered/clipped screen fan.
    let toward_eye = orthographic.map_or_else(
        || {
            let eye = frame.eye.to_array().map(f64::from);
            std::array::from_fn(|k| eye[k] - p[0][k])
        },
        |view| view.to_array().map(f64::from),
    );
    let terms = std::array::from_fn::<_, 3, _>(|k| cross[k] * toward_eye[k]);
    let facing = terms.into_iter().sum::<f64>();
    let uncertainty = error
        .into_iter()
        .zip(toward_eye)
        .map(|(e, v)| e * v.abs())
        .sum::<f64>()
        + 8.0 * f64::EPSILON * terms.into_iter().map(f64::abs).sum::<f64>();
    if facing.abs() <= uncertainty {
        return None;
    }

    let scaled = cross.map(|v| v / scale);
    let length = scaled.into_iter().map(|v| v * v).sum::<f64>().sqrt();
    let sign = facing.signum();
    let result = Vec3::from_array(scaled.map(|v| (sign * v / length) as f32));
    result.is_finite().then_some(result)
}

fn prepare_draw(
    frame: &Frame,
    draw: &Draw,
    draw_index: usize,
    orthographic: Option<Vec3>,
) -> Result<PreparedFlatShading, CpuFlatShadingError> {
    use CpuFlatShadingError as Error;
    let m = &draw.material;
    if !supported_surface(draw) {
        return Err(Error::UnsupportedSurface { draw_index });
    }
    if m.texture.as_ref().is_some_and(|source| {
        source.compressed_data().is_some()
            || source.filter() != TextureFilter::Nearest
            || source.mip_levels() != 1
            || source.cpu_mip_sampling()
            || source.cpu_nearest_mip_sampling()
            || source.constant_alpha_byte() != Some(255)
    }) {
        return Err(Error::UnsupportedTexture { draw_index });
    }
    let transforms = [m.base_color_uv, m.normal_uv];
    if !transforms.into_iter().all(bounded_transform) {
        return Err(Error::InvalidTransform { draw_index });
    }
    let vertices = draw.mesh.vertices();
    let vp = frame.unjittered_view_projection();
    let view = frame.view.elements;
    let row = [view[2], view[6], view[10], view[14]].map(|v| -f64::from(v));
    let mut world = Vec::new();
    world
        .try_reserve_exact(vertices.len())
        .map_err(|_| FrameError::Size)?;
    for (vertex_index, v) in vertices.iter().enumerate() {
        let invalid = Error::InvalidVertex {
            draw_index,
            vertex_index,
        };
        if !bounded_vec(v.position)
            || !bounded_vec(v.normal)
            || !bounded_vec(draw.normal.transform_vector(v.normal))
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
        if !v.uv.into_iter().all(bounded)
            || !transforms
                .into_iter()
                .all(|t| t.apply(v.uv).into_iter().all(bounded))
        {
            return Err(Error::InvalidTransform { draw_index });
        }
        // The represented world position is exactly what the ordinary static
        // ScreenMesh receives. Preflight every original vertex, including
        // hidden and unreferenced ones, without changing or expanding it.
        let Some(p) = draw.model.transform_point(v.position) else {
            return Err(invalid);
        };
        let wide = p.to_array().map(f64::from);
        let depth = row[0] * wide[0] + row[1] * wide[1] + row[2] * wide[2] + row[3];
        let clip = vp.transform_vec4([p.x, p.y, p.z, 1.0]);
        if !bounded_vec(p)
            || !(0.0 < depth && depth <= f64::from(MAX_COORDINATE))
            || !clip.into_iter().all(bounded)
            || clip[3] < 1.0e-6
            || !(0.0..=clip[3]).contains(&clip[2])
        {
            return Err(invalid);
        }
        world.push(wide);
    }
    let mut normals = Vec::new();
    normals
        .try_reserve_exact(draw.mesh.indices().len() / 3)
        .map_err(|_| FrameError::Size)?;
    for (triangle_index, ids) in draw.mesh.indices().as_chunks::<3>().0.iter().enumerate() {
        let normal = direction(frame, ids.map(|id| world[id as usize]), orthographic).ok_or(
            Error::InvalidTriangle {
                draw_index,
                triangle_index,
            },
        )?;
        normals.push(normal);
    }
    Ok(PreparedFlatShading {
        draw_index,
        normals,
    })
}

pub(crate) fn prepare(
    frame: &Frame,
    requests: &[usize],
) -> Result<Vec<PreparedFlatShading>, CpuFlatShadingError> {
    use CpuFlatShadingError as Error;
    if requests.len() > MAX_REQUESTS {
        return Err(Error::TooManyDraws {
            count: requests.len(),
        });
    }
    if !supported_frame(frame) {
        return Err(Error::UnsupportedFrame);
    }

    // Bound aggregate occurrences before allocating any per-vertex or
    // per-face data. The cap counts original ordinals, not distinct Arcs
    // or only the visible subset, and duplicates never silently collapse.
    let mut original = [0_usize; MAX_REQUESTS];
    let mut vertices = 0_usize;
    let mut indices = 0_usize;
    for (i, &draw_index) in requests.iter().enumerate() {
        let draw = frame
            .draws
            .get(draw_index)
            .ok_or(Error::InvalidDraw { draw_index })?;
        if original[..i].contains(&draw_index) {
            return Err(Error::DuplicateDraw { draw_index });
        }
        original[i] = draw_index;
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
    let orthographic = frame.orthographic_mesh_view_direction();
    let mut prepared = Vec::new();
    prepared
        .try_reserve_exact(requests.len())
        .map_err(|_| FrameError::Size)?;
    for &draw_index in requests {
        prepared.push(prepare_draw(
            frame,
            &frame.draws[draw_index],
            draw_index,
            orthographic,
        )?);
    }
    prepared.sort_unstable_by_key(|binding| binding.draw_index);
    Ok(prepared)
}

pub(crate) fn for_draw(prepared: &[PreparedFlatShading], draw_index: usize) -> Option<&[Vec3]> {
    prepared
        .binary_search_by_key(&draw_index, |binding| binding.draw_index)
        .ok()
        .map(|i| prepared[i].normals.as_slice())
}
