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
    tension: f32,
}

impl CatmullRomCurve3 {
    /// Creates a validated Catmull-Rom curve requiring at least 2 finite control points.
    ///
    /// Defaults `tension` to `0.5` (matching Three.js standard Catmull-Rom when
    /// `curve_type` is [`CatmullRomType::Uniform`]).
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
            tension: 0.5,
        })
    }

    /// Configures the Cardinal-Hermite tension used for [`CatmullRomType::Uniform`].
    ///
    /// Matches Three.js `CatmullRomCurve3.tension` (default `0.5`). Ignored for
    /// [`CatmullRomType::Centripetal`] and [`CatmullRomType::Chordal`].
    pub fn with_tension(mut self, tension: f32) -> Result<Self, MathError> {
        if !tension.is_finite() {
            return Err(MathError::NonFiniteInput {
                context: "CatmullRomCurve3::with_tension",
            });
        }
        self.tension = tension;
        Ok(self)
    }

    /// Returns the Cardinal-Hermite tension factor (default `0.5`).
    #[must_use]
    pub const fn tension(&self) -> f32 {
        self.tension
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
    ///
    /// Uniform evaluation preserves its ordinary finite result. If a finite
    /// parameter produces a nonfinite component, a conservative widened retry
    /// may recover the point without changing any already-finite component.
    /// Uncertifiable or unrepresentable retries keep the original result.
    #[must_use]
    pub fn point_at(&self, t: f32) -> Vec3 {
        let n = self.points.len();
        let finite_parameter = t.is_finite();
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
            (
                self.points[i0],
                self.points[i1],
                self.points[i2],
                self.points[i3],
            )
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

        match self.curve_type {
            CatmullRomType::Uniform => {
                let old = catmull_rom_cardinal(p0, p1, p2, p3, local_t, self.tension);
                if old.is_finite() || !finite_parameter || !local_t.is_finite() {
                    old
                } else {
                    self.recover_uniform_point(seg, local_t, old).unwrap_or(old)
                }
            }
            CatmullRomType::Centripetal => catmull_rom_barry_goldman(p0, p1, p2, p3, local_t, 0.5),
            CatmullRomType::Chordal => catmull_rom_barry_goldman(p0, p1, p2, p3, local_t, 1.0),
        }
    }

    fn recover_uniform_point(&self, seg: usize, u: f32, old: Vec3) -> Option<Vec3> {
        let n = self.points.len();
        // Use the original authored neighbors, not the rounded or overflowing
        // f32 endpoint extrapolations used by the ordinary evaluator.
        let p1 = self.points[seg].to_array().map(f64::from);
        let p2 = self.points[(seg + 1) % n].to_array().map(f64::from);
        let prev = if self.closed {
            Some(self.points[(seg + n - 1) % n])
        } else {
            seg.checked_sub(1).map(|i| self.points[i])
        };
        let next = if self.closed {
            Some(self.points[(seg + 2) % n])
        } else {
            self.points.get(seg + 2).copied()
        };
        let prev = prev.map(|p| p.to_array().map(f64::from));
        let next = next.map(|p| p.to_array().map(f64::from));
        let mut result = old.to_array();
        for (i, component) in result.iter_mut().enumerate() {
            if !component.is_finite() {
                *component = certified_cardinal_lane(
                    prev.map(|p| p[i]),
                    p1[i],
                    p2[i],
                    next.map(|p| p[i]),
                    f64::from(u),
                    f64::from(self.tension),
                )?;
            }
        }
        Some(Vec3::from_array(result))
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

fn catmull_rom_cardinal(p0: Vec3, p1: Vec3, p2: Vec3, p3: Vec3, u: f32, tension: f32) -> Vec3 {
    let t0 = (p2 - p0) * tension;
    let t1 = (p3 - p1) * tension;
    let c0 = p1;
    let c1 = t0;
    let c2 = p1 * -3.0 + p2 * 3.0 - t0 * 2.0 - t1;
    let c3 = p1 * 2.0 - p2 * 2.0 + t0 + t1;
    let u2 = u * u;
    let u3 = u2 * u;
    c0 + c1 * u + c2 * u2 + c3 * u3
}

// Each recovered scalar starts with exact promoted f32 inputs. Coordinates,
// tension and local u are multiples of 2^-149; even after one tension
// product and three Horner products, nonzero residuals are at least 2^-745.
// The short sums and products also have ample f64 exponent headroom. Require
// exact individual operations rather than silently dropping uncertain tails.
fn cardinal_exact_sum(a: f64, b: f64) -> Option<f64> {
    let (sum, residual) = sphere_two_sum(a, b);
    (sum.is_finite() && residual == 0.0).then_some(sum)
}

fn cardinal_exact_product(a: f64, b: f64) -> Option<f64> {
    let product = a * b;
    (product.is_finite() && a.mul_add(b, -product) == 0.0).then_some(product)
}

fn certified_cardinal_lane(
    p0: Option<f64>,
    p1: f64,
    p2: f64,
    p3: Option<f64>,
    u: f64,
    tension: f64,
) -> Option<f32> {
    // Exact endpoints do not depend on extrapolated neighbors or tension.
    if u == 0.0 {
        return Some(p1 as f32);
    }
    if u == 1.0 {
        return Some(p2 as f32);
    }
    let p0 = match p0 {
        Some(p) => p,
        None => cardinal_exact_sum(p1, cardinal_exact_sum(p1, -p2)?)?,
    };
    let p3 = match p3 {
        Some(p) => p,
        None => cardinal_exact_sum(p2, cardinal_exact_sum(p2, -p1)?)?,
    };
    let t0 = cardinal_exact_product(cardinal_exact_sum(p2, -p0)?, tension)?;
    let t1 = cardinal_exact_product(cardinal_exact_sum(p3, -p1)?, tension)?;
    let c2 = cardinal_exact_sum(
        cardinal_exact_product(p1, -3.0)?,
        cardinal_exact_product(p2, 3.0)?,
    )?;
    let c2 = cardinal_exact_sum(c2, -cardinal_exact_product(t0, 2.0)?)?;
    let c2 = cardinal_exact_sum(c2, -t1)?;
    let c3 = cardinal_exact_sum(
        cardinal_exact_product(p1, 2.0)?,
        -cardinal_exact_product(p2, 2.0)?,
    )?;
    let c3 = cardinal_exact_sum(cardinal_exact_sum(c3, t0)?, t1)?;
    let value = cardinal_exact_sum(cardinal_exact_product(c3, u)?, c2)?;
    let value = cardinal_exact_sum(cardinal_exact_product(value, u)?, t0)?;
    let value = cardinal_exact_sum(cardinal_exact_product(value, u)?, p1)? as f32;
    value.is_finite().then_some(value)
}

fn catmull_rom_barry_goldman(p0: Vec3, p1: Vec3, p2: Vec3, p3: Vec3, u: f32, alpha: f32) -> Vec3 {
    let knot = |ti: f32, a: Vec3, b: Vec3| -> f32 {
        let d = (b - a).length().max(1e-5);
        ti + d.powf(alpha)
    };
    let t0 = 0.0_f32;
    let evaluate = |t1: f32, t2: f32, t3: f32| {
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
    };

    // An exactly repeated outer neighbor has no authored chord length.
    // Give its knot interval the nondegenerate active interval instead
    // of a tiny artificial one, which otherwise flattens the end derivative.
    // Keep the legacy path for nonzero outer chords, repeated active
    // segments, endpoints, and insufficiently representable knot spans.
    if u > 0.0 && u < 1.0 && p1 != p2 && (p0 == p1 || p2 == p3) {
        let active_distance = (p2 - p1).length();
        let active = active_distance.powf(alpha);
        if active_distance >= 1e-5 && active.is_finite() && active >= 1e-4 {
            let t1 = if p0 == p1 { active } else { knot(t0, p0, p1) };
            let t2 = t1 + active;
            let t3 = if p2 == p3 {
                t2 + active
            } else {
                knot(t2, p2, p3)
            };
            if t3.is_finite() && t1 > t0 && t2 > t1 && t3 > t2 {
                let corrected = evaluate(t1, t2, t3);
                if corrected.is_finite() {
                    return corrected;
                }
            }
        }
    }

    let t1 = knot(t0, p0, p1);
    let t2 = knot(t1, p1, p2);
    let t3 = knot(t2, p2, p3);
    evaluate(t1, t2, t3)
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

// Promoted products of finite represented f32 values are exact in f64.
// Keep a high word and one exact residual; if any secondary or final
// residual would be lost, leave the exceptional calculation uncertified.
fn plane_certified_numerator(normal: Vec3, point: Vec3, d: f32) -> Option<f64> {
    if !normal.is_finite() || normal == Vec3::ZERO || !point.is_finite() || !d.is_finite() {
        return None;
    }
    let [nx, ny, nz] = normal.to_array().map(f64::from);
    let [x, y, z] = point.to_array().map(f64::from);
    let (mut high, mut low) = (0.0, 0.0);
    for term in [nx * x, ny * y, nz * z, f64::from(d)] {
        let (sum, error) = sphere_two_sum(high, term);
        let (residual, secondary) = sphere_two_sum(low, error);
        if secondary != 0.0 {
            return None;
        }
        high = sum;
        low = residual;
    }
    let (sum, remainder) = sphere_two_sum(high, low);
    (remainder == 0.0 && sum.is_finite()).then_some(sum)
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
    ///
    /// Preserves the ordinary finite offset. For an overflowing offset,
    /// retries with the certified widened sum of the represented terms.
    /// Returns [`MathError::InvalidRange`] if no finite offset can be recovered.
    pub fn from_point_normal(point: Vec3, normal: Vec3) -> Result<Self, MathError> {
        if !point.is_finite() || !normal.is_finite() {
            return Err(MathError::NonFiniteInput {
                context: "Plane::from_point_normal",
            });
        }
        let n = normal.try_normalize().ok_or(MathError::DegenerateInput {
            context: "Plane::from_point_normal",
        })?;
        let d = -n.dot(point);
        if d.is_finite() {
            return Ok(Self { normal: n, d });
        }
        let d = plane_certified_numerator(n, point, 0.0)
            .map(|value| (-value) as f32)
            .filter(|value| value.is_finite())
            .ok_or(MathError::InvalidRange {
                context: "Plane::from_point_normal",
            })?;
        Ok(Self { normal: n, d })
    }

    /// Signed distance from `point` to the plane.
    ///
    /// Preserves the ordinary finite result. For a nonfinite intermediate,
    /// retries with the certified widened sum; an uncertified or nonfinite
    /// narrowed result retains the original result.
    #[must_use]
    #[inline]
    pub fn distance_to_point(&self, point: Vec3) -> f32 {
        let distance = self.normal.dot(point) + self.d;
        if distance.is_finite() {
            return distance;
        }
        plane_certified_numerator(self.normal, point, self.d)
            .map(|value| value as f32)
            .filter(|value| value.is_finite())
            .unwrap_or(distance)
    }

    /// Intersects a ray `(origin, direction)` with the plane, returning hit distance `t >= 0`.
    ///
    /// Preserves the ordinary hit and denominator tolerance. A failed hit
    /// with an overflowing numerator and finite admissible denominator may
    /// recover using a certified widened numerator before division.
    #[must_use]
    pub fn intersect_ray(&self, origin: Vec3, direction: Vec3) -> Option<f32> {
        let denom = self.normal.dot(direction);
        if denom.abs() <= 1e-6 {
            return None;
        }
        let numerator = self.normal.dot(origin) + self.d;
        let t = -numerator / denom;
        if t >= 0.0 && t.is_finite() {
            return Some(t);
        }
        if numerator.is_finite() || !denom.is_finite() || !direction.is_finite() {
            return None;
        }
        let t = -plane_certified_numerator(self.normal, origin, self.d)? / f64::from(denom);
        // Reject a behind-origin hit before narrowing could round it to -0.
        if t < 0.0 {
            return None;
        }
        let t = t as f32;
        t.is_finite().then_some(t)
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

// The inputs below are finite represented f32 values. Promoted pair
// products are exact in f64, including the smallest subnormal products;
// these short sums also have ample f64 exponent headroom.
fn sphere_distance_terms(point: Vec3, center: Vec3) -> [f64; 9] {
    let [x, y, z] = point.to_array().map(f64::from);
    let [a, b, c] = center.to_array().map(f64::from);
    [
        x * x,
        a * a,
        -2.0 * (x * a),
        y * y,
        b * b,
        -2.0 * (y * b),
        z * z,
        c * c,
        -2.0 * (z * c),
    ]
}

fn sphere_two_sum(a: f64, b: f64) -> (f64, f64) {
    let sum = a + b;
    let b_virtual = sum - a;
    let residual = (a - (sum - b_virtual)) + (b - b_virtual);
    (sum, residual)
}

// Grow a fixed stack expansion with error-free additions. The highest
// nonzero component gives the exact sign, not a rounded magnitude.
fn sphere_exact_sign<const N: usize>(terms: [f64; N]) -> f64 {
    let mut expansion = [0.0; N];
    for (i, mut value) in terms.into_iter().enumerate() {
        for component in &mut expansion[..i] {
            let (sum, residual) = sphere_two_sum(value, *component);
            *component = residual;
            value = sum;
        }
        expansion[i] = value;
    }
    expansion
        .into_iter()
        .rev()
        .find(|&v| v != 0.0)
        .unwrap_or(0.0)
}

fn sphere_radius_covers(distance: [f64; 9], radius: f32) -> bool {
    let r = f64::from(radius);
    let mut terms = [0.0; 10];
    terms[..9].copy_from_slice(&distance);
    terms[9] = -(r * r);
    sphere_exact_sign(terms) <= 0.0
}

// Find the exact farthest squared distance in one pass, retaining its
// nine-term polynomial rather than a rounded squared distance. Then search
// the monotone nonnegative finite f32 radius words for the least enclosure.
fn sphere_outward_radius(points: &[Vec3], center: Vec3) -> Option<f32> {
    let mut farthest = [0.0; 9];
    for &point in points {
        let distance = sphere_distance_terms(point, center);
        let mut terms = [0.0; 18];
        terms[..9].copy_from_slice(&distance);
        for (term, previous) in terms[9..].iter_mut().zip(farthest) {
            *term = -previous;
        }
        if sphere_exact_sign(terms) > 0.0 {
            farthest = distance;
        }
    }
    if !sphere_radius_covers(farthest, f32::MAX) {
        return None;
    }
    let mut low = 0;
    let mut high = f32::MAX.to_bits();
    while low < high {
        let mid = low + (high - low) / 2;
        if sphere_radius_covers(farthest, f32::from_bits(mid)) {
            high = mid;
        } else {
            low = mid + 1;
        }
    }
    Some(f32::from_bits(low))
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

    /// Computes a bounding sphere from the axis-aligned midpoint of `points`.
    ///
    /// Preserves the ordinary finite calculation. If that calculation overflows,
    /// or gives a zero radius for distinct points, retries with a widened
    /// midpoint and the least finite radius enclosing the represented points at
    /// that center. Returns [`MathError::InvalidRange`] if no such radius fits.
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
        let radius = max_sq.sqrt();
        if center.is_finite() && radius.is_finite() && (radius != 0.0 || min == max) {
            return Ok(Self { center, radius });
        }
        let midpoint = |a, b| ((f64::from(a) + f64::from(b)) * 0.5) as f32;
        let center = Vec3::new(
            midpoint(min.x, max.x),
            midpoint(min.y, max.y),
            midpoint(min.z, max.z),
        );
        let radius = sphere_outward_radius(points, center).ok_or(MathError::InvalidRange {
            context: "BoundingSphere::from_points",
        })?;
        Ok(Self { center, radius })
    }

    fn has_finite_radius_and_center(&self) -> bool {
        self.center.is_finite() && self.radius.is_finite() && self.radius >= 0.0
    }

    /// Returns `true` if `point` lies inside or on the sphere.
    ///
    /// Preserves the ordinary finite comparison and its squared tolerance.
    /// For valid finite inputs whose intermediates overflow, compares the
    /// exact represented squared distance and radius with the same tolerance.
    #[must_use]
    pub fn contains_point(&self, point: Vec3) -> bool {
        let d = point - self.center;
        let distance = d.dot(d);
        let limit = self.radius * self.radius + 1e-6;
        if (distance.is_finite() && limit.is_finite())
            || !self.has_finite_radius_and_center()
            || !point.is_finite()
        {
            return distance <= limit;
        }
        let r = f64::from(self.radius);
        let mut terms = [0.0; 11];
        terms[..9].copy_from_slice(&sphere_distance_terms(point, self.center));
        terms[9] = -(r * r);
        terms[10] = -f64::from(1e-6_f32);
        sphere_exact_sign(terms) <= 0.0
    }

    /// Returns `true` if two spheres overlap or touch.
    ///
    /// Preserves the ordinary finite comparison and its squared tolerance.
    /// For valid finite inputs whose intermediates overflow, compares the
    /// exact represented squared distance and combined radius with that tolerance.
    #[must_use]
    pub fn intersects_sphere(&self, other: &Self) -> bool {
        let r = self.radius + other.radius;
        let d = other.center - self.center;
        let distance = d.dot(d);
        let limit = r * r + 1e-6;
        if (distance.is_finite() && limit.is_finite())
            || !self.has_finite_radius_and_center()
            || !other.has_finite_radius_and_center()
        {
            return distance <= limit;
        }
        let a = f64::from(self.radius);
        let b = f64::from(other.radius);
        let mut terms = [0.0; 13];
        terms[..9].copy_from_slice(&sphere_distance_terms(other.center, self.center));
        terms[9] = -(a * a);
        terms[10] = -(b * b);
        terms[11] = -2.0 * (a * b);
        terms[12] = -f64::from(1e-6_f32);
        sphere_exact_sign(terms) <= 0.0
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sample_pts() -> Vec<Vec3> {
        vec![
            Vec3::new(-4.0, 0.0, 1.0),
            Vec3::new(-1.0, 2.5, -0.5),
            Vec3::new(2.0, -1.5, 2.0),
            Vec3::new(5.0, 1.0, 0.0),
        ]
    }

    #[test]
    fn uniform_default_tension_matches_barry_goldman_alpha_zero() {
        let pts = sample_pts();
        let curve = CatmullRomCurve3::new(pts.clone(), false, CatmullRomType::Uniform).unwrap();
        assert_eq!(curve.tension(), 0.5);
        for i in 0..=20 {
            let t = i as f32 / 20.0;
            let got = curve.point_at(t);
            let segs = pts.len() - 1;
            let scaled = t * segs as f32;
            let seg = (scaled.floor() as usize).min(segs - 1);
            let u = (scaled - seg as f32).clamp(0.0, 1.0);
            let p1 = pts[seg];
            let p2 = pts[seg + 1];
            let p0 = if seg == 0 {
                p1 + (p1 - p2)
            } else {
                pts[seg - 1]
            };
            let p3 = if seg + 2 >= pts.len() {
                p2 + (p2 - p1)
            } else {
                pts[seg + 2]
            };
            let want = catmull_rom_barry_goldman(p0, p1, p2, p3, u, 0.0);
            assert!(
                (got - want).length() < 1e-5,
                "t={t}: got={got:?} want={want:?}"
            );
        }
    }

    #[test]
    fn custom_tension_changes_uniform_curve_and_preserves_endpoints() {
        let pts = sample_pts();
        let c03 = CatmullRomCurve3::new(pts.clone(), false, CatmullRomType::Uniform)
            .unwrap()
            .with_tension(0.3)
            .unwrap();
        let c07 = CatmullRomCurve3::new(pts.clone(), true, CatmullRomType::Uniform)
            .unwrap()
            .with_tension(0.7)
            .unwrap();
        assert!((c03.point_at(0.0) - pts[0]).length() < 1e-6);
        assert!((c03.point_at(1.0) - pts[3]).length() < 1e-6);
        assert!((c07.point_at(0.0) - pts[0]).length() < 1e-6);
        assert!((c07.point_at(1.0) - pts[0]).length() < 1e-6);

        let c05 = CatmullRomCurve3::new(pts, false, CatmullRomType::Uniform).unwrap();
        assert!((c03.point_at(0.17) - c05.point_at(0.17)).length() > 1e-2);
        assert!(c03.with_tension(f32::NAN).is_err());
        assert!(c05.with_tension(f32::INFINITY).is_err());
    }
}
