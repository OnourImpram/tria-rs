//! R95 finite represented uniform Catmull-Rom evaluation and tube consumer.
//! Every previously finite lane is literal; recover only certified failed lanes.
//! The Hermite/Fraction oracle is independent of the retained cardinal observer.
use tria::geometry::{MeshData, MeshError, SampleCurve3, Topology, tube_along_curve};
use tria::math::{CatmullRomCurve3, CatmullRomType, MathError, Vec3};

type Words = [u32; 3];

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    points: &'static [Words],
    closed: bool,
    kind: CatmullRomType,
    tension: u32,
    t: u32,
    legacy: Words,
    required: Words,
    red: bool,
}

// BEGIN INDEPENDENT FIXTURE WORDS
const CASES: &[Case] = &[
    Case {
        name: "constant_positive_start",
        points: &[
            [0x7f000000, 0x00000000, 0x00000000],
            [0x7f000000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x00000000,
        legacy: [0x7fc00000, 0x00000000, 0x00000000],
        required: [0x7f000000, 0x00000000, 0x00000000],
        red: true,
    },
    Case {
        name: "constant_positive_middle",
        points: &[
            [0x7f000000, 0x00000000, 0x00000000],
            [0x7f000000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x3f000000,
        legacy: [0x7fc00000, 0x00000000, 0x00000000],
        required: [0x7f000000, 0x00000000, 0x00000000],
        red: true,
    },
    Case {
        name: "constant_positive_end",
        points: &[
            [0x7f000000, 0x00000000, 0x00000000],
            [0x7f000000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x3f800000,
        legacy: [0x7fc00000, 0x00000000, 0x00000000],
        required: [0x7f000000, 0x00000000, 0x00000000],
        red: true,
    },
    Case {
        name: "constant_negative_middle",
        points: &[
            [0xff000000, 0x00000000, 0x00000000],
            [0xff000000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x3f000000,
        legacy: [0x7fc00000, 0x00000000, 0x00000000],
        required: [0xff000000, 0x00000000, 0x00000000],
        red: true,
    },
    Case {
        name: "opposite_endpoints_midpoint",
        points: &[
            [0xff000000, 0x00000000, 0x00000000],
            [0x7f000000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x3f000000,
        legacy: [0x7fc00000, 0x00000000, 0x00000000],
        required: [0x00000000, 0x00000000, 0x00000000],
        red: true,
    },
    Case {
        name: "opposite_endpoints_quarter",
        points: &[
            [0xff000000, 0x00000000, 0x00000000],
            [0x7f000000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x3e800000,
        legacy: [0x7fc00000, 0x00000000, 0x00000000],
        required: [0xfe800000, 0x00000000, 0x00000000],
        red: true,
    },
    Case {
        name: "closed_first_half",
        points: &[
            [0x7f000000, 0x00000000, 0x00000000],
            [0x7e800000, 0x00000000, 0x00000000],
            [0xff000000, 0x00000000, 0x00000000],
            [0x7e800000, 0x00000000, 0x00000000],
        ],
        closed: true,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x3e000000,
        legacy: [0x7fc00000, 0x00000000, 0x00000000],
        required: [0x7ee00000, 0x00000000, 0x00000000],
        red: true,
    },
    Case {
        name: "closed_wrap_half",
        points: &[
            [0x7f000000, 0x00000000, 0x00000000],
            [0x7e800000, 0x00000000, 0x00000000],
            [0xff000000, 0x00000000, 0x00000000],
            [0x7e800000, 0x00000000, 0x00000000],
        ],
        closed: true,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x3f600000,
        legacy: [0x7fc00000, 0x00000000, 0x00000000],
        required: [0x7ee00000, 0x00000000, 0x00000000],
        red: true,
    },
    Case {
        name: "closed_custom_tension",
        points: &[
            [0x7f000000, 0x00000000, 0x00000000],
            [0x7e800000, 0x00000000, 0x00000000],
            [0xff000000, 0x00000000, 0x00000000],
            [0x7e800000, 0x00000000, 0x00000000],
        ],
        closed: true,
        kind: CatmullRomType::Uniform,
        tension: 0x3e800000,
        t: 0x3e000000,
        legacy: [0x7fc00000, 0x00000000, 0x00000000],
        required: [0x7ed00000, 0x00000000, 0x00000000],
        red: true,
    },
    Case {
        name: "closed_max_boundary",
        points: &[
            [0x7f000000, 0x00000000, 0x00000000],
            [0x7f000000, 0x00000000, 0x00000000],
            [0xff000000, 0x00000000, 0x00000000],
            [0xff000000, 0x00000000, 0x00000000],
        ],
        closed: true,
        kind: CatmullRomType::Uniform,
        tension: 0x3ffffffe,
        t: 0x3e000000,
        legacy: [0x7fc00000, 0x00000000, 0x00000000],
        required: [0x7f7fffff, 0x00000000, 0x00000000],
        red: true,
    },
    Case {
        name: "mixed_retained_signed_zero",
        points: &[
            [0x7f000000, 0x80000000, 0x3f800000],
            [0x7f000000, 0x00000001, 0x40400000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f800000,
        t: 0x80000000,
        legacy: [0x7fc00000, 0x80000000, 0x3f800000],
        required: [0x7f000000, 0x80000000, 0x3f800000],
        red: true,
    },
    Case {
        name: "ordinary_linear",
        points: &[
            [0x3f800000, 0xbf800000, 0x00000000],
            [0x40400000, 0x40000000, 0x40800000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x3e800000,
        legacy: [0x3fc00000, 0xbe800000, 0x3f800000],
        required: [0x3fc00000, 0xbe800000, 0x3f800000],
        red: false,
    },
    Case {
        name: "ordinary_start",
        points: &[
            [0x3f800000, 0xbf800000, 0x00000000],
            [0x40400000, 0x40000000, 0x40800000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x00000000,
        legacy: [0x3f800000, 0xbf800000, 0x00000000],
        required: [0x3f800000, 0xbf800000, 0x00000000],
        red: false,
    },
    Case {
        name: "ordinary_end",
        points: &[
            [0x3f800000, 0xbf800000, 0x00000000],
            [0x40400000, 0x40000000, 0x40800000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x3f800000,
        legacy: [0x40400000, 0x40000000, 0x40800000],
        required: [0x40400000, 0x40000000, 0x40800000],
        red: false,
    },
    Case {
        name: "ordinary_closed",
        points: &[
            [0x00000000, 0x00000000, 0x00000000],
            [0x40800000, 0x00000000, 0x00000000],
            [0x41000000, 0x00000000, 0x00000000],
            [0x40800000, 0x00000000, 0x00000000],
        ],
        closed: true,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x3e000000,
        legacy: [0x3fc00000, 0x00000000, 0x00000000],
        required: [0x3fc00000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "ordinary_closed_join",
        points: &[
            [0x00000000, 0x00000000, 0x00000000],
            [0x40800000, 0x00000000, 0x00000000],
            [0x41000000, 0x00000000, 0x00000000],
            [0x40800000, 0x00000000, 0x00000000],
        ],
        closed: true,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x3f800000,
        legacy: [0x00000000, 0x00000000, 0x00000000],
        required: [0x00000000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "ordinary_zero_tension",
        points: &[
            [0x00000000, 0x00000000, 0x00000000],
            [0x40800000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x00000000,
        t: 0x3e800000,
        legacy: [0x3f200000, 0x00000000, 0x00000000],
        required: [0x3f200000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "ordinary_negative_tension",
        points: &[
            [0x00000000, 0x00000000, 0x00000000],
            [0x40800000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0xbf000000,
        t: 0x3e800000,
        legacy: [0x3e800000, 0x00000000, 0x00000000],
        required: [0x3e800000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "ordinary_signed_zero_subnormal",
        points: &[
            [0x80000000, 0x00000000, 0x00000000],
            [0x00000001, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f800000,
        t: 0x80000000,
        legacy: [0x80000000, 0x00000000, 0x00000000],
        required: [0x80000000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "ordinary_clamp_low",
        points: &[
            [0x3f800000, 0x00000000, 0x00000000],
            [0x40400000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0xbf800000,
        legacy: [0x3f800000, 0x00000000, 0x00000000],
        required: [0x3f800000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "ordinary_clamp_high",
        points: &[
            [0x3f800000, 0x00000000, 0x00000000],
            [0x40400000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x40000000,
        legacy: [0x40400000, 0x00000000, 0x00000000],
        required: [0x40400000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "ordinary_infinite_t_low",
        points: &[
            [0x3f800000, 0x00000000, 0x00000000],
            [0x40400000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0xff800000,
        legacy: [0x3f800000, 0x00000000, 0x00000000],
        required: [0x3f800000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "ordinary_infinite_t_high",
        points: &[
            [0x3f800000, 0x00000000, 0x00000000],
            [0x40400000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x7f800000,
        legacy: [0x40400000, 0x00000000, 0x00000000],
        required: [0x40400000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "ordinary_prior_finite_endpoint_loss",
        points: &[
            [0x4e800000, 0x00000000, 0x00000000],
            [0x3f800000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x3f800000,
        legacy: [0x00000000, 0x00000000, 0x00000000],
        required: [0x00000000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "centripetal_linear",
        points: &[
            [0x00000000, 0x00000000, 0x00000000],
            [0x40800000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Centripetal,
        tension: 0x3f000000,
        t: 0x3e800000,
        legacy: [0x3f800000, 0x00000000, 0x00000000],
        required: [0x3f800000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "centripetal_ignored_tension",
        points: &[
            [0x00000000, 0x00000000, 0x00000000],
            [0x40800000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Centripetal,
        tension: 0x40800000,
        t: 0x3e800000,
        legacy: [0x3f800000, 0x00000000, 0x00000000],
        required: [0x3f800000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "chordal_linear",
        points: &[
            [0x00000000, 0x00000000, 0x00000000],
            [0x40800000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Chordal,
        tension: 0x3f000000,
        t: 0x3f000000,
        legacy: [0x40000000, 0x00000000, 0x00000000],
        required: [0x40000000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "chordal_closed_wrap",
        points: &[
            [0x00000000, 0x00000000, 0x00000000],
            [0x40800000, 0x00000000, 0x00000000],
            [0x41000000, 0x00000000, 0x00000000],
            [0x40800000, 0x00000000, 0x00000000],
        ],
        closed: true,
        kind: CatmullRomType::Chordal,
        tension: 0x3f000000,
        t: 0x3f600000,
        legacy: [0x3fc00000, 0x00000000, 0x00000000],
        required: [0x3fc00000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "closed_true_overflow",
        points: &[
            [0x7f000000, 0x00000000, 0x00000000],
            [0x7f000000, 0x00000000, 0x00000000],
            [0xff000000, 0x00000000, 0x00000000],
            [0xff000000, 0x00000000, 0x00000000],
        ],
        closed: true,
        kind: CatmullRomType::Uniform,
        tension: 0x40800000,
        t: 0x3e000000,
        legacy: [0x7fc00000, 0x00000000, 0x00000000],
        required: [0x7fc00000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "closed_true_overflow_negative",
        points: &[
            [0xff000000, 0x00000000, 0x00000000],
            [0xff000000, 0x00000000, 0x00000000],
            [0x7f000000, 0x00000000, 0x00000000],
            [0x7f000000, 0x00000000, 0x00000000],
        ],
        closed: true,
        kind: CatmullRomType::Uniform,
        tension: 0x40800000,
        t: 0x3e000000,
        legacy: [0x7fc00000, 0x00000000, 0x00000000],
        required: [0x7fc00000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "closed_larger_true_overflow",
        points: &[
            [0x7f000000, 0x00000000, 0x00000000],
            [0x7f000000, 0x00000000, 0x00000000],
            [0xff000000, 0x00000000, 0x00000000],
            [0xff000000, 0x00000000, 0x00000000],
        ],
        closed: true,
        kind: CatmullRomType::Uniform,
        tension: 0x41800000,
        t: 0x3e000000,
        legacy: [0x7fc00000, 0x00000000, 0x00000000],
        required: [0x7fc00000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "closed_halfway_overflow",
        points: &[
            [0x7f000000, 0x00000000, 0x00000000],
            [0x7f000000, 0x00000000, 0x00000000],
            [0xff000000, 0x00000000, 0x00000000],
            [0xff000000, 0x00000000, 0x00000000],
        ],
        closed: true,
        kind: CatmullRomType::Uniform,
        tension: 0x3fffffff,
        t: 0x3e000000,
        legacy: [0x7fc00000, 0x00000000, 0x00000000],
        required: [0x7fc00000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "uncertified_open_ghost",
        points: &[
            [0x7f000000, 0x00000000, 0x00000000],
            [0x00000001, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x3f000000,
        legacy: [0x7fc00000, 0x00000000, 0x00000000],
        required: [0x7fc00000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "mixed_uncertified_whole_point",
        points: &[
            [0x7f000000, 0x7f000000, 0x3f800000],
            [0x7f000000, 0x00000001, 0x40400000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x3f000000,
        legacy: [0x7fc00000, 0x7fc00000, 0x40000000],
        required: [0x7fc00000, 0x7fc00000, 0x40000000],
        red: false,
    },
    Case {
        name: "nonfinite_t_nan",
        points: &[
            [0x3f800000, 0x00000000, 0x00000000],
            [0x40400000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x7fc00000,
        legacy: [0x7fc00000, 0x7fc00000, 0x7fc00000],
        required: [0x7fc00000, 0x7fc00000, 0x7fc00000],
        red: false,
    },
    Case {
        name: "nonfinite_t_high_on_extreme",
        points: &[
            [0x7f000000, 0x00000000, 0x00000000],
            [0x7f000000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Uniform,
        tension: 0x3f000000,
        t: 0x7f800000,
        legacy: [0x7fc00000, 0x00000000, 0x00000000],
        required: [0x7fc00000, 0x00000000, 0x00000000],
        red: false,
    },
    Case {
        name: "centripetal_extreme_unchanged",
        points: &[
            [0xff000000, 0x00000000, 0x00000000],
            [0x7f000000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Centripetal,
        tension: 0x3f000000,
        t: 0x3f000000,
        legacy: [0x7fc00000, 0x7fc00000, 0x7fc00000],
        required: [0x7fc00000, 0x7fc00000, 0x7fc00000],
        red: false,
    },
    Case {
        name: "chordal_extreme_unchanged",
        points: &[
            [0xff000000, 0x00000000, 0x00000000],
            [0x7f000000, 0x00000000, 0x00000000],
        ],
        closed: false,
        kind: CatmullRomType::Chordal,
        tension: 0x3f000000,
        t: 0x3f000000,
        legacy: [0x7fc00000, 0x7fc00000, 0x7fc00000],
        required: [0x7fc00000, 0x7fc00000, 0x7fc00000],
        red: false,
    },
];
// END INDEPENDENT FIXTURE WORDS

// BEGIN INDEPENDENT TUBE WORDS
const TUBE_AUTHORED: [Words; 2] = [
    [0x7f000000, 0x00000000, 0x00000000],
    [0x7f000000, 0x7d800000, 0x00000000],
];
const TUBE_PARAMETERS: [u32; 5] = [0x00000000, 0x3e800000, 0x3f000000, 0x3f400000, 0x3f800000];
const TUBE_POINTS: [Words; 5] = [
    [0x7f000000, 0x00000000, 0x00000000],
    [0x7f000000, 0x7c800000, 0x00000000],
    [0x7f000000, 0x7d000000, 0x00000000],
    [0x7f000000, 0x7d400000, 0x00000000],
    [0x7f000000, 0x7d800000, 0x00000000],
];
const TUBE_OLD_POINTS: [Words; 5] = [
    [0x7fc00000, 0x00000000, 0x00000000],
    [0x7fc00000, 0x7c800000, 0x00000000],
    [0x7fc00000, 0x7d000000, 0x00000000],
    [0x7fc00000, 0x7d400000, 0x00000000],
    [0x7fc00000, 0x7d800000, 0x00000000],
];
const TUBE_BOUNDS: [Words; 2] = [
    [0x7effff80, 0x00000000, 0xf6800000],
    [0x7f000040, 0x7d800000, 0x76800000],
];
const TUBE_RADIUS: u32 = 0x76800000;
const TUBE_TANGENT: Words = [0x00000000, 0x3f800000, 0x00000000];
const TUBE_OLD_TANGENT: Words = [0x00000000, 0x00000000, 0x3f800000];
const TUBE_INDICES: [u32; 96] = [
    0, 1, 5, 5, 1, 6, 1, 2, 6, 6, 2, 7, 2, 3, 7, 7, 3, 8, 3, 4, 8, 8, 4, 9, 5, 6, 10, 10, 6, 11, 6,
    7, 11, 11, 7, 12, 7, 8, 12, 12, 8, 13, 8, 9, 13, 13, 9, 14, 10, 11, 15, 15, 11, 16, 11, 12, 16,
    16, 12, 17, 12, 13, 17, 17, 13, 18, 13, 14, 18, 18, 14, 19, 15, 16, 20, 20, 16, 21, 16, 17, 21,
    21, 17, 22, 17, 18, 22, 22, 18, 23, 18, 19, 23, 23, 19, 24,
];
// END INDEPENDENT TUBE WORDS

fn vec(words: Words) -> Vec3 {
    Vec3::from_array(words.map(f32::from_bits))
}

fn word(value: f32) -> u32 {
    if value.is_nan() {
        // Diagnostic NaN sign and payload are not an accuracy contract.
        0x7fc00000
    } else {
        value.to_bits()
    }
}

fn words(value: Vec3) -> Words {
    value.to_array().map(word)
}

fn point_words(points: &[Vec3]) -> Vec<Words> {
    points.iter().copied().map(words).collect()
}

// Compatibility observer: retain the exact original f32 operation order,
// including open ghost points. It is not the independent required oracle.
fn legacy_point(points: &[Vec3], closed: bool, kind: CatmullRomType, tension: f32, t: f32) -> Vec3 {
    let n = points.len();
    let t = t.clamp(0.0, 1.0);
    let segs = if closed { n } else { n - 1 };
    let scaled = t * segs as f32;
    let seg = (scaled.floor() as usize).min(segs - 1);
    let u = (scaled - seg as f32).clamp(0.0, 1.0);
    let (p0, p1, p2, p3) = if closed {
        (
            points[(seg + n - 1) % n],
            points[seg % n],
            points[(seg + 1) % n],
            points[(seg + 2) % n],
        )
    } else {
        let p1 = points[seg];
        let p2 = points[seg + 1];
        let p0 = if seg == 0 {
            p1 + (p1 - p2)
        } else {
            points[seg - 1]
        };
        let p3 = if seg + 2 >= n {
            p2 + (p2 - p1)
        } else {
            points[seg + 2]
        };
        (p0, p1, p2, p3)
    };
    match kind {
        CatmullRomType::Uniform => {
            let t0 = (p2 - p0) * tension;
            let t1 = (p3 - p1) * tension;
            let c0 = p1;
            let c1 = t0;
            let c2 = p1 * -3.0 + p2 * 3.0 - t0 * 2.0 - t1;
            let c3 = p1 * 2.0 - p2 * 2.0 + t0 + t1;
            let u2 = u * u;
            let u3 = u2 * u;
            c0 + c1 * u + c2 * u2 + c3 * u3
        }
        CatmullRomType::Centripetal | CatmullRomType::Chordal => {
            let alpha = if kind == CatmullRomType::Centripetal {
                0.5
            } else {
                1.0
            };
            let knot = |ti: f32, a: Vec3, b: Vec3| {
                let d = (b - a).length().max(1e-5);
                ti + d.powf(alpha)
            };
            let t0 = 0.0_f32;
            let t1 = knot(t0, p0, p1);
            let t2 = knot(t1, p1, p2);
            let t3 = knot(t2, p2, p3);
            let t = t1 + (t2 - t1) * u;
            let lerp_t = |a: Vec3, b: Vec3, ta: f32, tb: f32| {
                let denom = (tb - ta).max(1e-6);
                a * ((tb - t) / denom) + b * ((t - ta) / denom)
            };
            let a1 = lerp_t(p0, p1, t0, t1);
            let a2 = lerp_t(p1, p2, t1, t2);
            let a3 = lerp_t(p2, p3, t2, t3);
            let b1 = lerp_t(a1, a2, t0, t2);
            let b2 = lerp_t(a2, a3, t1, t3);
            lerp_t(b1, b2, t1, t2)
        }
    }
}

fn run_point(case: Case) {
    let authored: Vec<Vec3> = case.points.iter().copied().map(vec).collect();
    let curve = CatmullRomCurve3::new(authored.clone(), case.closed, case.kind)
        .unwrap()
        .with_tension(f32::from_bits(case.tension))
        .unwrap();
    let before = point_words(curve.points());
    let t = f32::from_bits(case.t);
    let legacy = words(legacy_point(
        &authored,
        case.closed,
        case.kind,
        f32::from_bits(case.tension),
        t,
    ));
    let actual = words(curve.point_at(t));
    let after = point_words(curve.points());
    // A newly recovered exact zero has no specified sign. Never normalize
    // a previously finite lane, including its signed zero or underflow result.
    let compared: Words = std::array::from_fn(|i| {
        if !f32::from_bits(case.legacy[i]).is_finite()
            && case.required[i] == 0
            && f32::from_bits(actual[i]) == 0.0
        {
            0
        } else {
            actual[i]
        }
    });
    println!(
        "R95_CURVE_POINT {} points_before={:?} points_after={:?} closed={} kind={:?} tension={} t={} legacy={:?} actual={:?} compared={:?} required={:?}",
        case.name,
        before,
        after,
        curve.is_closed(),
        case.kind,
        curve.tension().to_bits(),
        case.t,
        legacy,
        actual,
        compared,
        case.required,
    );
    assert_eq!(before.as_slice(), case.points);
    assert_eq!(after, before);
    assert_eq!(curve.is_closed(), case.closed);
    assert_eq!(curve.tension().to_bits(), case.tension);
    assert_eq!(legacy, case.legacy, "literal legacy point {}", case.name);
    assert_eq!(case.red, case.legacy != case.required);
    assert_eq!(compared, case.required, "R95_CURVE_REQUIRED {}", case.name);
}

fn tube_curve() -> CatmullRomCurve3 {
    CatmullRomCurve3::new(
        TUBE_AUTHORED.map(vec).to_vec(),
        false,
        CatmullRomType::Uniform,
    )
    .unwrap()
}

struct LegacyLine([Vec3; 2]);

impl SampleCurve3 for LegacyLine {
    fn sample_point(&self, t: f32) -> Vec3 {
        legacy_point(&self.0, false, CatmullRomType::Uniform, 0.5, t)
    }

    fn sample_tangent(&self, t: f32) -> Vec3 {
        let eps = 1e-4_f32;
        let t0 = (t - eps).clamp(0.0, 1.0);
        let t1 = (t + eps).clamp(0.0, 1.0);
        let diff = self.sample_point(t1) - self.sample_point(t0);
        diff.try_normalize().unwrap_or(Vec3::Z)
    }
}

// Independent analytic center and tangent, not another Catmull-Rom path.
// Both tube calls deliberately use the existing tube generator, so this is
// a complete same-host mesh consumer comparator, not a second frame formula.
struct AnalyticLine;

impl SampleCurve3 for AnalyticLine {
    fn sample_point(&self, t: f32) -> Vec3 {
        Vec3::new(
            f32::from_bits(0x7f000000),
            f32::from_bits(0x7d800000) * t,
            0.0,
        )
    }

    fn sample_tangent(&self, _t: f32) -> Vec3 {
        Vec3::Y
    }
}

#[derive(Debug, PartialEq, Eq)]
struct SampleWords {
    points: Vec<Words>,
    trait_points: Vec<Words>,
    tangents: Vec<Words>,
    trait_tangents: Vec<Words>,
    single: Vec<Words>,
    empty_count: usize,
    arc: u32,
}

fn sample_reference(old: bool) -> SampleWords {
    let centers = if old { TUBE_OLD_POINTS } else { TUBE_POINTS };
    let tangent = if old { TUBE_OLD_TANGENT } else { TUBE_TANGENT };
    SampleWords {
        points: centers.to_vec(),
        trait_points: centers.to_vec(),
        tangents: vec![tangent; 5],
        trait_tangents: vec![tangent; 5],
        single: vec![centers[0]],
        empty_count: 0,
        arc: if old { 0x7fc00000 } else { 0x7d800000 },
    }
}

#[test]
fn r95_curve_samples_and_tangents() {
    let curve = tube_curve();
    let before = point_words(curve.points());
    let legacy = LegacyLine(TUBE_AUTHORED.map(vec));
    let params = TUBE_PARAMETERS.map(f32::from_bits);
    let analytic = AnalyticLine;
    let actual = SampleWords {
        points: point_words(&curve.sample_points(5)),
        trait_points: params.map(|t| words(curve.sample_point(t))).to_vec(),
        tangents: params.map(|t| words(curve.tangent_at(t))).to_vec(),
        trait_tangents: params.map(|t| words(curve.sample_tangent(t))).to_vec(),
        single: point_words(&curve.sample_points(1)),
        empty_count: curve.sample_points(0).len(),
        arc: word(curve.arc_length(4)),
    };
    let old = sample_reference(true);
    let required = sample_reference(false);
    let after = point_words(curve.points());
    println!(
        "R95_CURVE_SAMPLES points_before={:?} points_after={:?} parameters={:?} legacy={:?} actual={:?} required={:?}",
        before, after, TUBE_PARAMETERS, old, actual, required,
    );
    assert_eq!(before.as_slice(), &TUBE_AUTHORED);
    assert_eq!(after, before);
    assert_eq!(curve.tension().to_bits(), 0x3f000000);
    assert!(!curve.is_closed());
    assert_eq!(
        params.map(|t| words(legacy.sample_point(t))),
        TUBE_OLD_POINTS
    );
    assert_eq!(
        params.map(|t| words(legacy.sample_tangent(t))),
        [TUBE_OLD_TANGENT; 5]
    );
    assert_eq!(params.map(|t| words(analytic.sample_point(t))), TUBE_POINTS);
    assert_eq!(
        params.map(|t| words(analytic.sample_tangent(t))),
        [TUBE_TANGENT; 5]
    );
    assert_ne!(old, required);
    assert_eq!(actual, required, "R95_CURVE_SAMPLES_REQUIRED");
}

#[derive(Debug, PartialEq, Eq)]
struct MeshWords {
    vertices: Vec<[u32; 8]>,
    indices: Vec<u32>,
    bounds: [Words; 2],
    topology: Topology,
}

fn mesh_words(result: Result<MeshData, MeshError>) -> Result<MeshWords, MeshError> {
    let mesh = result?;
    mesh.validate().unwrap();
    assert!(mesh.tangents().is_none() && mesh.uv1().is_none() && mesh.source_uv0().is_none());
    assert!(mesh.colors().is_none() && mesh.joints().is_none() && mesh.weights().is_none());
    assert!(mesh.morph_targets().is_empty() && mesh.active_skin_joints().is_empty());
    assert!(mesh.has_constant_vertex_alpha() && !mesh.is_fully_weighted());
    let bounds = mesh.bounds().unwrap();
    let vertices = mesh
        .vertices()
        .iter()
        .map(|v| {
            let [x, y, z] = words(v.position);
            let [nx, ny, nz] = words(v.normal);
            [x, y, z, nx, ny, nz, word(v.uv[0]), word(v.uv[1])]
        })
        .collect();
    Ok(MeshWords {
        vertices,
        indices: mesh.indices().to_vec(),
        bounds: [words(bounds.min()), words(bounds.max())],
        topology: mesh.topology(),
    })
}

#[test]
fn r95_curve_tube_consumer() {
    let curve = tube_curve();
    let before = point_words(curve.points());
    let radius = f32::from_bits(TUBE_RADIUS);
    let actual = mesh_words(tube_along_curve(&curve, 4, radius, 4));
    let legacy = mesh_words(tube_along_curve(
        &LegacyLine(TUBE_AUTHORED.map(vec)),
        4,
        radius,
        4,
    ));
    let required = mesh_words(tube_along_curve(&AnalyticLine, 4, radius, 4));
    let after = point_words(curve.points());
    println!(
        "R95_CURVE_TUBE points_before={:?} points_after={:?} radius={} tubular=4 radial=4 legacy={:?} actual={:?} required={:?}",
        before, after, TUBE_RADIUS, legacy, actual, required,
    );
    assert_eq!(before.as_slice(), &TUBE_AUTHORED);
    assert_eq!(after, before);
    assert_eq!(legacy, Err(MeshError::NonFiniteVertex));
    let mesh = required.as_ref().unwrap();
    assert_eq!(mesh.vertices.len(), 25);
    assert_eq!(mesh.indices.as_slice(), &TUBE_INDICES);
    assert_eq!(mesh.bounds, TUBE_BOUNDS);
    assert_eq!(mesh.topology, Topology::TriangleList);
    for (i, row) in mesh.vertices.iter().enumerate() {
        assert_eq!(row[1], TUBE_POINTS[i / 5][1]);
        assert_eq!(row[6], TUBE_PARAMETERS[i / 5]);
        assert_eq!(row[7], TUBE_PARAMETERS[i % 5]);
    }
    assert_eq!(actual, required, "R95_CURVE_TUBE_REQUIRED");
}

#[test]
fn r95_curve_constant_positive_start() {
    run_point(CASES[0]);
}

#[test]
fn r95_curve_constant_positive_middle() {
    run_point(CASES[1]);
}

#[test]
fn r95_curve_constant_positive_end() {
    run_point(CASES[2]);
}

#[test]
fn r95_curve_constant_negative_middle() {
    run_point(CASES[3]);
}

#[test]
fn r95_curve_opposite_endpoints_midpoint() {
    run_point(CASES[4]);
}

#[test]
fn r95_curve_opposite_endpoints_quarter() {
    run_point(CASES[5]);
}

#[test]
fn r95_curve_closed_first_half() {
    run_point(CASES[6]);
}

#[test]
fn r95_curve_closed_wrap_half() {
    run_point(CASES[7]);
}

#[test]
fn r95_curve_closed_custom_tension() {
    run_point(CASES[8]);
}

#[test]
fn r95_curve_closed_max_boundary() {
    run_point(CASES[9]);
}

#[test]
fn r95_curve_mixed_retained_signed_zero() {
    run_point(CASES[10]);
}

#[test]
fn r95_curve_retained_uniform() {
    for case in CASES[11..24].iter().copied() {
        run_point(case);
    }
}

#[test]
fn r95_curve_retained_nonuniform() {
    for case in CASES[24..28].iter().copied() {
        run_point(case);
    }
}

#[test]
fn r95_curve_retained_unavailable() {
    for case in CASES[28..].iter().copied() {
        run_point(case);
    }
}

#[test]
fn r95_curve_retained_typed_inputs() {
    let kind = CatmullRomType::Uniform;
    let invalid = Vec3::new(f32::NAN, 0.0, 0.0);
    let constructors = [
        CatmullRomCurve3::new(vec![], false, kind).unwrap_err(),
        CatmullRomCurve3::new(vec![invalid], false, kind).unwrap_err(),
        CatmullRomCurve3::new(vec![Vec3::ZERO, invalid], false, kind).unwrap_err(),
        CatmullRomCurve3::new(
            vec![Vec3::ZERO, Vec3::new(f32::INFINITY, 0.0, 0.0)],
            true,
            kind,
        )
        .unwrap_err(),
    ];
    let tensions = [f32::NAN, f32::INFINITY, f32::NEG_INFINITY]
        .map(|v| tube_curve().with_tension(v).unwrap_err());
    let reference = AnalyticLine;
    let tube_errors = [
        tube_along_curve(&reference, 4, 0.0, 4).unwrap_err(),
        tube_along_curve(&reference, 4, f32::NAN, 4).unwrap_err(),
        tube_along_curve(&reference, 4, f32::INFINITY, 4).unwrap_err(),
        tube_along_curve(&reference, 1, 1.0, 4).unwrap_err(),
        tube_along_curve(&reference, 4, 1.0, 2).unwrap_err(),
        tube_along_curve(&reference, u32::MAX, 1.0, 4).unwrap_err(),
    ];
    println!(
        "R95_CURVE_TYPED constructors={:?} tensions={:?} tube_errors={:?}",
        constructors, tensions, tube_errors,
    );
    assert_eq!(
        constructors,
        [
            MathError::InsufficientPoints { min: 2, got: 0 },
            MathError::InsufficientPoints { min: 2, got: 1 },
            MathError::NonFiniteInput {
                context: "CatmullRomCurve3::new"
            },
            MathError::NonFiniteInput {
                context: "CatmullRomCurve3::new"
            },
        ]
    );
    assert_eq!(
        tensions,
        [MathError::NonFiniteInput {
            context: "CatmullRomCurve3::with_tension",
        }; 3]
    );
    assert_eq!(
        tube_errors,
        [
            MeshError::InvalidPrimitive,
            MeshError::InvalidPrimitive,
            MeshError::InvalidPrimitive,
            MeshError::InvalidPrimitive,
            MeshError::InvalidPrimitive,
            MeshError::TooManyVertices,
        ]
    );
}
