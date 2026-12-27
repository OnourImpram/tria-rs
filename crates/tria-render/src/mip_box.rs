//! The 2x2 box step of a mip pyramid for even sizes, with the numbers of the plain formula.
//!
//! The formula averages straight color in linear light and rounds to 8 bits. Asking `powf` for
//! every channel of every texel made the pyramid of one 2048 image cost more than decoding it,
//! so the encoded value comes from the 255 places where the rounded result changes.

use crate::{
    ColorSpace,
    frame::{linear_lut, srgb_encode},
};

/// Buckets of the first guess. The rounded result changes at most once in each: the closest two
/// changes are 1 / (255 * 12.92) apart.
const BUCKETS: usize = 4096;

struct Encoder {
    /// The smallest linear value that encodes to `k + 1`.
    steps: [f32; 256],
    /// Twice as long as needed: a power of two needs no check of the index.
    guess: [u8; 2 * BUCKETS],
}

impl Encoder {
    fn get() -> &'static Self {
        static ENCODER: std::sync::OnceLock<Encoder> = std::sync::OnceLock::new();
        ENCODER.get_or_init(|| {
            let mut steps = [f32::INFINITY; 256];
            for (k, step) in steps.iter_mut().take(255).enumerate() {
                // Positive floats order like their bits, so this halves the range of floats.
                let (mut low, mut high) = (0_u32, 1.0_f32.to_bits());
                while low < high {
                    let middle = low.midpoint(high);
                    if usize::from(srgb_encode(f32::from_bits(middle))) > k {
                        high = middle;
                    } else {
                        low = middle + 1;
                    }
                }
                *step = f32::from_bits(low);
            }
            let guess = std::array::from_fn(|i| srgb_encode(i as f32 / BUCKETS as f32));
            Encoder { steps, guess }
        })
    }

    /// The same value as [`srgb_encode`].
    #[inline]
    fn encode(&self, linear: f32) -> u8 {
        // `max` and `min` in this order turn a NaN into 0, as the formula does. The product with
        // a power of two is exact.
        let linear = linear.max(0.0).min(1.0);
        let guess = self.guess[(linear * BUCKETS as f32) as usize & (2 * BUCKETS - 1)];
        guess + u8::from(linear >= self.steps[usize::from(guess)])
    }
}

/// One level from the level above it. Each side is even or 1.
pub(crate) fn halve(
    [width, height]: [u32; 2],
    source: &[u8],
    color_space: ColorSpace,
    constant_alpha: Option<u8>,
) -> Vec<u8> {
    let stride = width as usize * 4;
    let (next_width, next_height) = ((width / 2).max(1) as usize, (height / 2).max(1) as usize);
    let right = if width > 1 { 4 } else { 0 };
    let below = if height > 1 { stride } else { 0 };
    let (encoder, linear) = (Encoder::get(), linear_lut());
    let mut out = vec![0; next_width * next_height * 4];
    for (y, out) in out.chunks_exact_mut(next_width * 4).enumerate() {
        let top = &source[y * 2 * stride..][..stride];
        let bottom = &source[y * 2 * stride + below..][..stride];
        for (x, out) in out.as_chunks_mut::<4>().0.iter_mut().enumerate() {
            let at = x * 8;
            let texel = |row: &[u8], at: usize| -> [u8; 4] {
                row[at..at + 4].try_into().expect("four bytes")
            };
            let four = [
                texel(top, at),
                texel(top, at + right),
                texel(bottom, at),
                texel(bottom, at + right),
            ];
            // The rounded average in whole numbers. For all sums of four bytes it is what the
            // float formula gives.
            let mut sum = [2_u16; 4];
            for texel in four {
                for k in 0..4 {
                    sum[k] += u16::from(texel[k]);
                }
            }
            for k in 0..4 {
                out[k] = (sum[k] >> 2) as u8;
            }
            if color_space == ColorSpace::Srgb {
                let light = four.map(|texel| texel.map(|v| linear[usize::from(v)]));
                let mut sum = [0.0_f32; 4];
                for texel in light {
                    for k in 0..4 {
                        sum[k] += texel[k];
                    }
                }
                for k in 0..3 {
                    out[k] = encoder.encode(sum[k] * 0.25);
                }
            }
            if let Some(alpha) = constant_alpha {
                out[3] = alpha;
            }
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_encoder_gives_the_values_of_the_formula() {
        let encoder = Encoder::get();
        for i in 0..=2_000_000_u32 {
            let linear = i as f32 / 2_000_000.0;
            assert_eq!(encoder.encode(linear), srgb_encode(linear), "{linear}");
        }
        for &step in &encoder.steps[..255] {
            for near in [step.next_down(), step, step.next_up()] {
                assert_eq!(encoder.encode(near), srgb_encode(near), "{near}");
            }
        }
        for outside in [-1.0, 1.5, f32::NAN] {
            assert_eq!(encoder.encode(outside), srgb_encode(outside));
        }
    }

    fn plain(size: [u32; 2], source: &[u8], color_space: ColorSpace) -> Vec<u8> {
        let [width, height] = size;
        let lut = linear_lut();
        let mut out = Vec::new();
        for y in 0..(height / 2).max(1) {
            for x in 0..(width / 2).max(1) {
                let (x0, x1) = ((x * 2).min(width - 1), (x * 2 + 1).min(width - 1));
                let (y0, y1) = ((y * 2).min(height - 1), (y * 2 + 1).min(height - 1));
                for k in 0..4 {
                    let mut sum = 0.0_f32;
                    for (sx, sy) in [(x0, y0), (x1, y0), (x0, y1), (x1, y1)] {
                        let v = source[4 * (sy * width + sx) as usize + k];
                        sum += if k < 3 && color_space == ColorSpace::Srgb {
                            lut[v as usize]
                        } else {
                            v as f32 / 255.0
                        };
                    }
                    out.push(if k < 3 && color_space == ColorSpace::Srgb {
                        srgb_encode(sum * 0.25)
                    } else {
                        ((sum * 0.25).clamp(0.0, 1.0) * 255.0).round() as u8
                    });
                }
            }
        }
        out
    }

    #[test]
    fn halving_gives_the_bytes_of_the_formula() {
        for size in [[128, 128], [2, 64], [1, 64], [64, 1], [1, 2], [2, 2]] {
            let mut state = 7_u32;
            let source: Vec<u8> = (0..size[0] * size[1] * 4)
                .map(|_| {
                    state = state.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
                    (state >> 24) as u8
                })
                .collect();
            for space in [ColorSpace::Srgb, ColorSpace::Linear] {
                assert_eq!(
                    halve(size, &source, space, None),
                    plain(size, &source, space)
                );
            }
            assert!(
                halve(size, &source, ColorSpace::Srgb, Some(9))
                    .chunks(4)
                    .all(|t| t[3] == 9)
            );
        }
    }
}
