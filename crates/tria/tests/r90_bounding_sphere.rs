//! Test-only finite bounding-sphere envelope and overflow-query witnesses.
//! Inputs and required binary32 words are literal. The independent exact
//! rational observer separately checks the represented squared distance,
//! conservative outward retry radius and preserved legacy f32 evaluation.
//! Actual native tests are authoritative; no production helper is used as
//! an expected-value oracle.

use tria::math::{BoundingSphere, MathError, Vec3};

type SphereWords = Result<[u32; 4], MathError>;

struct ConstructCase {
    name: &'static str,
    points: &'static [[u32; 3]],
    old: SphereWords,
    required: SphereWords,
}

struct ContainsCase {
    name: &'static str,
    sphere: [u32; 4],
    point: [u32; 3],
    old: bool,
    required: bool,
}

struct OverlapCase {
    name: &'static str,
    left: [u32; 4],
    right: [u32; 4],
    old: [bool; 2],
    required: [bool; 2],
}

struct NewCase {
    name: &'static str,
    input: [u32; 4],
    required: SphereWords,
}

const CONSTRUCT: [ConstructCase; 22] = [
    ConstructCase {
        name: "duplicate_huge_positive",
        points: &[
            [0x7f000000, 0x00000000, 0x00000000],
            [0x7f000000, 0x00000000, 0x00000000],
        ],
        old: Ok([0x7f800000, 0x00000000, 0x00000000, 0x7f800000]),
        required: Ok([0x7f000000, 0x00000000, 0x00000000, 0x00000000]),
    },
    ConstructCase {
        name: "duplicate_huge_negative",
        points: &[
            [0xff000000, 0x00000000, 0x00000000],
            [0xff000000, 0x00000000, 0x00000000],
        ],
        old: Ok([0xff800000, 0x00000000, 0x00000000, 0x7f800000]),
        required: Ok([0xff000000, 0x00000000, 0x00000000, 0x00000000]),
    },
    ConstructCase {
        name: "translated_three_four",
        points: &[
            [0x7f000000, 0xc0400000, 0xc0800000],
            [0x7f000000, 0x40400000, 0x40800000],
        ],
        old: Ok([0x7f800000, 0x00000000, 0x00000000, 0x7f800000]),
        required: Ok([0x7f000000, 0x00000000, 0x00000000, 0x40a00000]),
    },
    ConstructCase {
        name: "large_diameter",
        points: &[
            [0xe7800000, 0x00000000, 0x00000000],
            [0x67800000, 0x00000000, 0x00000000],
        ],
        old: Ok([0x00000000, 0x00000000, 0x00000000, 0x7f800000]),
        required: Ok([0x00000000, 0x00000000, 0x00000000, 0x67800000]),
    },
    ConstructCase {
        name: "tiny_diameter",
        points: &[
            [0x97800000, 0x00000000, 0x00000000],
            [0x17800000, 0x00000000, 0x00000000],
        ],
        old: Ok([0x00000000, 0x00000000, 0x00000000, 0x00000000]),
        required: Ok([0x00000000, 0x00000000, 0x00000000, 0x17800000]),
    },
    ConstructCase {
        name: "subnormal_endpoints",
        points: &[
            [0x00000000, 0x00000000, 0x00000000],
            [0x00000001, 0x00000000, 0x00000000],
        ],
        old: Ok([0x00000000, 0x00000000, 0x00000000, 0x00000000]),
        required: Ok([0x00000000, 0x00000000, 0x00000000, 0x00000001]),
    },
    ConstructCase {
        name: "diagonal_large_upward",
        points: &[
            [0xe7800000, 0xe7800000, 0x00000000],
            [0x67800000, 0x67800000, 0x00000000],
        ],
        old: Ok([0x00000000, 0x00000000, 0x00000000, 0x7f800000]),
        required: Ok([0x00000000, 0x00000000, 0x00000000, 0x67b504f4]),
    },
    ConstructCase {
        name: "large_low_residual_upward",
        points: &[
            [0xe7800000, 0xbf800000, 0x00000000],
            [0x67800000, 0x3f800000, 0x00000000],
        ],
        old: Ok([0x00000000, 0x00000000, 0x00000000, 0x7f800000]),
        required: Ok([0x00000000, 0x00000000, 0x00000000, 0x67800001]),
    },
    ConstructCase {
        name: "impossible_diagonal_max",
        points: &[
            [0xff7fffff, 0xff7fffff, 0x00000000],
            [0x7f7fffff, 0x7f7fffff, 0x00000000],
        ],
        old: Ok([0x00000000, 0x00000000, 0x00000000, 0x7f800000]),
        required: Err(MathError::InvalidRange {
            context: "BoundingSphere::from_points",
        }),
    },
    ConstructCase {
        name: "impossible_max_low_residual",
        points: &[
            [0xff7fffff, 0xbf800000, 0x00000000],
            [0x7f7fffff, 0x3f800000, 0x00000000],
        ],
        old: Ok([0x00000000, 0x00000000, 0x00000000, 0x7f800000]),
        required: Err(MathError::InvalidRange {
            context: "BoundingSphere::from_points",
        }),
    },
    ConstructCase {
        name: "ordinary_three_four",
        points: &[
            [0xc0400000, 0xc0800000, 0x00000000],
            [0x40400000, 0x40800000, 0x00000000],
        ],
        old: Ok([0x00000000, 0x00000000, 0x00000000, 0x40a00000]),
        required: Ok([0x00000000, 0x00000000, 0x00000000, 0x40a00000]),
    },
    ConstructCase {
        name: "ordinary_translated",
        points: &[
            [0x41000000, 0xc0000000, 0x3f800000],
            [0x41600000, 0x40c00000, 0x3f800000],
        ],
        old: Ok([0x41300000, 0x40000000, 0x3f800000, 0x40a00000]),
        required: Ok([0x41300000, 0x40000000, 0x3f800000, 0x40a00000]),
    },
    ConstructCase {
        name: "ordinary_singleton",
        points: &[[0x40400000, 0xc0000000, 0x3f800000]],
        old: Ok([0x40400000, 0xc0000000, 0x3f800000, 0x00000000]),
        required: Ok([0x40400000, 0xc0000000, 0x3f800000, 0x00000000]),
    },
    ConstructCase {
        name: "duplicate_zero",
        points: &[
            [0x00000000, 0x00000000, 0x00000000],
            [0x00000000, 0x00000000, 0x00000000],
        ],
        old: Ok([0x00000000, 0x00000000, 0x00000000, 0x00000000]),
        required: Ok([0x00000000, 0x00000000, 0x00000000, 0x00000000]),
    },
    ConstructCase {
        name: "singleton_signed_zero",
        points: &[[0x80000000, 0x80000000, 0x80000000]],
        old: Ok([0x80000000, 0x80000000, 0x80000000, 0x00000000]),
        required: Ok([0x80000000, 0x80000000, 0x80000000, 0x00000000]),
    },
    ConstructCase {
        name: "square_finite_large",
        points: &[
            [0xd8800000, 0x00000000, 0x00000000],
            [0x58800000, 0x00000000, 0x00000000],
        ],
        old: Ok([0x00000000, 0x00000000, 0x00000000, 0x58800000]),
        required: Ok([0x00000000, 0x00000000, 0x00000000, 0x58800000]),
    },
    ConstructCase {
        name: "square_finite_tiny",
        points: &[
            [0xa1800000, 0x00000000, 0x00000000],
            [0x21800000, 0x00000000, 0x00000000],
        ],
        old: Ok([0x00000000, 0x00000000, 0x00000000, 0x21800000]),
        required: Ok([0x00000000, 0x00000000, 0x00000000, 0x21800000]),
    },
    ConstructCase {
        name: "ordinary_nearest_radius_retained",
        points: &[
            [0xbf800000, 0xbf800000, 0x00000000],
            [0x3f800000, 0x3f800000, 0x00000000],
        ],
        old: Ok([0x00000000, 0x00000000, 0x00000000, 0x3fb504f3]),
        required: Ok([0x00000000, 0x00000000, 0x00000000, 0x3fb504f3]),
    },
    ConstructCase {
        name: "empty",
        points: &[],
        old: Err(MathError::InsufficientPoints { min: 1, got: 0 }),
        required: Err(MathError::InsufficientPoints { min: 1, got: 0 }),
    },
    ConstructCase {
        name: "first_nan",
        points: &[
            [0x7fc12345, 0x00000000, 0x00000000],
            [0x3f800000, 0x00000000, 0x00000000],
        ],
        old: Err(MathError::NonFiniteInput {
            context: "BoundingSphere::from_points",
        }),
        required: Err(MathError::NonFiniteInput {
            context: "BoundingSphere::from_points",
        }),
    },
    ConstructCase {
        name: "late_positive_infinity",
        points: &[
            [0x00000000, 0x00000000, 0x00000000],
            [0x00000000, 0x7f800000, 0x00000000],
        ],
        old: Err(MathError::NonFiniteInput {
            context: "BoundingSphere::from_points",
        }),
        required: Err(MathError::NonFiniteInput {
            context: "BoundingSphere::from_points",
        }),
    },
    ConstructCase {
        name: "late_negative_infinity",
        points: &[
            [0x3f800000, 0x00000000, 0x00000000],
            [0x00000000, 0x00000000, 0xff800000],
        ],
        old: Err(MathError::NonFiniteInput {
            context: "BoundingSphere::from_points",
        }),
        required: Err(MathError::NonFiniteInput {
            context: "BoundingSphere::from_points",
        }),
    },
];

const CONTAINS: [ContainsCase; 16] = [
    ContainsCase {
        name: "point_outside_large",
        sphere: [0x00000000, 0x00000000, 0x00000000, 0x67800000],
        point: [0x68000000, 0x00000000, 0x00000000],
        old: true,
        required: false,
    },
    ContainsCase {
        name: "point_lost_axial_residual",
        sphere: [0xbf800000, 0x00000000, 0x00000000, 0x67800000],
        point: [0x67800000, 0x00000000, 0x00000000],
        old: true,
        required: false,
    },
    ContainsCase {
        name: "point_lost_perpendicular_residual",
        sphere: [0x00000000, 0x00000000, 0x00000000, 0x67800000],
        point: [0x67800000, 0x3f800000, 0x00000000],
        old: true,
        required: false,
    },
    ContainsCase {
        name: "point_opposite_maximum",
        sphere: [0xff7fffff, 0x00000000, 0x00000000, 0x7f7fffff],
        point: [0x7f7fffff, 0x00000000, 0x00000000],
        old: true,
        required: false,
    },
    ContainsCase {
        name: "point_huge_inside",
        sphere: [0x00000000, 0x00000000, 0x00000000, 0x67800000],
        point: [0x67000000, 0x00000000, 0x00000000],
        old: true,
        required: true,
    },
    ContainsCase {
        name: "point_huge_tangent",
        sphere: [0x00000000, 0x00000000, 0x00000000, 0x67800000],
        point: [0x67800000, 0x00000000, 0x00000000],
        old: true,
        required: true,
    },
    ContainsCase {
        name: "point_huge_axial_inside",
        sphere: [0x3f800000, 0x00000000, 0x00000000, 0x67800000],
        point: [0x67800000, 0x00000000, 0x00000000],
        old: true,
        required: true,
    },
    ContainsCase {
        name: "point_ordinary_inside",
        sphere: [0x00000000, 0x00000000, 0x00000000, 0x3f800000],
        point: [0x3f000000, 0x00000000, 0x00000000],
        old: true,
        required: true,
    },
    ContainsCase {
        name: "point_ordinary_tangent",
        sphere: [0x00000000, 0x00000000, 0x00000000, 0x3f800000],
        point: [0x3f800000, 0x00000000, 0x00000000],
        old: true,
        required: true,
    },
    ContainsCase {
        name: "point_ordinary_outside",
        sphere: [0x00000000, 0x00000000, 0x00000000, 0x3f800000],
        point: [0x40000000, 0x00000000, 0x00000000],
        old: false,
        required: false,
    },
    ContainsCase {
        name: "point_tolerance_retained",
        sphere: [0x00000000, 0x00000000, 0x00000000, 0x3f800000],
        point: [0x3f800001, 0x00000000, 0x00000000],
        old: true,
        required: true,
    },
    ContainsCase {
        name: "point_beyond_tolerance",
        sphere: [0x00000000, 0x00000000, 0x00000000, 0x3f800000],
        point: [0x3f800008, 0x00000000, 0x00000000],
        old: false,
        required: false,
    },
    ContainsCase {
        name: "point_zero_radius_tolerance",
        sphere: [0x00000000, 0x00000000, 0x00000000, 0x80000000],
        point: [0x3a000000, 0x00000000, 0x00000000],
        old: true,
        required: true,
    },
    ContainsCase {
        name: "point_signed_zero",
        sphere: [0x80000000, 0x80000000, 0x80000000, 0x80000000],
        point: [0x00000000, 0x80000000, 0x00000000],
        old: true,
        required: true,
    },
    ContainsCase {
        name: "point_nonfinite_ordinary_nan",
        sphere: [0x00000000, 0x00000000, 0x00000000, 0x3f800000],
        point: [0x7fc12345, 0x00000000, 0x00000000],
        old: false,
        required: false,
    },
    ContainsCase {
        name: "point_nonfinite_ordinary_infinity",
        sphere: [0x00000000, 0x00000000, 0x00000000, 0x3f800000],
        point: [0x00000000, 0x7f800000, 0x00000000],
        old: false,
        required: false,
    },
];

const OVERLAP: [OverlapCase; 12] = [
    OverlapCase {
        name: "sphere_disjoint_large",
        left: [0x00000000, 0x00000000, 0x00000000, 0x67800000],
        right: [0x68800000, 0x00000000, 0x00000000, 0x67800000],
        old: [true, true],
        required: [false, false],
    },
    OverlapCase {
        name: "sphere_lost_axial_radius_sum",
        left: [0xc0000000, 0x00000000, 0x00000000, 0x67800000],
        right: [0x67800000, 0x00000000, 0x00000000, 0x3f800000],
        old: [true, true],
        required: [false, false],
    },
    OverlapCase {
        name: "sphere_lost_perpendicular_residual",
        left: [0x00000000, 0x00000000, 0x00000000, 0x67800000],
        right: [0x67800000, 0x3f800000, 0x00000000, 0x00000000],
        old: [true, true],
        required: [false, false],
    },
    OverlapCase {
        name: "sphere_opposite_maximum",
        left: [0xff7fffff, 0x00000000, 0x00000000, 0x7f7fffff],
        right: [0x7f7fffff, 0x00000000, 0x00000000, 0x00000000],
        old: [true, true],
        required: [false, false],
    },
    OverlapCase {
        name: "sphere_huge_tangent",
        left: [0xfe800000, 0x00000000, 0x00000000, 0x7e800000],
        right: [0x7e800000, 0x00000000, 0x00000000, 0x7e800000],
        old: [true, true],
        required: [true, true],
    },
    OverlapCase {
        name: "sphere_maximum_radius_sum_tangent",
        left: [0xff7fffff, 0x00000000, 0x00000000, 0x7f7fffff],
        right: [0x7f7fffff, 0x00000000, 0x00000000, 0x7f7fffff],
        old: [true, true],
        required: [true, true],
    },
    OverlapCase {
        name: "sphere_huge_overlap",
        left: [0x00000000, 0x00000000, 0x00000000, 0x67800000],
        right: [0x67800000, 0x00000000, 0x00000000, 0x67800000],
        old: [true, true],
        required: [true, true],
    },
    OverlapCase {
        name: "sphere_ordinary_tangent",
        left: [0x00000000, 0x00000000, 0x00000000, 0x3f800000],
        right: [0x40000000, 0x00000000, 0x00000000, 0x3f800000],
        old: [true, true],
        required: [true, true],
    },
    OverlapCase {
        name: "sphere_ordinary_overlap",
        left: [0x00000000, 0x00000000, 0x00000000, 0x3f800000],
        right: [0x3fc00000, 0x00000000, 0x00000000, 0x3f800000],
        old: [true, true],
        required: [true, true],
    },
    OverlapCase {
        name: "sphere_ordinary_disjoint",
        left: [0x00000000, 0x00000000, 0x00000000, 0x3f800000],
        right: [0x40400000, 0x00000000, 0x00000000, 0x3f800000],
        old: [false, false],
        required: [false, false],
    },
    OverlapCase {
        name: "sphere_tolerance_retained",
        left: [0x00000000, 0x00000000, 0x00000000, 0x3f800000],
        right: [0x40000001, 0x00000000, 0x00000000, 0x3f800000],
        old: [true, true],
        required: [true, true],
    },
    OverlapCase {
        name: "sphere_zero_signed",
        left: [0x80000000, 0x00000000, 0x00000000, 0x80000000],
        right: [0x00000000, 0x80000000, 0x00000000, 0x00000000],
        old: [true, true],
        required: [true, true],
    },
];

const NEW: [NewCase; 7] = [
    NewCase {
        name: "new_ordinary",
        input: [0x40400000, 0xc0000000, 0x3f800000, 0x40a00000],
        required: Ok([0x40400000, 0xc0000000, 0x3f800000, 0x40a00000]),
    },
    NewCase {
        name: "new_huge",
        input: [0x7f7fffff, 0xff000000, 0x00000000, 0x7f7fffff],
        required: Ok([0x7f7fffff, 0xff000000, 0x00000000, 0x7f7fffff]),
    },
    NewCase {
        name: "new_signed_zero",
        input: [0x80000000, 0x80000000, 0x80000000, 0x80000000],
        required: Ok([0x80000000, 0x80000000, 0x80000000, 0x80000000]),
    },
    NewCase {
        name: "new_negative_radius",
        input: [0x00000000, 0x00000000, 0x00000000, 0xbf800000],
        required: Err(MathError::InvalidRange {
            context: "BoundingSphere::new",
        }),
    },
    NewCase {
        name: "new_nan_radius",
        input: [0x00000000, 0x00000000, 0x00000000, 0x7fc12345],
        required: Err(MathError::NonFiniteInput {
            context: "BoundingSphere::new",
        }),
    },
    NewCase {
        name: "new_infinite_radius",
        input: [0x00000000, 0x00000000, 0x00000000, 0x7f800000],
        required: Err(MathError::NonFiniteInput {
            context: "BoundingSphere::new",
        }),
    },
    NewCase {
        name: "new_nonfinite_center",
        input: [0x00000000, 0xff800000, 0x00000000, 0x3f800000],
        required: Err(MathError::NonFiniteInput {
            context: "BoundingSphere::new",
        }),
    },
];

fn point(words: [u32; 3]) -> Vec3 {
    Vec3::from_array(words.map(f32::from_bits))
}

fn point_words(v: Vec3) -> [u32; 3] {
    v.to_array().map(f32::to_bits)
}

fn sphere(words: [u32; 4]) -> Result<BoundingSphere, MathError> {
    let [x, y, z, radius] = words.map(f32::from_bits);
    BoundingSphere::new(Vec3::new(x, y, z), radius)
}

fn sphere_words(s: BoundingSphere) -> [u32; 4] {
    [s.center.x, s.center.y, s.center.z, s.radius].map(f32::to_bits)
}

fn canonical_nan(word: u32) -> u32 {
    if f32::from_bits(word).is_nan() {
        0x7fc00000
    } else {
        word
    }
}

// Reproduce only the old observable arithmetic. The frozen required values
// above are independent literals, not results from this diagnostic.
fn legacy_construct(points: &[Vec3]) -> SphereWords {
    let Some(&first) = points.first() else {
        return Err(MathError::InsufficientPoints { min: 1, got: 0 });
    };
    let mut min = first;
    let mut max = first;
    for &p in points {
        if !p.is_finite() {
            return Err(MathError::NonFiniteInput {
                context: "BoundingSphere::from_points",
            });
        }
        min = min.min(p);
        max = max.max(p);
    }
    let center = (min + max) * 0.5;
    let mut max_sq = 0.0_f32;
    for &p in points {
        let d = p - center;
        max_sq = max_sq.max(d.dot(d));
    }
    Ok([center.x, center.y, center.z, max_sq.sqrt()].map(f32::to_bits))
}

fn observe_construct(case: &ConstructCase) {
    let points: Vec<_> = case.points.iter().copied().map(point).collect();
    let input: Vec<_> = points.iter().copied().map(point_words).collect();
    let legacy = legacy_construct(&points);
    let actual = BoundingSphere::from_points(&points).map(sphere_words);
    println!(
        "R90_BOUNDING_CONSTRUCT {} points={:?} legacy={:?} actual={:?}",
        case.name, input, legacy, actual
    );
    assert_eq!(input.as_slice(), case.points, "exact input {}", case.name);
    assert_eq!(
        legacy.map(|words| words.map(canonical_nan)),
        case.old,
        "old diagnostic {}",
        case.name
    );
    assert_eq!(actual, case.required, "R90_BOUNDING_REQUIRED {}", case.name);
}

fn observe_contains(case: &ContainsCase) {
    let s = sphere(case.sphere).expect("valid authored sphere");
    let p = point(case.point);
    let d = p - s.center;
    let lhs = d.dot(d);
    let rhs = s.radius * s.radius + 1e-6;
    let legacy = lhs <= rhs;
    let raw = [lhs.to_bits(), rhs.to_bits()];
    let actual = s.contains_point(p);
    println!(
        "R90_BOUNDING_CONTAINS {} sphere={:?} point={:?} legacy_raw={:?} legacy={} actual={}",
        case.name,
        sphere_words(s),
        point_words(p),
        raw,
        legacy,
        actual
    );
    assert_eq!(sphere_words(s), case.sphere);
    assert_eq!(point_words(p), case.point);
    assert_eq!(legacy, case.old, "old diagnostic {}", case.name);
    assert_eq!(actual, case.required, "R90_BOUNDING_REQUIRED {}", case.name);
}

fn overlap_diagnostic(a: BoundingSphere, b: BoundingSphere) -> ([u32; 3], bool) {
    let r = a.radius + b.radius;
    let d = b.center - a.center;
    let lhs = d.dot(d);
    let rhs = r * r + 1e-6;
    ([r.to_bits(), lhs.to_bits(), rhs.to_bits()], lhs <= rhs)
}

fn observe_overlap(case: &OverlapCase) {
    let a = sphere(case.left).expect("valid authored left sphere");
    let b = sphere(case.right).expect("valid authored right sphere");
    let (ab_raw, ab_old) = overlap_diagnostic(a, b);
    let (ba_raw, ba_old) = overlap_diagnostic(b, a);
    let legacy = [ab_old, ba_old];
    let actual = [a.intersects_sphere(&b), b.intersects_sphere(&a)];
    println!(
        "R90_BOUNDING_OVERLAP {} left={:?} right={:?} legacy_raw={:?} legacy={:?} actual={:?}",
        case.name,
        sphere_words(a),
        sphere_words(b),
        [ab_raw, ba_raw],
        legacy,
        actual
    );
    assert_eq!(sphere_words(a), case.left);
    assert_eq!(sphere_words(b), case.right);
    assert_eq!(legacy, case.old, "old diagnostic {}", case.name);
    assert_eq!(actual, case.required, "R90_BOUNDING_REQUIRED {}", case.name);
}

fn observe_new(case: &NewCase) {
    let actual = sphere(case.input).map(sphere_words);
    println!(
        "R90_BOUNDING_NEW {} input={:?} actual={:?}",
        case.name, case.input, actual
    );
    assert_eq!(actual, case.required, "R90_BOUNDING_REQUIRED {}", case.name);
}

#[test]
fn r90_duplicate_huge_positive() {
    observe_construct(&CONSTRUCT[0]);
}

#[test]
fn r90_duplicate_huge_negative() {
    observe_construct(&CONSTRUCT[1]);
}

#[test]
fn r90_translated_three_four() {
    observe_construct(&CONSTRUCT[2]);
}

#[test]
fn r90_large_diameter() {
    observe_construct(&CONSTRUCT[3]);
}

#[test]
fn r90_tiny_diameter() {
    observe_construct(&CONSTRUCT[4]);
}

#[test]
fn r90_subnormal_endpoints() {
    observe_construct(&CONSTRUCT[5]);
}

#[test]
fn r90_diagonal_large_upward() {
    observe_construct(&CONSTRUCT[6]);
}

#[test]
fn r90_large_low_residual_upward() {
    observe_construct(&CONSTRUCT[7]);
}

#[test]
fn r90_impossible_diagonal_max() {
    observe_construct(&CONSTRUCT[8]);
}

#[test]
fn r90_impossible_max_low_residual() {
    observe_construct(&CONSTRUCT[9]);
}

#[test]
fn r90_point_outside_large() {
    observe_contains(&CONTAINS[0]);
}

#[test]
fn r90_point_lost_axial_residual() {
    observe_contains(&CONTAINS[1]);
}

#[test]
fn r90_point_lost_perpendicular_residual() {
    observe_contains(&CONTAINS[2]);
}

#[test]
fn r90_point_opposite_maximum() {
    observe_contains(&CONTAINS[3]);
}

#[test]
fn r90_sphere_disjoint_large() {
    observe_overlap(&OVERLAP[0]);
}

#[test]
fn r90_sphere_lost_axial_radius_sum() {
    observe_overlap(&OVERLAP[1]);
}

#[test]
fn r90_sphere_lost_perpendicular_residual() {
    observe_overlap(&OVERLAP[2]);
}

#[test]
fn r90_sphere_opposite_maximum() {
    observe_overlap(&OVERLAP[3]);
}

#[test]
fn r90_retained_finite_constructions() {
    for case in &CONSTRUCT[10..18] {
        observe_construct(case);
    }
}

#[test]
fn r90_retained_construct_admission() {
    for case in &CONSTRUCT[18..22] {
        observe_construct(case);
    }
}

#[test]
fn r90_retained_point_queries() {
    for case in &CONTAINS[4..16] {
        observe_contains(case);
    }
}

#[test]
fn r90_retained_sphere_queries() {
    for case in &OVERLAP[4..12] {
        observe_overlap(case);
    }
}

#[test]
fn r90_retained_direct_new_admission() {
    for case in &NEW[0..7] {
        observe_new(case);
    }
}
