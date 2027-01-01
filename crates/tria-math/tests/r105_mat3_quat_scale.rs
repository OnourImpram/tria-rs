//! Scale-invariant Mat3 rotation construction regression and independent oracle.
use tria_math::{Mat3, Mat4, MathError, Quat, Vec3};

fn words(m: Mat3) -> [[u32; 3]; 3] {
    m.cols.map(|c| c.map(f32::to_bits))
}

fn legacy(q: Quat) -> Mat3 {
    let inv = 1.0 / (q.w * q.w + q.x * q.x + q.y * q.y + q.z * q.z).sqrt();
    let (w, x, y, z) = (q.w * inv, q.x * inv, q.y * inv, q.z * inv);
    let (xx, yy, zz) = (x * x, y * y, z * z);
    let (xy, xz, yz) = (x * y, x * z, y * z);
    let (wx, wy, wz) = (w * x, w * y, w * z);
    Mat3::from_cols_array_2d([
        [1.0 - 2.0 * (yy + zz), 2.0 * (xy + wz), 2.0 * (xz - wy)],
        [2.0 * (xy - wz), 1.0 - 2.0 * (xx + zz), 2.0 * (yz + wx)],
        [2.0 * (xz + wy), 2.0 * (yz - wx), 1.0 - 2.0 * (xx + yy)],
    ])
}

fn check_axes(m: Mat3, expected: [Vec3; 3]) {
    assert!(m.is_finite());
    for (axis, expect) in [Vec3::X, Vec3::Y, Vec3::Z].into_iter().zip(expected) {
        assert!((m * axis - expect).length() < 2e-6);
    }
    assert!((m.determinant() - 1.0).abs() < 2e-6);
    let normal = m.transpose() * m;
    for (i, row) in normal.cols.into_iter().enumerate() {
        for (j, entry) in row.into_iter().enumerate() {
            assert!((entry - if i == j { 1.0 } else { 0.0 }).abs() < 2e-6);
        }
    }
}

fn target(label: &str, q: Quat, expected: [Vec3; 3]) {
    // Analytic columns are independent of all Tria quaternion/matrix formulas.
    // The existing normalized Mat4 and direct vector rotation are extra controls.
    let m4 = Mat3::from_mat4(&Mat4::from_quat(q).unwrap());
    check_axes(m4, expected);
    for (axis, expect) in [Vec3::X, Vec3::Y, Vec3::Z].into_iter().zip(expected) {
        assert!((q.rotate_vec3(axis).unwrap() - expect).length() < 2e-6);
    }
    let actual = Mat3::from_quat(q);
    match actual {
        Ok(m) => println!("R105_MAT3 {label} OK {:?}", words(m)),
        Err(err) => println!("R105_MAT3 {label} ERR {err:?}"),
    }
    let m = actual.expect("R105_MAT3 valid finite nonzero rotation rejected");
    check_axes(m, expected);
    for (c, other) in m.cols.into_iter().zip(m4.cols) {
        for (x, y) in c.into_iter().zip(other) {
            assert!((x - y).abs() < 2e-6);
        }
    }
}

#[test]
fn finite_small_normal_rotation() {
    let s = f32::from_bits(107_u32 << 23); // 2^-20
    target(
        "small_normal",
        Quat::new(s, 0.0, 0.0, s),
        [Vec3::Y, -Vec3::X, Vec3::Z],
    );
}

#[test]
fn finite_smallest_subnormal_rotation() {
    let s = f32::from_bits(1);
    target(
        "smallest_subnormal",
        Quat::new(s, 0.0, 0.0, s),
        [Vec3::Y, -Vec3::X, Vec3::Z],
    );
}

#[test]
fn finite_large_rotation() {
    let s = f32::from_bits(197_u32 << 23); // 2^70
    target(
        "large",
        Quat::new(s, 0.0, 0.0, s),
        [Vec3::Y, -Vec3::X, Vec3::Z],
    );
}

#[test]
fn finite_large_negative_scale_rotation() {
    let s = -f32::MAX;
    target(
        "large_negative",
        Quat::new(s, s, 0.0, 0.0),
        [Vec3::X, Vec3::Z, -Vec3::Y],
    );
}

#[test]
fn healthy_ordinary_bitwise_and_analytic() {
    for q in [
        Quat::IDENTITY,
        Quat::new(1.0, 0.0, 0.0, 1.0),
        Quat::new(-2.0, -2.0, 0.0, 0.0),
        Quat::new(0.25, -0.5, 0.75, 0.125),
        Quat::new(1.0, -0.0, 0.0, -0.0),
    ] {
        let m = Mat3::from_quat(q).unwrap();
        assert_eq!(words(m), words(legacy(q)));
        assert!(m.is_finite());
    }
    check_axes(
        Mat3::from_quat(Quat::new(1.0, 0.0, 0.0, 1.0)).unwrap(),
        [Vec3::Y, -Vec3::X, Vec3::Z],
    );
    check_axes(
        Mat3::from_quat(Quat::new(-2.0, -2.0, 0.0, 0.0)).unwrap(),
        [Vec3::X, Vec3::Z, -Vec3::Y],
    );
    println!("R105_MAT3 healthy_ordinary PASS");
}

#[test]
fn healthy_invalid_errors() {
    assert_eq!(
        Mat3::from_quat(Quat::new(0.0, -0.0, 0.0, 0.0)),
        Err(MathError::DegenerateInput {
            context: "Mat3::from_quat",
        })
    );
    for q in [
        Quat::new(f32::NAN, 1.0, 0.0, 0.0),
        Quat::new(1.0, f32::INFINITY, 0.0, 0.0),
        Quat::new(1.0, 0.0, f32::NEG_INFINITY, 0.0),
        Quat::new(1.0, 0.0, 0.0, f32::NAN),
    ] {
        assert_eq!(
            Mat3::from_quat(q),
            Err(MathError::NonFiniteInput {
                context: "Mat3::from_quat",
            })
        );
    }
    println!("R105_MAT3 healthy_invalid PASS");
}
