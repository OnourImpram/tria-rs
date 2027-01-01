//! Two-component single-precision vector.

use core::fmt;
use core::ops::{Add, AddAssign, Div, DivAssign, Mul, MulAssign, Neg, Sub, SubAssign};

use crate::{MathError, Vec3};

/// A two-component single-precision vector.
#[derive(Debug, Clone, Copy, PartialEq, Default)]
#[repr(C)]
pub struct Vec2 {
    /// X component.
    pub x: f32,
    /// Y component.
    pub y: f32,
}

impl Vec2 {
    /// `(0.0, 0.0)`.
    pub const ZERO: Self = Self::new(0.0, 0.0);
    /// `(1.0, 1.0)`.
    pub const ONE: Self = Self::new(1.0, 1.0);
    /// `(1.0, 0.0)`.
    pub const X: Self = Self::new(1.0, 0.0);
    /// `(0.0, 1.0)`.
    pub const Y: Self = Self::new(0.0, 1.0);

    /// Creates a vector.
    #[must_use]
    #[inline]
    pub const fn new(x: f32, y: f32) -> Self {
        Self { x, y }
    }

    /// Creates a vector with both components set to `v`.
    #[must_use]
    #[inline]
    pub const fn splat(v: f32) -> Self {
        Self { x: v, y: v }
    }

    /// Returns `true` when all components are finite.
    #[must_use]
    #[inline]
    pub fn is_finite(self) -> bool {
        self.x.is_finite() && self.y.is_finite()
    }

    /// Dot product.
    #[must_use]
    #[inline]
    pub const fn dot(self, rhs: Self) -> f32 {
        self.x * rhs.x + self.y * rhs.y
    }

    /// Squared Euclidean length.
    #[must_use]
    #[inline]
    pub const fn length_squared(self) -> f32 {
        self.dot(self)
    }

    /// Euclidean length.
    #[must_use]
    #[inline]
    pub fn length(self) -> f32 {
        let squared = self.length_squared();
        if squared.is_normal() || self == Self::ZERO || !self.is_finite() {
            squared.sqrt()
        } else {
            self.wide_length() as f32
        }
    }

    // Every finite f32 square is safely representable in f64, even when
    // the f32 squared norm underflows or overflows.
    fn wide_length(self) -> f64 {
        let [x, y] = self.to_array().map(f64::from);
        (x * x + y * y).sqrt()
    }

    /// Distance to `rhs`.
    #[must_use]
    #[inline]
    pub fn distance(self, rhs: Self) -> f32 {
        (self - rhs).length()
    }

    /// Returns a unit vector or `Vec2::ZERO` if degenerate.
    #[must_use]
    #[inline]
    pub fn normalize(self) -> Self {
        self.try_normalize().unwrap_or(Self::ZERO)
    }

    /// Checked normalization returning an error on non-finite or zero-length input.
    #[inline]
    pub fn try_normalize(self) -> Result<Self, MathError> {
        if !self.is_finite() {
            return Err(MathError::NonFiniteInput {
                context: "Vec2::try_normalize",
            });
        }
        if self == Self::ZERO {
            return Err(MathError::DegenerateInput {
                context: "Vec2::try_normalize",
            });
        }
        let len_sq = self.length_squared();
        if len_sq.is_normal() {
            // Preserve ordinary reciprocal-multiply rounding exactly.
            let inv = 1.0 / len_sq.sqrt();
            return Ok(Self::new(self.x * inv, self.y * inv));
        }
        // Normalize before narrowing the length, which may be subnormal
        // or exceed f32::MAX even though the unit vector is representable.
        let length = self.wide_length();
        Ok(Self::new(
            (f64::from(self.x) / length) as f32,
            (f64::from(self.y) / length) as f32,
        ))
    }

    /// Perpendicular vector rotated 90 degrees counter-clockwise: `(-y, x)`.
    #[must_use]
    #[inline]
    pub const fn perp(self) -> Self {
        Self::new(-self.y, self.x)
    }

    /// 2D cross product scalar (`x1*y2 - y1*x2`).
    #[must_use]
    #[inline]
    pub const fn perp_dot(self, rhs: Self) -> f32 {
        self.x * rhs.y - self.y * rhs.x
    }

    /// Linear interpolation between `self` and `rhs`.
    #[must_use]
    #[inline]
    pub const fn lerp(self, rhs: Self, t: f32) -> Self {
        Self::new(self.x + (rhs.x - self.x) * t, self.y + (rhs.y - self.y) * t)
    }

    /// Angle relative to `+X` in radians `[-π, π]`.
    #[must_use]
    #[inline]
    pub fn angle(self) -> f32 {
        self.y.atan2(self.x)
    }

    /// Unsigned angle between two vectors in radians `[0, π]`.
    pub fn angle_between(self, rhs: Self) -> Result<f32, MathError> {
        let a = self.try_normalize()?;
        let b = rhs.try_normalize()?;
        Ok(a.dot(b).clamp(-1.0, 1.0).acos())
    }

    /// Component-wise minimum.
    #[must_use]
    #[inline]
    pub fn min(self, rhs: Self) -> Self {
        Self::new(self.x.min(rhs.x), self.y.min(rhs.y))
    }

    /// Component-wise maximum.
    #[must_use]
    #[inline]
    pub fn max(self, rhs: Self) -> Self {
        Self::new(self.x.max(rhs.x), self.y.max(rhs.y))
    }

    /// Component-wise clamp.
    #[must_use]
    #[inline]
    pub fn clamp(self, min: Self, max: Self) -> Self {
        Self::new(self.x.clamp(min.x, max.x), self.y.clamp(min.y, max.y))
    }

    /// Component-wise absolute value.
    #[must_use]
    #[inline]
    pub fn abs(self) -> Self {
        Self::new(self.x.abs(), self.y.abs())
    }

    /// Extends to [`Vec3`] by appending `z`.
    #[must_use]
    #[inline]
    pub const fn extend(self, z: f32) -> Vec3 {
        Vec3::new(self.x, self.y, z)
    }

    /// Converts to `[x, y]`.
    #[must_use]
    #[inline]
    pub const fn to_array(self) -> [f32; 2] {
        [self.x, self.y]
    }

    /// Builds from `[x, y]`.
    #[must_use]
    #[inline]
    pub const fn from_array(a: [f32; 2]) -> Self {
        Self::new(a[0], a[1])
    }
}

impl Add for Vec2 {
    type Output = Self;
    fn add(self, rhs: Self) -> Self {
        Self::new(self.x + rhs.x, self.y + rhs.y)
    }
}
impl AddAssign for Vec2 {
    fn add_assign(&mut self, rhs: Self) {
        self.x += rhs.x;
        self.y += rhs.y;
    }
}
impl Sub for Vec2 {
    type Output = Self;
    fn sub(self, rhs: Self) -> Self {
        Self::new(self.x - rhs.x, self.y - rhs.y)
    }
}
impl SubAssign for Vec2 {
    fn sub_assign(&mut self, rhs: Self) {
        self.x -= rhs.x;
        self.y -= rhs.y;
    }
}
impl Mul<f32> for Vec2 {
    type Output = Self;
    fn mul(self, rhs: f32) -> Self {
        Self::new(self.x * rhs, self.y * rhs)
    }
}
impl Mul<Vec2> for f32 {
    type Output = Vec2;
    fn mul(self, rhs: Vec2) -> Vec2 {
        Vec2::new(self * rhs.x, self * rhs.y)
    }
}
impl Mul<Vec2> for Vec2 {
    type Output = Self;
    fn mul(self, rhs: Self) -> Self {
        Self::new(self.x * rhs.x, self.y * rhs.y)
    }
}
impl MulAssign<f32> for Vec2 {
    fn mul_assign(&mut self, rhs: f32) {
        self.x *= rhs;
        self.y *= rhs;
    }
}
impl Div<f32> for Vec2 {
    type Output = Self;
    fn div(self, rhs: f32) -> Self {
        Self::new(self.x / rhs, self.y / rhs)
    }
}
impl DivAssign<f32> for Vec2 {
    fn div_assign(&mut self, rhs: f32) {
        self.x /= rhs;
        self.y /= rhs;
    }
}
impl Neg for Vec2 {
    type Output = Self;
    fn neg(self) -> Self {
        Self::new(-self.x, -self.y)
    }
}
impl From<[f32; 2]> for Vec2 {
    fn from(a: [f32; 2]) -> Self {
        Self::from_array(a)
    }
}
impl From<Vec2> for [f32; 2] {
    fn from(v: Vec2) -> Self {
        v.to_array()
    }
}
impl fmt::Display for Vec2 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "Vec2({}, {})", self.x, self.y)
    }
}
