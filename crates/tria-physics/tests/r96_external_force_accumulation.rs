//! R96 external force / torque finite transactional contract.
//! Independent authored dyadic references, exact ordinary binary32 controls.
//! No solver or integration-wide robustness claim.
use tria_math::{Quat, Vec3};
use tria_physics::{ColliderShape, PhysicsWorld, RigidBody};

const NAN: u32 = 0x7fc0_0000;
const INF: u32 = 0x7f80_0000;
const NEG_ZERO: u32 = 0x8000_0000;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Role {
    Dynamic,
    Fixed,
    Kinematic,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Method {
    Force,
    Torque,
    Point,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct Accum {
    force: [u32; 3],
    torque: [u32; 3],
    sleeping: bool,
    timer: u32,
}
#[derive(Clone, Copy, Debug)]
struct Case {
    name: &'static str,
    method: Method,
    role: Role,
    position: [u32; 3],
    point: [u32; 3],
    value: [u32; 3],
    before: Accum,
    legacy: Accum,
    required: Accum,
    recovery: bool,
}

const CASES: &[Case] = &[
    // BEGIN FROZEN R96 CASES
    Case {
        name: "center_force_overflow",
        method: Method::Force,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x00000000, 0x00000000, 0x00000000],
        value: [0x7f000000, 0x40a00000, 0x00000000],
        before: Accum {
            force: [0x7f000000, 0x80000000, 0x40400000],
            torque: [0x3f800000, 0x40000000, 0x40400000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x7f800000, 0x40a00000, 0x40400000],
            torque: [0x3f800000, 0x40000000, 0x40400000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0x7f000000, 0x80000000, 0x40400000],
            torque: [0x3f800000, 0x40000000, 0x40400000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "center_torque_overflow",
        method: Method::Torque,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x00000000, 0x00000000, 0x00000000],
        value: [0xff000000, 0x40a00000, 0x00000000],
        before: Accum {
            force: [0x3f800000, 0x40000000, 0x40400000],
            torque: [0xff000000, 0x80000000, 0x40400000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x3f800000, 0x40000000, 0x40400000],
            torque: [0xff800000, 0x40a00000, 0x40400000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0x3f800000, 0x40000000, 0x40400000],
            torque: [0xff000000, 0x80000000, 0x40400000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "wide_arm",
        method: Method::Point,
        role: Role::Dynamic,
        position: [0xff000000, 0x00000000, 0x00000000],
        point: [0x7f000000, 0x00000000, 0x00000000],
        value: [0x00000000, 0x3f000000, 0x00000000],
        before: Accum {
            force: [0x00000000, 0x00000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0x00000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x00000000, 0x3f000000, 0x00000000],
            torque: [0x00000000, 0x7fc00000, 0x7f800000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0x00000000, 0x3f000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0x7f000000],
            sleeping: false,
            timer: 0x00000000,
        },
        recovery: true,
    },
    Case {
        name: "wide_arm_mirror",
        method: Method::Point,
        role: Role::Dynamic,
        position: [0x7f000000, 0x00000000, 0x00000000],
        point: [0xff000000, 0x00000000, 0x00000000],
        value: [0x00000000, 0x3f000000, 0x00000000],
        before: Accum {
            force: [0x00000000, 0x00000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0x00000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x00000000, 0x3f000000, 0x00000000],
            torque: [0x00000000, 0x7fc00000, 0xff800000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0x00000000, 0x3f000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0xff000000],
            sleeping: false,
            timer: 0x00000000,
        },
        recovery: true,
    },
    Case {
        name: "cross_cancel",
        method: Method::Point,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x7f000000, 0x7f000000, 0x00000000],
        value: [0x40000000, 0x40000000, 0x00000000],
        before: Accum {
            force: [0x40400000, 0xc0000000, 0x3f800000],
            torque: [0x40a00000, 0xc0e00000, 0x40400000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x40a00000, 0x00000000, 0x3f800000],
            torque: [0x40a00000, 0xc0e00000, 0x7fc00000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0x40a00000, 0x00000000, 0x3f800000],
            torque: [0x40a00000, 0xc0e00000, 0x40400000],
            sleeping: false,
            timer: 0x00000000,
        },
        recovery: true,
    },
    Case {
        name: "prior_torque_cancel",
        method: Method::Point,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x7f000000, 0x00000000, 0x00000000],
        value: [0x00000000, 0x40000000, 0x00000000],
        before: Accum {
            force: [0x00000000, 0x00000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0xff000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x00000000, 0x40000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0x7f800000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0x00000000, 0x40000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0x7f000000],
            sleeping: false,
            timer: 0x00000000,
        },
        recovery: true,
    },
    Case {
        name: "max_boundary",
        method: Method::Point,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x7f000000, 0x00000000, 0x00000000],
        value: [0x00000000, 0x40000000, 0x00000000],
        before: Accum {
            force: [0x00000000, 0x00000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0xf3800000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x00000000, 0x40000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0x7f800000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0x00000000, 0x40000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0x7f7fffff],
            sleeping: false,
            timer: 0x00000000,
        },
        recovery: true,
    },
    Case {
        name: "overflow_midpoint",
        method: Method::Point,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x7f000000, 0x00000000, 0x00000000],
        value: [0x00000000, 0x40000000, 0x00000000],
        before: Accum {
            force: [0x00000000, 0x00000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0xf3000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x00000000, 0x40000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0x7f800000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0x00000000, 0x00000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0xf3000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "uncertified_residual",
        method: Method::Point,
        role: Role::Dynamic,
        position: [0xff000000, 0x00000000, 0x00000000],
        point: [0x3f800000, 0x00000000, 0x00000000],
        value: [0x00000000, 0x40000000, 0x00000000],
        before: Accum {
            force: [0x00000000, 0x00000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0xff000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x00000000, 0x40000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0x7f800000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0x00000000, 0x00000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0xff000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "torque_true_overflow",
        method: Method::Point,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x7f000000, 0x00000000, 0x00000000],
        value: [0x00000000, 0x40000000, 0x00000000],
        before: Accum {
            force: [0x00000000, 0x00000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0x00000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x00000000, 0x40000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0x7f800000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0x00000000, 0x00000000, 0x00000000],
            torque: [0x00000000, 0x00000000, 0x00000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "force_true_overflow",
        method: Method::Point,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x00000000, 0x3f800000, 0x00000000],
        value: [0x7f000000, 0x3f800000, 0x00000000],
        before: Accum {
            force: [0x7f000000, 0x00000000, 0x00000000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x7f800000, 0x3f800000, 0x00000000],
            torque: [0x40800000, 0x40a00000, 0xff000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0x7f000000, 0x00000000, 0x00000000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "wide_zero_force",
        method: Method::Point,
        role: Role::Dynamic,
        position: [0xff000000, 0x00000000, 0x00000000],
        point: [0x7f000000, 0x00000000, 0x00000000],
        value: [0x00000000, 0x00000000, 0x00000000],
        before: Accum {
            force: [0x3f800000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x3f800000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x7fc00000, 0x7fc00000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0x3f800000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: false,
            timer: 0x00000000,
        },
        recovery: true,
    },
    Case {
        name: "ordinary_point",
        method: Method::Point,
        role: Role::Dynamic,
        position: [0x40400000, 0x40800000, 0x40a00000],
        point: [0x40a00000, 0x40400000, 0x40e00000],
        value: [0x3f800000, 0x40000000, 0x40400000],
        before: Accum {
            force: [0xc0000000, 0x40800000, 0x00000000],
            torque: [0x40000000, 0xc0800000, 0x41000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0xbf800000, 0x40c00000, 0x40400000],
            torque: [0xc0a00000, 0xc1000000, 0x41500000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0xbf800000, 0x40c00000, 0x40400000],
            torque: [0xc0a00000, 0xc1000000, 0x41500000],
            sleeping: false,
            timer: 0x00000000,
        },
        recovery: false,
    },
    Case {
        name: "ordinary_force",
        method: Method::Force,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x00000000, 0x00000000, 0x00000000],
        value: [0x40000000, 0xbf800000, 0x40800000],
        before: Accum {
            force: [0xc0400000, 0x40c00000, 0xc0000000],
            torque: [0x40a00000, 0xc0e00000, 0x40000000],
            sleeping: false,
            timer: 0x3e800000,
        },
        legacy: Accum {
            force: [0xbf800000, 0x40a00000, 0x40000000],
            torque: [0x40a00000, 0xc0e00000, 0x40000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0xbf800000, 0x40a00000, 0x40000000],
            torque: [0x40a00000, 0xc0e00000, 0x40000000],
            sleeping: false,
            timer: 0x00000000,
        },
        recovery: false,
    },
    Case {
        name: "ordinary_torque",
        method: Method::Torque,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x00000000, 0x00000000, 0x00000000],
        value: [0x40000000, 0xbf800000, 0x40800000],
        before: Accum {
            force: [0x40a00000, 0xc0e00000, 0x40000000],
            torque: [0xc0400000, 0x40c00000, 0xc0000000],
            sleeping: false,
            timer: 0x3e800000,
        },
        legacy: Accum {
            force: [0x40a00000, 0xc0e00000, 0x40000000],
            torque: [0xbf800000, 0x40a00000, 0x40000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0x40a00000, 0xc0e00000, 0x40000000],
            torque: [0xbf800000, 0x40a00000, 0x40000000],
            sleeping: false,
            timer: 0x00000000,
        },
        recovery: false,
    },
    Case {
        name: "ordinary_finite_lost_arm",
        method: Method::Point,
        role: Role::Dynamic,
        position: [0x3f800000, 0x00000000, 0x00000000],
        point: [0x7f000000, 0x7f000000, 0x00000000],
        value: [0x3f800000, 0x3f800000, 0x00000000],
        before: Accum {
            force: [0x00000000, 0x00000000, 0x00000000],
            torque: [0x3f800000, 0x40000000, 0x40400000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x3f800000, 0x3f800000, 0x00000000],
            torque: [0x3f800000, 0x40000000, 0x40400000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0x3f800000, 0x3f800000, 0x00000000],
            torque: [0x3f800000, 0x40000000, 0x40400000],
            sleeping: false,
            timer: 0x00000000,
        },
        recovery: false,
    },
    Case {
        name: "signed_force",
        method: Method::Force,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x00000000, 0x00000000, 0x00000000],
        value: [0x80000000, 0x00000000, 0x80000000],
        before: Accum {
            force: [0x80000000, 0x80000000, 0x00000000],
            torque: [0x80000000, 0x00000000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x80000000, 0x00000000, 0x00000000],
            torque: [0x80000000, 0x00000000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0x80000000, 0x00000000, 0x00000000],
            torque: [0x80000000, 0x00000000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
        recovery: false,
    },
    Case {
        name: "signed_torque",
        method: Method::Torque,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x00000000, 0x00000000, 0x00000000],
        value: [0x80000000, 0x00000000, 0x80000000],
        before: Accum {
            force: [0x80000000, 0x00000000, 0x80000000],
            torque: [0x80000000, 0x80000000, 0x00000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x80000000, 0x00000000, 0x80000000],
            torque: [0x80000000, 0x00000000, 0x00000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0x80000000, 0x00000000, 0x80000000],
            torque: [0x80000000, 0x00000000, 0x00000000],
            sleeping: false,
            timer: 0x00000000,
        },
        recovery: false,
    },
    Case {
        name: "signed_point",
        method: Method::Point,
        role: Role::Dynamic,
        position: [0x80000000, 0x00000000, 0x80000000],
        point: [0x80000000, 0x00000000, 0x80000000],
        value: [0x80000000, 0x00000000, 0x80000000],
        before: Accum {
            force: [0x80000000, 0x80000000, 0x00000000],
            torque: [0x80000000, 0x00000000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x80000000, 0x00000000, 0x00000000],
            torque: [0x80000000, 0x00000000, 0x00000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0x80000000, 0x00000000, 0x00000000],
            torque: [0x80000000, 0x00000000, 0x00000000],
            sleeping: false,
            timer: 0x00000000,
        },
        recovery: false,
    },
    Case {
        name: "zero_point",
        method: Method::Point,
        role: Role::Dynamic,
        position: [0x40400000, 0x40800000, 0x40a00000],
        point: [0x40400000, 0x40800000, 0x40a00000],
        value: [0x40000000, 0xbf800000, 0x40800000],
        before: Accum {
            force: [0x3f800000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x40400000, 0x3f800000, 0x40e00000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: Accum {
            force: [0x40400000, 0x3f800000, 0x40e00000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: false,
            timer: 0x00000000,
        },
        recovery: false,
    },
    Case {
        name: "fixed_force",
        method: Method::Force,
        role: Role::Fixed,
        position: [0x3f800000, 0x40000000, 0x40400000],
        point: [0x40000000, 0x40400000, 0x40800000],
        value: [0x40400000, 0x40800000, 0x40a00000],
        before: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "fixed_torque",
        method: Method::Torque,
        role: Role::Fixed,
        position: [0x3f800000, 0x40000000, 0x40400000],
        point: [0x40000000, 0x40400000, 0x40800000],
        value: [0x40400000, 0x40800000, 0x40a00000],
        before: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "fixed_point",
        method: Method::Point,
        role: Role::Fixed,
        position: [0x3f800000, 0x40000000, 0x40400000],
        point: [0x40000000, 0x40400000, 0x40800000],
        value: [0x40400000, 0x40800000, 0x40a00000],
        before: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "kinematic_force",
        method: Method::Force,
        role: Role::Kinematic,
        position: [0x3f800000, 0x40000000, 0x40400000],
        point: [0x40000000, 0x40400000, 0x40800000],
        value: [0x40400000, 0x40800000, 0x40a00000],
        before: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "kinematic_torque",
        method: Method::Torque,
        role: Role::Kinematic,
        position: [0x3f800000, 0x40000000, 0x40400000],
        point: [0x40000000, 0x40400000, 0x40800000],
        value: [0x40400000, 0x40800000, 0x40a00000],
        before: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "kinematic_point",
        method: Method::Point,
        role: Role::Kinematic,
        position: [0x3f800000, 0x40000000, 0x40400000],
        point: [0x40000000, 0x40400000, 0x40800000],
        value: [0x40400000, 0x40800000, 0x40a00000],
        before: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "invalid_force_nan",
        method: Method::Force,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x00000000, 0x00000000, 0x00000000],
        value: [0x7fc00000, 0x3f800000, 0x00000000],
        before: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x00000000, 0x00000000, 0x00000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x00000000, 0x00000000, 0x00000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x00000000, 0x00000000, 0x00000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "invalid_force_inf",
        method: Method::Force,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x00000000, 0x00000000, 0x00000000],
        value: [0x7f800000, 0x00000000, 0x00000000],
        before: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x00000000, 0x00000000, 0x00000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x00000000, 0x00000000, 0x00000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x00000000, 0x00000000, 0x00000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "invalid_torque_inf",
        method: Method::Torque,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x00000000, 0x00000000, 0x00000000],
        value: [0xff800000, 0x00000000, 0x00000000],
        before: Accum {
            force: [0x00000000, 0x00000000, 0x00000000],
            torque: [0x80000000, 0x40000000, 0x40400000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x00000000, 0x00000000, 0x00000000],
            torque: [0x80000000, 0x40000000, 0x40400000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: Accum {
            force: [0x00000000, 0x00000000, 0x00000000],
            torque: [0x80000000, 0x40000000, 0x40400000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "invalid_torque_nan",
        method: Method::Torque,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x00000000, 0x00000000, 0x00000000],
        value: [0x00000000, 0x7fc00000, 0x00000000],
        before: Accum {
            force: [0x00000000, 0x00000000, 0x00000000],
            torque: [0x80000000, 0x40000000, 0x40400000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x00000000, 0x00000000, 0x00000000],
            torque: [0x80000000, 0x40000000, 0x40400000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: Accum {
            force: [0x00000000, 0x00000000, 0x00000000],
            torque: [0x80000000, 0x40000000, 0x40400000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "invalid_point_nan",
        method: Method::Point,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x00000000, 0x7fc00000, 0x00000000],
        value: [0x3f800000, 0x40000000, 0x40400000],
        before: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "invalid_point_inf",
        method: Method::Point,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x7f800000, 0x00000000, 0x00000000],
        value: [0x3f800000, 0x40000000, 0x40400000],
        before: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "invalid_point_force_nan",
        method: Method::Point,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x3f800000, 0x40000000, 0x40400000],
        value: [0x7fc00000, 0x00000000, 0x00000000],
        before: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    Case {
        name: "invalid_point_force_inf",
        method: Method::Point,
        role: Role::Dynamic,
        position: [0x00000000, 0x00000000, 0x00000000],
        point: [0x3f800000, 0x40000000, 0x40400000],
        value: [0x00000000, 0xff800000, 0x00000000],
        before: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: Accum {
            force: [0x80000000, 0x40000000, 0x40400000],
            torque: [0x40800000, 0x40a00000, 0x40c00000],
            sleeping: true,
            timer: 0x3f400000,
        },
        recovery: false,
    },
    // END FROZEN R96 CASES
];

fn vec(words: [u32; 3]) -> Vec3 {
    Vec3::from_array(words.map(f32::from_bits))
}

fn word(x: f32) -> u32 {
    if x.is_nan() { NAN } else { x.to_bits() }
}

fn words(v: Vec3) -> [u32; 3] {
    v.to_array().map(word)
}

fn accum(b: &RigidBody) -> Accum {
    Accum {
        force: words(b.force),
        torque: words(b.torque),
        sleeping: b.is_sleeping,
        timer: word(b.sleep_timer),
    }
}

fn unrelated(b: &RigidBody) -> Vec<u32> {
    let ColliderShape::Box { half_extents } = b.shape else {
        panic!("unexpected changed shape");
    };
    let q = b.rotation;
    let mut out = Vec::with_capacity(26);
    for p in [
        b.position,
        b.velocity,
        b.angular_velocity,
        b.inv_inertia_local,
    ] {
        out.extend(words(p));
    }
    out.extend(
        [
            q.w,
            q.x,
            q.y,
            q.z,
            b.inv_mass,
            b.linear_damping,
            b.angular_damping,
            b.material.restitution,
            b.material.friction,
        ]
        .map(word),
    );
    out.extend(words(half_extents));
    out.extend([u32::from(b.is_kinematic), u32::from(b.is_sensor)]);
    out
}

fn expected_unrelated(c: &Case) -> Vec<u32> {
    let mut out = c.position.to_vec();
    out.extend([
        0x3c80_0000,
        0xbd00_0000,
        0x0000_0000,
        0xbc80_0000,
        0x3d00_0000,
        NEG_ZERO,
    ]);
    out.extend(if c.role == Role::Dynamic {
        [0x4040_0000; 3]
    } else {
        [0; 3]
    });
    out.extend([
        0x3f00_0000,
        0xbf00_0000,
        0x3f00_0000,
        0xbf00_0000,
        if c.role == Role::Dynamic {
            0x4000_0000
        } else {
            0
        },
        0x3e00_0000,
        0x3e80_0000,
        0x3e80_0000,
        0x3f00_0000,
    ]);
    out.extend([0x3f80_0000; 3]);
    out.extend([u32::from(c.role == Role::Kinematic), 0]);
    out
}

fn body(c: &Case) -> RigidBody {
    let mut b = RigidBody::try_dynamic(
        vec(c.position),
        ColliderShape::Box {
            half_extents: Vec3::ONE,
        },
        if c.role == Role::Dynamic { 0.5 } else { 0.0 },
    )
    .unwrap();
    b.rotation = Quat::new(0.5, -0.5, 0.5, -0.5);
    b.velocity = Vec3::new(0.015625, -0.03125, 0.0);
    b.angular_velocity = Vec3::new(-0.015625, 0.03125, -0.0);
    b.force = vec(c.before.force);
    b.torque = vec(c.before.torque);
    b.linear_damping = 0.125;
    b.angular_damping = 0.25;
    b.material.restitution = 0.25;
    b.material.friction = 0.5;
    b.is_sleeping = c.before.sleeping;
    b.sleep_timer = f32::from_bits(c.before.timer);
    b.is_kinematic = c.role == Role::Kinematic;
    b
}

// Literal previous public call order, kept in the fixture independently of
// the implementation under test. The dyadic oracle separately checks each
// IEEE binary32 word/class without calling this helper.
fn legacy(mut b: RigidBody, c: &Case) -> RigidBody {
    let value = vec(c.value);
    let point = vec(c.point);
    if b.inv_mass > 0.0 && value.is_finite() {
        match c.method {
            Method::Force => b.force += value,
            Method::Torque => b.torque += value,
            Method::Point if point.is_finite() => {
                let r = point - b.position;
                b.force += value;
                b.torque += r.cross(value);
            }
            Method::Point => return b,
        }
        b.is_sleeping = false;
        b.sleep_timer = 0.0;
    }
    b
}

fn apply(b: &mut RigidBody, c: &Case) {
    let value = vec(c.value);
    match c.method {
        Method::Force => b.apply_force(value),
        Method::Torque => b.apply_torque(value),
        Method::Point => b.apply_force_at_point(value, vec(c.point)),
    }
}

fn check(c: &Case) -> RigidBody {
    let before = body(c);
    let other_before = unrelated(&before);
    assert_eq!(accum(&before), c.before);
    assert_eq!(
        other_before,
        expected_unrelated(c),
        "independent admitted body input {}",
        c.name
    );
    let old = legacy(before, c);
    assert_eq!(accum(&old), c.legacy, "frozen f32 legacy {}", c.name);
    assert_eq!(unrelated(&old), other_before);
    let mut after = before;
    apply(&mut after, c);
    let actual = accum(&after);
    let other_after = unrelated(&after);
    assert_eq!(
        other_after, other_before,
        "unrelated body fields changed {}",
        c.name
    );
    let mut compared = actual;
    // Only a genuinely recovered formerly nonfinite torque component has
    // unspecified zero sign. Previously finite lanes and every rejected
    // call must keep the literal authored signed-zero bits.
    if c.recovery {
        for (i, t) in compared.torque.iter_mut().enumerate() {
            if c.legacy.torque[i] & INF == INF && c.required.torque[i] == 0 && *t == NEG_ZERO {
                *t = 0;
            }
        }
    }
    println!(
        "R96_FORCE_ROW case={} method={:?} role={:?} position={:?} point={:?} value={:?} before={:?} legacy={:?} actual={:?} compared={:?} required={:?} other_before={:?} other_after={:?}",
        c.name,
        c.method,
        c.role,
        c.position,
        c.point,
        c.value,
        c.before,
        c.legacy,
        actual,
        compared,
        c.required,
        other_before,
        other_after,
    );
    assert_eq!(compared, c.required, "R96_FORCE_REQUIRED {}", c.name);
    after
}

fn case(name: &str) -> &Case {
    CASES.iter().find(|c| c.name == name).unwrap()
}

#[test]
fn r96_force_center_force_overflow() {
    check(case("center_force_overflow"));
}
#[test]
fn r96_force_center_torque_overflow() {
    check(case("center_torque_overflow"));
}
#[test]
fn r96_force_wide_arm() {
    check(case("wide_arm"));
}
#[test]
fn r96_force_wide_arm_mirror() {
    check(case("wide_arm_mirror"));
}
#[test]
fn r96_force_cross_cancel() {
    check(case("cross_cancel"));
}
#[test]
fn r96_force_prior_torque_cancel() {
    check(case("prior_torque_cancel"));
}
#[test]
fn r96_force_max_boundary() {
    check(case("max_boundary"));
}
#[test]
fn r96_force_overflow_midpoint() {
    check(case("overflow_midpoint"));
}
#[test]
fn r96_force_uncertified_residual() {
    check(case("uncertified_residual"));
}
#[test]
fn r96_force_force_true_overflow() {
    check(case("force_true_overflow"));
}
#[test]
fn r96_force_wide_zero_force() {
    check(case("wide_zero_force"));
}

fn isolated_world(b: RigidBody) -> PhysicsWorld {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    world.sleep_enabled = false;
    assert_eq!(world.add_body(b).0, 0);
    world
}

fn same_world(a: &PhysicsWorld, b: &PhysicsWorld) {
    assert_eq!(a.bodies().len(), 1);
    assert_eq!(b.bodies().len(), a.bodies().len());
    let actual = &a.bodies()[0];
    let expected = &b.bodies()[0];
    assert_eq!(unrelated(actual), unrelated(expected));
    assert_eq!(accum(actual), accum(expected));
    assert_eq!(a.last_contacts(), b.last_contacts());
    assert_eq!(a.trigger_overlaps(), b.trigger_overlaps());
    assert!(a.last_contacts().is_empty() && a.trigger_overlaps().is_empty());
}

#[test]
fn r96_force_torque_true_overflow() {
    let c = case("torque_true_overflow");
    // The old body is observed and fails the required final assertion in
    // check(); never integrate an actual old nonfinite state.
    let after = check(c);
    let original = body(c);
    assert_eq!(accum(&after), accum(&original));
    let mut actual = isolated_world(after);
    let mut untouched = isolated_world(original);
    actual.step(0.25);
    untouched.step(0.25);
    same_world(&actual, &untouched);
    assert_eq!(unrelated(&actual.bodies()[0]), expected_unrelated(c));
    assert_eq!(accum(&actual.bodies()[0]), c.before);
    println!(
        "R96_FORCE_WORLD case=rejected_step accum={:?} other={:?} contacts=0 triggers=0 control_exact=true",
        accum(&actual.bodies()[0]),
        unrelated(&actual.bodies()[0])
    );
}

#[test]
fn r96_force_retained_ordinary() {
    for name in [
        "ordinary_point",
        "ordinary_force",
        "ordinary_torque",
        "ordinary_finite_lost_arm",
    ] {
        check(case(name));
    }
}

#[test]
fn r96_force_retained_signed_zero() {
    for name in [
        "signed_force",
        "signed_torque",
        "signed_point",
        "zero_point",
    ] {
        check(case(name));
    }
}

#[test]
fn r96_force_retained_fixed_roles() {
    for name in [
        "fixed_force",
        "fixed_torque",
        "fixed_point",
        "kinematic_force",
        "kinematic_torque",
        "kinematic_point",
    ] {
        check(case(name));
    }
}

#[test]
fn r96_force_retained_input_denials() {
    for name in [
        "invalid_force_nan",
        "invalid_force_inf",
        "invalid_torque_inf",
        "invalid_torque_nan",
        "invalid_point_nan",
        "invalid_point_inf",
        "invalid_point_force_nan",
        "invalid_point_force_inf",
    ] {
        check(case(name));
    }
}

#[test]
fn r96_force_retained_world_ordinary_step() {
    let position = Vec3::new(1.0, 2.0, 3.0);
    let mut original = RigidBody::try_dynamic(
        position,
        ColliderShape::Box {
            half_extents: Vec3::ONE,
        },
        0.5,
    )
    .unwrap();
    original.linear_damping = 0.0;
    original.angular_damping = 0.0;
    original.is_sleeping = true;
    original.sleep_timer = 0.75;
    let mut direct = original;
    // Independent manual reference: total F=(1,2,3), torque=0, mass=.5,
    // dt=.25 gives v=(.5,1,1.5) and p=(1.125,2.25,3.375).
    direct.force = Vec3::new(1.0, 2.0, 3.0);
    direct.is_sleeping = false;
    direct.sleep_timer = 0.0;
    let mut actual = isolated_world(original);
    let mut manual = isolated_world(direct);
    let b = actual.body_mut(tria_physics::BodyId(0)).unwrap();
    b.apply_force(Vec3::new(0.5, 1.0, 1.5));
    b.apply_force_at_point(Vec3::new(0.5, 1.0, 1.5), position);
    b.apply_torque(Vec3::ZERO);
    same_world(&actual, &manual);
    actual.step(0.25);
    manual.step(0.25);
    same_world(&actual, &manual);
    let b = &actual.bodies()[0];
    assert_eq!(words(b.position), [0x3f90_0000, 0x4010_0000, 0x4058_0000]);
    assert_eq!(words(b.velocity), [0x3f00_0000, 0x3f80_0000, 0x3fc0_0000]);
    assert_eq!(
        accum(b),
        Accum {
            force: [0; 3],
            torque: [0; 3],
            sleeping: false,
            timer: 0
        }
    );
    println!(
        "R96_FORCE_WORLD case=ordinary_step position={:?} velocity={:?} accum={:?} contacts=0 triggers=0 control_exact=true",
        words(b.position),
        words(b.velocity),
        accum(b)
    );
}
