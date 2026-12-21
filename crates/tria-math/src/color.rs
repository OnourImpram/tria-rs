//! Linear RGBA color with sRGB, HSL, Hex, ACES Filmic and AgX conversions.

use crate::MathError;

/// Linear-space RGBA color.
#[derive(Debug, Clone, Copy, PartialEq)]
#[repr(C)]
pub struct Color {
    /// Linear red channel.
    pub r: f32,
    /// Linear green channel.
    pub g: f32,
    /// Linear blue channel.
    pub b: f32,
    /// Alpha channel in `[0, 1]`.
    pub a: f32,
}

impl Default for Color {
    fn default() -> Self {
        Self::WHITE
    }
}

#[inline]
fn srgb_to_linear_channel(c: f32) -> f32 {
    if c <= 0.04045 {
        c / 12.92
    } else {
        ((c + 0.055) / 1.055).powf(2.4)
    }
}

#[inline]
fn linear_to_srgb_channel(c: f32) -> f32 {
    let clamped = c.clamp(0.0, 1.0);
    if clamped <= 0.003_130_8 {
        clamped * 12.92
    } else {
        1.055 * clamped.powf(1.0 / 2.4) - 0.055
    }
}

#[inline]
fn agx_contrast_approx(x: f32) -> f32 {
    let x2 = x * x;
    let x4 = x2 * x2;
    15.5 * x4 * x2
        - 40.14 * x4 * x
        + 31.96 * x4
        - 6.868 * x2 * x
        + 0.4298 * x2
        + 0.1191 * x
        - 0.00232
}

impl Color {
    /// Opaque black.
    pub const BLACK: Self = Self::new(0.0, 0.0, 0.0, 1.0);
    /// Opaque white.
    pub const WHITE: Self = Self::new(1.0, 1.0, 1.0, 1.0);
    /// Opaque linear red.
    pub const RED: Self = Self::new(1.0, 0.0, 0.0, 1.0);
    /// Opaque linear green.
    pub const GREEN: Self = Self::new(0.0, 1.0, 0.0, 1.0);
    /// Opaque linear blue.
    pub const BLUE: Self = Self::new(0.0, 0.0, 1.0, 1.0);
    /// Transparent black.
    pub const TRANSPARENT: Self = Self::new(0.0, 0.0, 0.0, 0.0);

    /// Creates a linear RGBA color.
    #[must_use]
    #[inline]
    pub const fn new(r: f32, g: f32, b: f32, a: f32) -> Self {
        Self { r, g, b, a }
    }

    /// Creates an opaque linear RGB color.
    #[must_use]
    #[inline]
    pub const fn rgb(r: f32, g: f32, b: f32) -> Self {
        Self::new(r, g, b, 1.0)
    }

    /// Checked linear RGBA constructor.
    pub fn try_new(r: f32, g: f32, b: f32, a: f32) -> Result<Self, MathError> {
        let c = Self::new(r, g, b, a);
        if !c.is_finite() {
            return Err(MathError::NonFiniteInput {
                context: "Color::try_new",
            });
        }
        Ok(c)
    }

    /// Returns `true` when all channels are finite.
    #[must_use]
    #[inline]
    pub fn is_finite(self) -> bool {
        self.r.is_finite() && self.g.is_finite() && self.b.is_finite() && self.a.is_finite()
    }

    /// Converts sRGB channels in `[0, 1]` to a linear [`Color`].
    #[must_use]
    pub fn from_srgb(r: f32, g: f32, b: f32, a: f32) -> Self {
        Self::new(
            srgb_to_linear_channel(r.clamp(0.0, 1.0)),
            srgb_to_linear_channel(g.clamp(0.0, 1.0)),
            srgb_to_linear_channel(b.clamp(0.0, 1.0)),
            a.clamp(0.0, 1.0),
        )
    }

    /// Encodes this linear color into sRGB `[r, g, b, a]` in `[0, 1]`.
    #[must_use]
    pub fn to_srgb(self) -> [f32; 4] {
        [
            linear_to_srgb_channel(self.r),
            linear_to_srgb_channel(self.g),
            linear_to_srgb_channel(self.b),
            self.a.clamp(0.0, 1.0),
        ]
    }

    /// Decodes a `0xRRGGBB` sRGB hex literal into a linear [`Color`].
    #[must_use]
    pub fn from_hex(hex: u32) -> Self {
        let r = ((hex >> 16) & 0xFF) as f32 / 255.0;
        let g = ((hex >> 8) & 0xFF) as f32 / 255.0;
        let b = (hex & 0xFF) as f32 / 255.0;
        Self::from_srgb(r, g, b, 1.0)
    }

    /// Builds a linear color from HSL (`h` in `[0, 1)`, `s` and `l` in `[0, 1]`).
    #[must_use]
    pub fn from_hsl(h: f32, s: f32, l: f32) -> Self {
        let h = h.rem_euclid(1.0);
        let s = s.clamp(0.0, 1.0);
        let l = l.clamp(0.0, 1.0);
        if s <= 1e-6 {
            return Self::from_srgb(l, l, l, 1.0);
        }
        let q = if l < 0.5 {
            l * (1.0 + s)
        } else {
            l + s - l * s
        };
        let p = 2.0 * l - q;
        let hue2rgb = |mut t: f32| {
            if t < 0.0 {
                t += 1.0;
            }
            if t > 1.0 {
                t -= 1.0;
            }
            if t < 1.0 / 6.0 {
                p + (q - p) * 6.0 * t
            } else if t < 0.5 {
                q
            } else if t < 2.0 / 3.0 {
                p + (q - p) * (2.0 / 3.0 - t) * 6.0
            } else {
                p
            }
        };
        Self::from_srgb(
            hue2rgb(h + 1.0 / 3.0),
            hue2rgb(h),
            hue2rgb(h - 1.0 / 3.0),
            1.0,
        )
    }

    /// Converts this linear color to sRGB `[h, s, l]`.
    #[must_use]
    pub fn to_hsl(self) -> [f32; 3] {
        let [r, g, b, _] = self.to_srgb();
        let max = r.max(g).max(b);
        let min = r.min(g).min(b);
        let l = 0.5 * (max + min);
        let d = max - min;
        if d <= 1e-6 {
            return [0.0, 0.0, l];
        }
        let s = if l > 0.5 {
            d / (2.0 - max - min)
        } else {
            d / (max + min)
        };
        let h = if (max - r).abs() <= 1e-6 {
            ((g - b) / d + if g < b { 6.0 } else { 0.0 }) / 6.0
        } else if (max - g).abs() <= 1e-6 {
            ((b - r) / d + 2.0) / 6.0
        } else {
            ((r - g) / d + 4.0) / 6.0
        };
        [h.rem_euclid(1.0), s.clamp(0.0, 1.0), l.clamp(0.0, 1.0)]
    }

    /// Linear interpolation between two colors in linear space.
    #[must_use]
    #[inline]
    pub const fn lerp(self, rhs: Self, t: f32) -> Self {
        Self::new(
            self.r + (rhs.r - self.r) * t,
            self.g + (rhs.g - self.g) * t,
            self.b + (rhs.b - self.b) * t,
            self.a + (rhs.a - self.a) * t,
        )
    }

    /// Rec. 709 relative luminance in linear space.
    #[must_use]
    #[inline]
    pub const fn luminance(self) -> f32 {
        0.2126 * self.r + 0.7152 * self.g + 0.0722 * self.b
    }

    /// Krzysztof Narkowicz ACES Filmic tone mapping (`[0, 1]`).
    #[must_use]
    pub fn aces_filmic_tonemap(self) -> Self {
        let map = |x: f32| {
            let x = x.max(0.0);
            ((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14)).clamp(0.0, 1.0)
        };
        Self::new(map(self.r), map(self.g), map(self.b), self.a)
    }

    /// AgX tone mapping (Troy Sobotka inset + sigmoid + outset, `[0, 1]`).
    #[must_use]
    pub fn agx_tonemap(self) -> Self {
        let r = self.r.max(1e-10);
        let g = self.g.max(1e-10);
        let b = self.b.max(1e-10);
        // AgX inset matrix
        let ir = 0.842_479_06 * r + 0.078_433_6 * g + 0.079_223_75 * b;
        let ig = 0.042_328_24 * r + 0.878_468_63 * g + 0.079_166_13 * b;
        let ib = 0.042_375_65 * r + 0.078_433_6 * g + 0.879_143 * b;

        let min_ev = -12.47393_f32;
        let max_ev = 4.026069_f32;
        let encode = |v: f32| {
            let ev = v.max(1e-10).log2().clamp(min_ev, max_ev);
            let norm = (ev - min_ev) / (max_ev - min_ev);
            agx_contrast_approx(norm).clamp(0.0, 1.0)
        };
        let er = encode(ir);
        let eg = encode(ig);
        let eb = encode(ib);

        // AgX outset inverse matrix
        let or = (1.196_879 * er - 0.098_020_88 * eg - 0.099_029_74 * eb).max(0.0);
        let og = (-0.052_896_85 * er + 1.151_903_1 * eg - 0.098_961_18 * eb).max(0.0);
        let ob = (-0.052_971_64 * er - 0.098_043_45 * eg + 1.151_073_7 * eb).max(0.0);

        Self::new(
            or.powf(2.2).clamp(0.0, 1.0),
            og.powf(2.2).clamp(0.0, 1.0),
            ob.powf(2.2).clamp(0.0, 1.0),
            self.a,
        )
    }

    /// Returns `[r, g, b, a]` in linear space.
    #[must_use]
    #[inline]
    pub const fn to_array(self) -> [f32; 4] {
        [self.r, self.g, self.b, self.a]
    }

    /// Returns `[r, g, b]` in linear space.
    #[must_use]
    #[inline]
    pub const fn to_rgb_array(self) -> [f32; 3] {
        [self.r, self.g, self.b]
    }
}
