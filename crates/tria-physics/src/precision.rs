//! Higher precision local geometry for time-of-impact and ray queries.
use core::ops::{Add, Div, Mul, Neg, Sub};

use tria_math::{Quat, Vec3};

#[derive(Clone, Copy, Debug)]
pub(crate) struct Wide(pub [f64; 3]);

impl From<Vec3> for Wide {
    fn from(v: Vec3) -> Self {
        Self(v.to_array().map(f64::from))
    }
}

impl Wide {
    pub(crate) fn narrow(self) -> Vec3 {
        let [x, y, z] = self.0.map(|v| v as f32);
        Vec3::new(x, y, z)
    }

    pub(crate) fn dot(self, rhs: Self) -> f64 {
        self.0.into_iter().zip(rhs.0).map(|(a, b)| a * b).sum()
    }

    pub(crate) fn cross(self, rhs: Self) -> Self {
        let [a, b, c] = self.0;
        let [x, y, z] = rhs.0;
        Self([b * z - c * y, c * x - a * z, a * y - b * x])
    }

    pub(crate) fn length(self) -> f64 {
        self.dot(self).sqrt()
    }

    pub(crate) fn unit(self) -> Option<Self> {
        let length = self.length();
        (length > 0.0 && length.is_finite()).then(|| self / length)
    }

    /// Quaternion rotation without narrowing a long relative ray origin
    /// or its direction to f32. The rotation itself uses the represented
    /// quaternion components, normalized in f64.
    pub(crate) fn rotate(self, q: Quat) -> Option<Self> {
        let [w, x, y, z] = [q.w, q.x, q.y, q.z].map(f64::from);
        let length = (w * w + x * x + y * y + z * z).sqrt();
        if !(length > 0.0 && length.is_finite()) {
            return None;
        }
        let axis = Self([x / length, y / length, z / length]);
        let twice = axis.cross(self) * 2.0;
        let result = self + twice * (w / length) + axis.cross(twice);
        result.finite().then_some(result)
    }

    pub(crate) fn finite(self) -> bool {
        self.0.iter().all(|v| v.is_finite())
    }
}

impl Add for Wide {
    type Output = Self;
    fn add(self, rhs: Self) -> Self {
        Self(std::array::from_fn(|i| self.0[i] + rhs.0[i]))
    }
}
impl Sub for Wide {
    type Output = Self;
    fn sub(self, rhs: Self) -> Self {
        Self(std::array::from_fn(|i| self.0[i] - rhs.0[i]))
    }
}
impl Mul<f64> for Wide {
    type Output = Self;
    fn mul(self, rhs: f64) -> Self {
        Self(self.0.map(|v| v * rhs))
    }
}
impl Div<f64> for Wide {
    type Output = Self;
    fn div(self, rhs: f64) -> Self {
        Self(self.0.map(|v| v / rhs))
    }
}
impl Neg for Wide {
    type Output = Self;
    fn neg(self) -> Self {
        Self(self.0.map(|v| -v))
    }
}

/// Earliest entry into a ball (or into a cylinder with perpendicular projected
/// inputs). Starts inside return zero. Compute clearance at closest approach
/// rather than subtracting two large, nearly equal quadratic terms.
pub(crate) fn entry_distance(offset: Wide, direction: Wide, r: f64) -> Option<f64> {
    if !(offset.finite() && direction.finite() && r.is_finite() && r > 0.0) {
        return None;
    }
    let a = direction.dot(direction);
    let b = offset.dot(direction);
    let c = offset.dot(offset) - r * r;
    if c <= 0.0 {
        return Some(0.0);
    }
    if a <= 0.0 || b >= 0.0 {
        return None;
    }
    // The squared perpendicular clearance is independent of speed.
    let closest = offset + direction * (-b / a);
    let discriminant = a * (r * r - closest.dot(closest));
    if discriminant < 0.0 {
        return None;
    }
    // Reciprocal form of the entry root avoids losing near-zero entries.
    let distance = c / (-b + discriminant.sqrt());
    (distance.is_finite() && distance >= 0.0).then_some(distance)
}
