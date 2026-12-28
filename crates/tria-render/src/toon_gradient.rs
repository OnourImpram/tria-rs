//! Explicit one-dimensional authored Toon ramps for bounded static CPU triangles.
use std::{f32::consts::PI, fmt};

use tria_geometry::Topology;
use tria_math::Vec3;

use crate::{
    AddressMode, ColorSpace, Draw, Frame, FrameError, ShadingModel, Texture, TextureFilter,
    bump_map,
};

/// Borrowed linear Toon-gradient source for one original entry in `Frame::draws`.
///
/// The decoded red row is sampled from the signed shading-normal/light dot
/// product, not from mesh UVs. Alpha and the other color channels are ignored.
#[derive(Clone, Copy, Debug)]
pub struct CpuDrawToonGradient<'a> {
    /// Original draw ordinal, before filtering visibility or batching.
    pub draw_index: usize,
    /// Decoded linear nearest-filtered 1..=256 by 1 RGBA8 texture.
    pub source: &'a Texture,
}

/// Rejected authored Toon-gradient binding, frame profile or ordinary rendering failure.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuToonGradientError {
    /// More than 256 requests.
    TooManyDraws {
        /// Number of requested original draw ordinals.
        count: usize,
    },
    /// The ordinal is outside the original frame.
    InvalidDraw {
        /// Rejected original draw ordinal.
        draw_index: usize,
    },
    /// More than one request refers to the same draw.
    DuplicateDraw {
        /// Repeated original draw ordinal.
        draw_index: usize,
    },
    /// The draw is outside the bounded static opaque authored Toon profile.
    UnsupportedSurface {
        /// Affected original draw ordinal.
        draw_index: usize,
    },
    /// The source is outside the bounded decoded linear nearest single-row profile.
    UnsupportedSource {
        /// Affected original draw ordinal.
        draw_index: usize,
    },
    /// The camera, post effects, lights or overlays are outside the supported profile.
    UnsupportedFrame,
    /// Ordinary frame validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuToonGradientError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::TooManyDraws { count } => write!(f, "Toon gradients support at most 256 draws, got {count}"),
            Self::InvalidDraw { draw_index } => write!(f, "Toon gradient draw {draw_index} is outside the frame"),
            Self::DuplicateDraw { draw_index } => write!(f, "duplicate Toon gradient for draw {draw_index}"),
            Self::UnsupportedSurface { draw_index } => write!(f, "Toon gradient draw {draw_index} requires a supported static opaque Toon triangle surface"),
            Self::UnsupportedSource { draw_index } => write!(f, "Toon gradient draw {draw_index} requires a decoded linear nearest single-level clamped row of 1..=256 texels"),
            Self::UnsupportedFrame => f.write_str("Toon gradients require a supported unjittered camera, neutral Linear post-processing and bounded directional-only lighting without ambient, shadows, fog or overlays"),
            Self::Frame(source) => write!(f, "Toon gradient rendering: {source}"),
        }
    }
}

impl std::error::Error for CpuToonGradientError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuToonGradientError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

#[derive(Clone, Copy)]
pub(crate) struct PreparedToonGradient<'a>(CpuDrawToonGradient<'a>);

impl PreparedToonGradient<'_> {
    fn draw_index(self) -> usize {
        self.0.draw_index
    }

    pub(crate) fn shade(
        self,
        base: [f32; 4],
        normal: Vec3,
        sun: Option<(Vec3, [f32; 3])>,
        directionals: &[(Vec3, [f32; 3])],
    ) -> [f32; 4] {
        let diffuse = [base[0] / PI, base[1] / PI, base[2] / PI];
        let mut linear = [0.0; 3];
        let mut add_light = |direction: Vec3, radiance: [f32; 3]| {
            // Signed dot: a negative cosine can still receive the authored
            // ramp's nonzero red value. No old clamped-cosine early return.
            let u = 0.5 * normal.dot(direction).clamp(-1.0, 1.0) + 0.5;
            let red = self.0.source.sample([u, 0.0])[0];
            for c in 0..3 {
                linear[c] += diffuse[c] * radiance[c] * red;
            }
        };
        if let Some((direction, radiance)) = sun {
            add_light(direction, radiance);
        }
        for &(direction, radiance) in directionals {
            add_light(direction, radiance);
        }
        [linear[0], linear[1], linear[2], base[3]]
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
        && frame.lights.directionals.iter().all(|light| bounded_radiance(light.radiance()))
        // The existing native CPU lighting uses frame.sun when the rig
        // marks its sun active, not the optional rig value's own fields.
        && (frame.lights.sun.is_none() || bounded_radiance(frame.sun.color))
}

fn supported_surface(draw: &Draw) -> bool {
    let m = &draw.material;
    draw.mesh.topology() == Topology::TriangleList
        && !m.unlit
        && matches!(m.shading_model, ShadingModel::Toon { .. })
        && !m.transparent()
        && m.base_color[3] == 1.0
        && m.alpha_cutoff.is_none()
        && !m.double_sided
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
                .all(|color| color[3] == 1.0 && color[..3].iter().all(|v| (0.0..=1.0).contains(v)))
        })
        && bump_map::positive_static_model(draw)
}

fn supported_source(source: &Texture) -> bool {
    source.color_space() == ColorSpace::Linear
        && source.compressed_data().is_none()
        && source.filter() == TextureFilter::Nearest
        && source.mip_levels() == 1
        && !source.cpu_mip_sampling()
        && !source.cpu_nearest_mip_sampling()
        && (1..=256).contains(&source.width())
        && source.height() == 1
        && source.address_modes() == [AddressMode::ClampToEdge; 2]
}

pub(crate) fn prepare<'a>(
    frame: &Frame,
    requests: &[CpuDrawToonGradient<'a>],
) -> Result<Vec<PreparedToonGradient<'a>>, CpuToonGradientError> {
    use CpuToonGradientError as Error;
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
    // Check every requested original ordinal, including hidden draws.
    for &request in requests {
        let draw_index = request.draw_index;
        let draw = frame
            .draws
            .get(draw_index)
            .ok_or(Error::InvalidDraw { draw_index })?;
        if !supported_surface(draw) {
            return Err(Error::UnsupportedSurface { draw_index });
        }
        if !supported_source(request.source) {
            return Err(Error::UnsupportedSource { draw_index });
        }
        prepared.push(PreparedToonGradient(request));
    }
    prepared.sort_unstable_by_key(|gradient| gradient.draw_index());
    if let Some(pair) = prepared
        .windows(2)
        .find(|pair| pair[0].draw_index() == pair[1].draw_index())
    {
        return Err(Error::DuplicateDraw {
            draw_index: pair[0].draw_index(),
        });
    }
    Ok(prepared)
}

pub(crate) fn for_draw<'a>(
    prepared: &[PreparedToonGradient<'a>],
    draw_index: usize,
) -> Option<PreparedToonGradient<'a>> {
    prepared
        .binary_search_by_key(&draw_index, |gradient| gradient.draw_index())
        .ok()
        .map(|i| prepared[i])
}
