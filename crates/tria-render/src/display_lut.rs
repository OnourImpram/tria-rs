//! Explicit display-referred color grading of the completed CPU framebuffer.
use std::fmt;

use crate::{
    SoftwareFramebuffer,
    bands::for_rows,
    raster::{decode, encode},
};

/// Validation failure for a borrowed display color lookup table or its application.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum DisplayColorLutError {
    /// The cubic grid edge size is outside 2 through 65.
    InvalidSize,
    /// The number of RGB entries does not equal the cube of the edge size.
    InvalidLength,
    /// A table component is nonfinite or outside the unit interval.
    InvalidTexel,
    /// The application intensity is nonfinite or outside the unit interval.
    InvalidIntensity,
}

impl fmt::Display for DisplayColorLutError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Self::InvalidSize => "display color LUT size must be from 2 through 65",
            Self::InvalidLength => "display color LUT must contain exactly size cubed RGB entries",
            Self::InvalidTexel => "display color LUT components must be finite and in [0, 1]",
            Self::InvalidIntensity => "display color LUT intensity must be finite and in [0, 1]",
        })
    }
}

impl std::error::Error for DisplayColorLutError {}

/// Borrowed cubic RGB lookup table in normalized linear display-referred sRGB.
///
/// Entries are ordered with R increasing fastest, then G, then B. Each axis
/// samples the inclusive unit interval at evenly spaced grid nodes. This is
/// not a scene-linear HDR transform or a GPU texture.
#[derive(Clone, Copy, Debug)]
pub struct DisplayColorLut<'a> {
    size: usize,
    texels: &'a [[f32; 3]],
}

impl<'a> DisplayColorLut<'a> {
    /// Validate an immutable, borrowed RGB table without copying its entries.
    ///
    /// The edge size must be in `2..=65`, the slice must contain exactly
    /// `size * size * size` entries, and every component must be finite and in
    /// `[0, 1]`. Validation is in that order.
    pub fn new(size: usize, texels: &'a [[f32; 3]]) -> Result<Self, DisplayColorLutError> {
        if !(2..=65).contains(&size) {
            return Err(DisplayColorLutError::InvalidSize);
        }
        // The validated bound also makes all later R-major index arithmetic safe.
        if texels.len() != size * size * size {
            return Err(DisplayColorLutError::InvalidLength);
        }
        if texels
            .iter()
            .flatten()
            .any(|component| !(0.0..=1.0).contains(component))
        {
            return Err(DisplayColorLutError::InvalidTexel);
        }
        Ok(Self { size, texels })
    }

    /// Internal native GPU consumer view of this already validated borrowed table.
    #[cfg(not(target_arch = "wasm32"))]
    #[doc(hidden)]
    pub fn native_gpu_parts(&self) -> (usize, &'a [[f32; 3]]) {
        (self.size, self.texels)
    }

    /// Internal native GPU display codec: exact f32 decode values and the first
    /// f32 value of each existing CPU encoder interval, in byte-code order.
    #[cfg(not(target_arch = "wasm32"))]
    #[doc(hidden)]
    pub fn native_gpu_transfer_tables() -> ([f32; 256], [f32; 256]) {
        crate::raster::display_transfer_tables()
    }

    fn sample(&self, rgb: [f64; 3]) -> [f64; 3] {
        let last = self.size - 1;
        let [(r0, r1, rt), (g0, g1, gt), (b0, b1, bt)] = rgb.map(|channel| {
            let grid = channel.clamp(0.0, 1.0) * last as f64;
            let low = grid.floor() as usize;
            (low, (low + 1).min(last), grid - low as f64)
        });
        let at = |r, g, b| self.texels[(b * self.size + g) * self.size + r];
        let c000 = at(r0, g0, b0);
        let c100 = at(r1, g0, b0);
        let c010 = at(r0, g1, b0);
        let c110 = at(r1, g1, b0);
        let c001 = at(r0, g0, b1);
        let c101 = at(r1, g0, b1);
        let c011 = at(r0, g1, b1);
        let c111 = at(r1, g1, b1);
        std::array::from_fn(|k| {
            let r00 = mix(f64::from(c000[k]), f64::from(c100[k]), rt);
            let r10 = mix(f64::from(c010[k]), f64::from(c110[k]), rt);
            let r01 = mix(f64::from(c001[k]), f64::from(c101[k]), rt);
            let r11 = mix(f64::from(c011[k]), f64::from(c111[k]), rt);
            mix(mix(r00, r10, gt), mix(r01, r11, gt), bt)
        })
    }
}

fn mix(a: f64, b: f64, t: f64) -> f64 {
    a * (1.0 - t) + b * t
}

impl SoftwareFramebuffer {
    /// Apply an explicit borrowed 3D color lookup table to the completed display image.
    ///
    /// RGB bytes are decoded from sRGB, trilinearly looked up and mixed at the
    /// given intensity in linear display RGB, then encoded to sRGB once. Every
    /// pixel is treated alike, including clear/transparent pixels. Alpha bytes
    /// and every depth bit are preserved. Invalid intensity is rejected before
    /// writes; zero intensity leaves the entire framebuffer exactly unchanged.
    ///
    /// The caller chooses where to place this pass after rendering and any
    /// existing display effects. It does not change the default render path.
    /// Native worker requests are clamped to 1 through 16; wasm is serial.
    pub fn apply_color_lut(
        &mut self,
        lut: &DisplayColorLut<'_>,
        intensity: f32,
        workers: usize,
    ) -> Result<(), DisplayColorLutError> {
        if !(0.0..=1.0).contains(&intensity) {
            return Err(DisplayColorLutError::InvalidIntensity);
        }
        if intensity == 0.0 {
            return Ok(());
        }
        let width = self.width() as usize;
        let workers = if cfg!(target_arch = "wasm32") {
            1
        } else {
            workers.clamp(1, 16)
        };
        let t = f64::from(intensity);
        for_rows(&mut self.color, width, workers, |_, row| {
            for pixel in row {
                let source = [pixel[0], pixel[1], pixel[2]].map(|b| f64::from(decode(b)));
                let graded = lut.sample(source);
                let rgb =
                    std::array::from_fn::<_, 3, _>(|k| encode(mix(source[k], graded[k], t) as f32));
                pixel[..3].copy_from_slice(&rgb);
            }
        });
        Ok(())
    }
}
