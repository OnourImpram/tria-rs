//! Regression tests for large and small coordinates and rotation conventions.

use std::f32::consts::{FRAC_PI_2, PI};
use tria_math::{Mat4, Quat, Vec3};

fn near(a: Vec3, b: Vec3) {
    assert!((a - b).length() < 1e-4, "{a:?} versus {b:?}");
}

#[test]
fn normalizes_large_tiny_and_subnormal_inputs() {
    for magnitude in [f32::MAX, 1.0e-23, f32::from_bits(1)] {
        let axis = Vec3::new(magnitude, magnitude, 0.0)
            .try_normalize()
            .unwrap();
        near(axis, (Vec3::X + Vec3::Y).try_normalize().unwrap());
        let rot = Quat::new(magnitude, 0.0, 0.0, magnitude);
        near(rot.rotate_vec3(Vec3::X).unwrap(), Vec3::Y);
    }
    assert!(Quat::new(1.0, f32::NAN, 0.0, 0.0).try_normalize().is_none());
    assert!(Vec3::new(1.0, f32::INFINITY, 0.0).try_normalize().is_none());
    let endpoint = Vec3::X * f32::MAX;
    assert_eq!(endpoint.lerp(-endpoint, 0.5), Vec3::ZERO);
}

#[test]
fn quaternion_basis_recovers_arbitrary_half_turns_and_rejects_reflections() {
    for axis in [
        Vec3::X,
        Vec3::Y,
        Vec3::Z,
        Vec3::ONE,
        Vec3::new(-7.0, 5.0, 0.2),
    ] {
        for angle in [0.0, 0.25, FRAC_PI_2, PI, -PI, 4.8] {
            let q = Quat::from_axis_angle(axis, angle).unwrap();
            let axes = [Vec3::X, Vec3::Y, Vec3::Z].map(|v| q.rotate_vec3(v).unwrap());
            let recovered = Quat::from_basis(axes[0], axes[1], axes[2]).unwrap();
            assert!((q.dot(recovered).abs() - 1.0).abs() < 1e-5);
        }
    }
    assert!(Quat::from_basis(Vec3::X, Vec3::Y, -Vec3::Z).is_none());
    assert!(Quat::from_basis(Vec3::X, Vec3::X, Vec3::Z).is_none());
}

#[test]
fn slerp_obeys_shortest_arc_and_antipodal_equivalence() {
    let q = Quat::from_axis_angle(Vec3::Y, FRAC_PI_2).unwrap();
    let opposite = Quat::new(-q.w, -q.x, -q.y, -q.z);
    near(
        q.slerp(opposite, 0.5)
            .unwrap()
            .rotate_vec3(Vec3::Z)
            .unwrap(),
        Vec3::X,
    );
    let quarter = Quat::IDENTITY.slerp(opposite, 0.5).unwrap();
    near(
        quarter.rotate_vec3(Vec3::Z).unwrap(),
        (Vec3::X + Vec3::Z).try_normalize().unwrap(),
    );
    for t in [-0.1, 1.1, f32::NAN] {
        assert!(q.slerp(opposite, t).is_none());
    }
}

#[test]
fn inverse_roundtrips_affine_and_projective_matrices() {
    let view = Mat4::look_at_rh(Vec3::new(3.0, 2.0, 1.0), Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(1.1, 1.7, 0.1, 2000.0).unwrap();
    let swap_axes = Mat4::from_cols([
        0.0, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0,
    ]);
    for m in [
        projection.mul_mat4(view),
        view.mul_mat4(Mat4::from_scale(Vec3::new(-4.0, 0.5, 3.0))),
        Mat4::from_scale(Vec3::new(1e-25, 1e20, 1.0)),
        swap_axes,
    ] {
        let inverse = m.inverse().unwrap();
        assert_eq!(m.transpose().transpose(), m);
        for eye in [inverse.mul_mat4(m), m.mul_mat4(inverse)] {
            for (actual, expected) in eye.elements.into_iter().zip(Mat4::IDENTITY.elements) {
                assert!((actual - expected).abs() < 1e-4, "{eye:?}");
            }
        }
    }
    for invalid in [Vec3::ZERO, Vec3::ONE * f32::NAN, Vec3::X] {
        assert!(Mat4::from_scale(invalid).inverse().is_none());
    }
}

#[test]
fn inverse_transpose_preserves_orthogonality_after_nonuniform_scale() {
    let scale = Mat4::from_scale(Vec3::new(2.0, 1.0, -3.0));
    let tangent = scale.transform_vector(Vec3::X + Vec3::Y);
    let normal = scale.transform_normal(Vec3::X - Vec3::Y).unwrap();
    assert!(normal.dot(tangent).abs() < 1e-6);
    assert!(
        Mat4::perspective_rh_zo(1.0, 1.0, 0.1, 100.0)
            .unwrap()
            .transform_normal(Vec3::Y)
            .is_none()
    );
}

#[test]
fn projection_rejects_degenerate_or_unrepresentable_values() {
    for fov in [0.0, f32::from_bits(1), PI, f32::NAN] {
        assert!(Mat4::perspective_rh_zo(fov, 1.0, 1.0, 2.0).is_none());
    }
    assert!(Mat4::perspective_rh_zo(1.0, 1.0, 1.0e25, 1.0e26).is_some());
    assert!(Mat4::orthographic_rh_zo(0.0, f32::from_bits(1), 0.0, 1.0, 0.0, 1.0).is_none());
    assert!(Mat4::look_at_rh(Vec3::ONE, Vec3::ZERO, Vec3::ONE).is_none());
}

#[test]
fn inverse_rejects_dependent_axes_without_rejecting_disparate_scales() {
    // The third column is exactly the sum of the first two. Ordinary
    // elimination can leave a small nonzero last pivot after cancellation.
    let dependent = Mat4::from_cols([
        1.0, 3.0, 7.0, 0.0, 2.0, 7.0, 11.0, 0.0, 3.0, 10.0, 18.0, 0.0, 2.0, 4.0, 1.0, 1.0,
    ]);
    assert_eq!(dependent.inverse(), None);
    for scale in [1e-20, 1.0, 1e20] {
        let m = Mat4::from_scale(Vec3::new(1.0 / scale, scale, 1.0));
        let inverse = m.inverse().unwrap();
        near(inverse.mul_mat4(m).transform_vector(Vec3::ONE), Vec3::ONE);
    }
    let translated = Mat4::from_translation(Vec3::X * 1e25);
    assert_eq!(translated.inverse().unwrap().elements[12], -1e25);
}
