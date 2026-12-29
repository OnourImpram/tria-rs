//! Test-only finite represented camera view recovery and legacy controls.
//! Exact input/basis words are independently authored with a separate
//! rational/decimal observer. Native old/current executions are mandatory.
//! The recovery scope is view construction only; no extreme world projection
//! or general camera conditioning claim is made.

use tria::{
    camera::{CameraError, OrthographicCamera, PerspectiveCamera},
    geometry::Ray,
    math::{Mat4, Vec3},
};

type MatrixWords = [u32; 16];
type VectorWords = [u32; 3];

struct Case {
    name: &'static str,
    eye: VectorWords,
    target: VectorWords,
    up: VectorWords,
    old: Option<MatrixWords>,
    required: Option<MatrixWords>,
    ray: bool,
}

const CASES: [Case; 26] = [
    Case {
        name: "overflow_delta_positive",
        eye: [0x7f000000, 0x00000000, 0x00000000],
        target: [0xff000000, 0x00000000, 0x00000000],
        up: [0x00000000, 0x3f800000, 0x00000000],
        old: None,
        required: Some([
            0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0xbf800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000,
            0xff000000, 0x3f800000,
        ]),
        ray: false,
    },
    Case {
        name: "overflow_delta_negative",
        eye: [0xff000000, 0x00000000, 0x00000000],
        target: [0x7f000000, 0x00000000, 0x00000000],
        up: [0x00000000, 0x3f800000, 0x00000000],
        old: None,
        required: Some([
            0x00000000, 0x00000000, 0xbf800000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000,
            0xff000000, 0x3f800000,
        ]),
        ray: false,
    },
    Case {
        name: "near_parallel_unit",
        eye: [0x00000000, 0x00000000, 0x00000000],
        target: [0x3f800000, 0x3f7ffc00, 0x00000000],
        up: [0x3f7ffc00, 0x3f7ff800, 0x00000000],
        old: None,
        required: Some([
            0x00000000, 0x3f350389, 0xbf35065d, 0x00000000, 0x00000000, 0xbf35065d, 0xbf350389,
            0x00000000, 0xbf800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ]),
        ray: true,
    },
    Case {
        name: "near_parallel_reverse",
        eye: [0x00000000, 0x00000000, 0x00000000],
        target: [0x3f7ffc00, 0x3f7ff800, 0x00000000],
        up: [0x3f800000, 0x3f7ffc00, 0x00000000],
        old: None,
        required: Some([
            0x00000000, 0xbf350389, 0xbf35065d, 0x00000000, 0x00000000, 0x3f35065d, 0xbf350389,
            0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ]),
        ray: true,
    },
    Case {
        name: "near_parallel_small",
        eye: [0x00000000, 0x00000000, 0x00000000],
        target: [0x32800000, 0x327ffc00, 0x00000000],
        up: [0x327ffc00, 0x327ff800, 0x00000000],
        old: None,
        required: Some([
            0x00000000, 0x3f350389, 0xbf35065d, 0x00000000, 0x00000000, 0xbf35065d, 0xbf350389,
            0x00000000, 0xbf800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ]),
        ray: true,
    },
    Case {
        name: "near_parallel_large",
        eye: [0x00000000, 0x00000000, 0x00000000],
        target: [0x5a800000, 0x5a7ffc00, 0x00000000],
        up: [0x5a7ffc00, 0x5a7ff800, 0x00000000],
        old: None,
        required: Some([
            0x00000000, 0x3f350389, 0xbf35065d, 0x00000000, 0x00000000, 0xbf35065d, 0xbf350389,
            0x00000000, 0xbf800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ]),
        ray: true,
    },
    Case {
        name: "translation_dot_overflow",
        eye: [0x7f600000, 0x7f600000, 0x7f600000],
        target: [0x7f400000, 0x7f400000, 0x7f700000],
        up: [0xc0000000, 0x3f800000, 0xc0000000],
        old: None,
        required: Some([
            0x3eaaaaab, 0xbf2aaaab, 0x3f2aaaab, 0x00000000, 0xbf2aaaab, 0x3eaaaaab, 0x3f2aaaab,
            0x00000000, 0xbf2aaaab, 0xbf2aaaab, 0xbeaaaaab, 0x00000000, 0x7f600000, 0x7f600000,
            0xff600000, 0x3f800000,
        ]),
        ray: false,
    },
    Case {
        name: "translation_dot_mirror",
        eye: [0xff600000, 0xff600000, 0xff600000],
        target: [0xff400000, 0xff400000, 0xff700000],
        up: [0x40000000, 0xbf800000, 0x40000000],
        old: None,
        required: Some([
            0x3eaaaaab, 0x3f2aaaab, 0xbf2aaaab, 0x00000000, 0xbf2aaaab, 0xbeaaaaab, 0xbf2aaaab,
            0x00000000, 0xbf2aaaab, 0x3f2aaaab, 0x3eaaaaab, 0x00000000, 0xff600000, 0x7f600000,
            0xff600000, 0x3f800000,
        ]),
        ray: false,
    },
    Case {
        name: "ordinary_z",
        eye: [0x00000000, 0x00000000, 0x40a00000],
        target: [0x00000000, 0x00000000, 0x00000000],
        up: [0x00000000, 0x3f800000, 0x00000000],
        old: Some([
            0x3f800000, 0x00000000, 0x80000000, 0x00000000, 0x80000000, 0x3f800000, 0x80000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x80000000, 0x80000000,
            0xc0a00000, 0x3f800000,
        ]),
        required: Some([
            0x3f800000, 0x00000000, 0x80000000, 0x00000000, 0x80000000, 0x3f800000, 0x80000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x80000000, 0x80000000,
            0xc0a00000, 0x3f800000,
        ]),
        ray: true,
    },
    Case {
        name: "ordinary_roll",
        eye: [0x00000000, 0x00000000, 0x40a00000],
        target: [0x00000000, 0x00000000, 0x00000000],
        up: [0x3f800000, 0x00000000, 0x00000000],
        old: Some([
            0x00000000, 0x3f800000, 0x80000000, 0x00000000, 0xbf800000, 0x00000000, 0x80000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x80000000, 0x80000000,
            0xc0a00000, 0x3f800000,
        ]),
        required: Some([
            0x00000000, 0x3f800000, 0x80000000, 0x00000000, 0xbf800000, 0x00000000, 0x80000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x80000000, 0x80000000,
            0xc0a00000, 0x3f800000,
        ]),
        ray: true,
    },
    Case {
        name: "ordinary_x_translated",
        eye: [0x40000000, 0x40400000, 0x40800000],
        target: [0x40400000, 0x40400000, 0x40800000],
        up: [0x00000000, 0x3f800000, 0x00000000],
        old: Some([
            0x00000000, 0x00000000, 0xbf800000, 0x00000000, 0x00000000, 0x3f800000, 0x80000000,
            0x00000000, 0x3f800000, 0x00000000, 0x80000000, 0x00000000, 0xc0800000, 0xc0400000,
            0x40000000, 0x3f800000,
        ]),
        required: Some([
            0x00000000, 0x00000000, 0xbf800000, 0x00000000, 0x00000000, 0x3f800000, 0x80000000,
            0x00000000, 0x3f800000, 0x00000000, 0x80000000, 0x00000000, 0xc0800000, 0xc0400000,
            0x40000000, 0x3f800000,
        ]),
        ray: true,
    },
    Case {
        name: "ordinary_oblique",
        eye: [0x40400000, 0x40000000, 0x3f800000],
        target: [0x00000000, 0x00000000, 0x00000000],
        up: [0x00000000, 0x3f800000, 0x00000000],
        old: Some([
            0x3ea1e89c, 0xbf01d0d1, 0x3f4d41b2, 0x00000000, 0x00000000, 0x3f585c08, 0x3f08d677,
            0x00000000, 0xbf72dce9, 0xbe2d166d, 0x3e88d677, 0x00000000, 0xb3800000, 0xb3400000,
            0xc06f7751, 0x3f800000,
        ]),
        required: Some([
            0x3ea1e89c, 0xbf01d0d1, 0x3f4d41b2, 0x00000000, 0x00000000, 0x3f585c08, 0x3f08d677,
            0x00000000, 0xbf72dce9, 0xbe2d166d, 0x3e88d677, 0x00000000, 0xb3800000, 0xb3400000,
            0xc06f7751, 0x3f800000,
        ]),
        ray: true,
    },
    Case {
        name: "ordinary_scaled_up",
        eye: [0x00000000, 0x00000000, 0x40a00000],
        target: [0x00000000, 0x00000000, 0x00000000],
        up: [0x00000000, 0x41000000, 0x00000000],
        old: Some([
            0x3f800000, 0x00000000, 0x80000000, 0x00000000, 0x80000000, 0x3f800000, 0x80000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x80000000, 0x80000000,
            0xc0a00000, 0x3f800000,
        ]),
        required: Some([
            0x3f800000, 0x00000000, 0x80000000, 0x00000000, 0x80000000, 0x3f800000, 0x80000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x80000000, 0x80000000,
            0xc0a00000, 0x3f800000,
        ]),
        ray: true,
    },
    Case {
        name: "ordinary_signed_zero",
        eye: [0x80000000, 0x00000000, 0x80000000],
        target: [0x80000000, 0x00000000, 0xbf800000],
        up: [0x80000000, 0x3f800000, 0x80000000],
        old: Some([
            0x3f800000, 0x80000000, 0x80000000, 0x00000000, 0x00000000, 0x3f800000, 0x80000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x80000000, 0x80000000,
            0x00000000, 0x3f800000,
        ]),
        required: Some([
            0x3f800000, 0x80000000, 0x80000000, 0x00000000, 0x00000000, 0x3f800000, 0x80000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x80000000, 0x80000000,
            0x00000000, 0x3f800000,
        ]),
        ray: true,
    },
    Case {
        name: "large_already_finite",
        eye: [0x7e800000, 0x00000000, 0x00000000],
        target: [0x00000000, 0x00000000, 0x00000000],
        up: [0x00000000, 0x3f800000, 0x00000000],
        old: Some([
            0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x3f800000, 0x80000000,
            0x00000000, 0xbf800000, 0x00000000, 0x80000000, 0x00000000, 0x80000000, 0x80000000,
            0xfe800000, 0x3f800000,
        ]),
        required: Some([
            0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x3f800000, 0x80000000,
            0x00000000, 0xbf800000, 0x00000000, 0x80000000, 0x00000000, 0x80000000, 0x80000000,
            0xfe800000, 0x3f800000,
        ]),
        ray: false,
    },
    Case {
        name: "near_parallel_already_finite",
        eye: [0x00000000, 0x00000000, 0x00000000],
        target: [0x3f800000, 0x3f800000, 0x00000000],
        up: [0x3f800000, 0x3f802000, 0x00000000],
        old: Some([
            0x00000000, 0xbf3504f3, 0xbf3504f3, 0x00000000, 0x00000000, 0x3f3504f3, 0xbf3504f3,
            0x00000000, 0x3f800000, 0x00000000, 0x80000000, 0x00000000, 0x80000000, 0x80000000,
            0x00000000, 0x3f800000,
        ]),
        required: Some([
            0x00000000, 0xbf3504f3, 0xbf3504f3, 0x00000000, 0x00000000, 0x3f3504f3, 0xbf3504f3,
            0x00000000, 0x3f800000, 0x00000000, 0x80000000, 0x00000000, 0x80000000, 0x80000000,
            0x00000000, 0x3f800000,
        ]),
        ray: true,
    },
    Case {
        name: "same_eye_target",
        eye: [0x3f800000, 0x40000000, 0x40400000],
        target: [0x3f800000, 0x40000000, 0x40400000],
        up: [0x00000000, 0x3f800000, 0x00000000],
        old: None,
        required: None,
        ray: false,
    },
    Case {
        name: "zero_up",
        eye: [0x00000000, 0x00000000, 0x00000000],
        target: [0x00000000, 0x00000000, 0x3f800000],
        up: [0x00000000, 0x00000000, 0x00000000],
        old: None,
        required: None,
        ray: false,
    },
    Case {
        name: "parallel",
        eye: [0x00000000, 0x00000000, 0x00000000],
        target: [0x00000000, 0x3f800000, 0x00000000],
        up: [0x00000000, 0x3f800000, 0x00000000],
        old: None,
        required: None,
        ray: false,
    },
    Case {
        name: "antiparallel",
        eye: [0x00000000, 0x00000000, 0x00000000],
        target: [0x00000000, 0x3f800000, 0x00000000],
        up: [0x00000000, 0xbf800000, 0x00000000],
        old: None,
        required: None,
        ray: false,
    },
    Case {
        name: "prior_exact_parallel",
        eye: [0x3f800000, 0x3f800000, 0x3f800000],
        target: [0x00000000, 0x00000000, 0x00000000],
        up: [0x3f800000, 0x3f800000, 0x3f800000],
        old: None,
        required: None,
        ray: false,
    },
    Case {
        name: "nonfinite_eye",
        eye: [0x7fc00000, 0x00000000, 0x00000000],
        target: [0x00000000, 0x00000000, 0x3f800000],
        up: [0x00000000, 0x3f800000, 0x00000000],
        old: None,
        required: None,
        ray: false,
    },
    Case {
        name: "nonfinite_target",
        eye: [0x00000000, 0x00000000, 0x00000000],
        target: [0x00000000, 0x00000000, 0x7f800000],
        up: [0x00000000, 0x3f800000, 0x00000000],
        old: None,
        required: None,
        ray: false,
    },
    Case {
        name: "nonfinite_up",
        eye: [0x00000000, 0x00000000, 0x00000000],
        target: [0x00000000, 0x00000000, 0x3f800000],
        up: [0x00000000, 0x7f800000, 0x00000000],
        old: None,
        required: None,
        ray: false,
    },
    Case {
        name: "unrepresentable_translation",
        eye: [0x7f7fffff, 0x7f7fffff, 0x00000000],
        target: [0x00000000, 0x00000000, 0x00000000],
        up: [0x00000000, 0x00000000, 0x3f800000],
        old: None,
        required: None,
        ray: false,
    },
    Case {
        name: "uncertified_difference",
        eye: [0x3f800000, 0x00000000, 0x00000000],
        target: [0x71800000, 0x71800000, 0x00000000],
        up: [0x3f800000, 0x3f800000, 0x00000000],
        old: None,
        required: None,
        ray: false,
    },
];

fn point(words: VectorWords) -> Vec3 {
    Vec3::from_array(words.map(f32::from_bits))
}

fn words(v: Vec3) -> VectorWords {
    v.to_array().map(f32::to_bits)
}

fn matrix_words(m: Mat4) -> MatrixWords {
    m.elements.map(f32::to_bits)
}

fn zero_word(w: u32) -> u32 {
    if w & 0x7fff_ffff == 0 { 0 } else { w }
}

fn result_words(case: &Case, actual: Option<MatrixWords>) -> Option<MatrixWords> {
    if case.old.is_none() && case.required.is_some() {
        // Recovered basis zeros have no directional sign. Existing successful
        // results, including signed zero, are compared literally instead.
        actual.map(|w| w.map(zero_word))
    } else {
        actual
    }
}

struct LegacyTrace {
    delta: VectorWords,
    forward: Option<VectorWords>,
    up: Option<VectorWords>,
    cross: Option<VectorWords>,
    side: Option<VectorWords>,
    corrected_up: Option<VectorWords>,
    translation: Option<VectorWords>,
    raw: Option<MatrixWords>,
    result: Option<MatrixWords>,
}

// Exact old public look_at_rh arithmetic and evaluation order, independently
// observed without invoking the production look-at expected-value path.
fn legacy(eye: Vec3, target: Vec3, up: Vec3) -> LegacyTrace {
    let delta = target - eye;
    let mut t = LegacyTrace {
        delta: words(delta),
        forward: None,
        up: None,
        cross: None,
        side: None,
        corrected_up: None,
        translation: None,
        raw: None,
        result: None,
    };
    let Some(forward) = delta.try_normalize() else {
        return t;
    };
    t.forward = Some(words(forward));
    let Some(up) = up.try_normalize() else {
        return t;
    };
    t.up = Some(words(up));
    let side = forward.cross(up);
    t.cross = Some(words(side));
    let Some(side) = side.try_normalize() else {
        return t;
    };
    t.side = Some(words(side));
    let corrected_up = side.cross(forward);
    t.corrected_up = Some(words(corrected_up));
    let translation = Vec3::new(-side.dot(eye), -corrected_up.dot(eye), forward.dot(eye));
    t.translation = Some(words(translation));
    let matrix = Mat4::from_cols([
        side.x,
        corrected_up.x,
        -forward.x,
        0.0,
        side.y,
        corrected_up.y,
        -forward.y,
        0.0,
        side.z,
        corrected_up.z,
        -forward.z,
        0.0,
        translation.x,
        translation.y,
        translation.z,
        1.0,
    ]);
    t.raw = Some(matrix_words(matrix));
    t.result = matrix.is_finite().then_some(matrix_words(matrix));
    t
}

type RayWords = Result<[VectorWords; 2], CameraError>;

#[derive(Debug, PartialEq)]
struct CameraSnapshot {
    pose: [VectorWords; 3],
    view: Result<MatrixWords, CameraError>,
    projection: Result<MatrixWords, CameraError>,
    ray: Option<RayWords>,
}

fn ray_words(ray: Ray) -> [VectorWords; 2] {
    [words(ray.origin()), words(ray.direction())]
}

fn perspective(eye: Vec3, target: Vec3, up: Vec3) -> Result<PerspectiveCamera, CameraError> {
    PerspectiveCamera::new(eye, target, up, 1.0, 1.5, 0.5, 64.0)
}

fn ortho(eye: Vec3, target: Vec3, up: Vec3) -> Result<OrthographicCamera, CameraError> {
    OrthographicCamera::new(eye, target, up, -2.0, 2.0, -1.0, 1.0, 0.5, 64.0)
}

fn p_snapshot(c: PerspectiveCamera, ray: bool) -> CameraSnapshot {
    CameraSnapshot {
        pose: [words(c.eye()), words(c.target()), words(c.up())],
        view: c.view_matrix().map(matrix_words),
        projection: c.projection_matrix().map(matrix_words),
        ray: ray.then(|| c.ray_from_ndc(0.0, 0.0).map(ray_words)),
    }
}

fn o_snapshot(c: OrthographicCamera, ray: bool) -> CameraSnapshot {
    CameraSnapshot {
        pose: [words(c.eye()), words(c.target()), words(c.up())],
        view: c.view_matrix().map(matrix_words),
        projection: c.projection_matrix().map(matrix_words),
        ray: ray.then(|| c.ray_from_ndc(0.0, 0.0).map(ray_words)),
    }
}

fn check_snapshot(case: &Case, got: &CameraSnapshot, before: &CameraSnapshot) {
    assert_eq!(got.pose, [case.eye, case.target, case.up]);
    assert_eq!(result_words(case, got.view.ok()), case.required);
    assert_eq!(
        got.projection, before.projection,
        "unchanged authored clipping and projection"
    );
    if case.ray {
        let matrix = case
            .required
            .expect("ordinary-scale view")
            .map(f32::from_bits);
        // Independent fixed expected view basis, not the actual returned one.
        let forward = Vec3::new(-matrix[2], -matrix[6], -matrix[10]);
        let expected_origin = point(case.eye) + forward * 0.5;
        let [origin, direction] = got.ray.expect("requested ray").expect("finite center ray");
        for (observed, expected) in point(origin)
            .to_array()
            .into_iter()
            .zip(expected_origin.to_array())
        {
            assert!(
                (observed - expected).abs() <= 2e-5,
                "independent center-ray origin for {}",
                case.name
            );
        }
        for (observed, expected) in point(direction)
            .to_array()
            .into_iter()
            .zip(forward.to_array())
        {
            assert!(
                (observed - expected).abs() <= 2e-6,
                "independent center-ray direction for {}",
                case.name
            );
        }
    } else {
        assert!(got.ray.is_none());
    }
}

fn observe(case: &Case) {
    let eye = point(case.eye);
    let target = point(case.target);
    let up = point(case.up);
    let LegacyTrace {
        delta,
        forward,
        up: old_up,
        cross,
        side,
        corrected_up,
        translation,
        raw,
        result: old,
    } = legacy(eye, target, up);
    let actual = Mat4::look_at_rh(eye, target, up).map(matrix_words);
    let p_new = perspective(eye, target, up).map(|c| p_snapshot(c, case.ray));
    let o_new = ortho(eye, target, up).map(|c| o_snapshot(c, case.ray));
    let mut p = perspective(Vec3::Z * 4.0, Vec3::ZERO, Vec3::Y).unwrap();
    let mut o = ortho(Vec3::Z * 4.0, Vec3::ZERO, Vec3::Y).unwrap();
    let p_before = p_snapshot(p, case.ray);
    let o_before = o_snapshot(o, case.ray);
    let p_set = p.set_view(eye, target, up);
    let o_set = o.set_view(eye, target, up);
    let p_after = p_snapshot(p, case.ray);
    let o_after = o_snapshot(o, case.ray);
    // Emit every actual matrix, legacy intermediate, constructor, setter,
    // pose, unchanged projection and supported ray before the intended assert.
    println!(
        "R91_LOOK_AT {} eye={:?} target={:?} up={:?} delta={:?} forward={:?} normalized_up={:?} cross={:?} side={:?} corrected_up={:?} translation={:?} raw={:?} old={:?} actual={:?}",
        case.name,
        words(eye),
        words(target),
        words(up),
        delta,
        forward,
        old_up,
        cross,
        side,
        corrected_up,
        translation,
        raw,
        old,
        actual
    );
    println!(
        "R91_LOOK_AT_CAMERA {} perspective_new={:?} ortho_new={:?} perspective_before={:?} ortho_before={:?} perspective_set={:?} ortho_set={:?} perspective_after={:?} ortho_after={:?}",
        case.name, p_new, o_new, p_before, o_before, p_set, o_set, p_after, o_after
    );
    assert_eq!(words(eye), case.eye);
    assert_eq!(words(target), case.target);
    assert_eq!(words(up), case.up);
    assert_eq!(old, case.old, "exact old view diagnostic {}", case.name);
    assert_eq!(
        result_words(case, actual),
        case.required,
        "R91_LOOK_AT_REQUIRED {}",
        case.name
    );
    if case.required.is_some() {
        assert_eq!(p_set, Ok(()));
        assert_eq!(o_set, Ok(()));
        assert_eq!(p_new.as_ref(), Ok(&p_after));
        assert_eq!(o_new.as_ref(), Ok(&o_after));
        check_snapshot(case, p_new.as_ref().unwrap(), &p_before);
        check_snapshot(case, o_new.as_ref().unwrap(), &o_before);
    } else {
        assert_eq!(p_new, Err(CameraError::InvalidView));
        assert_eq!(o_new, Err(CameraError::InvalidView));
        assert_eq!(p_set, Err(CameraError::InvalidView));
        assert_eq!(o_set, Err(CameraError::InvalidView));
        assert_eq!(p_after, p_before);
        assert_eq!(o_after, o_before);
    }
}

#[test]
fn r91_overflow_delta_positive() {
    observe(&CASES[0]);
}

#[test]
fn r91_overflow_delta_negative() {
    observe(&CASES[1]);
}

#[test]
fn r91_near_parallel_unit() {
    observe(&CASES[2]);
}

#[test]
fn r91_near_parallel_reverse() {
    observe(&CASES[3]);
}

#[test]
fn r91_near_parallel_small() {
    observe(&CASES[4]);
}

#[test]
fn r91_near_parallel_large() {
    observe(&CASES[5]);
}

#[test]
fn r91_translation_dot_overflow() {
    observe(&CASES[6]);
}

#[test]
fn r91_translation_dot_mirror() {
    observe(&CASES[7]);
}

#[test]
fn r91_retained_finite_views() {
    for case in &CASES[8..16] {
        observe(case);
    }
}

#[test]
fn r91_retained_invalid_views() {
    for case in &CASES[16..] {
        observe(case);
    }
}

#[test]
fn r91_projection_denials() {
    let case = &CASES[2];
    let (eye, target, up) = (point(case.eye), point(case.target), point(case.up));
    let checks = [
        PerspectiveCamera::new(eye, target, up, 0.0, 1.0, 0.5, 64.0).map(|_| ()),
        PerspectiveCamera::new(eye, target, up, 1.0, 0.0, 0.5, 64.0).map(|_| ()),
        OrthographicCamera::new(eye, target, up, 0.0, 0.0, -1.0, 1.0, 0.5, 64.0).map(|_| ()),
        OrthographicCamera::new(eye, target, up, -2.0, 2.0, -1.0, 1.0, 1.0, 0.5).map(|_| ()),
    ];
    println!("R91_LOOK_AT_PROJECTION {:?}", checks);
    assert_eq!(checks, [Err(CameraError::InvalidProjection); 4]);
}
