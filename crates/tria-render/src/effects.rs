//! Configurable display-space effects. All RGB math uses decoded linear values.
use crate::{
    FieldIssue, FrameError, SoftwareFramebuffer, ToneMapMode,
    bands::for_rows,
    error::{Span, check},
    raster::{decode, encode},
};

/// Narkowicz ACES filmic tone-mapping operator matching `post_v4.wgsl`.
#[must_use]
pub fn tonemap_aces(rgb: [f32; 3]) -> [f32; 3] {
    const A: f32 = 2.51;
    const B: f32 = 0.03;
    const C: f32 = 2.43;
    const D: f32 = 0.59;
    const E: f32 = 0.14;
    rgb.map(|x| {
        let x = x.max(0.0);
        ((x * (A * x + B)) / (x * (C * x + D) + E)).clamp(0.0, 1.0)
    })
}

/// AgX filmic tone-mapping curve matching `post_v4.wgsl`.
#[must_use]
pub fn tonemap_agx(rgb: [f32; 3]) -> [f32; 3] {
    let [r, g, b] = rgb;
    tria_math::Color::rgb(r, g, b).agx_tonemap().to_rgb_array()
}

/// Global Reinhard tone-mapping operator `x / (x + 1)`.
#[must_use]
pub fn tonemap_reinhard(rgb: [f32; 3]) -> [f32; 3] {
    rgb.map(|x| {
        let x = x.max(0.0);
        x / (1.0 + x)
    })
}

/// Film print curve of Hejl and Burgess-Dawson, returned as linear light.
#[must_use]
pub fn tonemap_cineon(rgb: [f32; 3]) -> [f32; 3] {
    rgb.map(|x| {
        let x = (x - 0.004).max(0.0);
        ((x * (6.2 * x + 0.5)) / (x * (6.2 * x + 1.7) + 0.06)).powf(2.2)
    })
}

/// Khronos PBR Neutral tone mapping operator.
#[must_use]
pub fn tonemap_neutral(rgb: [f32; 3]) -> [f32; 3] {
    // Peak where compression starts, less the 0.04 a dielectric reflects head-on.
    const START: f32 = 0.8 - 0.04;
    const DESATURATION: f32 = 0.15;
    let rgb = rgb.map(|c| c.max(0.0));
    let low = rgb[0].min(rgb[1]).min(rgb[2]);
    let offset = if low < 0.08 {
        low - 6.25 * low * low
    } else {
        0.04
    };
    let rgb = rgb.map(|c| c - offset);
    let peak = rgb[0].max(rgb[1]).max(rgb[2]);
    if peak < START {
        return rgb;
    }
    let room = 1.0 - START;
    let new_peak = 1.0 - room * room / (peak + room - START);
    let white = 1.0 - 1.0 / (DESATURATION * (peak - new_peak) + 1.0);
    rgb.map(|c| c * new_peak / peak * (1.0 - white) + new_peak * white)
}

/// Applies the selected [`ToneMapMode`] to linear HDR RGB.
#[must_use]
pub fn apply_tone_map(rgb: [f32; 3], mode: ToneMapMode) -> [f32; 3] {
    match mode {
        ToneMapMode::Aces => tonemap_aces(rgb),
        ToneMapMode::AgX => tonemap_agx(rgb),
        ToneMapMode::Reinhard => tonemap_reinhard(rgb),
        ToneMapMode::Linear => rgb.map(|c| c.clamp(0.0, 1.0)),
        ToneMapMode::Cineon => tonemap_cineon(rgb),
        ToneMapMode::Neutral => tonemap_neutral(rgb),
    }
}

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
    /// Filmic or global tone-mapping curve applied in linear RGB space.
    ToneMap(ToneMapMode),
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
            match *effect {
                Effect::Exposure(x) if (-16.0..=16.).contains(&x) => Ok(()),
                Effect::Exposure(value) => Err(FieldIssue {
                    field: "Effect::Exposure",
                    value,
                    expected: "a number of stops from -16 to 16",
                }),
                Effect::Monochrome(x) => check(&[("Effect::Monochrome", x, Span::Unit)]),
                Effect::Vignette(x) => check(&[("Effect::Vignette", x, Span::Unit)]),
                Effect::Bloom { radius, .. } if !(1..=32).contains(&radius) => Err(FieldIssue {
                    field: "Effect::Bloom.radius",
                    value: f32::from(radius),
                    expected: "a whole number of pixels from 1 to 32",
                }),
                Effect::Bloom {
                    threshold,
                    strength,
                    ..
                } => check(&[
                    ("Effect::Bloom.threshold", threshold, Span::Unit),
                    ("Effect::Bloom.strength", strength, Span::Unit),
                ]),
                Effect::ToneMap(_) => Ok(()),
            }
            .map_err(FrameError::InvalidEffect)?;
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
                blur_rows(&self.tmp, &mut self.blur, w, radius as usize, 1);
                blur_columns(&self.blur, &mut self.tmp, w, radius as usize);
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
                    Effect::ToneMap(mode) => apply_tone_map(rgb, mode),
                };
                p[..3].copy_from_slice(&c.map(encode))
            }
        }
        Ok(())
    }
}
pub(crate) fn luma(c: [f32; 3]) -> f32 {
    c[0] * 0.2126 + c[1] * 0.7152 + c[2] * 0.0722
}
/// Horizontal box blur with a running sum per row.
pub(crate) fn blur_rows(
    src: &[[f32; 3]],
    dst: &mut [[f32; 3]],
    w: usize,
    r: usize,
    workers: usize,
) {
    for_rows(dst, w, workers, |y, row| {
        let line = &src[y * w..(y + 1) * w];
        let mut sum = [0.; 3];
        let (mut start, mut end) = (0, 0);
        for (x, out) in row.iter_mut().enumerate() {
            while end < (x + r + 1).min(w) {
                add(&mut sum, line[end], 1.0);
                end += 1;
            }
            while start < x.saturating_sub(r) {
                add(&mut sum, line[start], -1.0);
                start += 1;
            }
            *out = sum.map(|v| v / (end - start) as f32);
        }
    });
}

/// Vertical box blur. Keeps one running sum per column and walks memory row by row,
/// which avoids a cache miss per texel.
pub(crate) fn blur_columns(src: &[[f32; 3]], dst: &mut [[f32; 3]], w: usize, r: usize) {
    let h = src.len() / w;
    let mut sums = vec![[0.; 3]; w];
    let (mut start, mut end) = (0, 0);
    for (y, row) in dst.chunks_exact_mut(w).enumerate() {
        while end < (y + r + 1).min(h) {
            for (sum, p) in sums.iter_mut().zip(&src[end * w..]) {
                add(sum, *p, 1.0);
            }
            end += 1;
        }
        while start < y.saturating_sub(r) {
            for (sum, p) in sums.iter_mut().zip(&src[start * w..]) {
                add(sum, *p, -1.0);
            }
            start += 1;
        }
        for (out, sum) in row.iter_mut().zip(&sums) {
            *out = sum.map(|v| v / (end - start) as f32);
        }
    }
}

fn add(sum: &mut [f32; 3], p: [f32; 3], sign: f32) {
    for (s, v) in sum.iter_mut().zip(p) {
        *s += sign * v;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn close(a: [f32; 3], b: [f32; 3]) {
        for (x, y) in a.iter().zip(b) {
            assert!((x - y).abs() < 1e-4, "{a:?} is not {b:?}");
        }
    }

    #[test]
    fn agx_matches_independent_linear_srgb_reference() {
        // Binary64 evaluation of three.js r188 AgXToneMapping, exposure 1. The
        // reference used its four separate column-major matrices, not Tria's code.
        // Non-neutral colors expose a transpose or a missing gamut conversion.
        for (input, expected) in [
            ([0.0; 3], [0.0; 3]),
            ([0.18; 3], [0.214549, 0.214502, 0.214499]),
            ([1.0, 0.0, 0.0], [0.723276, 0.105847, 0.066736]),
            ([0.0, 1.0, 0.0], [0.234997, 0.584542, 0.130356]),
            ([0.0, 0.0, 1.0], [0.034013, 0.135471, 0.730010]),
            ([4.0, 0.5, 0.01], [0.990849, 0.522830, 0.313858]),
            ([0.0, 0.01, 8.0], [0.390195, 0.561763, 1.0]),
            ([-0.1, 0.5, 2.0], [0.141879, 0.498671, 0.827240]),
            ([1000.0; 3], [0.996978, 0.996879, 0.996779]),
        ] {
            close(apply_tone_map(input, ToneMapMode::AgX), expected);
            let [r, g, b] = input;
            let result = tria_math::Color::new(r, g, b, 0.375).agx_tonemap();
            close(result.to_rgb_array(), expected);
            assert_eq!(result.a, 0.375, "tone mapping must not affect alpha");
        }
    }

    #[test]
    fn film_print_curve_matches_values_by_hand() {
        // 0.18 * (6.2 * 0.18 + 0.5) / (0.18 * (6.2 * 0.18 + 1.7) + 0.06) = 0.513124, ^2.2.
        close(tonemap_cineon([0.184, 0.0, -1.0]), [0.230_404, 0.0, 0.0]);
    }

    #[test]
    fn neutral_keeps_base_colors_and_compresses_highlights() {
        // 0.04 off, or 0.02 - 6.25 * 0.02^2 = 0.0175 off in the dark.
        close(tonemap_neutral([0.5; 3]), [0.46; 3]);
        close(tonemap_neutral([0.5, 0.02, 0.02]), [0.4825, 0.0025, 0.0025]);
        // Peak 1.96 becomes 1 - 0.24^2 / 1.44 = 0.96, and 0.1304 of white is mixed in.
        close(
            tonemap_neutral([2.0, 1.0, 1.0]),
            [0.96, 0.534_091, 0.534_091],
        );
        close(tonemap_neutral([0.0; 3]), [0.0; 3]);
    }
}
