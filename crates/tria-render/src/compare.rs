//! Image comparison for golden tests and for tools that check their own output.
use crate::SoftwareFramebuffer;

/// How two images of the same size differ.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ImageDiff {
    /// Pixels with at least one channel beyond the tolerance.
    pub changed_pixels: usize,
    /// [`Self::changed_pixels`] over all pixels, from 0 to 1.
    pub changed_share: f32,
    /// Largest channel difference, tolerance not applied.
    pub max_delta: u8,
    /// Peak signal to noise ratio in decibels over RGB. Infinite for equal images.
    pub psnr: f64,
    /// Smallest box `[left, top, right, bottom]` holding every changed pixel, with
    /// exclusive right and bottom edges.
    pub region: Option<[u32; 4]>,
}

impl SoftwareFramebuffer {
    /// Compares colors with `other`. Channel differences up to `tolerance` do not count
    /// as changes. Returns `None` when the sizes differ.
    ///
    /// ```
    /// use tria_render::SoftwareFramebuffer;
    /// let a = SoftwareFramebuffer::new(4, 4).unwrap();
    /// let mut b = a.clone();
    /// b.clear([9, 0, 0, 255], 1.0);
    /// let diff = a.compare(&b, 2).unwrap();
    /// assert_eq!((diff.changed_pixels, diff.max_delta), (16, 9));
    /// assert_eq!(a.compare(&b, 9).unwrap().region, None);
    /// ```
    #[must_use]
    pub fn compare(&self, other: &Self, tolerance: u8) -> Option<ImageDiff> {
        if (self.width(), self.height()) != (other.width(), other.height()) {
            return None;
        }
        let (mut changed_pixels, mut max_delta, mut squares) = (0, 0, 0_u64);
        let mut region: Option<[u32; 4]> = None;
        for (i, (a, b)) in self.pixels().iter().zip(other.pixels()).enumerate() {
            let delta: [u8; 4] = std::array::from_fn(|k| a[k].abs_diff(b[k]));
            squares += delta[..3].iter().map(|d| u64::from(*d).pow(2)).sum::<u64>();
            let worst = delta.into_iter().max().unwrap_or(0);
            max_delta = max_delta.max(worst);
            if worst > tolerance {
                changed_pixels += 1;
                let (x, y) = (i as u32 % self.width(), i as u32 / self.width());
                region = Some(region.map_or([x, y, x + 1, y + 1], |[l, t, r, b]| {
                    [l.min(x), t.min(y), r.max(x + 1), b.max(y + 1)]
                }));
            }
        }
        let mean = squares as f64 / (self.pixels().len() * 3) as f64;
        Some(ImageDiff {
            changed_pixels,
            changed_share: changed_pixels as f32 / self.pixels().len() as f32,
            max_delta,
            psnr: 10.0 * (255.0 * 255.0 / mean).log10(),
            region,
        })
    }

    /// 64-bit FNV-1a hash of size and colors. Equal scenes give equal values within one
    /// build. Between operating systems or CPU types, math functions may round
    /// differently, so use [`Self::compare`] with a tolerance there.
    #[must_use]
    pub fn checksum(&self) -> u64 {
        let size = [self.width().to_le_bytes(), self.height().to_le_bytes()];
        size.iter()
            .chain(self.pixels())
            .flatten()
            .fold(0xcbf2_9ce4_8422_2325, |hash, byte| {
                (hash ^ u64::from(*byte)).wrapping_mul(0x0100_0000_01b3)
            })
    }

    /// Encodes the color attachment as PNG bytes.
    #[must_use]
    pub fn to_png(&self) -> Vec<u8> {
        crate::encode_png(self.width(), self.height(), self.rgba8())
            .expect("a framebuffer always has a valid size")
    }

    /// Writes the color attachment as a PNG file.
    pub fn write_png(&self, path: impl AsRef<std::path::Path>) -> std::io::Result<()> {
        std::fs::write(path, self.to_png())
    }
}
