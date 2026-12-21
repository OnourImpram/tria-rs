//! Configurable display-space effects. All RGB math uses decoded linear values.
use crate::{
    FrameError, SoftwareFramebuffer,
    raster::{decode, encode},
};

/// A display transform applied after rendering.
#[derive(Clone, Copy, Debug)]
pub enum Effect {
    /// Brightness adjustment in stops, limited to ±16.
    Exposure(f32),
    /// Desaturate by a fraction in `[0, 1]`.
    Monochrome(f32),
    /// Darken the corners by a fraction in `[0, 1]`.
    Vignette(f32),
    /// Soft halo from bright pixels. Threshold and strength are in `[0, 1]`.
    Bloom {
        /// Luminance cutoff.
        threshold: f32,
        /// Additive intensity.
        strength: f32,
        /// Radius in pixels (1–32).
        radius: u8,
    },
}
/// Ordered chain of validated effects. Scratch surfaces are reused between frames.
#[derive(Default)]
pub struct EffectChain {
    passes: Vec<Effect>,
    tmp: Vec<[f32; 3]>,
    blur: Vec<[f32; 3]>,
}
impl EffectChain {
    /// Build an immutable sequence of effects.
    pub fn new(passes: Vec<Effect>) -> Result<Self, FrameError> {
        for effect in &passes {
            let valid = match effect {
                Effect::Exposure(x) => (-16.0..=16.).contains(x),
                Effect::Monochrome(x) | Effect::Vignette(x) => (0.0..=1.).contains(x),
                Effect::Bloom {
                    threshold,
                    strength,
                    radius,
                } => {
                    (0.0..=1.).contains(threshold)
                        && (0.0..=1.).contains(strength)
                        && (1..=32).contains(radius)
                }
            };
            if !valid {
                return Err(FrameError::InvalidEffect);
            }
        }
        Ok(Self {
            passes,
            ..Default::default()
        })
    }
    /// Execute in place, preserving alpha and depth.
    pub fn apply(&mut self, fb: &mut SoftwareFramebuffer) -> Result<(), FrameError> {
        let (w, h) = (fb.width() as usize, fb.height() as usize);
        for &effect in &self.passes {
            if let Effect::Bloom {
                threshold, radius, ..
            } = effect
            {
                for buf in [&mut self.tmp, &mut self.blur] {
                    buf.try_reserve((w * h).saturating_sub(buf.len()))
                        .map_err(|_| FrameError::Size)?;
                    buf.resize(w * h, [0.; 3]);
                }
                for (i, p) in fb.pixels().iter().enumerate() {
                    let c = [decode(p[0]), decode(p[1]), decode(p[2])];
                    self.tmp[i] = c.map(|v| v * (luma(c) - threshold).max(0.))
                }
                blur(&self.tmp, &mut self.blur, w, h, radius as usize, false);
                blur(&self.blur, &mut self.tmp, w, h, radius as usize, true);
            }
            for (i, p) in fb.color.iter_mut().enumerate() {
                let rgb = [decode(p[0]), decode(p[1]), decode(p[2])];
                let c = match effect {
                    Effect::Exposure(stops) => rgb.map(|v| v * stops.exp2()),
                    Effect::Monochrome(t) => rgb.map(|v| v * (1. - t) + t * luma(rgb)),
                    Effect::Vignette(t) => {
                        let x = 2. * ((i % w) as f32 + 0.5) / w as f32 - 1.;
                        let y = 2. * ((i / w) as f32 + 0.5) / h as f32 - 1.;
                        rgb.map(|v| v * (1. - t * 0.5 * (x * x + y * y)))
                    }
                    Effect::Bloom { strength, .. } => {
                        std::array::from_fn(|k| rgb[k] + strength * self.tmp[i][k])
                    }
                };
                p[..3].copy_from_slice(&c.map(encode))
            }
        }
        Ok(())
    }
}
fn luma(c: [f32; 3]) -> f32 {
    c[0] * 0.2126 + c[1] * 0.7152 + c[2] * 0.0722
}
fn blur(src: &[[f32; 3]], dst: &mut [[f32; 3]], w: usize, h: usize, r: usize, vertical: bool) {
    let (rows, cols, stride, inc) = if vertical { (w, h, 1, w) } else { (h, w, w, 1) };
    for y in 0..rows {
        let mut sum = [0.; 3];
        let mut start = 0;
        let mut end = 0;
        for x in 0..cols {
            while end < (x + r + 1).min(cols) {
                let p = src[y * stride + end * inc];
                for k in 0..3 {
                    sum[k] += p[k]
                }
                end += 1;
            }
            while start < x.saturating_sub(r) {
                let p = src[y * stride + start * inc];
                for k in 0..3 {
                    sum[k] -= p[k]
                }
                start += 1;
            }
            dst[y * stride + x * inc] = sum.map(|v| v / (end - start) as f32)
        }
    }
}
