//! Scale-aware scalar normal-contact impulse fallback.
//!
//! Keep the existing ordinary f32 row and accumulated impulse semantics.
//! Small or unrepresentable f32 effective masses are not absolute-zero rows:
//! evaluate the same effective mass in f64 and admit only a representable
//! accumulated f32 impulse.
use tria_math::{Mat3, Vec3};

use crate::precision::Wide;

/// A scalar accumulated normal impulse. The previous cutoff selects the
/// ordinary fast path only; it no longer rejects positive small rows.
pub(crate) fn accumulate(
    old: f32,
    bias: f32,
    velocity: f32,
    effective: f32,
    precise_effective: impl FnOnce() -> Option<f64>,
) -> Option<f32> {
    if !(old >= 0.0 && old.is_finite() && bias.is_finite() && velocity.is_finite()) {
        return None;
    }
    if effective > 1e-8 && effective.is_finite() {
        let delta = (bias - velocity) / effective;
        let accumulated = old + delta;
        if delta.is_finite() && accumulated.is_finite() {
            return Some(accumulated.max(0.0));
        }
    }
    let effective = precise_effective()?;
    if !(effective > 0.0 && effective.is_finite()) {
        return None;
    }
    let delta = (f64::from(bias) - f64::from(velocity)) / effective;
    let accumulated = (f64::from(old) + delta).max(0.0) as f32;
    (delta.is_finite() && accumulated.is_finite()).then_some(accumulated)
}

/// n^T M^-1 n + (r x n)^T I^-1 (r x n) for both bodies. Widen before
/// summing inverse masses or forming the rotational response, avoiding
/// overflow/underflow of the old f32 scalar when its finite row is solvable.
pub(crate) fn effective_mass(
    masses: [f32; 2],
    inertias: [Mat3; 2],
    arms: [Vec3; 2],
    normal: Vec3,
) -> Option<f64> {
    if !masses.iter().all(|m| m.is_finite() && *m >= 0.0)
        || !normal.is_finite()
        || normal == Vec3::ZERO
        || !arms.iter().all(|arm| arm.is_finite())
    {
        return None;
    }
    let normal = Wide::from(normal);
    let mut effective = f64::from(masses[0]) + f64::from(masses[1]);
    for (inertia, arm) in inertias.into_iter().zip(arms) {
        let row = Wide::from(arm).cross(normal);
        let response = Wide::from(inertia.col(0)) * row.0[0]
            + Wide::from(inertia.col(1)) * row.0[1]
            + Wide::from(inertia.col(2)) * row.0[2];
        effective += row.dot(response);
    }
    (effective > 0.0 && effective.is_finite()).then_some(effective)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ordinary_fast_path_preserves_f32_accumulation() {
        let (old, bias, velocity, k) = (0.3_f32, 1.2_f32, -0.7_f32, 0.8_f32);
        let expected = (old + (bias - velocity) / k).max(0.0);
        assert_eq!(
            accumulate(old, bias, velocity, k, || panic!("ordinary fast path")),
            Some(expected)
        );
        assert_eq!(
            accumulate(0.2, 0., 1., 1., || panic!("ordinary fast path")),
            Some(0.)
        );
    }

    #[test]
    fn positive_small_and_large_effective_rows_are_not_absolute_nullspace() {
        let small = effective_mass([1e-18, 0.], [Mat3::ZERO; 2], [Vec3::ZERO; 2], Vec3::X).unwrap();
        assert_eq!(
            accumulate(0., 0., -2., 1e-18, || Some(small)),
            Some((2. / small) as f32)
        );
        let large = effective_mass(
            [f32::MAX, f32::MAX],
            [Mat3::ZERO; 2],
            [Vec3::ZERO; 2],
            Vec3::X,
        )
        .unwrap();
        assert!(large > f64::from(f32::MAX));
        let impulse = accumulate(0., 0., -2., f32::INFINITY, || Some(large)).unwrap();
        assert!(impulse > 0. && impulse.is_finite());
    }

    #[test]
    fn rotational_effective_mass_matches_quadratic_row() {
        let k = effective_mass(
            [0.5, 0.25],
            [Mat3::from_scale(1., 2., 3.), Mat3::ZERO],
            [Vec3::Y * 2., Vec3::ZERO],
            Vec3::X,
        );
        assert_eq!(k, Some(12.75));
        assert_eq!(
            effective_mass(
                [0.5, 0.],
                [Mat3::from_scale(1., 0., 0.), Mat3::ZERO],
                [Vec3::Y * 2., Vec3::ZERO],
                Vec3::X,
            ),
            Some(0.5)
        );
    }

    #[test]
    fn invalid_null_and_unrepresentable_impulses_are_not_admitted() {
        for row in [0., -1., f64::NAN, f64::INFINITY] {
            assert_eq!(accumulate(0., 0., -2., 0., || Some(row)), None);
        }
        assert_eq!(accumulate(0., 0., -2., 0., || Some(1e-39)), None);
        assert_eq!(accumulate(f32::NAN, 0., -2., 1., || Some(1.)), None);
        assert_eq!(accumulate(0., f32::INFINITY, -2., 1., || Some(1.)), None);
        assert_eq!(accumulate(0., 0., f32::NAN, 1., || Some(1.)), None);
        assert_eq!(
            effective_mass([0., 0.], [Mat3::ZERO; 2], [Vec3::ZERO; 2], Vec3::X,),
            None
        );
        assert_eq!(
            effective_mass([-1., 1.], [Mat3::ZERO; 2], [Vec3::ZERO; 2], Vec3::X,),
            None
        );
        assert_eq!(
            effective_mass(
                [1., 0.],
                [Mat3::from_scale(1., 1., f32::NAN), Mat3::ZERO],
                [Vec3::Y, Vec3::ZERO],
                Vec3::X,
            ),
            None
        );
    }
}
