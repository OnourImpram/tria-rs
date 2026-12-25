//! Staged contact velocity and position response with finite wide fallbacks.

use tria_math::{Mat3, Vec3};

use crate::{RigidBody, precision::Wide};

fn transform(matrix: Mat3, v: Wide) -> Wide {
    Wide::from(matrix.col(0)) * v.0[0]
        + Wide::from(matrix.col(1)) * v.0[1]
        + Wide::from(matrix.col(2)) * v.0[2]
}

/// Apply a contact impulse to both bodies, or leave both untouched.
///
/// Keep the ordinary f32 operation order. If an intermediate overflows, the
/// same represented inputs can still produce four finite final velocities:
/// form the impulse, rotational moment, inertia response and sum in f64
/// before narrowing. The caller commits its accumulator only on success.
pub(crate) fn apply(
    bodies: &mut [RigidBody],
    [a, b]: [usize; 2],
    [ma, mb]: [f32; 2],
    [ia, ib]: [Mat3; 2],
    [ra, rb]: [Vec3; 2],
    impulse: Vec3,
    precise_impulse: impl FnOnce() -> Wide,
) -> bool {
    let (va, wa) = (bodies[a].velocity, bodies[a].angular_velocity);
    let (vb, wb) = (bodies[b].velocity, bodies[b].angular_velocity);
    let mut next = [
        va - impulse * ma,
        wa - ia.mul_vec3(ra.cross(impulse)),
        vb + impulse * mb,
        wb + ib.mul_vec3(rb.cross(impulse)),
    ];
    let finite = |v: &[Vec3; 4]| v.iter().all(|v| v.is_finite());
    if !finite(&next) {
        let impulse = precise_impulse();
        next = [
            (Wide::from(va) - impulse * f64::from(ma)).narrow(),
            (Wide::from(wa) - transform(ia, Wide::from(ra).cross(impulse))).narrow(),
            (Wide::from(vb) + impulse * f64::from(mb)).narrow(),
            (Wide::from(wb) + transform(ib, Wide::from(rb).cross(impulse))).narrow(),
        ];
        if !finite(&next) {
            return false;
        }
    }
    let [va, wa, vb, wb] = next;
    bodies[a].velocity = va;
    bodies[a].angular_velocity = wa;
    bodies[b].velocity = vb;
    bodies[b].angular_velocity = wb;
    true
}

/// Apply the existing positional correction to both contact bodies atomically.
/// Effective inverse masses already include joint easing and sleeping/static
/// zero weights. Keep the ordinary finite f32 operation order, including
/// subnormal quotient rounding. If an intermediate or staged position is
/// unrepresentable, form the represented inverse-mass ratios in f64 instead
/// of the possibly overflowing depth / inverse-mass sum. Commit only when
/// both resulting positions narrow to finite f32 coordinates.
pub(crate) fn correct_positions(
    bodies: &mut [RigidBody],
    [a, b]: [usize; 2],
    [ma, mb]: [f32; 2],
    normal: Vec3,
    depth: f32,
) -> bool {
    if !(ma.is_finite()
        && ma >= 0.0
        && mb.is_finite()
        && mb >= 0.0
        && normal.is_finite()
        && depth.is_finite()
        && depth >= 0.0)
        || (ma == 0.0 && mb == 0.0)
    {
        return false;
    }
    let before = [bodies[a].position, bodies[b].position];
    let finite = |v: &[Vec3; 2]| v.iter().all(|p| p.is_finite());
    if !finite(&before) {
        return false;
    }

    let sum = ma + mb;
    let quotient = depth / sum;
    let corr = normal * quotient;
    let mut next = before;
    if ma > 0.0 {
        next[0] -= corr * ma;
    }
    if mb > 0.0 {
        next[1] += corr * mb;
    }
    if !sum.is_finite() || !quotient.is_finite() || !corr.is_finite() || !finite(&next) {
        let sum = f64::from(ma) + f64::from(mb);
        let normal = Wide::from(normal);
        let depth = f64::from(depth);
        next = before;
        if ma > 0.0 {
            next[0] = (Wide::from(before[0]) - normal * (depth * (f64::from(ma) / sum))).narrow();
        }
        if mb > 0.0 {
            next[1] = (Wide::from(before[1]) + normal * (depth * (f64::from(mb) / sum))).narrow();
        }
        if !finite(&next) {
            return false;
        }
    }
    let [pa, pb] = next;
    bodies[a].position = pa;
    bodies[b].position = pb;
    true
}

/// A normal-size dynamic box can contribute up to eight fixed-plane corner
/// corrections from the same original penetration geometry. Keep every
/// ordinary finite row bit-exact while the actual represented normal
/// displacement from this pair's starting pose fits its deepest depth.
/// If adding a row would exceed that budget, retry with the remaining
/// distance (leaving the usual slop); reject an unrepresentable cap.
///
/// The plane has exactly zero effective inverse mass. Only the moving box
/// position can change, and a rejected attempt restores its original bits.
/// Other manifold groups and the small-body correction path are unchanged.
pub(crate) fn correct_fixed_box_plane_position(
    bodies: &mut [RigidBody],
    [a, b]: [usize; 2],
    ma: f32,
    normal: Vec3,
    depth: f32,
    (group_start, deepest): (Vec3, f32),
    slop: f32,
) -> bool {
    let direction = Wide::from(normal);
    let norm_sq = direction.dot(direction);
    let previous = bodies[a].position;
    if !(group_start.is_finite()
        && deepest.is_finite()
        && deepest > 0.0
        && norm_sq.is_finite()
        && norm_sq > 0.0
        && slop.is_finite()
        && slop >= 0.0)
    {
        return correct_positions(bodies, [a, b], [ma, 0.0], normal, depth);
    }
    let progress = |position| (Wide::from(group_start) - Wide::from(position)).dot(direction);
    let limit = f64::from(deepest);
    let before = progress(previous);
    if !correct_positions(bodies, [a, b], [ma, 0.0], normal, depth) {
        return false;
    }
    if progress(bodies[a].position) <= limit {
        return true;
    }

    // The legacy row would eject the box beyond the original deepest
    // separation. Never pull it backwards: reduce or omit this row instead.
    bodies[a].position = previous;
    let remaining = ((limit - before - f64::from(slop)).max(0.0) / norm_sq)
        .min(f64::from(depth)) as f32;
    if remaining > 0.0
        && correct_positions(bodies, [a, b], [ma, 0.0], normal, remaining)
        && progress(bodies[a].position) <= limit
    {
        return true;
    }

    // At large coordinates even a finite reduced displacement may round
    // beyond the limit. Leave both positions unchanged in that case.
    bodies[a].position = previous;
    false
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn fixed_box_plane_cap_preserves_represented_ordinary_rows_and_caps_oblique_progress() {
        let normal = -Vec3::new(0.6, 0.8, 0.0);
        let start = Vec3::new(-0.2, -0.3, 0.75);
        let original = [
            RigidBody::dynamic_box(start, Vec3::splat(0.5), 1.0),
            RigidBody::static_plane(-normal, 0.0),
        ];
        // Include finite effective weights with subnormal quotient rounding.
        for ma in [0.5, 1.0, f32::MIN_POSITIVE, f32::MAX] {
            let mut expected = original;
            let mut actual = original;
            assert!(correct_positions(
                &mut expected,
                [0, 1],
                [ma, 0.0],
                normal,
                0.049
            ));
            assert!(correct_fixed_box_plane_position(
                &mut actual,
                [0, 1],
                ma,
                normal,
                0.049,
                (start, 0.5),
                0.005
            ));
            assert_eq!(actual, expected);
            assert_eq!(
                actual.map(|b| b.position.to_array().map(f32::to_bits)),
                expected.map(|b| b.position.to_array().map(f32::to_bits))
            );
        }

        let displacement = |p| (Wide::from(start) - Wide::from(p)).dot(Wide::from(normal));
        let mut bodies = original;
        // Two old rows fit. The third would exceed the deepest separation.
        for _ in 0..2 {
            let mut expected = bodies;
            assert!(correct_positions(
                &mut expected,
                [0, 1],
                [1.0, 0.0],
                normal,
                0.2
            ));
            assert!(correct_fixed_box_plane_position(
                &mut bodies,
                [0, 1],
                1.0,
                normal,
                0.2,
                (start, 0.5),
                0.005
            ));
            assert_eq!(bodies, expected);
        }
        let previous = displacement(bodies[0].position);
        assert!(previous > 0.39 && previous < 0.41);
        let mut uncapped = bodies;
        assert!(correct_positions(
            &mut uncapped,
            [0, 1],
            [1.0, 0.0],
            normal,
            0.2
        ));
        assert!(displacement(uncapped[0].position) > 0.59);
        assert!(correct_fixed_box_plane_position(
            &mut bodies,
            [0, 1],
            1.0,
            normal,
            0.2,
            (start, 0.5),
            0.005
        ));
        let capped = displacement(bodies[0].position);
        assert!(capped > 0.49 && capped <= 0.5 && capped >= previous);
        let mut expected = original;
        expected[0].position = bodies[0].position;
        assert_eq!(bodies, expected);
    }

    #[test]
    fn fixed_box_plane_cap_counts_only_current_pair_after_other_manifold_translation() {
        let normal = -Vec3::Y;
        let initial = [
            RigidBody::dynamic_box(Vec3::ZERO, Vec3::splat(0.5), 1.0),
            RigidBody::static_plane(Vec3::Y, 0.0),
            RigidBody::static_plane(Vec3::Y, -1.0),
        ];
        let mut bodies = initial;
        // An earlier unrelated manifold already contributed half a unit.
        assert!(correct_positions(
            &mut bodies,
            [0, 1],
            [1.0, 0.0],
            normal,
            0.5
        ));
        let start = bodies[0].position;
        assert_eq!(start, Vec3::Y * 0.5);
        let mut expected = bodies;
        assert!(correct_positions(
            &mut expected,
            [0, 2],
            [1.0, 0.0],
            normal,
            0.125
        ));
        // This row would exceed a *global* 0.3 budget, but it fits the
        // new pair's budget, so it must retain the old bits.
        assert!(correct_fixed_box_plane_position(
            &mut bodies,
            [0, 2],
            1.0,
            normal,
            0.125,
            (start, 0.3),
            0.005
        ));
        assert_eq!(bodies, expected);
        let before = bodies[0].position.y;
        assert!(correct_fixed_box_plane_position(
            &mut bodies,
            [0, 2],
            1.0,
            normal,
            0.25,
            (start, 0.3),
            0.005
        ));
        let progress = f64::from(bodies[0].position.y) - f64::from(start.y);
        assert!(progress > 0.29 && progress <= f64::from(0.3_f32));
        assert!(bodies[0].position.y >= before);
        expected[0].position = bodies[0].position;
        assert_eq!(bodies, expected);
    }

    #[test]
    fn fixed_box_plane_cap_rejects_rounding_past_budget_without_partial_commit() {
        let start = Vec3::X * 16_777_216.0;
        let normal = -Vec3::X;
        let initial = [
            RigidBody::dynamic_box(start, Vec3::splat(0.5), 1.0),
            RigidBody::static_plane(Vec3::X, 0.0),
        ];
        // Spacing is two: the ordinary row and its finite reduced depth
        // both round up to a displacement of two, exceeding this budget.
        let mut legacy = initial;
        assert!(correct_positions(
            &mut legacy,
            [0, 1],
            [1.0, 0.0],
            normal,
            1.5
        ));
        assert_eq!(legacy[0].position.x - start.x, 2.0);
        let mut capped = initial;
        assert!(!correct_fixed_box_plane_position(
            &mut capped,
            [0, 1],
            1.0,
            normal,
            1.5,
            (start, 1.25),
            0.005
        ));
        assert_eq!(capped, initial);
        assert_eq!(
            capped.map(|b| b.position.to_array().map(f32::to_bits)),
            initial.map(|b| b.position.to_array().map(f32::to_bits))
        );
        assert!(correct_fixed_box_plane_position(
            &mut capped,
            [0, 1],
            1.0,
            normal,
            1.5,
            (start, 2.5),
            0.005
        ));
        assert_eq!(capped, legacy);
    }

    #[test]
    fn finite_position_correction_keeps_legacy_rounding_and_effective_zero_weights() {
        let normal = Vec3::new(0.6, 0.8, 0.0);
        let depth = 0.049_f32;
        for masses in [
            [1.0, 0.5],
            [1.2499999e38, 1.2499999e38],
            [0.0, 0.5],
            [1.0, 0.0],
        ] {
            let mut bodies = [
                RigidBody::dynamic_sphere(Vec3::new(0.03, -0.2, -0.0), 0.25, 1.0),
                RigidBody::dynamic_sphere(Vec3::new(-0.07, 0.1, -0.0), 0.25, 2.0),
            ];
            bodies[0].is_sleeping = masses[0] == 0.0;
            bodies[1].is_sleeping = masses[1] == 0.0;
            let mut expected = bodies;
            let corr = normal * (depth / (masses[0] + masses[1]));
            if masses[0] > 0.0 {
                expected[0].position -= corr * masses[0];
            }
            if masses[1] > 0.0 {
                expected[1].position += corr * masses[1];
            }
            assert!(correct_positions(
                &mut bodies,
                [0, 1],
                masses,
                normal,
                depth
            ));
            assert_eq!(bodies, expected);
            assert_eq!(
                bodies.map(|b| b.position.to_array().map(f32::to_bits)),
                expected.map(|b| b.position.to_array().map(f32::to_bits))
            );
        }
    }

    #[test]
    fn wide_position_ratio_commits_both_finite_endpoints() {
        // Synthetic effective weights test the stage arithmetic directly.
        let mut bodies = [
            RigidBody::dynamic_sphere(Vec3::ZERO, 0.25, 1.0),
            RigidBody::dynamic_sphere(Vec3::X, 0.25, 1.0),
        ];
        assert!(correct_positions(
            &mut bodies,
            [0, 1],
            [f32::MAX; 2],
            Vec3::X,
            0.5
        ));
        assert_eq!(bodies[0].position, -Vec3::X * 0.25);
        assert_eq!(bodies[1].position, Vec3::X * 1.25);
    }

    #[test]
    fn unrepresentable_position_update_leaves_both_endpoints_unchanged() {
        // A synthetic pair, not a claim of admitted overlapping geometry:
        // one proposed endpoint is finite, the other cannot narrow finitely.
        // Neither endpoint may commit, in either solver pair order.
        let initial = [
            RigidBody::dynamic_sphere(Vec3::ZERO, 0.25, 1.0),
            RigidBody::dynamic_sphere(Vec3::X * f32::MAX, 0.25, 1.0),
        ];
        for (ids, normal) in [([0, 1], Vec3::X), ([1, 0], -Vec3::X)] {
            let mut bodies = initial;
            assert!(!correct_positions(
                &mut bodies,
                ids,
                [1.0; 2],
                normal,
                f32::MAX
            ));
            assert_eq!(bodies, initial);
        }
    }

    #[test]
    fn invalid_or_zero_effective_position_rows_do_not_commit() {
        let initial = [
            RigidBody::dynamic_sphere(Vec3::ZERO, 0.25, 1.0),
            RigidBody::dynamic_sphere(Vec3::X, 0.25, 1.0),
        ];
        for (masses, normal, depth) in [
            ([0.0, 0.0], Vec3::X, 0.5),
            ([-1.0, 2.0], Vec3::X, 0.5),
            ([f32::NAN, 1.0], Vec3::X, 0.5),
            ([1.0, f32::INFINITY], Vec3::X, 0.5),
            ([1.0, 1.0], Vec3::new(f32::NAN, 0.0, 0.0), 0.5),
            ([1.0, 1.0], Vec3::X, f32::INFINITY),
            ([1.0, 1.0], Vec3::X, -1.0),
        ] {
            let mut bodies = initial;
            assert!(!correct_positions(
                &mut bodies,
                [0, 1],
                masses,
                normal,
                depth
            ));
            assert_eq!(bodies, initial);
        }
    }

    #[test]
    fn ordinary_response_never_uses_wide_fallback() {
        let mut bodies = [RigidBody::dynamic_sphere(Vec3::ZERO, 1., 1.); 2];
        bodies[0].velocity = Vec3::new(0.3, -0.4, 1.);
        bodies[0].angular_velocity = Vec3::new(-0.1, 0.2, 0.3);
        bodies[1].velocity = Vec3::new(-0.7, 1.2, 0.9);
        bodies[1].angular_velocity = Vec3::new(0.4, -0.1, 0.9);
        let impulse = Vec3::new(0.2, 0.3, -0.4);
        let arms = [Vec3::Y, Vec3::Z];
        let masses = [0.7, 1.2];
        let inertia = [Mat3::from_scale(1., 2., 3.), Mat3::from_scale(0.5, 0.2, 1.)];
        let expected = [
            bodies[0].velocity - impulse * masses[0],
            bodies[0].angular_velocity - inertia[0].mul_vec3(arms[0].cross(impulse)),
            bodies[1].velocity + impulse * masses[1],
            bodies[1].angular_velocity + inertia[1].mul_vec3(arms[1].cross(impulse)),
        ];
        assert!(apply(
            &mut bodies,
            [0, 1],
            masses,
            inertia,
            arms,
            impulse,
            || panic!("finite ordinary response must not widen"),
        ));
        assert_eq!(
            [
                bodies[0].velocity,
                bodies[0].angular_velocity,
                bodies[1].velocity,
                bodies[1].angular_velocity,
            ]
            .map(|v| v.to_array().map(f32::to_bits)),
            expected.map(|v| v.to_array().map(f32::to_bits))
        );
    }

    #[test]
    fn unrepresentable_final_update_leaves_both_bodies_unchanged() {
        let mut bodies = [RigidBody::dynamic_sphere(Vec3::ZERO, 1., 1.); 2];
        bodies[1].velocity = Vec3::X * f32::MAX;
        let old = bodies;
        let impulse = Vec3::X * f32::MAX;
        assert!(!apply(
            &mut bodies,
            [0, 1],
            [1.; 2],
            [Mat3::IDENTITY; 2],
            [Vec3::ZERO; 2],
            impulse,
            || Wide::from(impulse),
        ));
        assert_eq!(bodies, old);
    }

    #[test]
    fn representable_response_can_use_impulse_widened_before_subtraction() {
        // Two opposite accumulated f32 components can differ by more than
        // f32::MAX even when the represented velocities after applying that
        // change are finite.
        let mut bodies = [RigidBody::dynamic_sphere(Vec3::ZERO, 1., 4.); 2];
        let delta = 2. * f64::from(f32::MAX);
        assert!(apply(
            &mut bodies,
            [0, 1],
            [0.25; 2],
            [Mat3::ZERO; 2],
            [Vec3::ZERO; 2],
            Vec3::new(f32::INFINITY, 0., 0.),
            || Wide([delta, 0., 0.]),
        ));
        assert_eq!(bodies[0].velocity, -Vec3::X * (f32::MAX * 0.5));
        assert_eq!(bodies[1].velocity, Vec3::X * (f32::MAX * 0.5));
        assert_eq!(bodies[0].angular_velocity, Vec3::ZERO);
        assert_eq!(bodies[1].angular_velocity, Vec3::ZERO);
    }
}
