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
