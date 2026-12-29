//! Test-only represented quaternion rotation recovery and retained legacy controls.
//! All inputs and expected binary32 words are independently authored exact
//! dyadics. The separate rational oracle checks the represented rotation and
//! binary32 legacy evaluation; actual native execution is required.

use tria::prelude::{Quat, Vec3};

struct Case {
    name: &'static str,
    quaternion: [u32; 4],
    vector: [u32; 3],
    normalized: Option<[u32; 4]>,
    twice_cross: Option<[u32; 3]>,
    legacy_raw: Option<[u32; 3]>,
    old: Option<[u32; 3]>,
    required: Option<[u32; 3]>,
}

const CASES: [Case; 24] = [
    Case {
        name: "z_half",
        quaternion: [0x00000000, 0x00000000, 0x00000000, 0x3f800000],
        vector: [0x7f000000, 0x3f800000, 0x40000000],
        normalized: Some([0x00000000, 0x00000000, 0x00000000, 0x3f800000]),
        twice_cross: Some([0xc0000000, 0x7f800000, 0x00000000]),
        legacy_raw: Some([0xff800000, 0x7fc00000, 0x7fc00000]),
        old: None,
        required: Some([0xff000000, 0xbf800000, 0x40000000]),
    },
    Case {
        name: "x_half",
        quaternion: [0x00000000, 0x3f800000, 0x00000000, 0x00000000],
        vector: [0x3f800000, 0xff000000, 0x40000000],
        normalized: Some([0x00000000, 0x3f800000, 0x00000000, 0x00000000]),
        twice_cross: Some([0x00000000, 0xc0800000, 0xff800000]),
        legacy_raw: Some([0x7fc00000, 0x7f800000, 0x7fc00000]),
        old: None,
        required: Some([0x3f800000, 0x7f000000, 0xc0000000]),
    },
    Case {
        name: "negative_subnormal_y_half",
        quaternion: [0x00000000, 0x00000000, 0x80000001, 0x00000000],
        vector: [0x7f000000, 0x3f800000, 0xff000000],
        normalized: Some([0x00000000, 0x00000000, 0xbf800000, 0x00000000]),
        twice_cross: Some([0x7f800000, 0x00000000, 0x7f800000]),
        legacy_raw: Some([0x7fc00000, 0x7fc00000, 0x7fc00000]),
        old: None,
        required: Some([0xff000000, 0x3f800000, 0x7f000000]),
    },
    Case {
        name: "cycle",
        quaternion: [0x3f000000, 0x3f000000, 0x3f000000, 0x3f000000],
        vector: [0x7f000000, 0xff000000, 0x7e800000],
        normalized: Some([0x3f000000, 0x3f000000, 0x3f000000, 0x3f000000]),
        twice_cross: Some([0x7f400000, 0x7e800000, 0xff800000]),
        legacy_raw: Some([0xff800000, 0x7f800000, 0xff800000]),
        old: None,
        required: Some([0x7e800000, 0x7f000000, 0xff000000]),
    },
    Case {
        name: "negative_scaled_cycle",
        quaternion: [0xff000000, 0xff000000, 0xff000000, 0xff000000],
        vector: [0x7f000000, 0xfe800000, 0xff000000],
        normalized: Some([0xbf000000, 0xbf000000, 0xbf000000, 0xbf000000]),
        twice_cross: Some([0x7e800000, 0xff800000, 0x7f400000]),
        legacy_raw: Some([0xff800000, 0x7f800000, 0x7f800000]),
        old: None,
        required: Some([0xff000000, 0x7f000000, 0xfe800000]),
    },
    Case {
        name: "quarterish_x",
        quaternion: [0x3f800000, 0x3f800000, 0x00000000, 0x00000000],
        vector: [0x3f800000, 0x7f200000, 0x7f200000],
        normalized: Some([0x3f3504f3, 0x3f3504f3, 0x00000000, 0x00000000]),
        twice_cross: Some([0x00000000, 0xff624630, 0x7f624630]),
        legacy_raw: Some([0x3f800000, 0xff200000, 0x7f800000]),
        old: None,
        required: Some([0x3f800000, 0xff1fffff, 0x7f200000]),
    },
    Case {
        name: "quarterish_z",
        quaternion: [0x3f800000, 0x00000000, 0x00000000, 0x3f800000],
        vector: [0xff200000, 0x7f200000, 0x3f800000],
        normalized: Some([0x3f3504f3, 0x00000000, 0x00000000, 0x3f3504f3]),
        twice_cross: Some([0xff624630, 0xff624630, 0x00000000]),
        legacy_raw: Some([0xff800000, 0xff200000, 0x3f800000]),
        old: None,
        required: Some([0xff200000, 0xff1fffff, 0x3f800000]),
    },
    Case {
        name: "identity_huge_signed_zero",
        quaternion: [0x3f800000, 0x00000000, 0x00000000, 0x00000000],
        vector: [0x7f000000, 0x80000000, 0x3f800000],
        normalized: Some([0x3f800000, 0x00000000, 0x00000000, 0x00000000]),
        twice_cross: Some([0x00000000, 0x00000000, 0x80000000]),
        legacy_raw: Some([0x7f000000, 0x00000000, 0x3f800000]),
        old: Some([0x7f000000, 0x00000000, 0x3f800000]),
        required: Some([0x7f000000, 0x00000000, 0x3f800000]),
    },
    Case {
        name: "ordinary_cycle",
        quaternion: [0x3f000000, 0x3f000000, 0x3f000000, 0x3f000000],
        vector: [0x3f800000, 0x40000000, 0x40400000],
        normalized: Some([0x3f000000, 0x3f000000, 0x3f000000, 0x3f000000]),
        twice_cross: Some([0x3f800000, 0xc0000000, 0x3f800000]),
        legacy_raw: Some([0x40400000, 0x3f800000, 0x40000000]),
        old: Some([0x40400000, 0x3f800000, 0x40000000]),
        required: Some([0x40400000, 0x3f800000, 0x40000000]),
    },
    Case {
        name: "retained_finite_loss",
        quaternion: [0x3f000000, 0x3f000000, 0x3f000000, 0x3f000000],
        vector: [0x4e800000, 0x3f800000, 0x40000000],
        normalized: Some([0x3f000000, 0x3f000000, 0x3f000000, 0x3f000000]),
        twice_cross: Some([0x3f800000, 0x4e800000, 0xce800000]),
        legacy_raw: Some([0x00000000, 0x4e800000, 0x00000000]),
        old: Some([0x00000000, 0x4e800000, 0x00000000]),
        required: Some([0x00000000, 0x4e800000, 0x00000000]),
    },
    Case {
        name: "ordinary_half_signed_zero",
        quaternion: [0x00000000, 0x00000000, 0x00000000, 0x3f800000],
        vector: [0x3f800000, 0x80000000, 0x40000000],
        normalized: Some([0x00000000, 0x00000000, 0x00000000, 0x3f800000]),
        twice_cross: Some([0x00000000, 0x40000000, 0x80000000]),
        legacy_raw: Some([0xbf800000, 0x00000000, 0x40000000]),
        old: Some([0xbf800000, 0x00000000, 0x40000000]),
        required: Some([0xbf800000, 0x00000000, 0x40000000]),
    },
    Case {
        name: "subnormal_vector_half",
        quaternion: [0x00000000, 0x00000000, 0x80000001, 0x00000000],
        vector: [0x00000001, 0x80000001, 0x00000000],
        normalized: Some([0x00000000, 0x00000000, 0xbf800000, 0x00000000]),
        twice_cross: Some([0x00000000, 0x00000000, 0x00000002]),
        legacy_raw: Some([0x80000001, 0x80000001, 0x00000000]),
        old: Some([0x80000001, 0x80000001, 0x00000000]),
        required: Some([0x80000001, 0x80000001, 0x00000000]),
    },
    Case {
        name: "identity_subnormal_vector",
        quaternion: [0x3f800000, 0x00000000, 0x00000000, 0x00000000],
        vector: [0x00000001, 0x80000001, 0x80000000],
        normalized: Some([0x3f800000, 0x00000000, 0x00000000, 0x00000000]),
        twice_cross: Some([0x00000000, 0x00000000, 0x80000000]),
        legacy_raw: Some([0x00000001, 0x80000001, 0x00000000]),
        old: Some([0x00000001, 0x80000001, 0x00000000]),
        required: Some([0x00000001, 0x80000001, 0x00000000]),
    },
    Case {
        name: "zero_vector",
        quaternion: [0x3f000000, 0x3f000000, 0x3f000000, 0x3f000000],
        vector: [0x00000000, 0x00000000, 0x00000000],
        normalized: Some([0x3f000000, 0x3f000000, 0x3f000000, 0x3f000000]),
        twice_cross: Some([0x00000000, 0x00000000, 0x00000000]),
        legacy_raw: Some([0x00000000, 0x00000000, 0x00000000]),
        old: Some([0x00000000, 0x00000000, 0x00000000]),
        required: Some([0x00000000, 0x00000000, 0x00000000]),
    },
    Case {
        name: "true_narrow_overflow",
        quaternion: [0x3f800000, 0x00000000, 0x00000000, 0x3f000000],
        vector: [0x7f400000, 0x7f400000, 0x00000000],
        normalized: Some([0x3f64f92e, 0x00000000, 0x00000000, 0x3ee4f92e]),
        twice_cross: Some([0xff2bbae2, 0x7f2bbae2, 0x00000000]),
        legacy_raw: Some([0xfe199996, 0x7f800000, 0x00000000]),
        old: None,
        required: None,
    },
    Case {
        name: "unresolved_far_low_row",
        quaternion: [0x3f800000, 0x3f800000, 0x00000000, 0x00000000],
        vector: [0x3f800000, 0x7f600000, 0x0d800000],
        normalized: Some([0x3f3504f3, 0x3f3504f3, 0x00000000, 0x00000000]),
        twice_cross: Some([0x00000000, 0x8db504f3, 0x7f800000]),
        legacy_raw: Some([0x7fc00000, 0xff800000, 0x7f800000]),
        old: None,
        required: None,
    },
    Case {
        name: "nearzero_quaternion_low_row",
        quaternion: [0x00000001, 0x00000000, 0x00000000, 0x3f800000],
        vector: [0x7f000000, 0x3f800000, 0x40000000],
        normalized: Some([0x00000001, 0x00000000, 0x00000000, 0x3f800000]),
        twice_cross: Some([0xc0000000, 0x7f800000, 0x00000000]),
        legacy_raw: Some([0xff800000, 0x7f800000, 0x7fc00000]),
        old: None,
        required: None,
    },
    Case {
        name: "unresolved_dense_product",
        quaternion: [0x3f800000, 0x3f800000, 0x00000000, 0x00000000],
        vector: [0x3f800000, 0x7f200001, 0x7f200002],
        normalized: Some([0x3f3504f3, 0x3f3504f3, 0x00000000, 0x00000000]),
        twice_cross: Some([0x00000000, 0xff624633, 0x7f624631]),
        legacy_raw: Some([0x3f800000, 0xff200002, 0x7f800000]),
        old: None,
        required: None,
    },
    Case {
        name: "unresolved_coefficient",
        quaternion: [0x00000000, 0x00000001, 0x00000000, 0x3f800000],
        vector: [0x7f000000, 0x3f800000, 0x40000000],
        normalized: Some([0x00000000, 0x00000001, 0x00000000, 0x3f800000]),
        twice_cross: Some([0xc0000000, 0x7f800000, 0x00000002]),
        legacy_raw: Some([0xff800000, 0x7fc00000, 0x7f800000]),
        old: None,
        required: None,
    },
    Case {
        name: "zero_quaternion",
        quaternion: [0x00000000, 0x80000000, 0x00000000, 0x80000000],
        vector: [0x3f800000, 0x40000000, 0x40400000],
        normalized: None,
        twice_cross: None,
        legacy_raw: None,
        old: None,
        required: None,
    },
    Case {
        name: "nan_quaternion",
        quaternion: [0x3f800000, 0x7fc00000, 0x00000000, 0x00000000],
        vector: [0x3f800000, 0x40000000, 0x40400000],
        normalized: None,
        twice_cross: None,
        legacy_raw: None,
        old: None,
        required: None,
    },
    Case {
        name: "infinite_quaternion",
        quaternion: [0x7f800000, 0x00000000, 0x00000000, 0x00000000],
        vector: [0x3f800000, 0x40000000, 0x40400000],
        normalized: None,
        twice_cross: None,
        legacy_raw: None,
        old: None,
        required: None,
    },
    Case {
        name: "nan_vector",
        quaternion: [0x3f800000, 0x00000000, 0x00000000, 0x00000000],
        vector: [0x7fc00000, 0x3f800000, 0x40000000],
        normalized: Some([0x3f800000, 0x00000000, 0x00000000, 0x00000000]),
        twice_cross: Some([0x00000000, 0x7fc00000, 0x7fc00000]),
        legacy_raw: Some([0x7fc00000, 0x7fc00000, 0x7fc00000]),
        old: None,
        required: None,
    },
    Case {
        name: "infinite_vector",
        quaternion: [0x3f800000, 0x00000000, 0x00000000, 0x00000000],
        vector: [0x7f800000, 0x3f800000, 0x40000000],
        normalized: Some([0x3f800000, 0x00000000, 0x00000000, 0x00000000]),
        twice_cross: Some([0x00000000, 0x7fc00000, 0x7fc00000]),
        legacy_raw: Some([0x7fc00000, 0x7fc00000, 0x7fc00000]),
        old: None,
        required: None,
    },
];

fn vec_words(vector: Vec3) -> [u32; 3] {
    vector.to_array().map(f32::to_bits)
}

fn quat_words(quaternion: Quat) -> [u32; 4] {
    [quaternion.w, quaternion.x, quaternion.y, quaternion.z].map(f32::to_bits)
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
    let [w, x, y, z] = case.quaternion.map(f32::from_bits);
    let quaternion = Quat::new(w, x, y, z);
    let vector = Vec3::from_array(case.vector.map(f32::from_bits));
    let normalized = quaternion.try_normalize();

    // Diagnostic reproduction of the old expression, not the required
    // recovery implementation. Keep its complete represented words so a
    // new finite result cannot be inferred from an omitted legacy failure.
    let legacy = normalized.map(|rotation| {
        let axis = Vec3::new(rotation.x, rotation.y, rotation.z);
        let twice_cross = axis.cross(vector) * 2.0;
        let raw = vector + twice_cross * rotation.w + axis.cross(twice_cross);
        (twice_cross, raw)
    });
    let unit = normalized.map(quat_words);
    let twice = legacy.map(|(twice_cross, _)| vec_words(twice_cross));
    let raw = legacy.map(|(_, raw)| vec_words(raw));
    let old = legacy
        .filter(|(_, raw)| raw.is_finite())
        .map(|(_, raw)| vec_words(raw));
    let actual = quaternion.rotate_vec3(vector).map(vec_words);
    println!(
        "R89_QUATERNION {} quaternion={:?} vector={:?} normalized={:?} twice_cross={:?} legacy_raw={:?} old={:?} actual={:?}",
        case.name,
        quat_words(quaternion),
        vec_words(vector),
        unit,
        twice,
        raw,
        old,
        actual
    );

    // Every actual word is recorded, then only NaN payload/sign is
    // canonicalized for legacy raw comparison. Non-NaN bits (including
    // signed zeros and infinities) must remain exact.
    assert_eq!(
        quat_words(quaternion),
        case.quaternion,
        "input quaternion {}",
        case.name
    );
    assert_eq!(vec_words(vector), case.vector, "input vector {}", case.name);
    assert_eq!(unit, case.normalized, "normalization {}", case.name);
    assert_eq!(
        twice.map(|words| words.map(canonical_nan)),
        case.twice_cross,
        "legacy twice-cross {}",
        case.name
    );
    assert_eq!(
        raw.map(|words| words.map(canonical_nan)),
        case.legacy_raw,
        "legacy raw result {}",
        case.name
    );
    assert_eq!(old, case.old, "legacy finite gate {}", case.name);
    assert_eq!(
        actual, case.required,
        "R89_QUATERNION_REQUIRED {}",
        case.name
    );
}

#[test]
fn r89_z_half() {
    observe(0);
}

#[test]
fn r89_x_half() {
    observe(1);
}

#[test]
fn r89_negative_subnormal_y_half() {
    observe(2);
}

#[test]
fn r89_cycle() {
    observe(3);
}

#[test]
fn r89_negative_scaled_cycle() {
    observe(4);
}

#[test]
fn r89_quarterish_x() {
    observe(5);
}

#[test]
fn r89_quarterish_z() {
    observe(6);
}

#[test]
fn r89_retained_finite_rotation_words() {
    for index in 7..14 {
        observe(index);
    }
}

#[test]
fn r89_retained_overflow_unresolved_and_invalid_denials() {
    for index in 14..24 {
        observe(index);
    }
}
