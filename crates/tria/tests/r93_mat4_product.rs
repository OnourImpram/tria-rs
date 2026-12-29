//! Test-only represented Mat4 composition recovery and real scene consumers.
//! Independent Fraction/f32 words pin the exceptional failed cells, preserve
//! every old finite cell (including a lost unit in a recovered matrix), and
//! leave unrepresentable or uncertified products and nonfinite inputs invalid.
//! No guarantee of general exact multiplication or raw vector changes.

use tria::math::{Mat4, Quat, Vec3};
use tria::scene::{Node, NodeId, Scene, SceneError, Transform, WorldNode};

type Words = [u32; 16];

struct Case {
    name: &'static str,
    lhs: Words,
    rhs: Words,
    legacy: Words,
    required: Words,
    recover: bool,
}

// BEGIN INDEPENDENT FIXTURE WORDS
const CASES: [Case; 16] = [
    Case {
        name: "positive_affine_translation",
        lhs: [
            0x7f000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0xff000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        rhs: [
            0x3f000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x40000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        legacy: [
            0x7e800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x7f800000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        required: [
            0x7e800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x7f000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        recover: true,
    },
    Case {
        name: "reflected_affine_translation",
        lhs: [
            0xff000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x7f000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        rhs: [
            0x3f000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x40000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        legacy: [
            0xfe800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0xff800000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        required: [
            0xfe800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0xff000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        recover: true,
    },
    Case {
        name: "double_overflow_and_retained_finite_lane",
        lhs: [
            0x7f000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x3f800000, 0x00000000,
            0x00000000, 0xff000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        rhs: [
            0x40000000, 0x40400000, 0x40000000, 0x00000000, 0x3f800000, 0x3f800000, 0x3f800000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        legacy: [
            0x7fc00000, 0x40400000, 0x40000000, 0x00000000, 0x00000000, 0x3f800000, 0x3f800000,
            0x00000000, 0xff000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        required: [
            0x40400000, 0x40400000, 0x40000000, 0x00000000, 0x00000000, 0x3f800000, 0x3f800000,
            0x00000000, 0xff000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        recover: true,
    },
    Case {
        name: "intermediate_add_overflow",
        lhs: [
            0x7f000000, 0x00000000, 0x00000000, 0x00000000, 0x7f000000, 0x3f800000, 0x00000000,
            0x00000000, 0xff000000, 0x00000000, 0x3f800000, 0x00000000, 0xff000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        rhs: [
            0x3f800000, 0x3f800000, 0x3f800000, 0x3f800000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        legacy: [
            0x7f800000, 0x3f800000, 0x3f800000, 0x3f800000, 0x7f000000, 0x3f800000, 0x00000000,
            0x00000000, 0xff000000, 0x00000000, 0x3f800000, 0x00000000, 0xff000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        required: [
            0x00000000, 0x3f800000, 0x3f800000, 0x3f800000, 0x7f000000, 0x3f800000, 0x00000000,
            0x00000000, 0xff000000, 0x00000000, 0x3f800000, 0x00000000, 0xff000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        recover: true,
    },
    Case {
        name: "projective_bottom_row",
        lhs: [
            0x3f800000, 0x00000000, 0x00000000, 0x7f000000, 0x00000000, 0x3f800000, 0x00000000,
            0xff000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        rhs: [
            0x3f800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x40000000, 0x40000000,
            0x00000000, 0x3f800000,
        ],
        legacy: [
            0x3f800000, 0x00000000, 0x00000000, 0x7f000000, 0x00000000, 0x3f800000, 0x00000000,
            0xff000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x40000000, 0x40000000,
            0x00000000, 0x7fc00000,
        ],
        required: [
            0x3f800000, 0x00000000, 0x00000000, 0x7f000000, 0x00000000, 0x3f800000, 0x00000000,
            0xff000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x40000000, 0x40000000,
            0x00000000, 0x3f800000,
        ],
        recover: true,
    },
    Case {
        name: "lost_low_after_overflow",
        lhs: [
            0x7f000000, 0x00000000, 0x00000000, 0x00000000, 0x7f000000, 0x3f800000, 0x00000000,
            0x00000000, 0x3f800000, 0x00000000, 0x3f800000, 0x00000000, 0xff000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        rhs: [
            0x40000000, 0xbf800000, 0x40400000, 0x3f800000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        legacy: [
            0x7f800000, 0xbf800000, 0x40400000, 0x3f800000, 0x7f000000, 0x3f800000, 0x00000000,
            0x00000000, 0x3f800000, 0x00000000, 0x3f800000, 0x00000000, 0xff000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        required: [
            0x40400000, 0xbf800000, 0x40400000, 0x3f800000, 0x7f000000, 0x3f800000, 0x00000000,
            0x00000000, 0x3f800000, 0x00000000, 0x3f800000, 0x00000000, 0xff000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        recover: true,
    },
    Case {
        name: "ordinary_translation_times_scale",
        lhs: [
            0x3f800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x40400000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        rhs: [
            0x40000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        legacy: [
            0x40000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x40400000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        required: [
            0x40000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x40400000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        recover: false,
    },
    Case {
        name: "ordinary_scale_times_translation",
        lhs: [
            0x40000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        rhs: [
            0x3f800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x40400000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        legacy: [
            0x40000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x40c00000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        required: [
            0x40000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x40c00000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        recover: false,
    },
    Case {
        name: "ordinary_projective_shear",
        lhs: [
            0x3f800000, 0x00000000, 0x3f800000, 0x00000000, 0x40000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0xc0000000, 0x3f800000, 0x3f000000, 0x40400000, 0x00000000,
            0xbf800000, 0x3f800000,
        ],
        rhs: [
            0x40000000, 0xbf800000, 0x00000000, 0x3f000000, 0x00000000, 0x3f800000, 0x40000000,
            0x00000000, 0x3f800000, 0x00000000, 0x3f800000, 0x00000000, 0x3f800000, 0x00000000,
            0x40400000, 0x3f800000,
        ],
        legacy: [
            0x3fc00000, 0xbf800000, 0x3fc00000, 0x3f000000, 0x40000000, 0xc0400000, 0x40000000,
            0x3f800000, 0x3f800000, 0xc0000000, 0x40000000, 0x3f000000, 0x40800000, 0xc0c00000,
            0x40400000, 0x40200000,
        ],
        required: [
            0x3fc00000, 0xbf800000, 0x3fc00000, 0x3f000000, 0x40000000, 0xc0400000, 0x40000000,
            0x3f800000, 0x3f800000, 0xc0000000, 0x40000000, 0x3f000000, 0x40800000, 0xc0c00000,
            0x40400000, 0x40200000,
        ],
        recover: false,
    },
    Case {
        name: "finite_old_cancellation_retained",
        lhs: [
            0x7f000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x3f800000, 0x00000000,
            0x00000000, 0xff000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        rhs: [
            0x3f800000, 0x3f800000, 0x3f800000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        legacy: [
            0x00000000, 0x3f800000, 0x3f800000, 0x00000000, 0x3f800000, 0x3f800000, 0x00000000,
            0x00000000, 0xff000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        required: [
            0x00000000, 0x3f800000, 0x3f800000, 0x00000000, 0x3f800000, 0x3f800000, 0x00000000,
            0x00000000, 0xff000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        recover: false,
    },
    Case {
        name: "finite_signed_zero_retained",
        lhs: [
            0x80000000, 0x00000000, 0x00000000, 0x00000000, 0x80000000, 0x3f800000, 0x00000000,
            0x00000000, 0x80000000, 0x00000000, 0x3f800000, 0x00000000, 0x80000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        rhs: [
            0x3f800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        legacy: [
            0x80000000, 0x00000000, 0x00000000, 0x00000000, 0x80000000, 0x3f800000, 0x00000000,
            0x00000000, 0x80000000, 0x00000000, 0x3f800000, 0x00000000, 0x80000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        required: [
            0x80000000, 0x00000000, 0x00000000, 0x00000000, 0x80000000, 0x3f800000, 0x00000000,
            0x00000000, 0x80000000, 0x00000000, 0x3f800000, 0x00000000, 0x80000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        recover: false,
    },
    Case {
        name: "finite_product_underflow_retained",
        lhs: [
            0x0d800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        rhs: [
            0x0d800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        legacy: [
            0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        required: [
            0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        recover: false,
    },
    Case {
        name: "truly_unrepresentable_product",
        lhs: [
            0x7f000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        rhs: [
            0x40000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        legacy: [
            0x7f800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        required: [
            0x7f800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        recover: false,
    },
    Case {
        name: "uncertified_huge_plus_unit",
        lhs: [
            0x7f000000, 0x00000000, 0x00000000, 0x00000000, 0xff000000, 0x3f800000, 0x00000000,
            0x00000000, 0x7f000000, 0x00000000, 0x3f800000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        rhs: [
            0x40000000, 0x40000000, 0x3f800000, 0x3f800000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        legacy: [
            0x7fc00000, 0x40000000, 0x3f800000, 0x3f800000, 0xff000000, 0x3f800000, 0x00000000,
            0x00000000, 0x7f000000, 0x00000000, 0x3f800000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        required: [
            0x7fc00000, 0x40000000, 0x3f800000, 0x3f800000, 0xff000000, 0x3f800000, 0x00000000,
            0x00000000, 0x7f000000, 0x00000000, 0x3f800000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        recover: false,
    },
    Case {
        name: "nonfinite_input_blocks_retry",
        lhs: [
            0x7f000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x7fc00000, 0x00000000,
            0x00000000, 0xff000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        rhs: [
            0x40000000, 0x40400000, 0x40000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        legacy: [
            0x7fc00000, 0x7fc00000, 0x40000000, 0x00000000, 0x3f800000, 0x7fc00000, 0x00000000,
            0x00000000, 0xff000000, 0x7fc00000, 0x3f800000, 0x00000000, 0x00000000, 0x7fc00000,
            0x00000000, 0x3f800000,
        ],
        required: [
            0x7fc00000, 0x7fc00000, 0x40000000, 0x00000000, 0x3f800000, 0x7fc00000, 0x00000000,
            0x00000000, 0xff000000, 0x7fc00000, 0x3f800000, 0x00000000, 0x00000000, 0x7fc00000,
            0x00000000, 0x3f800000,
        ],
        recover: false,
    },
    Case {
        name: "mixed_recoverable_and_unrepresentable",
        lhs: [
            0x7f000000, 0x7f000000, 0x00000000, 0x00000000, 0x3f800000, 0x3f800000, 0x00000000,
            0x00000000, 0xff000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        rhs: [
            0x40000000, 0x40400000, 0x40000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
            0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        legacy: [
            0x7fc00000, 0x7f800000, 0x40000000, 0x00000000, 0x3f800000, 0x3f800000, 0x00000000,
            0x00000000, 0xff000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        required: [
            0x7fc00000, 0x7f800000, 0x40000000, 0x00000000, 0x3f800000, 0x3f800000, 0x00000000,
            0x00000000, 0xff000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
            0x00000000, 0x3f800000,
        ],
        recover: false,
    },
];
const WORLD_POSITIVE: [Words; 4] = [
    [
        0x7f000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0xff000000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0x7e800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x7f000000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0x7e800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x7e800000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0x3f800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x40800000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
];
const WORLD_REFLECTED: [Words; 4] = [
    [
        0xff000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x7f000000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0xfe800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0xff000000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0xfe800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0xfe800000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0x3f800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x40800000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
];
const WORLD_ORDINARY: [Words; 4] = [
    [
        0x40000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0xc0000000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0x3f800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x40000000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0x3f800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0x3f800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x40800000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
];
const DUP_FINITE_BEFORE: [Words; 4] = [
    [
        0x3f000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x40000000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0x3f000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x3fc00000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0x7f000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0xff000000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0x7f000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0xff000000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
];
const DUP_FINITE_AFTER: [Words; 6] = [
    [
        0x3f000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x40000000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0x3f000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x3fc00000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0x7f000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0xff000000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0x7f000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0xff000000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0x7e800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x7f000000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0x7e800000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x7e800000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
];
const DUP_DENY_BEFORE: [Words; 4] = [
    [
        0x40000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0x40000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0xc0000000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0x7f000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
    [
        0x7f000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000,
        0x00000000, 0x00000000, 0x00000000, 0x3f800000, 0x00000000, 0x00000000, 0x00000000,
        0x00000000, 0x3f800000,
    ],
];
// END INDEPENDENT FIXTURE WORDS

fn bits(v: f32) -> u32 {
    // Only diagnostic NaN payload/sign is unspecified. Every finite word,
    // signed zero and infinity remains literal.
    if v.is_nan() { 0x7fc00000 } else { v.to_bits() }
}

fn matrix(w: Words) -> Mat4 {
    Mat4::from_cols(w.map(f32::from_bits))
}

fn words(m: Mat4) -> Words {
    m.elements.map(bits)
}

// The actual old f32 product order is retained as a separate observer. It
// is independently checked against the frozen rational/IEEE32 words below.
fn legacy_mul(lhs: Mat4, rhs: Mat4) -> Words {
    core::array::from_fn(|i| {
        let row = i % 4;
        let column = (i / 4) * 4;
        bits(
            lhs.elements[row] * rhs.elements[column]
                + lhs.elements[4 + row] * rhs.elements[column + 1]
                + lhs.elements[8 + row] * rhs.elements[column + 2]
                + lhs.elements[12 + row] * rhs.elements[column + 3],
        )
    })
}

fn normalized_recovery(case: &Case, observed: Words) -> Words {
    // Only a newly recovered zero cell has unspecified sign. The old finite
    // cells in the same matrix must retain their exact original word.
    if case.recover {
        core::array::from_fn(|i| {
            if case.legacy[i] & 0x7f800000 == 0x7f800000 && observed[i] & 0x7fffffff == 0 {
                0
            } else {
                observed[i]
            }
        })
    } else {
        observed
    }
}

fn observe(case: &Case) {
    let lhs = matrix(case.lhs);
    let rhs = matrix(case.rhs);
    let old = legacy_mul(lhs, rhs);
    let actual = words(lhs.mul_mat4(rhs));
    let operator = words(lhs * rhs);
    println!(
        "R93_MAT4_PRODUCT {} lhs={:?} rhs={:?} legacy={:?} actual={:?} operator={:?} required={:?}",
        case.name,
        words(lhs),
        words(rhs),
        old,
        actual,
        operator,
        case.required
    );
    assert_eq!(words(lhs), case.lhs);
    assert_eq!(words(rhs), case.rhs);
    assert_eq!(old, case.legacy, "independent old {}", case.name);
    assert_eq!(operator, actual, "Mul must delegate {}", case.name);
    assert_eq!(
        normalized_recovery(case, actual),
        case.required,
        "R93_MAT4_PRODUCT_REQUIRED {}",
        case.name
    );
}

#[test]
fn r93_positive_affine_translation() {
    observe(&CASES[0]);
}

#[test]
fn r93_reflected_affine_translation() {
    observe(&CASES[1]);
}

#[test]
fn r93_double_overflow_and_retained_finite_lane() {
    observe(&CASES[2]);
}

#[test]
fn r93_intermediate_add_overflow() {
    observe(&CASES[3]);
}

#[test]
fn r93_projective_bottom_row() {
    observe(&CASES[4]);
}

#[test]
fn r93_lost_low_after_overflow() {
    observe(&CASES[5]);
}

#[test]
fn r93_retained_finite_products() {
    for case in &CASES[6..12] {
        observe(case);
    }
}

#[test]
fn r93_retained_nonfinite_products() {
    for case in &CASES[12..] {
        observe(case);
    }
}

// Scene snapshots use stable ordinal positions in this authored fixture,
// never process-global numeric NodeIds across independent executions.
type LocalWords = [u32; 10];
type Authored = (
    usize,
    Option<usize>,
    Vec<usize>,
    String,
    bool,
    LocalWords,
    Words,
);
type WorldRow = (usize, Option<usize>, Words, bool);
type Singles = Vec<Result<Words, SceneError>>;
type Snapshot = Result<Vec<WorldRow>, SceneError>;
type Matrices = Result<Vec<(usize, Words)>, SceneError>;

#[derive(Debug, PartialEq, Eq)]
struct WorldObservation {
    single: Singles,
    snapshot: Snapshot,
    matrices: Matrices,
    visit_exit: Result<(), SceneError>,
    visit_rows: Vec<WorldRow>,
}

fn ordinal(ids: &[NodeId], id: NodeId) -> usize {
    ids.iter().position(|&n| n == id).unwrap()
}

fn root_ordinals(scene: &Scene, ids: &[NodeId]) -> Vec<usize> {
    scene.roots().iter().map(|&id| ordinal(ids, id)).collect()
}

fn make_node(name: &str, s: f32, tx: f32, visible: bool) -> Node {
    let mut node = Node::new(name);
    *node.transform_mut() =
        Transform::new(Vec3::new(tx, 0., 0.), Quat::IDENTITY, Vec3::new(s, 1., 1.));
    node.set_visible(visible);
    node
}

fn authored(scene: &Scene, ids: &[NodeId]) -> Vec<Authored> {
    assert_eq!(scene.len(), ids.len());
    ids.iter()
        .enumerate()
        .map(|(i, &id)| {
            let n = scene.node(id).unwrap();
            let tr = n.transform();
            let t = tr.translation().to_array();
            let q = tr.rotation();
            let s = tr.scale().to_array();
            (
                i,
                n.parent().map(|p| ordinal(ids, p)),
                n.children().iter().map(|&p| ordinal(ids, p)).collect(),
                n.name().to_owned(),
                n.is_visible(),
                [t[0], t[1], t[2], q.w, q.x, q.y, q.z, s[0], s[1], s[2]].map(bits),
                words((*tr).matrix().unwrap()),
            )
        })
        .collect()
}

fn authored_row(
    i: usize,
    parent: Option<usize>,
    children: &[usize],
    name: &str,
    visible: bool,
    s: f32,
    tx: f32,
) -> Authored {
    // These local identity-rotation TRSs are known literal dyadic matrices,
    // not products derived using the method under test.
    let local = [tx, 0., 0., 1., 0., 0., 0., s, 1., 1.].map(bits);
    let affine = [
        s, 0., 0., 0., 0., 1., 0., 0., 0., 0., 1., 0., tx, 0., 0., 1.,
    ]
    .map(bits);
    (
        i,
        parent,
        children.to_vec(),
        name.to_owned(),
        visible,
        local,
        affine,
    )
}

fn world_row(ids: &[NodeId], n: WorldNode) -> WorldRow {
    (
        ordinal(ids, n.id),
        n.parent.map(|p| ordinal(ids, p)),
        words(n.world),
        n.visible,
    )
}

fn observe_world(scene: &Scene, ids: &[NodeId]) -> WorldObservation {
    let single = ids
        .iter()
        .map(|&n| scene.world_matrix(n).map(words))
        .collect();
    let snapshot = scene
        .world_nodes()
        .map(|ns| ns.into_iter().map(|n| world_row(ids, n)).collect());
    let matrices = scene.world_matrices().map(|ns| {
        ns.into_iter()
            .map(|(id, m)| (ordinal(ids, id), words(m)))
            .collect()
    });
    let mut visit_rows = Vec::new();
    let visit_exit = scene.visit_world(|node, _| visit_rows.push(world_row(ids, node)));
    WorldObservation {
        single,
        snapshot,
        matrices,
        visit_exit,
        visit_rows,
    }
}

fn coherent(obs: &WorldObservation) {
    for row in &obs.visit_rows {
        assert_eq!(obs.single[row.0], Ok(row.2));
    }
    match &obs.snapshot {
        Ok(rows) => {
            assert_eq!(&obs.visit_rows, rows);
            assert_eq!(obs.visit_exit, Ok(()));
            assert_eq!(
                obs.matrices,
                Ok(rows.iter().map(|r| (r.0, r.2)).collect::<Vec<_>>())
            );
        }
        Err(e) => {
            assert_eq!(obs.visit_exit, Err(*e));
            assert_eq!(obs.matrices, Err(*e));
        }
    }
}

fn expected_world(
    words: &[Words],
    parents: &[Option<usize>],
    visible: &[bool],
) -> WorldObservation {
    assert_eq!(words.len(), parents.len());
    assert_eq!(words.len(), visible.len());
    let rows: Vec<_> = words
        .iter()
        .enumerate()
        .map(|(i, &w)| (i, parents[i], w, visible[i]))
        .collect();
    WorldObservation {
        single: words.iter().copied().map(Ok).collect(),
        snapshot: Ok(rows.clone()),
        matrices: Ok(rows.iter().map(|r| (r.0, r.2)).collect()),
        visit_exit: Ok(()),
        visit_rows: rows,
    }
}

fn emit_world(
    name: &str,
    auth_before: &[Authored],
    auth_after: &[Authored],
    same_rev: bool,
    obs: &WorldObservation,
) {
    println!(
        "R93_MAT4_WORLD {} authored_before={:?} authored_after={:?} rev_same={} single={:?} snapshot={:?} matrices={:?} visit_exit={:?} visit_rows={:?}",
        name,
        auth_before,
        auth_after,
        same_rev,
        obs.single,
        obs.snapshot,
        obs.matrices,
        obs.visit_exit,
        obs.visit_rows
    );
}

fn world_case(name: &str, s: f32, visible: bool, expected: [Words; 4]) {
    let mut scene = Scene::new();
    let p = scene.add_root(make_node("parent", s, -s, visible)).unwrap();
    let c = scene
        .add_child(p, make_node("child", 0.5, 2., true))
        .unwrap();
    let g = scene
        .add_child(c, make_node("grandchild", 1., -1., true))
        .unwrap();
    let other = scene
        .add_root(make_node("other root", 1., 4., true))
        .unwrap();
    let ids = [p, c, g, other];
    let before = authored(&scene, &ids);
    let rev = scene.revision();
    let actual = observe_world(&scene, &ids);
    let after = authored(&scene, &ids);
    let same_rev = scene.revision() == rev;
    emit_world(name, &before, &after, same_rev, &actual);
    assert_eq!(
        before,
        [
            authored_row(0, None, &[1], "parent", visible, s, -s),
            authored_row(1, Some(0), &[2], "child", true, 0.5, 2.),
            authored_row(2, Some(1), &[], "grandchild", true, 1., -1.),
            authored_row(3, None, &[], "other root", true, 1., 4.),
        ]
    );
    assert_eq!(after, before);
    assert!(same_rev);
    assert_eq!(root_ordinals(&scene, &ids), [0, 3]);
    coherent(&actual);
    // On the original, the complete actual typed single/snapshot/partial
    // traversal observations above are captured before this intended red.
    assert_eq!(
        actual,
        expected_world(
            &expected,
            &[None, Some(0), Some(1), None],
            &[visible, visible, visible, true]
        ),
        "R93_MAT4_WORLD_REQUIRED {name}"
    );
}

#[test]
fn r93_scene_positive_world() {
    world_case(
        "positive_world",
        f32::from_bits(0x7f000000),
        true,
        WORLD_POSITIVE,
    );
}

#[test]
fn r93_scene_reflected_hidden_world() {
    world_case(
        "reflected_hidden_world",
        f32::from_bits(0xff000000),
        false,
        WORLD_REFLECTED,
    );
}

#[test]
fn r93_retained_ordinary_world() {
    world_case("ordinary_world", 2., true, WORLD_ORDINARY);
}

type Mapping = Result<Vec<(usize, usize)>, SceneError>;
#[derive(Debug, PartialEq, Eq)]
struct DuplicateObservation {
    mapping: Mapping,
    authored: Vec<Authored>,
    world: WorldObservation,
    revision_changed: bool,
    roots: Vec<usize>,
    len: usize,
}

fn duplicate_case(finite: bool) {
    let (name, source_scale, source_tx, destination_tx, expected_before) = if finite {
        (
            "finite_duplicate",
            0.5,
            2.,
            -f32::from_bits(0x7f000000),
            DUP_FINITE_BEFORE,
        )
    } else {
        ("true_overflow_duplicate", 2., 0., 0., DUP_DENY_BEFORE)
    };
    let h = f32::from_bits(0x7f000000);
    let mut scene = Scene::new();
    let source = scene
        .add_root(make_node("source", source_scale, source_tx, true))
        .unwrap();
    let source_child = scene
        .add_child(source, make_node("source child", 1., -1., false))
        .unwrap();
    let dest = scene
        .add_root(make_node("destination", h, destination_tx, true))
        .unwrap();
    let tail = scene
        .add_child(dest, make_node("tail", 1., 0., true))
        .unwrap();
    let mut ids = vec![source, source_child, dest, tail];
    let before = authored(&scene, &ids);
    let before_world = observe_world(&scene, &ids);
    let rev = scene.revision();
    let copied = scene.duplicate_subtree(source, Some(dest));
    if let Ok(map) = &copied {
        for &(_, copy) in map {
            assert!(!ids.contains(&copy));
            ids.push(copy);
        }
    }
    let mapping = copied.map(|map| {
        map.into_iter()
            .map(|(a, b)| (ordinal(&ids, a), ordinal(&ids, b)))
            .collect()
    });
    let after = DuplicateObservation {
        mapping,
        authored: authored(&scene, &ids),
        world: observe_world(&scene, &ids),
        revision_changed: scene.revision() != rev,
        roots: root_ordinals(&scene, &ids),
        len: scene.len(),
    };
    println!(
        "R93_MAT4_DUPLICATE {} authored_before={:?} before_world={:?} mapping={:?} authored_after={:?} after_world={:?} revision_changed={} roots={:?} len={}",
        name,
        before,
        before_world,
        after.mapping,
        after.authored,
        after.world,
        after.revision_changed,
        after.roots,
        after.len
    );
    assert_eq!(
        before,
        [
            authored_row(0, None, &[1], "source", true, source_scale, source_tx),
            authored_row(1, Some(0), &[], "source child", false, 1., -1.),
            authored_row(2, None, &[3], "destination", true, h, destination_tx),
            authored_row(3, Some(2), &[], "tail", true, 1., 0.),
        ]
    );
    let ordinary_before = expected_world(
        &expected_before,
        &[None, Some(0), None, Some(2)],
        &[true, false, true, true],
    );
    assert_eq!(before_world, ordinary_before);
    coherent(&after.world);
    if after.mapping.is_err() {
        // Every real rejected duplicate must remain atomic, even while the
        // intended old red is still a rejection.
        assert_eq!(after.mapping, Err(SceneError::InvalidTransform));
        assert_eq!(after.authored, before);
        assert_eq!(after.world, before_world);
        assert!(!after.revision_changed);
        assert_eq!(after.roots, [0, 2]);
        assert_eq!(after.len, 4);
    }
    let expected_after = if finite {
        let authored_after = vec![
            before[0].clone(),
            before[1].clone(),
            authored_row(2, None, &[3, 4], "destination", true, h, destination_tx),
            before[3].clone(),
            authored_row(4, Some(2), &[5], "source", true, source_scale, source_tx),
            authored_row(5, Some(4), &[], "source child", false, 1., -1.),
        ];
        DuplicateObservation {
            mapping: Ok(vec![(0, 4), (1, 5)]),
            authored: authored_after,
            world: expected_world(
                &DUP_FINITE_AFTER,
                &[None, Some(0), None, Some(2), Some(2), Some(4)],
                &[true, false, true, true, true, false],
            ),
            revision_changed: true,
            roots: vec![0, 2],
            len: 6,
        }
    } else {
        DuplicateObservation {
            mapping: Err(SceneError::InvalidTransform),
            authored: before.clone(),
            world: ordinary_before,
            revision_changed: false,
            roots: vec![0, 2],
            len: 4,
        }
    };
    assert_eq!(after, expected_after, "R93_MAT4_DUPLICATE_REQUIRED {name}");
    if !finite {
        // True output overflow remains denied by existing world-query APIs;
        // the failed duplicate above did not change the destination.
        let bad = scene
            .add_child(dest, make_node("overflow", 2., 0., true))
            .unwrap();
        ids.push(bad);
        let pre = authored(&scene, &ids);
        let rev = scene.revision();
        let actual = observe_world(&scene, &ids);
        let post = authored(&scene, &ids);
        let same_rev = rev == scene.revision();
        emit_world(
            "true_overflow_world_after_rejected_copy",
            &pre,
            &post,
            same_rev,
            &actual,
        );
        assert_eq!(
            pre,
            [
                before[0].clone(),
                before[1].clone(),
                authored_row(2, None, &[3, 4], "destination", true, h, 0.),
                before[3].clone(),
                authored_row(4, Some(2), &[], "overflow", true, 2., 0.)
            ]
        );
        assert_eq!(post, pre);
        assert!(same_rev);
        coherent(&actual);
        let mut wanted = expected_world(
            &DUP_DENY_BEFORE,
            &[None, Some(0), None, Some(2)],
            &[true, false, true, true],
        );
        wanted.single.push(Err(SceneError::InvalidTransform));
        wanted.snapshot = Err(SceneError::InvalidTransform);
        wanted.matrices = Err(SceneError::InvalidTransform);
        wanted.visit_exit = Err(SceneError::InvalidTransform);
        assert_eq!(actual, wanted);
    }
}

#[test]
fn r93_scene_duplicate_finite() {
    duplicate_case(true);
}

#[test]
fn r93_retained_scene_denials() {
    duplicate_case(false);
}
