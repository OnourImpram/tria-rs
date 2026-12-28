//! Test-only represented homogeneous point recovery and literal legacy controls.
//! Every original input is an authored IEEE-754 word. No production arithmetic
//! is reproduced here; the separate exact rational oracle checks the fixture.

use tria::prelude::{Aabb, Mat4, Vec3};

struct Case {
    name: &'static str,
    matrix: [u32; 16],
    point: [u32; 3],
    raw: [u32; 4],
    expected: Option<[u32; 3]>,
    bounds: Option<[u32; 3]>,
    affine: bool,
}

const CASES: [Case; 18] = [
    Case {
        name: "scale_identity_overflow",
        matrix: [
            0x71800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x71800000, 0x00000000, 0x00000000,
            0x00000000, 0x00000000, 0x71800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x71800000,
        ],
        point: [0x5d800000, 0xd8800000, 0x35800000],
        raw: [0x7f800000, 0xff800000, 0x67800000, 0x71800000],
        expected: Some([0x5d800000, 0xd8800000, 0x35800000]),
        bounds: None,
        affine: false,
    },
    Case {
        name: "scale_identity_negative_w",
        matrix: [
            0xf1800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0xf1800000, 0x00000000, 0x00000000,
            0x00000000, 0x00000000, 0xf1800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0xf1800000,
        ],
        point: [0x5d800000, 0xd8800000, 0x35800000],
        raw: [0xff800000, 0x7f800000, 0xe7800000, 0xf1800000],
        expected: Some([0x5d800000, 0xd8800000, 0x35800000]),
        bounds: None,
        affine: false,
    },
    Case {
        name: "projective_w_overflow",
        matrix: [
            0x00000000, 0x00000000, 0x00000000, 0x71800000,
            0x00000000, 0x71800000, 0x00000000, 0x00000000,
            0x00000000, 0x00000000, 0x71800000, 0x00000000,
            0x71800000, 0x00000000, 0x00000000, 0x00000000,
        ],
        point: [0x5d800000, 0x5e000000, 0xdd000000],
        raw: [0x71800000, 0x7f800000, 0xff800000, 0x7f800000],
        expected: Some([0x21800000, 0x40000000, 0xbf000000]),
        bounds: None,
        affine: false,
    },
    Case {
        name: "projective_w_underflow",
        matrix: [
            0x00000000, 0x00000000, 0x00000000, 0x0d800000,
            0x00000000, 0x0d800000, 0x00000000, 0x00000000,
            0x00000000, 0x00000000, 0x0d800000, 0x00000000,
            0x0d800000, 0x00000000, 0x00000000, 0x00000000,
        ],
        point: [0x21800000, 0x22000000, 0xa1000000],
        raw: [0x0d800000, 0x00000000, 0x00000000, 0x00000000],
        expected: Some([0x5d800000, 0x40000000, 0xbf000000]),
        bounds: None,
        affine: false,
    },
    Case {
        name: "affine_cancel_overflow",
        matrix: [
            0x71800000, 0x00000000, 0x00000000, 0x00000000,
            0xf1800000, 0x3f800000, 0x00000000, 0x00000000,
            0x3f800000, 0x00000000, 0x3f800000, 0x00000000,
            0x3f800000, 0x00000000, 0x00000000, 0x3f800000,
        ],
        point: [0x5d800000, 0x5d800000, 0x40000000],
        raw: [0x7fc00000, 0x5d800000, 0x40000000, 0x3f800000],
        expected: Some([0x40400000, 0x5d800000, 0x40000000]),
        bounds: Some([0x40400000, 0x5d800000, 0x40000000]),
        affine: true,
    },
    Case {
        name: "projective_w_lost_one",
        matrix: [
            0x00000000, 0x00000000, 0x00000000, 0x3f800000,
            0x00000000, 0x3f800000, 0x00000000, 0x3f800000,
            0x00000000, 0x00000000, 0x3f800000, 0xbf800000,
            0x3f800000, 0x00000000, 0x00000000, 0x00000000,
        ],
        point: [0x5d800000, 0x3f800000, 0x5d800000],
        raw: [0x3f800000, 0x3f800000, 0x5d800000, 0x00000000],
        expected: Some([0x3f800000, 0x3f800000, 0x5d800000]),
        bounds: None,
        affine: false,
    },
    Case {
        name: "true_w_zero",
        matrix: [
            0x00000000, 0x00000000, 0x00000000, 0x3f800000,
            0x00000000, 0x3f800000, 0x00000000, 0x00000000,
            0x00000000, 0x00000000, 0x3f800000, 0xbf800000,
            0x3f800000, 0x00000000, 0x00000000, 0x00000000,
        ],
        point: [0x5d800000, 0x3f800000, 0x5d800000],
        raw: [0x3f800000, 0x3f800000, 0x5d800000, 0x00000000],
        expected: None,
        bounds: None,
        affine: false,
    },
    Case {
        name: "unresolved_row",
        matrix: [
            0x00000000, 0x00000000, 0x00000000, 0x3f800000,
            0x00000000, 0x3f800000, 0x00000000, 0x3f800000,
            0x00000000, 0x00000000, 0x3f800000, 0x3f800000,
            0x3f800000, 0x00000000, 0x00000000, 0xfb800000,
        ],
        point: [0x7b800000, 0x5d800000, 0x3f800000],
        raw: [0x3f800000, 0x5d800000, 0x3f800000, 0x00000000],
        expected: None,
        bounds: None,
        affine: false,
    },
    Case {
        name: "unrepresentable_quotient",
        matrix: [
            0x00000000, 0x00000000, 0x00000000, 0x0d800000,
            0x00000000, 0x3f800000, 0x00000000, 0x00000000,
            0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x3f800000, 0x00000000, 0x00000000, 0x00000000,
        ],
        point: [0x21800000, 0x00000000, 0x00000000],
        raw: [0x3f800000, 0x00000000, 0x00000000, 0x00000000],
        expected: None,
        bounds: None,
        affine: false,
    },
    Case {
        name: "retained_ordinary_f32_loss",
        matrix: [
            0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x3f800000, 0x3f800000, 0x00000000, 0x00000000,
            0xbf800000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000,
        ],
        point: [0x5d800000, 0x3f800000, 0x5d800000],
        raw: [0x00000000, 0x3f800000, 0x5d800000, 0x3f800000],
        expected: Some([0x00000000, 0x3f800000, 0x5d800000]),
        bounds: Some([0x00000000, 0x3f800000, 0x5d800000]),
        affine: true,
    },
    Case {
        name: "retained_ordinary_identity",
        matrix: [
            0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000, 0x00000000, 0x00000000,
            0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000,
        ],
        point: [0x3e800000, 0xbf000000, 0x3fc00000],
        raw: [0x3e800000, 0xbf000000, 0x3fc00000, 0x3f800000],
        expected: Some([0x3e800000, 0xbf000000, 0x3fc00000]),
        bounds: Some([0x3e800000, 0xbf000000, 0x3fc00000]),
        affine: true,
    },
    Case {
        name: "retained_ordinary_affine",
        matrix: [
            0x40000000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0xc0000000, 0x00000000, 0x00000000,
            0x00000000, 0x00000000, 0x3f000000, 0x00000000,
            0x40800000, 0xbf800000, 0x3f800000, 0x3f800000,
        ],
        point: [0x3f800000, 0x40000000, 0xc0800000],
        raw: [0x40c00000, 0xc0a00000, 0xbf800000, 0x3f800000],
        expected: Some([0x40c00000, 0xc0a00000, 0xbf800000]),
        bounds: Some([0x40c00000, 0xc0a00000, 0xbf800000]),
        affine: true,
    },
    Case {
        name: "retained_negative_w_signed_zero",
        matrix: [
            0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000, 0x00000000, 0x00000000,
            0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0xbf800000,
        ],
        point: [0x00000000, 0x3e800000, 0xbf000000],
        raw: [0x00000000, 0x3e800000, 0xbf000000, 0xbf800000],
        expected: Some([0x80000000, 0xbe800000, 0x3f000000]),
        bounds: None,
        affine: false,
    },
    Case {
        name: "unrepresentable_affine",
        matrix: [
            0x71800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000, 0x00000000, 0x00000000,
            0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000,
        ],
        point: [0x5d800000, 0x40000000, 0xc0400000],
        raw: [0x7f800000, 0x40000000, 0xc0400000, 0x3f800000],
        expected: None,
        bounds: None,
        affine: true,
    },
    Case {
        name: "nonfinite_matrix_inf",
        matrix: [
            0x7f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000, 0x00000000, 0x00000000,
            0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000,
        ],
        point: [0x3f800000, 0x40000000, 0x40400000],
        raw: [0x7f800000, 0x40000000, 0x40400000, 0x3f800000],
        expected: None,
        bounds: None,
        affine: false,
    },
    Case {
        name: "nonfinite_matrix_nan",
        matrix: [
            0x7fc00000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000, 0x00000000, 0x00000000,
            0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000,
        ],
        point: [0x3f800000, 0x40000000, 0x40400000],
        raw: [0x7fc00000, 0x40000000, 0x40400000, 0x3f800000],
        expected: None,
        bounds: None,
        affine: false,
    },
    Case {
        name: "nonfinite_point_inf",
        matrix: [
            0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000, 0x00000000, 0x00000000,
            0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000,
        ],
        point: [0x7f800000, 0x40000000, 0x40400000],
        raw: [0x7f800000, 0x7fc00000, 0x7fc00000, 0x7fc00000],
        expected: None,
        bounds: None,
        affine: true,
    },
    Case {
        name: "nonfinite_point_nan",
        matrix: [
            0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000, 0x00000000, 0x00000000,
            0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000,
        ],
        point: [0x7fc00000, 0x40000000, 0x40400000],
        raw: [0x7fc00000, 0x7fc00000, 0x7fc00000, 0x7fc00000],
        expected: None,
        bounds: None,
        affine: true,
    },
];

fn words(v: Vec3) -> [u32; 3] {
    [v.x.to_bits(), v.y.to_bits(), v.z.to_bits()]
}

fn canonical_nan(word: u32) -> u32 {
    if f32::from_bits(word).is_nan() {
        0x7fc00000
    } else {
        word
    }
}

fn observe(index: usize) {
    let case = &CASES[index];
    let [x, y, z] = case.point.map(f32::from_bits);
    let point = Vec3::new(x, y, z);
    let matrix = Mat4::from_cols(case.matrix.map(f32::from_bits));
    let raw = matrix.transform_vec4([x, y, z, 1.0]).map(f32::to_bits);
    let hit = matrix.transform_point(point).map(words);
    let bound = Aabb::new(point, point)
        .and_then(|aabb| aabb.transformed(matrix))
        .map(|b| [words(b.min()), words(b.max())]);
    println!(
        "R88_HOMOGENEOUS {} matrix={:?} point={:?} raw={:?} hit={:?} bound={:?} affine={}",
        case.name, case.matrix, case.point, raw, hit, bound, matrix.is_affine()
    );

    // The raw API must keep the old represented result, including signed
    // zeros and infinities. NaN payload/sign is not a stable Rust guarantee;
    // all actual raw words are recorded above before classifying NaN.
    assert_eq!(raw.map(canonical_nan), case.raw, "raw {}", case.name);
    assert_eq!(matrix.is_affine(), case.affine, "affine {}", case.name);
    assert_eq!(matrix.elements.map(f32::to_bits), case.matrix);
    assert_eq!(words(point), case.point);
    assert_eq!(hit, case.expected, "R88_HOMOGENEOUS_REQUIRED {}", case.name);
    assert_eq!(
        bound,
        case.bounds.map(|p| [p, p]),
        "R88_HOMOGENEOUS_BOUND_REQUIRED {}",
        case.name,
    );
}

#[test]
fn r88_scale_identity_overflow() {
    observe(0);
}

#[test]
fn r88_scale_identity_negative_w() {
    observe(1);
}

#[test]
fn r88_projective_w_overflow() {
    observe(2);
}

#[test]
fn r88_projective_w_underflow() {
    observe(3);
}

#[test]
fn r88_affine_cancel_overflow() {
    observe(4);
}

#[test]
fn r88_projective_w_lost_one() {
    observe(5);
}

#[test]
fn r88_retained_ordinary_and_signed_zero_values() {
    for index in 9..13 {
        observe(index);
    }
}

#[test]
fn r88_retained_true_zero_unresolved_and_invalid_denials() {
    for index in [6, 7, 8, 13, 14, 15, 16, 17] {
        observe(index);
    }
}
