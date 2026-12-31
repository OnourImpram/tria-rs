//! Frozen OLD-first regression proof for exact repeated outer Catmull-Rom neighbors.
use tria_math::{CatmullRomCurve3, CatmullRomType, Vec3};

const A: Vec3 = Vec3::new(0.0, 0.0, 0.0);
const B: Vec3 = Vec3::new(1.0, 1.0, 0.5);
const C: Vec3 = Vec3::new(2.0, 0.0, -0.5);
const D: Vec3 = Vec3::new(3.0, 2.0, 1.0);
const T: [f32; 5] = [0.25, 0.3125, 0.375, 0.4375, 0.5];

fn legacy(p: [Vec3; 4], u: f32, alpha: f32) -> Vec3 {
    let knot = |t: f32, a: Vec3, b: Vec3| t + (b - a).length().max(1e-5).powf(alpha);
    let x = knot(0.0, p[0], p[1]);
    let y = knot(x, p[1], p[2]);
    let z = knot(y, p[2], p[3]);
    let t = x + (y - x) * u;
    let l = |a: Vec3, b: Vec3, lo: f32, hi: f32| {
        let d = (hi - lo).max(1e-6);
        a * ((hi - t) / d) + b * ((t - lo) / d)
    };
    let a = l(p[0], p[1], 0.0, x);
    let b = l(p[1], p[2], x, y);
    let c = l(p[2], p[3], y, z);
    l(l(a, b, 0.0, y), l(b, c, x, z), x, y)
}

// Independent f64 Hermite basis with interval secant weights. This is
// deliberately not a copy of the existing Barry-Goldman interpolation.
fn expected(p: [Vec3; 4], u: f32, alpha: f64) -> [f64; 3] {
    let q = p.map(|v| v.to_array().map(f64::from));
    let dist = |a: [f64; 3], b: [f64; 3]| {
        a.iter()
            .zip(b)
            .map(|(x, y)| (x - y).powi(2))
            .sum::<f64>()
            .powf(alpha / 2.0)
    };
    let mut h = [dist(q[0], q[1]), dist(q[1], q[2]), dist(q[2], q[3])];
    // Fixture scope: exact outer duplicates, distinct active endpoints.
    assert!(h[1] > 1e-4);
    if h[0] == 0.0 {
        h[0] = h[1];
    }
    if h[2] == 0.0 {
        h[2] = h[1];
    }
    let t = f64::from(u);
    let t2 = t * t;
    let t3 = t2 * t;
    std::array::from_fn(|i| {
        let (a, b, c) = (h[0], h[1], h[2]);
        let (s0, s1, s2) = (
            (q[1][i] - q[0][i]) / a,
            (q[2][i] - q[1][i]) / b,
            (q[3][i] - q[2][i]) / c,
        );
        let m0 = b * (b * s0 + a * s1) / (a + b);
        let m1 = b * (c * s1 + b * s2) / (b + c);
        (2.0 * t3 - 3.0 * t2 + 1.0) * q[1][i]
            + (t3 - 2.0 * t2 + t) * m0
            + (-2.0 * t3 + 3.0 * t2) * q[2][i]
            + (t3 - t2) * m1
    })
}
fn words(v: Vec3) -> [u32; 3] {
    v.to_array().map(f32::to_bits)
}
fn emit(case: &str, mode: &str, index: usize, v: Vec3) {
    let [x, y, z] = words(v);
    println!("R104_RAW {case} {mode} {index} {x:08x} {y:08x} {z:08x}");
}
fn target(case: &str, p: [Vec3; 5], closed: bool, reverse: bool, mirrored: bool) {
    let mut p = p;
    if reverse {
        p.reverse();
    }
    if mirrored {
        p = p.map(|v| Vec3::new(-v.x, v.y, -v.z));
    }
    let mut bad = false;
    for (mode, kind, alpha) in [
        ("centripetal", CatmullRomType::Centripetal, 0.5_f64),
        ("chordal", CatmullRomType::Chordal, 1.0),
    ] {
        let curve = CatmullRomCurve3::new(p.to_vec(), closed, kind).unwrap();
        for (i, t) in T.into_iter().enumerate() {
            let u = (i as f32) * 0.25;
            let (actual, neighbors, local) = if closed {
                // Closed seam active segment 4->0, sampled with dyadic u.
                let t = (4.0 + u) / 5.0;
                // Compute native local parameter exactly as the public API.
                let f = t * 5.0;
                let k = (f.floor() as usize).min(4);
                (
                    curve.point_at(t),
                    [p[(k + 4) % 5], p[k], p[(k + 1) % 5], p[(k + 2) % 5]],
                    (f - k as f32).clamp(0.0, 1.0),
                )
            } else if reverse {
                (curve.point_at(1.0 - t), [p[1], p[2], p[3], p[4]], 1.0 - u)
            } else {
                (curve.point_at(t), [p[0], p[1], p[2], p[3]], u)
            };
            assert!(actual.is_finite());
            emit(case, mode, i, actual);
            let expected = expected(neighbors, local, alpha);
            let err = actual
                .to_array()
                .into_iter()
                .zip(expected)
                .map(|(a, b)| (f64::from(a) - b).abs())
                .fold(0.0_f64, f64::max);
            bad |= err > 2e-5;
        }
    }
    assert!(!bad, "R104_REPEATED_NEIGHBOR_REQUIRED {case}");
}
#[test]
fn repeated_predecessor() {
    target("predecessor", [A, A, B, C, D], false, false, false);
}
#[test]
fn repeated_successor() {
    target("successor", [A, B, C, C, D], false, false, false);
}
#[test]
fn repeated_both() {
    target("both", [A, A, B, B, D], false, false, false);
}
#[test]
fn repeated_reversed_mirrored() {
    target("reverse_mirror", [A, A, B, C, D], false, true, true);
}
#[test]
fn repeated_closed_seam() {
    target("closed", [B, B, C, A, A], true, false, false);
}
// Preserve the exact dyadic OLD/NEW oracle fixture literal.
#[test]
#[allow(clippy::excessive_precision)]
fn preserve_legacy_controls() {
    // Ordinary, tiny nonzero (even below Three's threshold), and active
    // repeated segment are deliberately outside the exact-outer scope.
    let cases = [
        ("ordinary", [A, B, C, D, A]),
        ("tiny_outer", [Vec3::new(-0.000001, 0.0, 0.0), A, B, C, D]),
        (
            "tiny_outer_above",
            [Vec3::new(-0.000244140625, 0.0, 0.0), A, B, C, D],
        ),
        ("active_duplicate", [A, B, B, C, D]),
    ];
    for (case, p) in cases {
        for (mode, kind, alpha) in [
            ("centripetal", CatmullRomType::Centripetal, 0.5_f32),
            ("chordal", CatmullRomType::Chordal, 1.0),
        ] {
            let c = CatmullRomCurve3::new(p.to_vec(), false, kind).unwrap();
            for (i, t) in T.into_iter().enumerate().take(4) {
                let v = c.point_at(t);
                assert!(v.is_finite());
                emit(case, mode, i, v);
                assert_eq!(
                    words(v),
                    words(legacy([p[0], p[1], p[2], p[3]], i as f32 * 0.25, alpha))
                );
            }
        }
    }
    let c = CatmullRomCurve3::new(vec![A, A, B, B, D], false, CatmullRomType::Uniform).unwrap();
    for (i, t) in T.into_iter().enumerate() {
        let v = c.point_at(t);
        emit("uniform", "uniform", i, v);
        assert!(v.is_finite());
    }
    assert_eq!(c.point_at(0.375), B * 0.5);
    assert!(CatmullRomCurve3::new(vec![A], false, CatmullRomType::Centripetal).is_err());
    assert!(
        CatmullRomCurve3::new(
            vec![A, Vec3::new(f32::NAN, 0.0, 0.0)],
            false,
            CatmullRomType::Chordal
        )
        .is_err()
    );
}
