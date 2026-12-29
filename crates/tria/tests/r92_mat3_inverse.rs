//! Test-only represented Mat3 inverse recovery and inherited normal matrices.
//! Exact dyadic and legacy f32 words come from a separate Fraction oracle.
//! Preserve old finite successes bit-for-bit; recovery zero sign is unspecified.
//! This does not change the const determinant or Mat4 / matrix multiplication.

use tria::math::{Mat3, Mat4, MathError};

type Words = [u32; 9];
type Outcome = Result<Words, MathError>;

struct Case {
    name: &'static str,
    input: Words,
    det: u32,
    old: Outcome,
    required: Outcome,
    recover: bool,
}

const CASES: [Case; 28] = [
    Case {
        name: "uniform_small_absolute_cutoff",
        input: [
            0x39800000, 0x00000000, 0x00000000, 0x00000000, 0x39800000, 0x00000000, 0x00000000,
            0x00000000, 0x39800000,
        ],
        det: 0x2d800000,
        old: Err(MathError::SingularMatrix),
        required: Ok([
            0x45800000, 0x00000000, 0x00000000, 0x00000000, 0x45800000, 0x00000000, 0x00000000,
            0x00000000, 0x45800000,
        ]),
        recover: true,
    },
    Case {
        name: "uniform_tiny_det_underflow",
        input: [
            0x0d800000, 0x00000000, 0x00000000, 0x00000000, 0x0d800000, 0x00000000, 0x00000000,
            0x00000000, 0x0d800000,
        ],
        det: 0x00000000,
        old: Err(MathError::SingularMatrix),
        required: Ok([
            0x71800000, 0x00000000, 0x00000000, 0x00000000, 0x71800000, 0x00000000, 0x00000000,
            0x00000000, 0x71800000,
        ]),
        recover: true,
    },
    Case {
        name: "uniform_large_det_overflow",
        input: [
            0x58800000, 0x00000000, 0x00000000, 0x00000000, 0x58800000, 0x00000000, 0x00000000,
            0x00000000, 0x58800000,
        ],
        det: 0x7f800000,
        old: Err(MathError::SingularMatrix),
        required: Ok([
            0x26800000, 0x00000000, 0x00000000, 0x00000000, 0x26800000, 0x00000000, 0x00000000,
            0x00000000, 0x26800000,
        ]),
        recover: true,
    },
    Case {
        name: "uniform_huge_cofactor_overflow",
        input: [
            0x71800000, 0x00000000, 0x00000000, 0x00000000, 0x71800000, 0x00000000, 0x00000000,
            0x00000000, 0x71800000,
        ],
        det: 0x7f800000,
        old: Err(MathError::SingularMatrix),
        required: Ok([
            0x0d800000, 0x00000000, 0x00000000, 0x00000000, 0x0d800000, 0x00000000, 0x00000000,
            0x00000000, 0x0d800000,
        ]),
        recover: true,
    },
    Case {
        name: "finite_det_nonfinite_inverse",
        input: [
            0x71800000, 0x00000000, 0x00000000, 0x00000000, 0x0d800000, 0x00000000, 0x00000000,
            0x00000000, 0x71800000,
        ],
        det: 0x71800000,
        old: Ok([
            0x0d800000, 0x00000000, 0x00000000, 0x00000000, 0x7f800000, 0x00000000, 0x00000000,
            0x00000000, 0x0d800000,
        ]),
        required: Ok([
            0x0d800000, 0x00000000, 0x00000000, 0x00000000, 0x71800000, 0x00000000, 0x00000000,
            0x00000000, 0x0d800000,
        ]),
        recover: true,
    },
    Case {
        name: "reflected_nonfinite_inverse",
        input: [
            0x71800000, 0x00000000, 0x00000000, 0x00000000, 0x0d800000, 0x00000000, 0x00000000,
            0x00000000, 0xf1800000,
        ],
        det: 0xf1800000,
        old: Ok([
            0x0d800000, 0x80000000, 0x80000000, 0x80000000, 0x7f800000, 0x80000000, 0x80000000,
            0x80000000, 0x8d800000,
        ]),
        required: Ok([
            0x0d800000, 0x00000000, 0x00000000, 0x00000000, 0x71800000, 0x00000000, 0x00000000,
            0x00000000, 0x8d800000,
        ]),
        recover: true,
    },
    Case {
        name: "integer_sliver",
        input: [
            0x46800000, 0x467ffc00, 0x00000000, 0x467ffc00, 0x467ff800, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        det: 0x00000000,
        old: Err(MathError::SingularMatrix),
        required: Ok([
            0xc67ff800, 0x467ffc00, 0x00000000, 0x467ffc00, 0xc6800000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ]),
        recover: true,
    },
    Case {
        name: "tiny_integer_sliver",
        input: [
            0x32800000, 0x327ffc00, 0x00000000, 0x327ffc00, 0x327ff800, 0x00000000, 0x00000000,
            0x00000000, 0x2b800000,
        ],
        det: 0x00000000,
        old: Err(MathError::SingularMatrix),
        required: Ok([
            0xda7ff800, 0x5a7ffc00, 0x00000000, 0x5a7ffc00, 0xda800000, 0x00000000, 0x00000000,
            0x00000000, 0x53800000,
        ]),
        recover: true,
    },
    Case {
        name: "large_swapped_sliver",
        input: [
            0x5a7ffc00, 0x5a7ff800, 0x00000000, 0x5a800000, 0x5a7ffc00, 0x00000000, 0x00000000,
            0x00000000, 0x53800000,
        ],
        det: 0x7fc00000,
        old: Err(MathError::SingularMatrix),
        required: Ok([
            0x327ffc00, 0xb27ff800, 0x00000000, 0xb2800000, 0x327ffc00, 0x00000000, 0x00000000,
            0x00000000, 0x2b800000,
        ]),
        recover: true,
    },
    Case {
        name: "nonsymmetric_small_shear",
        input: [
            0x30800000, 0x00000000, 0x00000000, 0x31000000, 0x30800000, 0x00000000, 0x00000000,
            0x30800000, 0x30800000,
        ],
        det: 0x12800000,
        old: Err(MathError::SingularMatrix),
        required: Ok([
            0x4e800000, 0x00000000, 0x00000000, 0xcf000000, 0x4e800000, 0x00000000, 0x4f000000,
            0xce800000, 0x4e800000,
        ]),
        recover: true,
    },
    Case {
        name: "subnormal_scale_finite_reciprocal",
        input: [
            0x00400000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        det: 0x00400000,
        old: Err(MathError::SingularMatrix),
        required: Ok([
            0x7f000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ]),
        recover: true,
    },
    Case {
        name: "identity",
        input: [
            0x3f800000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        det: 0x3f800000,
        old: Ok([
            0x3f800000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ]),
        required: Ok([
            0x3f800000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ]),
        recover: false,
    },
    Case {
        name: "ordinary_diagonal",
        input: [
            0x40000000, 0x00000000, 0x00000000, 0x00000000, 0x40800000, 0x00000000, 0x00000000,
            0x00000000, 0x41000000,
        ],
        det: 0x42800000,
        old: Ok([
            0x3f000000, 0x00000000, 0x00000000, 0x00000000, 0x3e800000, 0x00000000, 0x00000000,
            0x00000000, 0x3e000000,
        ]),
        required: Ok([
            0x3f000000, 0x00000000, 0x00000000, 0x00000000, 0x3e800000, 0x00000000, 0x00000000,
            0x00000000, 0x3e000000,
        ]),
        recover: false,
    },
    Case {
        name: "ordinary_shear",
        input: [
            0x40000000, 0x00000000, 0x00000000, 0x3f800000, 0x40800000, 0x00000000, 0x00000000,
            0x40000000, 0x41000000,
        ],
        det: 0x42800000,
        old: Ok([
            0x3f000000, 0x00000000, 0x00000000, 0xbe000000, 0x3e800000, 0x00000000, 0x3d000000,
            0xbd800000, 0x3e000000,
        ]),
        required: Ok([
            0x3f000000, 0x00000000, 0x00000000, 0xbe000000, 0x3e800000, 0x00000000, 0x3d000000,
            0xbd800000, 0x3e000000,
        ]),
        recover: false,
    },
    Case {
        name: "ordinary_reflection",
        input: [
            0xc0000000, 0x00000000, 0x00000000, 0x3f800000, 0x40800000, 0x00000000, 0x00000000,
            0xc0000000, 0x41000000,
        ],
        det: 0xc2800000,
        old: Ok([
            0xbf000000, 0x00000000, 0x80000000, 0x3e000000, 0x3e800000, 0x80000000, 0x3d000000,
            0x3d800000, 0x3e000000,
        ]),
        required: Ok([
            0xbf000000, 0x00000000, 0x80000000, 0x3e000000, 0x3e800000, 0x80000000, 0x3d000000,
            0x3d800000, 0x3e000000,
        ]),
        recover: false,
    },
    Case {
        name: "ordinary_signed_zero",
        input: [
            0x00000000, 0xbf800000, 0x80000000, 0x3f800000, 0x80000000, 0x00000000, 0x80000000,
            0x00000000, 0x3f800000,
        ],
        det: 0x3f800000,
        old: Ok([
            0x80000000, 0x3f800000, 0x80000000, 0xbf800000, 0x00000000, 0x80000000, 0x00000000,
            0x00000000, 0x3f800000,
        ]),
        required: Ok([
            0x80000000, 0x3f800000, 0x80000000, 0xbf800000, 0x00000000, 0x80000000, 0x00000000,
            0x00000000, 0x3f800000,
        ]),
        recover: false,
    },
    Case {
        name: "ordinary_rounded_inverse",
        input: [
            0x40400000, 0x00000000, 0x00000000, 0x40000000, 0x40e00000, 0x00000000, 0x00000000,
            0x3f800000, 0x40a00000,
        ],
        det: 0x42d20000,
        old: Ok([
            0x3eaaaaab, 0x00000000, 0x00000000, 0xbdc30c31, 0x3e124925, 0x00000000, 0x3c9c09c1,
            0xbcea0ea2, 0x3e4ccccd,
        ]),
        required: Ok([
            0x3eaaaaab, 0x00000000, 0x00000000, 0xbdc30c31, 0x3e124925, 0x00000000, 0x3c9c09c1,
            0xbcea0ea2, 0x3e4ccccd,
        ]),
        recover: false,
    },
    Case {
        name: "retained_large_anisotropy",
        input: [
            0x53800000, 0x00000000, 0x00000000, 0x00000000, 0x2b800000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        det: 0x3f800000,
        old: Ok([
            0x2b800000, 0x00000000, 0x00000000, 0x00000000, 0x53800000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ]),
        required: Ok([
            0x2b800000, 0x00000000, 0x00000000, 0x00000000, 0x53800000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ]),
        recover: false,
    },
    Case {
        name: "retained_below_relative_guard",
        input: [
            0x3f800000, 0x00000000, 0x00000000, 0x3f800000, 0x21800000, 0x00000000, 0x00000000,
            0x00000000, 0x5d800000,
        ],
        det: 0x3f800000,
        old: Ok([
            0x3f800000, 0x00000000, 0x00000000, 0xdd800000, 0x5d800000, 0x00000000, 0x00000000,
            0x00000000, 0x21800000,
        ]),
        required: Ok([
            0x3f800000, 0x00000000, 0x00000000, 0xdd800000, 0x5d800000, 0x00000000, 0x00000000,
            0x00000000, 0x21800000,
        ]),
        recover: false,
    },
    Case {
        name: "zero_matrix",
        input: [
            0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x00000000,
        ],
        det: 0x00000000,
        old: Err(MathError::SingularMatrix),
        required: Err(MathError::SingularMatrix),
        recover: false,
    },
    Case {
        name: "zero_axis",
        input: [
            0x3f800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x40000000,
        ],
        det: 0x00000000,
        old: Err(MathError::SingularMatrix),
        required: Err(MathError::SingularMatrix),
        recover: false,
    },
    Case {
        name: "duplicate_axis",
        input: [
            0x3f800000, 0x40000000, 0x40400000, 0x3f800000, 0x40000000, 0x40400000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        det: 0x00000000,
        old: Err(MathError::SingularMatrix),
        required: Err(MathError::SingularMatrix),
        recover: false,
    },
    Case {
        name: "large_duplicate_axis",
        input: [
            0x71800000, 0x71800000, 0x00000000, 0x71800000, 0x71800000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        det: 0x7fc00000,
        old: Err(MathError::SingularMatrix),
        required: Err(MathError::SingularMatrix),
        recover: false,
    },
    Case {
        name: "inverse_outside_f32",
        input: [
            0x00000001, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        det: 0x00000001,
        old: Err(MathError::SingularMatrix),
        required: Err(MathError::SingularMatrix),
        recover: false,
    },
    Case {
        name: "near_relative_denial",
        input: [
            0x3f800000, 0x00000000, 0x00000000, 0x3f800000, 0x21800000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        det: 0x21800000,
        old: Err(MathError::SingularMatrix),
        required: Err(MathError::SingularMatrix),
        recover: false,
    },
    Case {
        name: "nonfinite_nan",
        input: [
            0x7fc00000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        det: 0x7fc00000,
        old: Err(MathError::NonFiniteInput {
            context: "Mat3::inverse",
        }),
        required: Err(MathError::NonFiniteInput {
            context: "Mat3::inverse",
        }),
        recover: false,
    },
    Case {
        name: "nonfinite_positive_inf",
        input: [
            0x3f800000, 0x00000000, 0x00000000, 0x00000000, 0x7f800000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        det: 0x7fc00000,
        old: Err(MathError::NonFiniteInput {
            context: "Mat3::inverse",
        }),
        required: Err(MathError::NonFiniteInput {
            context: "Mat3::inverse",
        }),
        recover: false,
    },
    Case {
        name: "nonfinite_negative_inf",
        input: [
            0x3f800000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000,
            0x00000000, 0xff800000,
        ],
        det: 0x7fc00000,
        old: Err(MathError::NonFiniteInput {
            context: "Mat3::inverse",
        }),
        required: Err(MathError::NonFiniteInput {
            context: "Mat3::inverse",
        }),
        recover: false,
    },
];

fn bits(v: f32) -> u32 {
    // NaN payload/sign is not a public numeric contract. Every other raw
    // word, including old output signed zero and infinity, stays literal.
    if v.is_nan() { 0x7fc00000 } else { v.to_bits() }
}

fn matrix(input: Words) -> Mat3 {
    Mat3::from_cols_array_2d(core::array::from_fn(|c| {
        core::array::from_fn(|r| f32::from_bits(input[3 * c + r]))
    }))
}

fn words(m: Mat3) -> Words {
    core::array::from_fn(|i| bits(m.cols[i / 3][i % 3]))
}

fn transpose(input: Words) -> Words {
    core::array::from_fn(|i| input[3 * (i % 3) + i / 3])
}

fn desired_words(case: &Case, outcome: Outcome) -> Outcome {
    if case.recover {
        outcome.map(|x| x.map(|u| if u & 0x7fffffff == 0 { 0 } else { u }))
    } else {
        outcome
    }
}

// Literal pre-recovery determinant and cofactor ordering. Independent expected
// words are checked separately, so reproducing this baseline alone cannot pass
// the new tests. Keep this observer unchanged on corrected source.
fn old_inverse(m: Mat3) -> (u32, Outcome) {
    let c = m.cols;
    let (c0, c1, c2) = (c[0], c[1], c[2]);
    let det = c0[0] * (c1[1] * c2[2] - c2[1] * c1[2]) - c1[0] * (c0[1] * c2[2] - c2[1] * c0[2])
        + c2[0] * (c0[1] * c1[2] - c1[1] * c0[2]);
    let inverse = if !m.is_finite() {
        Err(MathError::NonFiniteInput {
            context: "Mat3::inverse",
        })
    } else if !det.is_finite() || det.abs() <= 1e-8 {
        Err(MathError::SingularMatrix)
    } else {
        let inv_det = 1.0 / det;
        Ok(words(Mat3::from_cols_array_2d([
            [
                (c[1][1] * c[2][2] - c[2][1] * c[1][2]) * inv_det,
                (c[2][1] * c[0][2] - c[0][1] * c[2][2]) * inv_det,
                (c[0][1] * c[1][2] - c[1][1] * c[0][2]) * inv_det,
            ],
            [
                (c[2][0] * c[1][2] - c[1][0] * c[2][2]) * inv_det,
                (c[0][0] * c[2][2] - c[2][0] * c[0][2]) * inv_det,
                (c[1][0] * c[0][2] - c[0][0] * c[1][2]) * inv_det,
            ],
            [
                (c[1][0] * c[2][1] - c[2][0] * c[1][1]) * inv_det,
                (c[2][0] * c[0][1] - c[0][0] * c[2][1]) * inv_det,
                (c[0][0] * c[1][1] - c[1][0] * c[0][1]) * inv_det,
            ],
        ])))
    };
    (bits(det), inverse)
}

fn model(m: Mat3, decorated: bool) -> Mat4 {
    let c = m.cols;
    // The upper-left block alone is the existing Mat3 normal_matrix domain,
    // not whole-model affine inverse validation. Deliberate unrelated tails
    // pin that existing behavior (including nonfinite unused fields).
    let outside = if decorated {
        [
            f32::NAN,
            -2.0,
            f32::INFINITY,
            9.0,
            -7.0,
            f32::NEG_INFINITY,
            0.0,
        ]
    } else {
        [0.0, 0.0, 0.0, 2.0, -3.0, 4.0, 1.0]
    };
    Mat4::from_cols([
        c[0][0], c[0][1], c[0][2], outside[0], c[1][0], c[1][1], c[1][2], outside[1], c[2][0],
        c[2][1], c[2][2], outside[2], outside[3], outside[4], outside[5], outside[6],
    ])
}

fn observe(case: &Case) {
    let m = matrix(case.input);
    let plain_model = model(m, false);
    let decorated_model = model(m, true);
    let plain_before = plain_model.elements.map(bits);
    let decorated_before = decorated_model.elements.map(bits);
    let (old_det, old) = old_inverse(m);
    let det = bits(m.determinant());
    let actual = m.inverse().map(words);
    let normal = Mat3::normal_matrix(&plain_model).map(words);
    let decorated = Mat3::normal_matrix(&decorated_model).map(words);
    println!(
        "R92_MAT3_INVERSE {} input={:?} det={:?} old_det={:?} old={:?} actual={:?} model={:?} normal={:?} decorated_model={:?} decorated_normal={:?}",
        case.name,
        words(m),
        det,
        old_det,
        old,
        actual,
        plain_before,
        normal,
        decorated_before,
        decorated
    );
    assert_eq!(words(m), case.input);
    assert_eq!(words(Mat3::from_mat4(&plain_model)), case.input);
    assert_eq!(words(Mat3::from_mat4(&decorated_model)), case.input);
    assert_eq!(plain_model.elements.map(bits), plain_before);
    assert_eq!(decorated_model.elements.map(bits), decorated_before);
    assert_eq!(
        old_det, case.det,
        "independent old determinant {}",
        case.name
    );
    assert_eq!(det, case.det, "unchanged raw determinant {}", case.name);
    assert_eq!(
        old, case.old,
        "independent pre-recovery inverse {}",
        case.name
    );
    // Even before recovery, both actual normal routes must be the literal
    // transpose of the actual inverse (including exact error/context).
    assert_eq!(normal, actual.map(transpose));
    assert_eq!(decorated, normal);
    assert_eq!(
        desired_words(case, actual),
        case.required,
        "R92_MAT3_INVERSE_REQUIRED {}",
        case.name
    );
    assert_eq!(desired_words(case, normal), case.required.map(transpose));
    assert_eq!(desired_words(case, decorated), case.required.map(transpose));
}

#[test]
fn r92_uniform_small_absolute_cutoff() {
    observe(&CASES[0]);
}

#[test]
fn r92_uniform_tiny_det_underflow() {
    observe(&CASES[1]);
}

#[test]
fn r92_uniform_large_det_overflow() {
    observe(&CASES[2]);
}

#[test]
fn r92_uniform_huge_cofactor_overflow() {
    observe(&CASES[3]);
}

#[test]
fn r92_finite_det_nonfinite_inverse() {
    observe(&CASES[4]);
}

#[test]
fn r92_reflected_nonfinite_inverse() {
    observe(&CASES[5]);
}

#[test]
fn r92_integer_sliver() {
    observe(&CASES[6]);
}

#[test]
fn r92_tiny_integer_sliver() {
    observe(&CASES[7]);
}

#[test]
fn r92_large_swapped_sliver() {
    observe(&CASES[8]);
}

#[test]
fn r92_nonsymmetric_small_shear() {
    observe(&CASES[9]);
}

#[test]
fn r92_subnormal_scale_finite_reciprocal() {
    observe(&CASES[10]);
}

#[test]
fn r92_retained_finite_results() {
    for case in &CASES[11..19] {
        observe(case);
    }
}

#[test]
fn r92_retained_typed_denials() {
    for case in &CASES[19..] {
        observe(case);
    }
}
