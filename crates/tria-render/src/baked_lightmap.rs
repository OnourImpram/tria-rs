//! Explicit per-render baked diffuse irradiance for the native CPU reference.
use std::fmt;

use tria_geometry::Topology;

use crate::{ColorSpace, Frame, FrameError, ShadingModel, Texture, TextureTransform};

/// Mesh chart used by an explicitly bound CPU baked lightmap.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CpuBakedLightmapUv {
    /// The mesh's primary sampling stream.
    Primary,
    /// The complementary stream, including retained source UV0 when present.
    Complementary,
}

/// Borrowed linear RGB baked irradiance for one original entry in `Frame::draws`.
///
/// The source is sampled at level zero using its configured wrap and filter;
/// source alpha and its PBR sampling-view UV metadata are ignored.
#[derive(Clone, Copy, Debug)]
pub struct CpuBakedLightmap<'a> {
    /// Original draw ordinal, before layer/visibility filtering or band batching.
    pub draw_index: usize,
    /// Decoded linear RGBA8 texture holding baked irradiance in its RGB channels.
    pub source: &'a Texture,
    /// Explicit chart selection, independent of every material texture slot.
    pub uv: CpuBakedLightmapUv,
    /// Applied to the chosen interpolated UV immediately before sampling.
    pub transform: TextureTransform,
    /// Finite irradiance multiplier in `[0, 64]`.
    pub intensity: f32,
}

/// Rejected binding or ordinary framebuffer rendering error.
#[derive(Clone, Debug, PartialEq)]
pub enum CpuBakedLightmapError {
    /// Draw ordinal outside the frame.
    InvalidDraw {
        /// Rejected ordinal.
        draw_index: usize,
    },
    /// More than one request refers to the same draw.
    DuplicateDraw {
        /// Repeated ordinal.
        draw_index: usize,
    },
    /// The requested complementary chart is absent.
    MissingSecondaryUv {
        /// Affected draw.
        draw_index: usize,
    },
    /// Baked irradiance must be decoded and linear.
    UnsupportedSource {
        /// Affected draw.
        draw_index: usize,
    },
    /// Only the bounded standard, nonblended triangle surface is admitted.
    UnsupportedSurface {
        /// Affected draw.
        draw_index: usize,
    },
    /// Intensity is outside the finite supported range.
    InvalidIntensity {
        /// Affected draw.
        draw_index: usize,
    },
    /// UV transform or its chosen chart exceeds the finite arithmetic bound.
    InvalidTransform {
        /// Affected draw.
        draw_index: usize,
    },
    /// Ordinary frame validation, allocation or rendering failure.
    Frame(FrameError),
}

impl fmt::Display for CpuBakedLightmapError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidDraw { draw_index } => {
                write!(f, "baked lightmap draw {draw_index} is outside the frame")
            }
            Self::DuplicateDraw { draw_index } => {
                write!(f, "duplicate baked lightmap for draw {draw_index}")
            }
            Self::MissingSecondaryUv { draw_index } => write!(
                f,
                "baked lightmap draw {draw_index} has no complementary UV chart"
            ),
            Self::UnsupportedSource { draw_index } => write!(
                f,
                "baked lightmap draw {draw_index} requires a decoded linear RGB source"
            ),
            Self::UnsupportedSurface { draw_index } => write!(
                f,
                "baked lightmap draw {draw_index} is not a supported standard triangle surface"
            ),
            Self::InvalidIntensity { draw_index } => write!(
                f,
                "baked lightmap draw {draw_index} requires finite intensity from 0 to 64"
            ),
            Self::InvalidTransform { draw_index } => write!(
                f,
                "baked lightmap draw {draw_index} requires a bounded finite UV transform"
            ),
            Self::Frame(source) => write!(f, "baked lightmap rendering: {source}"),
        }
    }
}

impl std::error::Error for CpuBakedLightmapError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Frame(source) => Some(source),
            _ => None,
        }
    }
}

impl From<FrameError> for CpuBakedLightmapError {
    fn from(source: FrameError) -> Self {
        Self::Frame(source)
    }
}

#[derive(Clone, Copy)]
pub(crate) struct PreparedLightmap<'a> {
    pub(crate) draw_index: usize,
    source: &'a Texture,
    uv: CpuBakedLightmapUv,
    transform: TextureTransform,
    irradiance_scale: f32,
}

impl PreparedLightmap<'_> {
    pub(crate) fn needs_complementary(self) -> bool {
        self.uv == CpuBakedLightmapUv::Complementary
    }

    pub(crate) fn add_diffuse(
        self,
        linear: &mut [f32; 3],
        uv: [f32; 2],
        secondary_uv: [f32; 2],
        albedo: [f32; 3],
        metallic: f32,
        ao: f32,
    ) {
        if metallic == 1.0 || ao == 0.0 {
            return;
        }
        let coord = self.transform.apply(if self.needs_complementary() {
            secondary_uv
        } else {
            uv
        });
        // Exceptional represented clipping/interpolation on an extreme frame
        // must not introduce a nonfinite sample through the new additive path.
        if !coord.iter().all(|c| c.is_finite()) {
            return;
        }
        let irradiance = self.source.sample(coord);
        let sum = std::array::from_fn(|c| {
            linear[c] + irradiance[c] * self.irradiance_scale * albedo[c] * (1.0 - metallic) * ao
        });
        if sum.iter().all(|c| c.is_finite()) {
            *linear = sum;
        }
    }
}

// Conservative absolute intermediate bound, not just a finite-field check:
// finite authored UV, scale and offset can still overflow their f32 products
// (and inf*0 during rotation). Leave generous headroom for clipping and
// perspective interpolation as well as the two-term rotated sum.
pub(crate) fn bounded_uv_domain(
    transform: TextureTransform,
    uvs: impl Iterator<Item = [f32; 2]>,
) -> bool {
    if !transform.rotation.is_finite()
        || !transform
            .scale
            .iter()
            .chain(&transform.offset)
            .all(|v| v.is_finite())
    {
        return false;
    }
    let mut max_uv = [0.0_f64; 2];
    for uv in uvs {
        for (max, value) in max_uv.iter_mut().zip(uv) {
            if !value.is_finite() {
                return false;
            }
            *max = max.max(f64::from(value).abs());
        }
    }
    let limit = f64::from(f32::MAX) / 1024.0;
    if max_uv.iter().any(|&uv| uv > limit) {
        return false;
    }
    let scaled = max_uv[0] * f64::from(transform.scale[0]).abs()
        + max_uv[1] * f64::from(transform.scale[1]).abs();
    let offset = f64::from(transform.offset[0])
        .abs()
        .max(f64::from(transform.offset[1]).abs());
    scaled + offset <= limit
}

pub(crate) fn prepare<'a>(
    frame: &Frame,
    requests: &[CpuBakedLightmap<'a>],
) -> Result<Vec<PreparedLightmap<'a>>, CpuBakedLightmapError> {
    use CpuBakedLightmapError as Error;
    let mut prepared = Vec::new();
    prepared
        .try_reserve_exact(requests.len())
        .map_err(|_| FrameError::Size)?;
    for request in requests {
        let draw_index = request.draw_index;
        let draw = frame
            .draws
            .get(draw_index)
            .ok_or(Error::InvalidDraw { draw_index })?;
        let material = &draw.material;
        if draw.mesh.topology() != Topology::TriangleList
            || material.effective_shading_model() != ShadingModel::Standard
            || material.alpha_blended()
            || material.transmission != 0.0
            || material.clearcoat != 0.0
            || material.sheen_color != [0.0; 3]
            || material.iridescence != 0.0
            || material.anisotropy != 0.0
        {
            return Err(Error::UnsupportedSurface { draw_index });
        }
        if request.source.color_space() != ColorSpace::Linear
            || request.source.compressed_data().is_some()
        {
            return Err(Error::UnsupportedSource { draw_index });
        }
        if !(0.0..=64.0).contains(&request.intensity) {
            return Err(Error::InvalidIntensity { draw_index });
        }
        let valid_uv = match request.uv {
            CpuBakedLightmapUv::Primary => {
                bounded_uv_domain(request.transform, draw.mesh.vertices().iter().map(|v| v.uv))
            }
            CpuBakedLightmapUv::Complementary => bounded_uv_domain(
                request.transform,
                draw.mesh
                    .secondary_sampling_uv()
                    .ok_or(Error::MissingSecondaryUv { draw_index })?
                    .iter()
                    .copied(),
            ),
        };
        if !valid_uv {
            return Err(Error::InvalidTransform { draw_index });
        }
        prepared.push(PreparedLightmap {
            draw_index,
            source: request.source,
            uv: request.uv,
            transform: request.transform,
            irradiance_scale: request.intensity / std::f32::consts::PI,
        });
    }
    // Resolve explicit bindings by original ordinal once, without a per-pixel
    // map or copying texture payloads. Check duplicates even for zero intensity.
    prepared.sort_unstable_by_key(|binding| binding.draw_index);
    if let Some(pair) = prepared
        .windows(2)
        .find(|p| p[0].draw_index == p[1].draw_index)
    {
        return Err(Error::DuplicateDraw {
            draw_index: pair[0].draw_index,
        });
    }
    prepared.retain(|binding| binding.irradiance_scale != 0.0);
    Ok(prepared)
}

/// Shared authored request validation for a separate native GPU profile.
/// Does not render, allocate textures or change the frame.
#[doc(hidden)]
pub fn validate_baked_lightmaps(
    frame: &Frame,
    requests: &[CpuBakedLightmap<'_>],
) -> Result<(), CpuBakedLightmapError> {
    frame.validate()?;
    prepare(frame, requests).map(|_| ())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn r63_baked_lightmap_transform_domain() {
        let ordinary = TextureTransform {
            rotation: 0.5,
            scale: [2., -3.],
            offset: [-1., 1.],
        };
        assert!(bounded_uv_domain(
            ordinary,
            [[0., 0.], [1., 2.]].into_iter()
        ));
        let overflow = TextureTransform {
            scale: [f32::MAX, 1.],
            ..Default::default()
        };
        assert!(!bounded_uv_domain(overflow, [[2., 0.]].into_iter()));
        assert!(bounded_uv_domain(overflow, [[0., 0.]].into_iter()));
        assert!(!bounded_uv_domain(
            TextureTransform::default(),
            [[f32::MAX, 0.]].into_iter()
        ));
        assert!(!bounded_uv_domain(
            TextureTransform {
                rotation: f32::NAN,
                ..ordinary
            },
            [[0., 0.]].into_iter()
        ));
        assert!(!bounded_uv_domain(
            TextureTransform {
                offset: [f32::MAX, 0.],
                ..ordinary
            },
            [[0., 0.]].into_iter()
        ));
    }
}
