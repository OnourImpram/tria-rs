//! Immediate closed sphere-volume queries against supported primitive geometry.
use crate::{ColliderShape, RigidBody, collision::unturned, precision::Wide};

fn positive_finite(value: f32) -> bool {
    value.is_finite() && value > 0.0
}

// Error-free addition for finite f64 products. The exact predicate below
// uses only original promoted f32 products (each is representable in f64)
// and powers of two, well within the f64 exponent range.
fn two_sum(a: f64, b: f64) -> (f64, f64) {
    let sum = a + b;
    let b_virtual = sum - a;
    let residual = (a - (sum - b_virtual)) + (b - b_virtual);
    (sum, residual)
}

fn exact_spherical_overlap(
    center: Wide,
    position: Wide,
    query_radius: f64,
    body_radius: f64,
) -> bool {
    let [x, y, z] = center.0;
    let [a, b, c] = position.0;
    // Expand ||center - position||² - (query_radius + body_radius)².
    // Each input is an exactly promoted finite f32, so each product is
    // exact in f64. This avoids losing a small relative-position or
    // combined-radius component before the boundary comparison.
    let terms = [
        x * x,
        a * a,
        -2.0 * (x * a),
        y * y,
        b * b,
        -2.0 * (y * b),
        z * z,
        c * c,
        -2.0 * (z * c),
        -(query_radius * query_radius),
        -(body_radius * body_radius),
        -2.0 * (query_radius * body_radius),
    ];
    // Grow a fixed stack expansion from least to greatest significance.
    // Error-free TwoSum preserves all low components, so the most
    // significant nonzero term gives the exact sign of the polynomial.
    let mut expansion = [0.0; 12];
    for (i, mut value) in terms.into_iter().enumerate() {
        for component in &mut expansion[..i] {
            let (sum, residual) = two_sum(value, *component);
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
        <= 0.0
}

fn spherical_overlap(center: Wide, position: Wide, query_radius: f64, body_radius: f64) -> bool {
    let delta = center - position;
    let distance = delta.dot(delta);
    let combined = query_radius + body_radius;
    let limit = combined * combined;
    let difference = distance - limit;
    // The promoted ordinary calculation has only a few relative rounding
    // steps (subtractions, squares, and sums). Away from the boundary the
    // sign is reliable; near it use the exact polynomial sign, not an
    // epsilon-expanded overlap region.
    let uncertainty = 32.0 * f64::EPSILON * (distance + limit);
    if difference.abs() > uncertainty {
        difference < 0.0
    } else {
        exact_spherical_overlap(center, position, query_radius, body_radius)
    }
}

/// Tests only a valid bounded primitive. The public query has already
/// checked the finite nonnegative sphere input; unsupported or unusable
/// body geometry never becomes a match.
pub(crate) fn overlaps(body: &RigidBody, center: Wide, query_radius: f64) -> bool {
    if !body.position.is_finite() {
        return false;
    }
    let position = Wide::from(body.position);
    match body.shape {
        ColliderShape::Sphere { radius } if positive_finite(radius) => {
            spherical_overlap(center, position, query_radius, f64::from(radius))
        }
        ColliderShape::Box { half_extents }
            if half_extents.to_array().into_iter().all(positive_finite) =>
        {
            let Some(local) = (center - position).rotate(unturned(body)) else {
                return false;
            };
            let half = half_extents.to_array().map(f64::from);
            let outside = Wide(core::array::from_fn(|i| {
                (local.0[i].abs() - half[i]).max(0.0)
            }));
            outside.dot(outside) <= query_radius * query_radius
        }
        ColliderShape::Capsule {
            radius,
            half_height,
        } if positive_finite(radius) && half_height.is_finite() && half_height >= 0.0 => {
            if half_height == 0.0 {
                // Its solid is exactly a sphere; retain the same robust
                // spherical boundary comparison, with no axis needed.
                return spherical_overlap(center, position, query_radius, f64::from(radius));
            }
            let Some(Wide([x, y, z])) = (center - position).rotate(unturned(body)) else {
                return false;
            };
            let axial = (y.abs() - f64::from(half_height)).max(0.0);
            let delta = Wide([x, axial, z]);
            let combined = query_radius + f64::from(radius);
            delta.dot(delta) <= combined * combined
        }
        _ => false,
    }
}

// Widened, outward-rounded intervals for a candidate on a closed segment.
// Exact dyadic operations retain point intervals, including rational
// tangencies tested before division. Uncertainty never expands a radius.
#[derive(Clone, Copy)]
struct Enclosed {
    low: f64,
    high: f64,
}

impl Enclosed {
    fn point(value: f64) -> Self {
        Self {
            low: value,
            high: value,
        }
    }

    fn sum(a: f64, b: f64) -> Self {
        let (value, residual) = two_sum(a, b);
        Self {
            low: if residual < 0.0 {
                value.next_down()
            } else {
                value
            },
            high: if residual > 0.0 {
                value.next_up()
            } else {
                value
            },
        }
    }

    fn product(a: f64, b: f64) -> Self {
        let value = a * b;
        if a == 0.0 || b == 0.0 {
            return Self::point(value);
        }
        // A residual itself can round to zero near the subnormal range.
        // Widen there even if the fused residual appears to vanish.
        if value.abs() < f64::MIN_POSITIVE / f64::EPSILON * 4.0 {
            return Self {
                low: value.next_down(),
                high: value.next_up(),
            };
        }
        let residual = a.mul_add(b, -value);
        Self {
            low: if residual < 0.0 {
                value.next_down()
            } else {
                value
            },
            high: if residual > 0.0 {
                value.next_up()
            } else {
                value
            },
        }
    }

    fn plus(self, other: Self) -> Self {
        Self {
            low: Self::sum(self.low, other.low).low,
            high: Self::sum(self.high, other.high).high,
        }
    }

    fn minus(self, other: Self) -> Self {
        self.plus(Self {
            low: -other.high,
            high: -other.low,
        })
    }

    fn times(self, other: Self) -> Self {
        let products = [
            Self::product(self.low, other.low),
            Self::product(self.low, other.high),
            Self::product(self.high, other.low),
            Self::product(self.high, other.high),
        ];
        Self {
            low: products.iter().fold(f64::INFINITY, |v, p| v.min(p.low)),
            high: products
                .iter()
                .fold(f64::NEG_INFINITY, |v, p| v.max(p.high)),
        }
    }

    fn scaled(self, scalar: f64) -> Self {
        self.times(Self::point(scalar))
    }

    fn abs(self) -> Self {
        if self.low >= 0.0 {
            self
        } else if self.high <= 0.0 {
            Self {
                low: -self.high,
                high: -self.low,
            }
        } else {
            Self {
                low: 0.0,
                high: self.high.max(-self.low),
            }
        }
    }

    fn positive_part(self) -> Self {
        Self {
            low: self.low.max(0.0),
            high: self.high.max(0.0),
        }
    }

    fn square_nonnegative(self) -> Self {
        Self {
            low: Self::product(self.low, self.low).low.max(0.0),
            high: Self::product(self.high, self.high).high,
        }
    }

    fn finite(self) -> bool {
        self.low.is_finite() && self.high.is_finite() && self.low <= self.high
    }
}

type EnclosedVec = [Enclosed; 3];

fn enclosed_cross(axis: [f64; 3], point: EnclosedVec) -> EnclosedVec {
    [
        point[2].scaled(axis[1]).minus(point[1].scaled(axis[2])),
        point[0].scaled(axis[2]).minus(point[2].scaled(axis[0])),
        point[1].scaled(axis[0]).minus(point[0].scaled(axis[1])),
    ]
}

fn local_sweep_point(
    point: Wide,
    position: Wide,
    rotation: Option<tria_math::Quat>,
) -> Option<(Wide, EnclosedVec)> {
    let delta = point - position;
    let input = std::array::from_fn(|i| Enclosed::sum(point.0[i], -position.0[i]));
    let Some(q) = rotation else {
        return Some((delta, input));
    };
    // Match Wide::rotate's represented normalized quaternion. Enclose the
    // calculation on the original widened relative inputs, not just the
    // rounded local endpoint (which can lose a small separation).
    let nominal = delta.rotate(q)?;
    let [w, x, y, z] = [q.w, q.x, q.y, q.z].map(f64::from);
    let length = (w * w + x * x + y * y + z * z).sqrt();
    let axis = [x / length, y / length, z / length];
    let twice = enclosed_cross(axis, input).map(|v| v.scaled(2.0));
    let cross = enclosed_cross(axis, twice);
    let bound = std::array::from_fn(|i| input[i].plus(twice[i].scaled(w / length)).plus(cross[i]));
    bound.iter().all(|v| v.finite()).then_some((nominal, bound))
}

#[derive(Clone, Copy)]
struct SweepParameter {
    numerator: f64,
    denominator: f64,
}

impl SweepParameter {
    fn at(self) -> f64 {
        self.numerator / self.denominator
    }

    fn interior(self) -> bool {
        self.numerator.is_finite()
            && self.denominator.is_finite()
            && self.numerator > 0.0
            && self.numerator < self.denominator
    }
}

// Verify a candidate point t=n/d without forming the rounded quotient.
// The actual core distance is evaluated regardless of which feature
// suggested the candidate. A rational stationary point such as t=1/5
// therefore retains exact represented dyadic tangency without tolerance.
fn certified_sweep_candidate(
    start: EnclosedVec,
    end: EnclosedVec,
    half: [f64; 3],
    radius: Enclosed,
    t: SweepParameter,
) -> bool {
    if !t.interior() {
        // The exact static endpoint predicates have already run.
        return false;
    }
    let n = t.numerator;
    let d = t.denominator;
    let a = Enclosed::sum(d, -n);
    let mut distance2 = Enclosed::point(0.0);
    for i in 0..3 {
        let position = start[i].times(a).plus(end[i].scaled(n));
        let excess = position
            .abs()
            .minus(Enclosed::product(half[i], d))
            .positive_part();
        distance2 = distance2.plus(excess.square_nonnegative());
    }
    let limit2 = radius.scaled(d).positive_part().square_nonnegative();
    distance2.finite() && limit2.finite() && distance2.high <= limit2.low
}

fn sweep_core(
    start: (Wide, EnclosedVec),
    end: (Wide, EnclosedVec),
    half: [f64; 3],
    radius: Enclosed,
) -> bool {
    let (s, s_bound) = start;
    let (e, e_bound) = end;
    let delta = e - s;
    let candidate = |t| certified_sweep_candidate(s_bound, e_bound, half, radius, t);
    // Squared exterior distance to the core is a continuous piecewise
    // quadratic. Each local axis can cross at most two slab boundaries:
    // six cuts plus the two closed segment endpoints, all on the stack.
    let zero = SweepParameter {
        numerator: 0.0,
        denominator: 1.0,
    };
    let mut cuts = [zero; 8];
    cuts[1] = SweepParameter {
        numerator: 1.0,
        denominator: 1.0,
    };
    let mut count = 2;
    for (axis, d) in delta.0.into_iter().enumerate() {
        if d == 0.0 {
            continue;
        }
        for boundary in [-half[axis], half[axis]] {
            let t = SweepParameter {
                numerator: (boundary - s.0[axis]) * d.signum(),
                denominator: d.abs(),
            };
            if t.interior() {
                if candidate(t) {
                    return true;
                }
                cuts[count] = t;
                count += 1;
            }
        }
    }
    let cuts = &mut cuts[..count];
    cuts.sort_unstable_by(|a, b| a.at().total_cmp(&b.at()));
    for interval in cuts.windows(2) {
        let lo = interval[0].at();
        let hi = interval[1].at();
        if lo >= hi {
            continue;
        }
        let mid = lo + (hi - lo) * 0.5;
        let sample = s + delta * mid;
        let mut offset = Wide([0.0; 3]);
        let mut slope = Wide([0.0; 3]);
        for (axis, h) in half.into_iter().enumerate() {
            let v = sample.0[axis];
            if v < -h || v > h {
                offset.0[axis] = s.0[axis] - v.signum() * h;
                slope.0[axis] = delta.0[axis];
            }
        }
        let denominator = slope.dot(slope);
        let t = if denominator > 0.0 {
            SweepParameter {
                numerator: -offset.dot(slope),
                denominator,
            }
        } else {
            SweepParameter {
                numerator: mid,
                denominator: 1.0,
            }
        };
        // No approximated closest-point or inflated-AABB acceptance:
        // even a stationary candidate from another feature must certify
        // its own actual point on the finite segment to be admitted.
        if candidate(t) {
            return true;
        }
    }
    false
}

/// Closed swept volume against one supported current primitive pose.
pub(crate) fn swept_overlaps(body: &RigidBody, start: Wide, end: Wide, radius: f64) -> bool {
    // Reuse the existing static endpoint predicates, including their
    // exact spherical boundary fallback and invalid geometry policy.
    if overlaps(body, start, radius) || overlaps(body, end, radius) {
        return true;
    }
    if !body.position.is_finite() {
        return false;
    }
    let (half, body_radius, rotation) = match body.shape {
        ColliderShape::Sphere { radius } if positive_finite(radius) => {
            ([0.0; 3], f64::from(radius), None)
        }
        ColliderShape::Box { half_extents }
            if half_extents.to_array().into_iter().all(positive_finite) =>
        {
            (
                half_extents.to_array().map(f64::from),
                0.0,
                Some(unturned(body)),
            )
        }
        ColliderShape::Capsule {
            radius,
            half_height,
        } if positive_finite(radius) && half_height.is_finite() && half_height >= 0.0 => {
            let rotation = (half_height != 0.0).then(|| unturned(body));
            (
                [0.0, f64::from(half_height), 0.0],
                f64::from(radius),
                rotation,
            )
        }
        _ => return false,
    };
    let position = Wide::from(body.position);
    let Some(start) = local_sweep_point(start, position, rotation) else {
        return false;
    };
    let Some(end) = local_sweep_point(end, position, rotation) else {
        return false;
    };
    sweep_core(start, end, half, Enclosed::sum(radius, body_radius))
}

// The mesh query uses the same enclosure arithmetic and represented pose
// convention as the primitive sweep. Its narrowphase is separate from
// contact/adjacency rules and never rounds a projected point onto the mesh.
pub(crate) struct MeshSphereQuery {
    center: Wide,
    center_bound: EnclosedVec,
    radius: f64,
}

impl MeshSphereQuery {
    pub(crate) fn new(body: &RigidBody, center: Wide, radius: f64) -> Option<Self> {
        if !body.position.is_finite() || !center.finite() || !radius.is_finite() || radius < 0.0 {
            return None;
        }
        let (center, center_bound) =
            local_sweep_point(center, Wide::from(body.position), Some(unturned(body)))?;
        Some(Self {
            center,
            center_bound,
            radius,
        })
    }

    // The minimum possible separation from the enclosed local center to
    // an AABB is a lower bound, not an acceptance test. Inconclusive bounds
    // keep the branch; only a definite separation can prune it.
    pub(crate) fn touches_bounds(&self, bounds: tria_geometry::Aabb) -> bool {
        let low = Wide::from(bounds.min());
        let high = Wide::from(bounds.max());
        let mut distance2 = Enclosed::point(0.0);
        for i in 0..3 {
            let below = Enclosed::sum(low.0[i], -self.center_bound[i].high).low;
            let above = Enclosed::sum(self.center_bound[i].low, -high.0[i]).low;
            let outside = Enclosed::point(below.max(above).max(0.0));
            distance2 = distance2.plus(outside.square_nonnegative());
        }
        // The finite f32 radius was promoted exactly; its square is exact.
        !distance2.finite() || distance2.low <= self.radius * self.radius
    }

    // A candidate with weights (d-u-v, u, v)/d is on the closed
    // triangle if each weight is nonnegative. Check feasibility and
    // compare the *scaled* actual residual instead of rounding u/d,
    // v/d and the reconstructed closest point. This also certifies
    // rational edge tangencies, strict point hits and adjacent misses.
    fn certify(&self, vertices: [Wide; 3], d: f64, u: f64, v: f64) -> bool {
        // F32 geometry and the represented normalized local center have
        // magnitudes far below 2^134. Bounding d to 2^320 also keeps
        // products and squared scaled residuals well inside finite f64
        // range, so interval min/max cannot hide an overflow or NaN.
        // Very ill-conditioned candidates outside this scope may miss.
        const MAX_DENOMINATOR: f64 = f64::from_bits(1343_u64 << 52); // 2^320
        if !(d > 0.0 && d <= MAX_DENOMINATOR && (0.0..=d).contains(&u) && (0.0..=d).contains(&v)) {
            return false;
        }
        let w = Enclosed::sum(d, -u).minus(Enclosed::point(v));
        if !w.finite() || w.low < 0.0 {
            return false;
        }
        let [a, b, c] = vertices;
        let mut distance2 = Enclosed::point(0.0);
        for i in 0..3 {
            let residual = self.center_bound[i]
                .scaled(d)
                .minus(w.scaled(a.0[i]))
                .minus(Enclosed::product(u, b.0[i]))
                .minus(Enclosed::product(v, c.0[i]));
            if !residual.finite() {
                return false;
            }
            distance2 = distance2.plus(residual.abs().square_nonnegative());
        }
        let limit2 = Enclosed::product(self.radius, d)
            .positive_part()
            .square_nonnegative();
        distance2.finite() && limit2.finite() && distance2.high <= limit2.low
    }

    pub(crate) fn touches_triangle(&self, corners: [tria_math::Vec3; 3]) -> bool {
        let vertices = corners.map(Wide::from);
        if !vertices.iter().all(|vertex| vertex.finite()) {
            return false;
        }
        // Evaluate the closed boundary explicitly. An edge's stationary
        // point is only a proposed feasible witness, so rounded dot
        // products cannot make a point off the triangle be admitted.
        for [i, j, k] in [[0, 1, 2], [1, 2, 0], [2, 0, 1]] {
            let edge_vertices = [vertices[i], vertices[j], vertices[k]];
            if self.certify(edge_vertices, 1.0, 0.0, 0.0) {
                return true;
            }
            let edge = vertices[j] - vertices[i];
            let d = edge.dot(edge);
            let u = (self.center - vertices[i]).dot(edge);
            if self.certify(edge_vertices, d, u, 0.0) {
                return true;
            }
        }
        // Orthogonal projection onto the supporting plane, expressed as
        // barycentric numerators with the squared area denominator. The
        // feasibility proof excludes candidates outside the closed face.
        let [a, b, c] = vertices;
        let ab = b - a;
        let ac = c - a;
        let aq = self.center - a;
        let normal = ab.cross(ac);
        let d = normal.dot(normal);
        let u = aq.cross(ac).dot(normal);
        let v = ab.cross(aq).dot(normal);
        self.certify(vertices, d, u, v)
    }
}


/// Two admitted local endpoint queries and a conservative certificate for
/// closed-segment/triangle pairs. This is independent of contact winding,
/// feature adjacency and simulated mesh-crossing impact rules.
pub(crate) struct MeshSweptSphereQuery {
    start: MeshSphereQuery,
    end: MeshSphereQuery,
}

impl MeshSweptSphereQuery {
    pub(crate) fn new(body: &RigidBody, start: Wide, end: Wide, radius: f64) -> Option<Self> {
        Some(Self {
            start: MeshSphereQuery::new(body, start, radius)?,
            end: MeshSphereQuery::new(body, end, radius)?,
        })
    }

    // The segment lies in the box enclosing both represented endpoints.
    // Distance from this box to a BVH node is only a lower bound.
    // An uncertain comparison retains the branch, never admits a hit.
    pub(crate) fn touches_bounds(&self, bounds: tria_geometry::Aabb) -> bool {
        let low = Wide::from(bounds.min());
        let high = Wide::from(bounds.max());
        let mut distance2 = Enclosed::point(0.0);
        for i in 0..3 {
            let s = self.start.center_bound[i];
            let e = self.end.center_bound[i];
            let below = Enclosed::sum(low.0[i], -s.high.max(e.high)).low;
            let above = Enclosed::sum(s.low.min(e.low), -high.0[i]).low;
            let outside = Enclosed::point(below.max(above).max(0.0));
            distance2 = distance2.plus(outside.square_nonnegative());
        }
        !distance2.finite() || distance2.low <= self.start.radius * self.start.radius
    }

    // Certificate of a feasible point pair, not a rounded minimum.
    // The interior path parameter is t/d and the closed triangle
    // barycentric weights are (d-u-v,u,v)/d. Endpoint admission is
    // delegated to the existing static query. A nominal minimizer can
    // be wrong without causing a false hit: compare the outward-enclosed
    // actual scaled residual only after checking both feasible points.
    fn certify(&self, vertices: [Wide; 3], d: f64, t: f64, u: f64, v: f64) -> bool {
        // The local represented endpoint and all stored vertices have
        // magnitude below 2^134. The same cap as the static certificate
        // keeps every scaled component and its squared norm finite in f64.
        const MAX_DENOMINATOR: f64 = f64::from_bits(1343_u64 << 52); // 2^320
        if !(d <= MAX_DENOMINATOR
            && t > 0.0
            && t < d
            && (0.0..=d).contains(&u)
            && (0.0..=d).contains(&v))
        {
            return false;
        }
        let left = Enclosed::sum(d, -t);
        let w = Enclosed::sum(d, -u).minus(Enclosed::point(v));
        if !left.finite() || left.low < 0.0 || !w.finite() || w.low < 0.0 {
            return false;
        }
        let [a, b, c] = vertices;
        let mut distance2 = Enclosed::point(0.0);
        for i in 0..3 {
            let residual = self.start.center_bound[i]
                .times(left)
                .plus(self.end.center_bound[i].scaled(t))
                .minus(w.scaled(a.0[i]))
                .minus(Enclosed::product(u, b.0[i]))
                .minus(Enclosed::product(v, c.0[i]));
            if !residual.finite() {
                return false;
            }
            distance2 = distance2.plus(residual.abs().square_nonnegative());
        }
        let limit2 = Enclosed::product(self.start.radius, d)
            .positive_part()
            .square_nonnegative();
        distance2.finite() && limit2.finite() && distance2.high <= limit2.low
    }

    pub(crate) fn touches_triangle(&self, corners: [tria_math::Vec3; 3]) -> bool {
        // Preserve the closed static sphere predicates for both endpoints.
        if self.start.touches_triangle(corners) || self.end.touches_triangle(corners) {
            return true;
        }
        let vertices = corners.map(Wide::from);
        if !vertices.iter().all(|v| v.finite()) {
            return false;
        }
        let origin = self.start.center;
        let step = self.end.center - origin;
        let length2 = step.dot(step);

        // Closed triangle boundary: vertex versus interior segment, and
        // segment versus each edge. Use the shared cross-product squared
        // denominator instead of subtracting a nearly equal pair of dot
        // products. Parallel pairs have an endpoint-of-either witness.
        for [i, j, k] in [[0, 1, 2], [1, 2, 0], [2, 0, 1]] {
            let ordered = [vertices[i], vertices[j], vertices[k]];
            let edge = ordered[1] - ordered[0];
            let offset = origin - ordered[0];
            let t = -offset.dot(step);
            if self.certify(ordered, length2, t, 0.0, 0.0) {
                return true;
            }
            let cross = step.cross(edge);
            let d = cross.dot(cross);
            let t = -offset.cross(edge).dot(cross);
            let u = offset.cross(step).dot(edge.cross(step));
            if self.certify(ordered, d, t, u, 0.0) {
                return true;
            }
        }

        // Nonparallel segment/supporting-plane intersection, with common
        // determinant and closed barycentric numerators. A parallel
        // projected path either has an endpoint over the face or reaches
        // the boundary; those candidates have already been considered.
        let [a, b, c] = vertices;
        let ab = b - a;
        let ac = c - a;
        let cross = step.cross(ac);
        let determinant = ab.dot(cross);
        let offset = origin - a;
        let q = offset.cross(ab);
        let sign = determinant.signum();
        self.certify(
            vertices,
            determinant.abs(),
            sign * ac.dot(q),
            sign * offset.dot(cross),
            sign * step.dot(q),
        )
    }
}
