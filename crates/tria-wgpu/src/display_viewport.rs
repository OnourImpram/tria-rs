//! Bounded native GPU display viewport admission, before scratch allocation.
use std::fmt;

use tria_render::Frame;

use crate::GpuError;

const FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Rgba8UnormSrgb;
const MAX_SCRATCH_PIXELS: u64 = 16_777_216;

/// Errors for explicit native GPU color rectangle composition.
#[derive(Debug)]
#[non_exhaustive]
pub enum GpuDisplayViewportError {
    /// The renderer and target must use sRGBA8; the target must be a
    /// single-sample, single-layer, single-mip 2D copy destination.
    InvalidTarget,
    /// Nonzero size and a wholly contained, non-overflowing rectangle are required.
    InvalidRectangle,
    /// The independent scratch extent exceeds the bounded pixel or device limit.
    ScratchLimit,
    /// A temporal or jittered frame is outside the independent viewport profile.
    UnsupportedFrame,
    /// The ordinary GPU renderer or copy reported an error.
    Gpu(GpuError),
}

impl fmt::Display for GpuDisplayViewportError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidTarget => f.write_str("invalid native display viewport target"),
            Self::InvalidRectangle => f.write_str("invalid native display viewport rectangle"),
            Self::ScratchLimit => f.write_str("native display viewport scratch limit exceeded"),
            Self::UnsupportedFrame => f.write_str("unsupported native display viewport frame"),
            Self::Gpu(e) => e.fmt(f),
        }
    }
}

impl std::error::Error for GpuDisplayViewportError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Gpu(e) => Some(e),
            _ => None,
        }
    }
}

impl From<GpuError> for GpuDisplayViewportError {
    fn from(error: GpuError) -> Self {
        Self::Gpu(error)
    }
}

fn check_rectangle(
    target: [u32; 2],
    origin: [u32; 2],
    size: [u32; 2],
    max_dimension: u32,
) -> Result<(), GpuDisplayViewportError> {
    use GpuDisplayViewportError as E;
    let [width, height] = size;
    if width == 0
        || height == 0
        || origin[0]
            .checked_add(width)
            .is_none_or(|end| end > target[0])
        || origin[1]
            .checked_add(height)
            .is_none_or(|end| end > target[1])
    {
        return Err(E::InvalidRectangle);
    }
    if width > max_dimension
        || height > max_dimension
        || u64::from(width) * u64::from(height) > MAX_SCRATCH_PIXELS
    {
        return Err(E::ScratchLimit);
    }
    Ok(())
}

pub(crate) fn admit(
    renderer_format: wgpu::TextureFormat,
    max_dimension: u32,
    target: &wgpu::Texture,
    origin: [u32; 2],
    size: [u32; 2],
    frame: &Frame,
) -> Result<(), GpuDisplayViewportError> {
    use GpuDisplayViewportError as E;
    if renderer_format != FORMAT
        || target.format() != FORMAT
        || target.dimension() != wgpu::TextureDimension::D2
        || target.mip_level_count() != 1
        || target.depth_or_array_layers() != 1
        || target.sample_count() != 1
        || target.width() == 0
        || target.height() == 0
        || target.width() > max_dimension
        || target.height() > max_dimension
        || !target.usage().contains(wgpu::TextureUsages::COPY_DST)
    {
        return Err(E::InvalidTarget);
    }
    check_rectangle(
        [target.width(), target.height()],
        origin,
        size,
        max_dimension,
    )?;
    frame.validate().map_err(GpuError::Frame)?;
    let post = frame.post_process;
    if frame.jitter_offset != [0.0; 2]
        || post.taa_enabled
        || post.volumetric_fog_enabled
        || post.ssr_enabled
        || post.motion_blur_enabled
    {
        return Err(E::UnsupportedFrame);
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    // Pure boundary proof without allocating large textures or a device.
    #[test]
    fn viewport_rectangle_cap_and_overflow() {
        let extent = [8192, 8192];
        assert!(check_rectangle(extent, [4096, 4096], [4096, 4096], 8192).is_ok());
        assert!(check_rectangle(extent, [8191, 8191], [1, 1], 8192).is_ok());
        assert!(matches!(
            check_rectangle(extent, [0, 0], [4096, 4097], 8192),
            Err(GpuDisplayViewportError::ScratchLimit)
        ));
        assert!(matches!(
            check_rectangle(extent, [0, 0], [4097, 1], 4096),
            Err(GpuDisplayViewportError::ScratchLimit)
        ));
        for (origin, size) in [
            ([0, 0], [0, 1]),
            ([0, 0], [1, 0]),
            ([u32::MAX, 0], [1, 1]),
            ([0, u32::MAX], [1, 1]),
            ([8192, 0], [1, 1]),
            ([0, 8192], [1, 1]),
        ] {
            assert!(matches!(
                check_rectangle(extent, origin, size, 8192),
                Err(GpuDisplayViewportError::InvalidRectangle)
            ));
        }
    }
}
