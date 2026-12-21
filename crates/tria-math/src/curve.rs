//! Splines, planes and bounding spheres for procedural geometry and cameras.

use crate::{MathError, Vec3};

/// Parameterization type for [`CatmullRomCurve3`].
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum CatmullRomType {
    /// Uniform (`alpha = 0.0`).
    Uniform,
    /// Centripetal (`alpha = 0.5`, cusp-free default).
    #[default]
    Centripetal,
    /// Chordal (`alpha = 1.0`).
    Chordal,
}

/// 3D Catmull-Rom spline curve.
#[derive(Debug, Clone, PartialEq)]
pub struct CatmullRomCurve3 {
    points: Vec<Vec3>,
    closed: bool,
    curve_type: CatmullRomType,
}

impl CatmullRomCurve3 {
    /// Creates a validated Catmull-Rom curve requiring at least 2 finite control points.
    pub fn new(
        points: Vec<Vec3>,
        closed: bool,
        curve_type: CatmullRomType,
    ) -> Result<Self, MathError> {
        if points.len() < 2 {
            return Err(MathError::InsufficientPoints {
                min: 2,
                got: points.len(),
            });
        }
        if !points.iter().all(|p| p.is_finite()) {
            return Err(MathError::NonFiniteInput {
                context: "CatmullRomCurve3::new",
            });
        }
        Ok(Self {
            points,
            closed,
            curve_type,
        })
    }

    /// Control points slice.
    #[must_use]
    pub fn points(&self) -> &[Vec3] {
        &self.points
    }

    /// Whether the curve loops back to the first point.
    #[must_use]
    pub const fn is_closed(&self) -> bool {
        self.closed
    }

    /// Evaluates the curve at `t` in `[0, 1]`.
    #[must_use]
    pub fn point_at(&self, t: f32) -> Vec3 {
        let n = self.points.len();
        let t = t.clamp(0.0, 1.0);
        let segs = if self.closed { n } else { n - 1 };
        let scaled = t * segs as f32;
        let seg = (scaled.floor() as usize).min(segs - 1);
        let local_t = (scaled - seg as f32).clamp(0.0, 1.0);

        let (p0, p1, p2, p3) = if self.closed {
            let i0 = (seg + n - 1) % n;
            let i1 = seg % n;
            let i2 = (seg + 1) % n;
            let i3 = (seg + 2) % n;
            (self.points[i0], self.points[i1], self.points[i2], self.points[i3])
        } else {
            let p1 = self.points[seg];
            let p2 = self.points[seg + 1];
            let p0 = if seg == 0 {
                p1 + (p1 - p2)
            } else {
                self.points[seg - 1]
            };
            let p3 = if seg + 2 >= n {
                p2 + (p2 - p1)
            } else {
                self.points[seg + 2]
            };
            (p0, p1, p2, p3)
        };

        let alpha = match self.curve_type {
            CatmullRomType::Uniform => 0.0,
            CatmullRomType::Centripetal => 0.5,
            CatmullRomType::Chordal => 1.0,
        };
        catmull_rom_barry_goldman(p0, p1, p2, p3, local_t, alpha)
    }

    /// Approximates the unit tangent at `t` using central finite differences.
    #[must_use]
    pub fn tangent_at(&self, t: f32) -> Vec3 {
        let eps = 1e-4_f32;
        let t0 = (t - eps).clamp(0.0, 1.0);
        let t1 = (t + eps).clamp(0.0, 1.0);
        let diff = self.point_at(t1) - self.point_at(t0);
        diff.try_normalize().unwrap_or(Vec3::Z)
    }

    /// Samples `count` evenly parameterized points along `[0, 1]`.
    #[must_use]
    pub fn sample_points(&self, count: usize) -> Vec<Vec3> {
        if count == 0 {
            return Vec::new();
        }
        if count == 1 {
            return vec![self.point_at(0.0)];
        }
        (0..count)
            .map(|i| self.point_at(i as f32 / (count - 1) as f32))
            .collect()
    }

    /// Computes approximate arc length using `steps` linear subdivisions.
    #[must_use]
    pub fn arc_length(&self, steps: usize) -> f32 {
        let s = steps.max(1);
        let mut total = 0.0_f32;
        let mut prev = self.point_at(0.0);
        for i in 1..=s {
            let cur = self.point_at(i as f32 / s as f32);
            total += (cur - prev).length();
            prev = cur;
        }
        total
    }
}

fn catmull_rom_barry_goldman(p0: Vec3, p1: Vec3, p2: Vec3, p3: Vec3, u: f32, alpha: f32) -> Vec3 {
    let knot = |ti: f32, a: Vec3, b: Vec3| -> f32 {
        let d = (b - a).length().max(1e-5);
        ti + d.powf(alpha)
    };
    let t0 = 0.0_f32;
    let t1 = knot(t0, p0, p1);
    let t2 = knot(t1, p1, p2);
    let t3 = knot(t2, p2, p3);
    let t = t1 + (t2 - t1) * u;

    let lerp_t = |a: Vec3, b: Vec3, ta: f32, tb: f32| -> Vec3 {
        let denom = (tb - ta).max(1e-6);
        a * ((tb - t) / denom) + b * ((t - ta) / denom)
    };
    let a1 = lerp_t(p0, p1, t0, t1);
    let a2 = lerp_t(p1, p2, t1, t2);
    let a3 = lerp_t(p2, p3, t2, t3);
    let b1 = lerp_t(a1, a2, t0, t2);
    let b2 = lerp_t(a2, a3, t1, t3);
    lerp_t(b1, b2, t1, t2)
}

/// 3D cubic Bezier curve.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct CubicBezierCurve3 {
    /// Start anchor.
    pub p0: Vec3,
    /// First control handle.
    pub p1: Vec3,
    /// Second control handle.
    pub p2: Vec3,
    /// End anchor.
    pub p3: Vec3,
}

impl CubicBezierCurve3 {
    /// Creates a validated cubic Bezier curve.
    pub fn new(p0: Vec3, p1: Vec3, p2: Vec3, p3: Vec3) -> Result<Self, MathError> {
        if !(p0.is_finite() && p1.is_finite() && p2.is_finite() && p3.is_finite()) {
            return Err(MathError::NonFiniteInput {
                context: "CubicBezierCurve3::new",
            });
        }
        Ok(Self { p0, p1, p2, p3 })
    }

    /// Evaluates the curve at `t` in `[0, 1]`.
    #[must_use]
    pub fn point_at(&self, t: f32) -> Vec3 {
        let t = t.clamp(0.0, 1.0);
        let u = 1.0 - t;
        let uu = u * u;
        let tt = t * t;
        self.p0 * (uu * u)
            + self.p1 * (3.0 * uu * t)
            + self.p2 * (3.0 * u * tt)
            + self.p3 * (tt * t)
    }

    /// Evaluates the unit tangent at `t` in `[0, 1]`.
    #[must_use]
    pub fn tangent_at(&self, t: f32) -> Vec3 {
        let t = t.clamp(0.0, 1.0);
        let u = 1.0 - t;
        let d = (self.p1 - self.p0) * (3.0 * u * u)
            + (self.p2 - self.p1) * (6.0 * u * t)
            + (self.p3 - self.p2) * (3.0 * t * t);
        d.try_normalize().unwrap_or(Vec3::Z)
    }
}

/// Infinite 3D plane defined by `dot(normal, p) + d = 0`.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Plane {
    /// Unit normal.
    pub normal: Vec3,
    /// Signed offset from origin.
    pub d: f32,
}

impl Plane {
    /// Creates a plane from a normal and offset `d`, normalizing the normal.
    pub fn new(normal: Vec3, d: f32) -> Result<Self, MathError> {
        if !normal.is_finite() || !d.is_finite() {
            return Err(MathError::NonFiniteInput {
                context: "Plane::new",
            });
        }
        let n = normal.try_normalize().ok_or(MathError::DegenerateInput {
            context: "Plane::new",
        })?;
        Ok(Self { normal: n, d })
    }

    /// Creates a plane passing through `point` with the given `normal`.
    pub fn from_point_normal(point: Vec3, normal: Vec3) -> Result<Self, MathError> {
        if !point.is_finite() || !normal.is_finite() {
            return Err(MathError::NonFiniteInput {
                context: "Plane::from_point_normal",
            });
        }
        let n = normal.try_normalize().ok_or(MathError::DegenerateInput {
            context: "Plane::from_point_normal",
        })?;
        Ok(Self {
            normal: n,
            d: -n.dot(point),
        })
    }

    /// Signed distance from `point` to the plane.
    #[must_use]
    #[inline]
    pub fn distance_to_point(&self, point: Vec3) -> f32 {
        self.normal.dot(point) + self.d
    }

    /// Intersects a ray `(origin, direction)` with the plane, returning hit distance `t >= 0`.
    #[must_use]
    pub fn intersect_ray(&self, origin: Vec3, direction: Vec3) -> Option<f32> {
        let denom = self.normal.dot(direction);
        if denom.abs() <= 1e-6 {
            return None;
        }
        let t = -(self.normal.dot(origin) + self.d) / denom;
        (t >= 0.0 && t.is_finite()).then_some(t)
    }
}

/// Bounding sphere in 3D space.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct BoundingSphere {
    /// Center point.
    pub center: Vec3,
    /// Non-negative radius.
    pub radius: f32,
}

impl BoundingSphere {
    /// Creates a validated bounding sphere.
    pub fn new(center: Vec3, radius: f32) -> Result<Self, MathError> {
        if !center.is_finite() || !radius.is_finite() {
            return Err(MathError::NonFiniteInput {
                context: "BoundingSphere::new",
            });
        }
        if radius < 0.0 {
            return Err(MathError::InvalidRange {
                context: "BoundingSphere::new",
            });
        }
        Ok(Self { center, radius })
    }

    /// Computes a bounding sphere enclosing `points`.
    pub fn from_points(points: &[Vec3]) -> Result<Self, MathError> {
        if points.is_empty() {
            return Err(MathError::InsufficientPoints { min: 1, got: 0 });
        }
        let mut min = points[0];
        let mut max = points[0];
        for &p in points {
            if !p.is_finite() {
                return Err(MathError::NonFiniteInput {
                    context: "BoundingSphere::from_points",
                });
            }
            min = min.min(p);
            max = max.max(p);
        }
        let center = (min + max) * 0.5;
        let mut max_sq = 0.0_f32;
        for &p in points {
            let d = p - center;
            max_sq = max_sq.max(d.dot(d));
        }
        Ok(Self {
            center,
            radius: max_sq.sqrt(),
        })
    }

    /// Returns `true` if `point` lies inside or on the sphere.
    #[must_use]
    pub fn contains_point(&self, point: Vec3) -> bool {
        let d = point - self.center;
        d.dot(d) <= self.radius * self.radius + 1e-6
    }

    /// Returns `true` if two spheres overlap or touch.
    #[must_use]
    pub fn intersects_sphere(&self, other: &Self) -> bool {
        let r = self.radius + other.radius;
        let d = other.center - self.center;
        d.dot(d) <= r * r + 1e-6
    }
}
