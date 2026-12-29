//! R94 finite represented plane coefficients, distances and ray numerators.
//! Ordinary finite values and existing denominator epsilon stay literal.
use tria::math::{MathError, Plane, Vec3};

type Words = [u32; 3];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum PlaneObservation {
    Plane([u32; 4]),
    Error(MathError),
}

#[derive(Clone, Copy)]
struct CtorCase {
    name: &'static str,
    normal: Words,
    point: Words,
    legacy: PlaneObservation,
    required: PlaneObservation,
    red: bool,
}
#[derive(Clone, Copy)]
struct NewCase {
    name: &'static str,
    normal: Words,
    d: u32,
    legacy: PlaneObservation,
    required: PlaneObservation,
    red: bool,
}
#[derive(Clone, Copy)]
struct DistanceCase {
    name: &'static str,
    normal: Words,
    d: u32,
    point: Words,
    legacy: u32,
    required: u32,
    red: bool,
}
#[derive(Clone, Copy)]
struct RayCase {
    name: &'static str,
    normal: Words,
    d: u32,
    origin: Words,
    direction: Words,
    legacy_numerator: u32,
    legacy_denominator: u32,
    legacy: Option<u32>,
    required: Option<u32>,
    red: bool,
}

// BEGIN INDEPENDENT FIXTURE WORDS
const CTORS: [CtorCase; 10] = [
    CtorCase {
        name: "constructor_positive",
        normal: [0x3f800000, 0x3f800000, 0xbf800000],
        point: [0x7f600000, 0x7f600000, 0x7f600000],
        legacy: PlaneObservation::Plane([0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a, 0xff800000]),
        required: PlaneObservation::Plane([0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a, 0xff015393]),
        red: true,
    },
    CtorCase {
        name: "constructor_negative",
        normal: [0x3f800000, 0x3f800000, 0xbf800000],
        point: [0xff600000, 0xff600000, 0xff600000],
        legacy: PlaneObservation::Plane([0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a, 0x7f800000]),
        required: PlaneObservation::Plane([0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a, 0x7f015393]),
        red: true,
    },
    CtorCase {
        name: "constructor_positive_out_of_range",
        normal: [0x3f800000, 0x3f800000, 0xbf800000],
        point: [0x7f600000, 0x7f600000, 0xff600000],
        legacy: PlaneObservation::Plane([0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a, 0xff800000]),
        required: PlaneObservation::Error(MathError::InvalidRange {
            context: "Plane::from_point_normal",
        }),
        red: true,
    },
    CtorCase {
        name: "constructor_negative_out_of_range",
        normal: [0x3f800000, 0x3f800000, 0xbf800000],
        point: [0xff600000, 0xff600000, 0x7f600000],
        legacy: PlaneObservation::Plane([0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a, 0x7f800000]),
        required: PlaneObservation::Error(MathError::InvalidRange {
            context: "Plane::from_point_normal",
        }),
        red: true,
    },
    CtorCase {
        name: "constructor_ordinary_point",
        normal: [0x00000000, 0x00000000, 0x40000000],
        point: [0x3f800000, 0x40000000, 0x40400000],
        legacy: PlaneObservation::Plane([0x00000000, 0x00000000, 0x3f800000, 0xc0400000]),
        required: PlaneObservation::Plane([0x00000000, 0x00000000, 0x3f800000, 0xc0400000]),
        red: false,
    },
    CtorCase {
        name: "constructor_negative_axis",
        normal: [0x00000000, 0x00000000, 0xc0000000],
        point: [0x3f800000, 0x40000000, 0x40400000],
        legacy: PlaneObservation::Plane([0x00000000, 0x00000000, 0xbf800000, 0x40400000]),
        required: PlaneObservation::Plane([0x00000000, 0x00000000, 0xbf800000, 0x40400000]),
        red: false,
    },
    CtorCase {
        name: "constructor_signed_zero",
        normal: [0x3f800000, 0x00000000, 0x00000000],
        point: [0x00000000, 0x00000000, 0x00000000],
        legacy: PlaneObservation::Plane([0x3f800000, 0x00000000, 0x00000000, 0x80000000]),
        required: PlaneObservation::Plane([0x3f800000, 0x00000000, 0x00000000, 0x80000000]),
        red: false,
    },
    CtorCase {
        name: "constructor_nonfinite_point",
        normal: [0x3f800000, 0x00000000, 0x00000000],
        point: [0x7f800000, 0x00000000, 0x00000000],
        legacy: PlaneObservation::Error(MathError::NonFiniteInput {
            context: "Plane::from_point_normal",
        }),
        required: PlaneObservation::Error(MathError::NonFiniteInput {
            context: "Plane::from_point_normal",
        }),
        red: false,
    },
    CtorCase {
        name: "constructor_nonfinite_normal",
        normal: [0x7fc00000, 0x00000000, 0x00000000],
        point: [0x00000000, 0x00000000, 0x00000000],
        legacy: PlaneObservation::Error(MathError::NonFiniteInput {
            context: "Plane::from_point_normal",
        }),
        required: PlaneObservation::Error(MathError::NonFiniteInput {
            context: "Plane::from_point_normal",
        }),
        red: false,
    },
    CtorCase {
        name: "constructor_zero_normal",
        normal: [0x00000000, 0x00000000, 0x00000000],
        point: [0x00000000, 0x00000000, 0x00000000],
        legacy: PlaneObservation::Error(MathError::DegenerateInput {
            context: "Plane::from_point_normal",
        }),
        required: PlaneObservation::Error(MathError::DegenerateInput {
            context: "Plane::from_point_normal",
        }),
        red: false,
    },
];

const NEWS: [NewCase; 5] = [
    NewCase {
        name: "new_offset_with_scaled_normal",
        normal: [0x00000000, 0x00000000, 0x40000000],
        d: 0xc0800000,
        legacy: PlaneObservation::Plane([0x00000000, 0x00000000, 0x3f800000, 0xc0800000]),
        required: PlaneObservation::Plane([0x00000000, 0x00000000, 0x3f800000, 0xc0800000]),
        red: false,
    },
    NewCase {
        name: "new_signed_zero",
        normal: [0x3f800000, 0x00000000, 0x00000000],
        d: 0x80000000,
        legacy: PlaneObservation::Plane([0x3f800000, 0x00000000, 0x00000000, 0x80000000]),
        required: PlaneObservation::Plane([0x3f800000, 0x00000000, 0x00000000, 0x80000000]),
        red: false,
    },
    NewCase {
        name: "new_nonfinite_offset",
        normal: [0x3f800000, 0x00000000, 0x00000000],
        d: 0x7fc00000,
        legacy: PlaneObservation::Error(MathError::NonFiniteInput {
            context: "Plane::new",
        }),
        required: PlaneObservation::Error(MathError::NonFiniteInput {
            context: "Plane::new",
        }),
        red: false,
    },
    NewCase {
        name: "new_zero_normal",
        normal: [0x00000000, 0x00000000, 0x00000000],
        d: 0x00000000,
        legacy: PlaneObservation::Error(MathError::DegenerateInput {
            context: "Plane::new",
        }),
        required: PlaneObservation::Error(MathError::DegenerateInput {
            context: "Plane::new",
        }),
        red: false,
    },
    NewCase {
        name: "new_nonfinite_normal",
        normal: [0x7f800000, 0x00000000, 0x00000000],
        d: 0x00000000,
        legacy: PlaneObservation::Error(MathError::NonFiniteInput {
            context: "Plane::new",
        }),
        required: PlaneObservation::Error(MathError::NonFiniteInput {
            context: "Plane::new",
        }),
        red: false,
    },
];

const DISTANCES: [DistanceCase; 14] = [
    DistanceCase {
        name: "distance_positive",
        normal: [0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a],
        d: 0x00000000,
        point: [0x7f600000, 0x7f600000, 0x7f600000],
        legacy: 0x7f800000,
        required: 0x7f015393,
        red: true,
    },
    DistanceCase {
        name: "distance_negative",
        normal: [0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a],
        d: 0x00000000,
        point: [0xff600000, 0xff600000, 0xff600000],
        legacy: 0xff800000,
        required: 0xff015393,
        red: true,
    },
    DistanceCase {
        name: "distance_offset_positive",
        normal: [0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a],
        d: 0xff600000,
        point: [0x7f600000, 0x7f600000, 0x00000000],
        legacy: 0x7f800000,
        required: 0x7e0a9c96,
        red: true,
    },
    DistanceCase {
        name: "distance_offset_negative",
        normal: [0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a],
        d: 0x7f600000,
        point: [0xff600000, 0xff600000, 0x00000000],
        legacy: 0xff800000,
        required: 0xfe0a9c96,
        red: true,
    },
    DistanceCase {
        name: "distance_true_overflow",
        normal: [0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a],
        d: 0x00000000,
        point: [0x7f600000, 0x7f600000, 0xff600000],
        legacy: 0x7f800000,
        required: 0x7f800000,
        red: false,
    },
    DistanceCase {
        name: "distance_true_negative_overflow",
        normal: [0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a],
        d: 0x00000000,
        point: [0xff600000, 0xff600000, 0x7f600000],
        legacy: 0xff800000,
        required: 0xff800000,
        red: false,
    },
    DistanceCase {
        name: "distance_uncertified_tiny_tail",
        normal: [0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a],
        d: 0x00000001,
        point: [0x7f600000, 0x7f600000, 0x7f600000],
        legacy: 0x7f800000,
        required: 0x7f800000,
        red: false,
    },
    DistanceCase {
        name: "distance_finite_cancellation_retained",
        normal: [0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a],
        d: 0x00000000,
        point: [0x71800000, 0x3f800000, 0x71800000],
        legacy: 0x00000000,
        required: 0x00000000,
        red: false,
    },
    DistanceCase {
        name: "distance_signed_zero",
        normal: [0xbf800000, 0x00000000, 0x00000000],
        d: 0x80000000,
        point: [0x00000000, 0x80000000, 0x80000000],
        legacy: 0x80000000,
        required: 0x80000000,
        red: false,
    },
    DistanceCase {
        name: "distance_ordinary_positive",
        normal: [0x00000000, 0x00000000, 0x3f800000],
        d: 0xc0800000,
        point: [0x00000000, 0x00000000, 0x40c00000],
        legacy: 0x40000000,
        required: 0x40000000,
        red: false,
    },
    DistanceCase {
        name: "distance_ordinary_negative",
        normal: [0x00000000, 0x00000000, 0x3f800000],
        d: 0xc0800000,
        point: [0x00000000, 0x00000000, 0x00000000],
        legacy: 0xc0800000,
        required: 0xc0800000,
        red: false,
    },
    DistanceCase {
        name: "distance_invalid_public_normal",
        normal: [0x7fc00000, 0x00000000, 0x00000000],
        d: 0x00000000,
        point: [0x00000000, 0x00000000, 0x00000000],
        legacy: 0x7fc00000,
        required: 0x7fc00000,
        red: false,
    },
    DistanceCase {
        name: "distance_invalid_point",
        normal: [0x3f800000, 0x00000000, 0x00000000],
        d: 0x00000000,
        point: [0x7f800000, 0x00000000, 0x00000000],
        legacy: 0x7f800000,
        required: 0x7f800000,
        red: false,
    },
    DistanceCase {
        name: "distance_zero_public_normal",
        normal: [0x00000000, 0x00000000, 0x00000000],
        d: 0xff600000,
        point: [0x7f600000, 0x7f600000, 0x7f600000],
        legacy: 0xff600000,
        required: 0xff600000,
        red: false,
    },
];

const RAYS: [RayCase; 18] = [
    RayCase {
        name: "ray_positive",
        normal: [0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a],
        d: 0x00000000,
        origin: [0x7f600000, 0x7f600000, 0x7f600000],
        direction: [0xbf800000, 0x00000000, 0x00000000],
        legacy_numerator: 0x7f800000,
        legacy_denominator: 0xbf13cd3a,
        legacy: None,
        required: Some(0x7f600000),
        red: true,
    },
    RayCase {
        name: "ray_negative",
        normal: [0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a],
        d: 0x00000000,
        origin: [0xff600000, 0xff600000, 0xff600000],
        direction: [0x3f800000, 0x00000000, 0x00000000],
        legacy_numerator: 0xff800000,
        legacy_denominator: 0x3f13cd3a,
        legacy: None,
        required: Some(0x7f600000),
        red: true,
    },
    RayCase {
        name: "ray_offset",
        normal: [0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a],
        d: 0xff600000,
        origin: [0x7f600000, 0x7f600000, 0x00000000],
        direction: [0xbf800000, 0x00000000, 0x00000000],
        legacy_numerator: 0x7f800000,
        legacy_denominator: 0xbf13cd3a,
        legacy: None,
        required: Some(0x7e70151b),
        red: true,
    },
    RayCase {
        name: "ray_behind",
        normal: [0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a],
        d: 0x00000000,
        origin: [0x7f600000, 0x7f600000, 0x7f600000],
        direction: [0x3f800000, 0x00000000, 0x00000000],
        legacy_numerator: 0x7f800000,
        legacy_denominator: 0x3f13cd3a,
        legacy: None,
        required: None,
        red: false,
    },
    RayCase {
        name: "ray_true_range",
        normal: [0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a],
        d: 0x00000000,
        origin: [0x7f600000, 0x7f600000, 0x7f600000],
        direction: [0xbe800000, 0x00000000, 0x00000000],
        legacy_numerator: 0x7f800000,
        legacy_denominator: 0xbe13cd3a,
        legacy: None,
        required: None,
        red: false,
    },
    RayCase {
        name: "ray_uncertified",
        normal: [0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a],
        d: 0x00000001,
        origin: [0x7f600000, 0x7f600000, 0x7f600000],
        direction: [0xbf800000, 0x00000000, 0x00000000],
        legacy_numerator: 0x7f800000,
        legacy_denominator: 0xbf13cd3a,
        legacy: None,
        required: None,
        red: false,
    },
    RayCase {
        name: "ray_parallel",
        normal: [0x3f800000, 0x00000000, 0x00000000],
        d: 0x00000000,
        origin: [0xbf800000, 0x00000000, 0x00000000],
        direction: [0x00000000, 0x3f800000, 0x00000000],
        legacy_numerator: 0xbf800000,
        legacy_denominator: 0x00000000,
        legacy: None,
        required: None,
        red: false,
    },
    RayCase {
        name: "ray_epsilon",
        normal: [0x3f800000, 0x00000000, 0x00000000],
        d: 0x00000000,
        origin: [0xbf800000, 0x00000000, 0x00000000],
        direction: [0x358637bd, 0x00000000, 0x00000000],
        legacy_numerator: 0xbf800000,
        legacy_denominator: 0x358637bd,
        legacy: None,
        required: None,
        red: false,
    },
    RayCase {
        name: "ray_just_above_epsilon",
        normal: [0x3f800000, 0x00000000, 0x00000000],
        d: 0x00000000,
        origin: [0xbf800000, 0x00000000, 0x00000000],
        direction: [0x358637be, 0x00000000, 0x00000000],
        legacy_numerator: 0xbf800000,
        legacy_denominator: 0x358637be,
        legacy: Some(0x497423fe),
        required: Some(0x497423fe),
        red: false,
    },
    RayCase {
        name: "ray_negative_epsilon",
        normal: [0x3f800000, 0x00000000, 0x00000000],
        d: 0x00000000,
        origin: [0x3f800000, 0x00000000, 0x00000000],
        direction: [0xb58637bd, 0x00000000, 0x00000000],
        legacy_numerator: 0x3f800000,
        legacy_denominator: 0xb58637bd,
        legacy: None,
        required: None,
        red: false,
    },
    RayCase {
        name: "ray_ordinary",
        normal: [0x00000000, 0x00000000, 0x3f800000],
        d: 0xc0800000,
        origin: [0x00000000, 0x00000000, 0x41000000],
        direction: [0x00000000, 0x00000000, 0xbf800000],
        legacy_numerator: 0x40800000,
        legacy_denominator: 0xbf800000,
        legacy: Some(0x40800000),
        required: Some(0x40800000),
        red: false,
    },
    RayCase {
        name: "ray_nonunit_direction",
        normal: [0x00000000, 0x00000000, 0x3f800000],
        d: 0xc0800000,
        origin: [0x00000000, 0x00000000, 0x41000000],
        direction: [0x00000000, 0x00000000, 0xc0000000],
        legacy_numerator: 0x40800000,
        legacy_denominator: 0xc0000000,
        legacy: Some(0x40000000),
        required: Some(0x40000000),
        red: false,
    },
    RayCase {
        name: "ray_signed_zero",
        normal: [0x3f800000, 0x00000000, 0x00000000],
        d: 0x00000000,
        origin: [0x00000000, 0x00000000, 0x00000000],
        direction: [0x3f800000, 0x00000000, 0x00000000],
        legacy_numerator: 0x00000000,
        legacy_denominator: 0x3f800000,
        legacy: Some(0x80000000),
        required: Some(0x80000000),
        red: false,
    },
    RayCase {
        name: "ray_finite_cancellation_retained",
        normal: [0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a],
        d: 0x00000000,
        origin: [0x71800000, 0x3f800000, 0x71800000],
        direction: [0xbf800000, 0x00000000, 0x00000000],
        legacy_numerator: 0x00000000,
        legacy_denominator: 0xbf13cd3a,
        legacy: Some(0x00000000),
        required: Some(0x00000000),
        red: false,
    },
    RayCase {
        name: "ray_nonfinite_direction_old_some",
        normal: [0x3f800000, 0x00000000, 0x00000000],
        d: 0x00000000,
        origin: [0xbf800000, 0x00000000, 0x00000000],
        direction: [0x7f800000, 0x00000000, 0x00000000],
        legacy_numerator: 0xbf800000,
        legacy_denominator: 0x7f800000,
        legacy: Some(0x00000000),
        required: Some(0x00000000),
        red: false,
    },
    RayCase {
        name: "ray_nonfinite_origin",
        normal: [0x3f800000, 0x00000000, 0x00000000],
        d: 0x00000000,
        origin: [0x7fc00000, 0x00000000, 0x00000000],
        direction: [0x3f800000, 0x00000000, 0x00000000],
        legacy_numerator: 0x7fc00000,
        legacy_denominator: 0x3f800000,
        legacy: None,
        required: None,
        red: false,
    },
    RayCase {
        name: "ray_overflowed_denom_old_some",
        normal: [0x3f13cd3a, 0x3f13cd3a, 0xbf13cd3a],
        d: 0x00000000,
        origin: [0xbf800000, 0x00000000, 0x00000000],
        direction: [0x7f600000, 0x7f600000, 0x7f600000],
        legacy_numerator: 0xbf13cd3a,
        legacy_denominator: 0x7f800000,
        legacy: Some(0x00000000),
        required: Some(0x00000000),
        red: false,
    },
    RayCase {
        name: "ray_nonfinite_public_offset",
        normal: [0x3f800000, 0x00000000, 0x00000000],
        d: 0x7f800000,
        origin: [0xbf800000, 0x00000000, 0x00000000],
        direction: [0x3f800000, 0x00000000, 0x00000000],
        legacy_numerator: 0x7f800000,
        legacy_denominator: 0x3f800000,
        legacy: None,
        required: None,
        red: false,
    },
];
// END INDEPENDENT FIXTURE WORDS

fn vec(words: Words) -> Vec3 {
    Vec3::from_array(words.map(f32::from_bits))
}

fn word(value: f32) -> u32 {
    if value.is_nan() {
        0x7fc00000
    } else {
        value.to_bits()
    }
}

fn plane_words(value: Plane) -> [u32; 4] {
    [
        word(value.normal.x),
        word(value.normal.y),
        word(value.normal.z),
        word(value.d),
    ]
}

fn observed(value: Result<Plane, MathError>) -> PlaneObservation {
    match value {
        Ok(plane) => PlaneObservation::Plane(plane_words(plane)),
        Err(error) => PlaneObservation::Error(error),
    }
}

// Keep the exact prior public constructor ordering as an independent
// observation. Literal expected words come from the separate Fraction oracle.
fn legacy_ctor(point: Vec3, normal: Vec3) -> Result<Plane, MathError> {
    if !point.is_finite() || !normal.is_finite() {
        return Err(MathError::NonFiniteInput {
            context: "Plane::from_point_normal",
        });
    }
    let n = normal.try_normalize().ok_or(MathError::DegenerateInput {
        context: "Plane::from_point_normal",
    })?;
    Ok(Plane {
        normal: n,
        d: -n.dot(point),
    })
}

fn legacy_new(normal: Vec3, d: f32) -> Result<Plane, MathError> {
    if !normal.is_finite() || !d.is_finite() {
        return Err(MathError::NonFiniteInput {
            context: "Plane::new",
        });
    }
    let n = normal.try_normalize().ok_or(MathError::DegenerateInput {
        context: "Plane::new",
    })?;
    Ok(Plane { normal: n, d })
}

fn run_ctor(case: CtorCase) {
    let normal = vec(case.normal);
    let point = vec(case.point);
    let legacy = observed(legacy_ctor(point, normal));
    let actual = observed(Plane::from_point_normal(point, normal));
    println!(
        "R94_PLANE_CTOR {} normal={:?} point={:?} legacy={:?} actual={:?} required={:?}",
        case.name, case.normal, case.point, legacy, actual, case.required,
    );
    assert_eq!(
        legacy, case.legacy,
        "literal old constructor: {}",
        case.name
    );
    assert_eq!(case.red, case.legacy != case.required);
    assert_eq!(
        actual, case.required,
        "R94_PLANE_CTOR_REQUIRED {}",
        case.name
    );
}

fn run_new(case: NewCase) {
    let normal = vec(case.normal);
    let d = f32::from_bits(case.d);
    let legacy = observed(legacy_new(normal, d));
    let actual = observed(Plane::new(normal, d));
    println!(
        "R94_PLANE_NEW {} normal={:?} d={:?} legacy={:?} actual={:?} required={:?}",
        case.name, case.normal, case.d, legacy, actual, case.required,
    );
    assert_eq!(legacy, case.legacy, "literal old Plane::new: {}", case.name);
    assert_eq!(case.red, case.legacy != case.required);
    assert_eq!(
        actual, case.required,
        "R94_PLANE_NEW_REQUIRED {}",
        case.name
    );
}

fn run_distance(case: DistanceCase) {
    let plane = Plane {
        normal: vec(case.normal),
        d: f32::from_bits(case.d),
    };
    let point = vec(case.point);
    let before = plane_words(plane);
    let legacy = word(plane.normal.dot(point) + plane.d);
    let actual = word(plane.distance_to_point(point));
    let after = plane_words(plane);
    println!(
        "R94_PLANE_DISTANCE {} plane_before={:?} plane_after={:?} point={:?} legacy={} actual={} required={}",
        case.name, before, after, case.point, legacy, actual, case.required,
    );
    assert_eq!(
        before,
        [case.normal[0], case.normal[1], case.normal[2], case.d]
    );
    assert_eq!(after, before, "immutable plane distance observation");
    assert_eq!(
        legacy, case.legacy,
        "literal old signed distance: {}",
        case.name
    );
    assert_eq!(case.red, case.legacy != case.required);
    assert_eq!(
        actual, case.required,
        "R94_PLANE_DISTANCE_REQUIRED {}",
        case.name
    );
}

// Existing epsilon is an explicit policy, not an invitation to change the
// near-parallel admission. Copy the same old finite/nonnegative t gate.
fn legacy_ray(numerator: f32, denominator: f32) -> Option<u32> {
    if denominator.abs() <= 1e-6 {
        return None;
    }
    let t = -numerator / denominator;
    (t >= 0.0 && t.is_finite()).then_some(word(t))
}

fn run_ray(case: RayCase) {
    let plane = Plane {
        normal: vec(case.normal),
        d: f32::from_bits(case.d),
    };
    let origin = vec(case.origin);
    let direction = vec(case.direction);
    let before = plane_words(plane);
    let numerator = plane.normal.dot(origin) + plane.d;
    let denominator = plane.normal.dot(direction);
    let legacy = legacy_ray(numerator, denominator);
    let actual = plane.intersect_ray(origin, direction).map(word);
    let after = plane_words(plane);
    println!(
        "R94_PLANE_RAY {} plane_before={:?} plane_after={:?} origin={:?} direction={:?} legacy_numerator={} legacy_denominator={} legacy={:?} actual={:?} required={:?}",
        case.name,
        before,
        after,
        case.origin,
        case.direction,
        word(numerator),
        word(denominator),
        legacy,
        actual,
        case.required,
    );
    assert_eq!(
        before,
        [case.normal[0], case.normal[1], case.normal[2], case.d]
    );
    assert_eq!(after, before, "immutable plane ray observation");
    assert_eq!(word(numerator), case.legacy_numerator);
    assert_eq!(word(denominator), case.legacy_denominator);
    assert_eq!(legacy, case.legacy, "literal old ray: {}", case.name);
    assert_eq!(case.red, case.legacy != case.required);
    assert_eq!(
        actual, case.required,
        "R94_PLANE_RAY_REQUIRED {}",
        case.name
    );
}

#[test]
fn r94_plane_constructor_positive() {
    run_ctor(CTORS[0]);
}
#[test]
fn r94_plane_constructor_negative() {
    run_ctor(CTORS[1]);
}
#[test]
fn r94_plane_constructor_positive_out_of_range() {
    run_ctor(CTORS[2]);
}
#[test]
fn r94_plane_constructor_negative_out_of_range() {
    run_ctor(CTORS[3]);
}
#[test]
fn r94_plane_distance_positive() {
    run_distance(DISTANCES[0]);
}
#[test]
fn r94_plane_distance_negative() {
    run_distance(DISTANCES[1]);
}
#[test]
fn r94_plane_distance_offset_positive() {
    run_distance(DISTANCES[2]);
}
#[test]
fn r94_plane_distance_offset_negative() {
    run_distance(DISTANCES[3]);
}
#[test]
fn r94_plane_ray_positive() {
    run_ray(RAYS[0]);
}
#[test]
fn r94_plane_ray_negative() {
    run_ray(RAYS[1]);
}
#[test]
fn r94_plane_ray_offset() {
    run_ray(RAYS[2]);
}

#[test]
fn r94_plane_retained_constructor_and_new() {
    for case in CTORS.into_iter().filter(|case| !case.red) {
        run_ctor(case);
    }
    for case in NEWS {
        run_new(case);
    }
}

#[test]
fn r94_plane_retained_distance() {
    for case in DISTANCES.into_iter().filter(|case| !case.red) {
        run_distance(case);
    }
}

#[test]
fn r94_plane_retained_ray() {
    for case in RAYS.into_iter().filter(|case| !case.red) {
        run_ray(case);
    }
}
