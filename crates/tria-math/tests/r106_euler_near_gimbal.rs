//! Independent rotation-matrix round trips across the near-gimbal branch boundary.

use tria_math::{Euler, EulerOrder, Mat3};

type Matrix = [[f64; 3]; 3];

fn axis(k: usize, angle: f64) -> Matrix {
    let (s, c) = angle.sin_cos();
    match k {
        0 => [[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]],
        1 => [[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]],
        2 => [[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]],
        _ => unreachable!(),
    }
}

fn compose(order: [usize; 3], angles: [f64; 3]) -> Matrix {
    let mut out = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]];
    for k in order {
        let rhs = axis(k, angles[k]);
        out = std::array::from_fn(|r| {
            std::array::from_fn(|c| (0..3).map(|j| out[r][j] * rhs[j][c]).sum())
        });
    }
    out
}

fn narrowed(order: [usize; 3], angles: [f64; 3]) -> Mat3 {
    let m = compose(order, angles);
    Mat3::from_cols_array_2d(std::array::from_fn(|c| {
        std::array::from_fn(|r| m[r][c] as f32)
    }))
}

fn axes(order: EulerOrder) -> ([usize; 3], (usize, usize), usize) {
    // Pivot (column,row) and canonical zero axis per public rotation order.
    match order {
        EulerOrder::XYZ => ([0, 1, 2], (2, 0), 2),
        EulerOrder::YXZ => ([1, 0, 2], (2, 1), 2),
        EulerOrder::ZXY => ([2, 0, 1], (1, 2), 1),
        EulerOrder::ZYX => ([2, 1, 0], (0, 2), 0),
        EulerOrder::YZX => ([1, 2, 0], (0, 1), 0),
        EulerOrder::XZY => ([0, 2, 1], (1, 0), 1),
    }
}

fn emit(case: &str, order: EulerOrder, sign: i32, m: &Mat3, e: Euler) {
    let src = m
        .cols
        .iter()
        .flatten()
        .map(|v| format!("{:08x}", v.to_bits()))
        .collect::<Vec<_>>()
        .join(" ");
    let dst = [e.x, e.y, e.z]
        .map(|v| format!("{:08x}", v.to_bits()))
        .join(" ");
    println!("R106_EULER {case} {order:?} {sign} {src} {dst}");
}

fn reconstruction_error(order: [usize; 3], m: &Mat3, e: Euler) -> f64 {
    let out = compose(order, [e.x, e.y, e.z].map(f64::from));
    let mut error = 0.0_f64;
    for (c, col) in m.cols.iter().enumerate() {
        for (r, v) in col.iter().enumerate() {
            error = error.max((out[r][c] - f64::from(*v)).abs());
        }
    }
    error
}

fn angle(order: [usize; 3], sign: i32, delta: f64) -> [f64; 3] {
    let mut a = [0.7, -0.8, 0.9];
    a[order[1]] = f64::from(sign) * (std::f64::consts::FRAC_PI_2 - delta);
    a
}

fn target(order: EulerOrder, sign: i32) {
    let (seq, (c, r), zero) = axes(order);
    let mut all = true;
    for (name, delta, pivot) in [
        ("gap", 0.001, 0x3f7f_fff8_u32),
        ("boundary", 1.0 / 2048.0, 0x3f7f_fffe),
    ] {
        let authored = angle(seq, sign, delta);
        let m = narrowed(seq, authored);
        assert_eq!(m.cols[c][r].abs().to_bits(), pivot, "fixture pivot");
        let e = Euler::from_mat3(&m, order);
        emit(name, order, sign, &m, e);
        let actual = [e.x, e.y, e.z];
        all &= e.order == order
            && actual.iter().all(|v| v.is_finite())
            && (f64::from(actual[zero]) - authored[zero]).abs() < 1e-4
            && reconstruction_error(seq, &m, e) < 1e-4;
    }
    assert!(all, "R106 near-gimbal regular rotation lost");
}

// Exact old-compatible healthy extraction formulas, separate from the
// target oracle (which reconstructs independently from axis matrices).
fn legacy(m: &Mat3, order: EulerOrder, canonical: bool) -> [f32; 3] {
    let [[a, d, g], [b, e, h], [c, f, i]] = m.cols;
    match (order, canonical) {
        (EulerOrder::XYZ, false) => [(-f).atan2(i), c.clamp(-1.0, 1.0).asin(), (-b).atan2(a)],
        (EulerOrder::XYZ, true) => [h.atan2(e), c.clamp(-1.0, 1.0).asin(), 0.0],
        (EulerOrder::YXZ, false) => [(-f).clamp(-1.0, 1.0).asin(), c.atan2(i), d.atan2(e)],
        (EulerOrder::YXZ, true) => [(-f).clamp(-1.0, 1.0).asin(), (-g).atan2(a), 0.0],
        (EulerOrder::ZXY, false) => [h.clamp(-1.0, 1.0).asin(), (-g).atan2(i), (-b).atan2(e)],
        (EulerOrder::ZXY, true) => [h.clamp(-1.0, 1.0).asin(), 0.0, d.atan2(a)],
        (EulerOrder::ZYX, false) => [h.atan2(i), (-g).clamp(-1.0, 1.0).asin(), d.atan2(a)],
        (EulerOrder::ZYX, true) => [0.0, (-g).clamp(-1.0, 1.0).asin(), (-b).atan2(e)],
        (EulerOrder::YZX, false) => [(-f).atan2(e), (-g).atan2(a), d.clamp(-1.0, 1.0).asin()],
        (EulerOrder::YZX, true) => [0.0, c.atan2(i), d.clamp(-1.0, 1.0).asin()],
        (EulerOrder::XZY, false) => [h.atan2(e), c.atan2(a), (-b).clamp(-1.0, 1.0).asin()],
        (EulerOrder::XZY, true) => [(-f).atan2(i), 0.0, (-b).clamp(-1.0, 1.0).asin()],
    }
}

fn healthy(order: EulerOrder) {
    let (seq, (c, r), zero) = axes(order);
    for sign in [-1, 1] {
        for (name, delta, canonical, cap) in [
            ("ordinary", 0.6, false, 1e-5),
            ("outer", 0.002, false, 1e-4),
            ("inner", 0.0003, true, 5e-4),
            ("singular", 0.0, true, 1e-5),
            ("clamp", 0.0, true, 1e-5),
        ] {
            let mut m = narrowed(seq, angle(seq, sign, delta));
            if name == "inner" {
                assert_eq!(m.cols[c][r].abs().to_bits(), 0x3f7f_ffff);
            }
            if name == "outer" {
                assert!(m.cols[c][r].abs() < 0.999_999_f32);
            }
            if name == "singular" || name == "clamp" {
                assert_eq!(m.cols[c][r].abs().to_bits(), 1.0_f32.to_bits());
            }
            if name == "clamp" {
                // One ULP beyond the domain models tiny external matrix roundoff.
                m.cols[c][r] = f32::from_bits(0x3f80_0001).copysign(m.cols[c][r]);
            }
            let e = Euler::from_mat3(&m, order);
            emit(name, order, sign, &m, e);
            let a = [e.x, e.y, e.z];
            assert_eq!(e.order, order);
            assert_eq!(
                a.map(f32::to_bits),
                legacy(&m, order, canonical).map(f32::to_bits)
            );
            assert!(a.iter().all(|v| v.is_finite()));
            if canonical {
                assert_eq!(a[zero].to_bits(), 0);
            }
            assert!(reconstruction_error(seq, &m, e) < cap);
        }
    }
}

macro_rules! cases {
    ($order:ident, $negative:ident, $positive:ident, $healthy:ident) => {
        #[test]
        fn $negative() {
            target(EulerOrder::$order, -1);
        }
        #[test]
        fn $positive() {
            target(EulerOrder::$order, 1);
        }
        #[test]
        fn $healthy() {
            healthy(EulerOrder::$order);
        }
    };
}
cases!(XYZ, xyz_negative, xyz_positive, xyz_healthy);
cases!(YXZ, yxz_negative, yxz_positive, yxz_healthy);
cases!(ZXY, zxy_negative, zxy_positive, zxy_healthy);
cases!(ZYX, zyx_negative, zyx_positive, zyx_healthy);
cases!(YZX, yzx_negative, yzx_positive, yzx_healthy);
cases!(XZY, xzy_negative, xzy_positive, xzy_healthy);
