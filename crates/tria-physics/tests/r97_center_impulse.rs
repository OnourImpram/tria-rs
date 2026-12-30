//! R97 center impulse transaction and certified finite recovery.
//! Frozen independent represented binary32 inputs, literal legacy order, and
//! exact dyadic policy. No general integration or other-engine parity claim.
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ColliderShape, PhysicsWorld, RigidBody};

const NAN: u32 = 0x7fc0_0000;
const INF: u32 = 0x7f80_0000;
const NEG_ZERO: u32 = 0x8000_0000;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Role {
    Dynamic,
    Fixed,
    Kinematic,
    Sensor,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct State {
    velocity: [u32; 3],
    sleeping: bool,
    timer: u32,
}

#[derive(Clone, Copy, Debug)]
struct Case {
    name: &'static str,
    role: Role,
    constructor_mass: u32,
    constructor_inv_mass: u32,
    inv_mass: u32,
    inv_inertia: u32,
    unrelated_nonfinite: bool,
    impulse: [u32; 3],
    before: State,
    legacy: State,
    required: State,
}

const CASES: &[Case] = &[
    // BEGIN FROZEN R97 CASES
    Case {
        name: "recover_plus",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x40000000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0x7f000000, 0x32800000, 0x80000000],
        before: State {
            velocity: [0xff000000, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x7f800000, 0x3f800000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0x7f000000, 0x3f800000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
    },
    Case {
        name: "recover_minus",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x40000000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0xff000000, 0x32800000, 0x80000000],
        before: State {
            velocity: [0x7f000000, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0xff800000, 0x3f800000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0xff000000, 0x3f800000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
    },
    Case {
        name: "max_plus",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x40000000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0x7f000000, 0x32800000, 0x80000000],
        before: State {
            velocity: [0xf3800000, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x7f800000, 0x3f800000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0x7f7fffff, 0x3f800000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
    },
    Case {
        name: "max_minus",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x40000000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0xff000000, 0x32800000, 0x80000000],
        before: State {
            velocity: [0x73800000, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0xff800000, 0x3f800000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0xff7fffff, 0x3f800000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
    },
    Case {
        name: "midpoint_plus",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x40000000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0x7f000000, 0x3f000000, 0x80000000],
        before: State {
            velocity: [0xf3000000, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x7f800000, 0x40000000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0xf3000000, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
    },
    Case {
        name: "midpoint_minus",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x40000000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0xff000000, 0x3f000000, 0x80000000],
        before: State {
            velocity: [0x73000000, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0xff800000, 0x40000000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0x73000000, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
    },
    Case {
        name: "uncertified_plus",
        role: Role::Dynamic,
        constructor_mass: 0x3f780000,
        constructor_inv_mass: 0x3f842108,
        inv_mass: 0x3f842108,
        inv_inertia: 0x3fc6318d,
        unrelated_nonfinite: false,
        impulse: [0x7f780000, 0x3f000000, 0x80000000],
        before: State {
            velocity: [0x80000001, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x7f800000, 0x3fc21084, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0x80000001, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
    },
    Case {
        name: "uncertified_minus",
        role: Role::Dynamic,
        constructor_mass: 0x3f780000,
        constructor_inv_mass: 0x3f842108,
        inv_mass: 0x3f842108,
        inv_inertia: 0x3fc6318d,
        unrelated_nonfinite: false,
        impulse: [0xff780000, 0x3f000000, 0x80000000],
        before: State {
            velocity: [0x00000001, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0xff800000, 0x3fc21084, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0x00000001, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
    },
    Case {
        name: "product_overflow",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x40000000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0x7f000000, 0x3f000000, 0x80000000],
        before: State {
            velocity: [0x00000000, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x7f800000, 0x40000000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0x00000000, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
    },
    Case {
        name: "sum_overflow",
        role: Role::Dynamic,
        constructor_mass: 0x3f800000,
        constructor_inv_mass: 0x3f800000,
        inv_mass: 0x3f800000,
        inv_inertia: 0x3fc00000,
        unrelated_nonfinite: false,
        impulse: [0x7f000000, 0x3f000000, 0x80000000],
        before: State {
            velocity: [0x7f000000, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x7f800000, 0x3fc00000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0x7f000000, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
    },
    Case {
        name: "invalid_inverse_mass",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x7f800000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0x3f800000, 0x3f000000, 0x80000000],
        before: State {
            velocity: [0x3f000000, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x7f800000, 0x7f800000, 0x7fc00000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0x3f000000, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
    },
    Case {
        name: "invalid_prior_linear",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x40000000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0x3e800000, 0x3f000000, 0x80000000],
        before: State {
            velocity: [0x7f800000, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x7f800000, 0x40000000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0x7f800000, 0x3f800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
    },
    Case {
        name: "ordinary",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x40000000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0x3e800000, 0x3f000000, 0xbf800000],
        before: State {
            velocity: [0x3f000000, 0xbf800000, 0x40000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x3f800000, 0x00000000, 0x00000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0x3f800000, 0x00000000, 0x00000000],
            sleeping: false,
            timer: 0x00000000,
        },
    },
    Case {
        name: "signed_zero",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x40000000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0x80000000, 0x80000000, 0x00000000],
        before: State {
            velocity: [0x80000000, 0x00000000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x80000000, 0x00000000, 0x00000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0x80000000, 0x00000000, 0x00000000],
            sleeping: false,
            timer: 0x00000000,
        },
    },
    Case {
        name: "rounded_lost",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x40000000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0x32800000, 0xb2800000, 0x80000000],
        before: State {
            velocity: [0x3f800000, 0xbf800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x3f800000, 0xbf800000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0x3f800000, 0xbf800000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
    },
    Case {
        name: "subnormal",
        role: Role::Dynamic,
        constructor_mass: 0x3f800000,
        constructor_inv_mass: 0x3f800000,
        inv_mass: 0x3f800000,
        inv_inertia: 0x3fc00000,
        unrelated_nonfinite: false,
        impulse: [0x00000001, 0x80000001, 0x80000000],
        before: State {
            velocity: [0x00000001, 0x80000001, 0x00000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x00000002, 0x80000002, 0x00000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0x00000002, 0x80000002, 0x00000000],
            sleeping: false,
            timer: 0x00000000,
        },
    },
    Case {
        name: "zero_wakes",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x40000000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0x00000000, 0x00000000, 0x80000000],
        before: State {
            velocity: [0x3f800000, 0xc0000000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x3f800000, 0xc0000000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0x3f800000, 0xc0000000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
    },
    Case {
        name: "awake_timer",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x40000000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0x3e800000, 0x3f000000, 0x3f400000],
        before: State {
            velocity: [0x00000000, 0x00000000, 0x00000000],
            sleeping: false,
            timer: 0x3e000000,
        },
        legacy: State {
            velocity: [0x3f000000, 0x3f800000, 0x3fc00000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0x3f000000, 0x3f800000, 0x3fc00000],
            sleeping: false,
            timer: 0x00000000,
        },
    },
    Case {
        name: "fixed",
        role: Role::Fixed,
        constructor_mass: 0x00000000,
        constructor_inv_mass: 0x00000000,
        inv_mass: 0x00000000,
        inv_inertia: 0x00000000,
        unrelated_nonfinite: false,
        impulse: [0x7f000000, 0x3f800000, 0x80000000],
        before: State {
            velocity: [0x3f000000, 0xbf800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x3f000000, 0xbf800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: State {
            velocity: [0x3f000000, 0xbf800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
    },
    Case {
        name: "kinematic",
        role: Role::Kinematic,
        constructor_mass: 0x00000000,
        constructor_inv_mass: 0x00000000,
        inv_mass: 0x00000000,
        inv_inertia: 0x00000000,
        unrelated_nonfinite: false,
        impulse: [0x7f000000, 0x3f800000, 0x80000000],
        before: State {
            velocity: [0x3f000000, 0xbf800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x3f000000, 0xbf800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: State {
            velocity: [0x3f000000, 0xbf800000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
    },
    Case {
        name: "negative_mass_field",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0xbf800000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0x3f800000, 0x3f000000, 0x80000000],
        before: State {
            velocity: [0x3f800000, 0x00000000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x3f800000, 0x00000000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: State {
            velocity: [0x3f800000, 0x00000000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
    },
    Case {
        name: "nan_mass_field",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x7fc00000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0x3f800000, 0x3f000000, 0x80000000],
        before: State {
            velocity: [0x3f800000, 0x00000000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x3f800000, 0x00000000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: State {
            velocity: [0x3f800000, 0x00000000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
    },
    Case {
        name: "nan_impulse",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x40000000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0x7fc00000, 0x3f000000, 0x80000000],
        before: State {
            velocity: [0x3f800000, 0x00000000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x3f800000, 0x00000000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: State {
            velocity: [0x3f800000, 0x00000000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
    },
    Case {
        name: "inf_impulse",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x40000000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0x7f800000, 0x3f000000, 0x80000000],
        before: State {
            velocity: [0x3f800000, 0x00000000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x3f800000, 0x00000000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        required: State {
            velocity: [0x3f800000, 0x00000000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
    },
    Case {
        name: "unrelated_invalid_public_bits",
        role: Role::Dynamic,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x40000000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: true,
        impulse: [0x3e800000, 0x3f000000, 0x80000000],
        before: State {
            velocity: [0x00000000, 0x00000000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x3f000000, 0x3f800000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0x3f000000, 0x3f800000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
    },
    Case {
        name: "sensor",
        role: Role::Sensor,
        constructor_mass: 0x3f000000,
        constructor_inv_mass: 0x40000000,
        inv_mass: 0x40000000,
        inv_inertia: 0x40400000,
        unrelated_nonfinite: false,
        impulse: [0x3e800000, 0x3f000000, 0x80000000],
        before: State {
            velocity: [0x00000000, 0x00000000, 0x80000000],
            sleeping: true,
            timer: 0x3f400000,
        },
        legacy: State {
            velocity: [0x3f000000, 0x3f800000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
        required: State {
            velocity: [0x3f000000, 0x3f800000, 0x80000000],
            sleeping: false,
            timer: 0x00000000,
        },
    },
    // END FROZEN R97 CASES
];

fn vec(words: [u32; 3]) -> Vec3 {
    Vec3::from_array(words.map(f32::from_bits))
}

fn raw_words(v: Vec3) -> [u32; 3] {
    v.to_array().map(f32::to_bits)
}

fn observed_word(x: f32) -> u32 {
    if x.is_nan() { NAN } else { x.to_bits() }
}

fn state(b: &RigidBody) -> State {
    State {
        velocity: b.velocity.to_array().map(observed_word),
        sleeping: b.is_sleeping,
        timer: observed_word(b.sleep_timer),
    }
}

// All public fields other than the touched velocity/sleep/timer, with literal
// raw bits even for deliberately unrelated authored nonfinite words.
fn untouched(b: &RigidBody) -> Vec<u32> {
    let ColliderShape::Box { half_extents } = b.shape else {
        panic!("unexpected changed shape");
    };
    let q = b.rotation;
    let mut out = Vec::with_capacity(29);
    out.extend(raw_words(b.position));
    out.extend([q.w, q.x, q.y, q.z].map(f32::to_bits));
    for v in [b.angular_velocity, b.force, b.torque] {
        out.extend(raw_words(v));
    }
    out.push(b.inv_mass.to_bits());
    out.extend(raw_words(b.inv_inertia_local));
    out.extend([b.linear_damping, b.angular_damping].map(f32::to_bits));
    out.extend([u32::from(b.is_kinematic), u32::from(b.is_sensor)]);
    out.extend(raw_words(half_extents));
    out.extend([b.material.restitution, b.material.friction].map(f32::to_bits));
    out
}

fn expected_untouched(c: &Case) -> Vec<u32> {
    let mut out = vec![
        if c.unrelated_nonfinite {
            INF
        } else {
            0x3f80_0000
        },
        0xc000_0000,
        0x4040_0000,
        0x3f00_0000,
        0xbf00_0000,
        0x3f00_0000,
        0xbf00_0000,
        0xbe00_0000,
        if c.unrelated_nonfinite {
            NAN
        } else {
            0x3e80_0000
        },
        NEG_ZERO,
        0x3f00_0000,
        0xbe80_0000,
        NEG_ZERO,
        0xbf00_0000,
        0x3f40_0000,
        0x3e00_0000,
        c.inv_mass,
    ];
    out.extend([c.inv_inertia; 3]);
    out.extend([
        0x3e00_0000,
        0x3e80_0000,
        u32::from(c.role == Role::Kinematic),
        u32::from(c.role == Role::Sensor),
        0x3f80_0000,
        0x3f80_0000,
        0x3f80_0000,
        0x3e80_0000,
        0x3f00_0000,
    ]);
    out
}

fn body(c: &Case) -> RigidBody {
    let mut b = RigidBody::try_dynamic(
        Vec3::new(1.0, -2.0, 3.0),
        ColliderShape::Box {
            half_extents: Vec3::ONE,
        },
        f32::from_bits(c.constructor_mass),
    )
    .unwrap();
    assert_eq!(b.inv_mass.to_bits(), c.constructor_inv_mass);
    assert_eq!(raw_words(b.inv_inertia_local), [c.inv_inertia; 3]);
    b.inv_mass = f32::from_bits(c.inv_mass);
    b.rotation = Quat::new(0.5, -0.5, 0.5, -0.5);
    b.velocity = vec(c.before.velocity);
    b.angular_velocity = Vec3::new(-0.125, 0.25, -0.0);
    b.force = Vec3::new(0.5, -0.25, -0.0);
    b.torque = Vec3::new(-0.5, 0.75, 0.125);
    b.linear_damping = 0.125;
    b.angular_damping = 0.25;
    b.material.restitution = 0.25;
    b.material.friction = 0.5;
    b.is_sleeping = c.before.sleeping;
    b.sleep_timer = f32::from_bits(c.before.timer);
    b.is_kinematic = c.role == Role::Kinematic;
    b.is_sensor = c.role == Role::Sensor;
    if c.unrelated_nonfinite {
        b.position.x = f32::INFINITY;
        b.angular_velocity.y = f32::from_bits(NAN);
    }
    b
}

// Exact old public operation order, independent of the implementation under
// test. The separate dyadic oracle verifies all frozen expected words.
fn legacy(mut b: RigidBody, impulse: Vec3) -> RigidBody {
    if b.inv_mass > 0.0 && impulse.is_finite() {
        b.velocity += impulse * b.inv_mass;
        b.is_sleeping = false;
        b.sleep_timer = 0.0;
    }
    b
}

fn check(c: &Case) {
    let before = body(c);
    let other_before = untouched(&before);
    assert_eq!(
        other_before,
        expected_untouched(c),
        "authored unrelated {}",
        c.name
    );
    assert_eq!(state(&before), c.before, "authored touched {}", c.name);
    assert_eq!(raw_words(before.velocity), c.before.velocity);
    let old = legacy(before, vec(c.impulse));
    assert_eq!(state(&old), c.legacy, "frozen legacy {}", c.name);
    assert_eq!(untouched(&old), other_before);
    let mut after = before;
    after.apply_impulse(vec(c.impulse));
    let actual = state(&after);
    let other_after = untouched(&after);
    assert_eq!(other_after, other_before, "unrelated changed {}", c.name);
    println!(
        "R97_IMPULSE_ROW case={} role={:?} constructor_mass={} constructor_inv_mass={} inv_mass={} impulse={:?} before={:?} legacy={:?} actual={:?} required={:?} other_before={:?} other_after={:?}",
        c.name,
        c.role,
        c.constructor_mass,
        c.constructor_inv_mass,
        c.inv_mass,
        c.impulse,
        c.before,
        c.legacy,
        actual,
        c.required,
        other_before,
        other_after,
    );
    assert_eq!(actual, c.required, "R97_IMPULSE_REQUIRED {}", c.name);
    // No normalization of zero signs or accepted finite siblings; rejected
    // authored bits remain literal, not merely equivalent float values.
    assert_eq!(raw_words(after.velocity), c.required.velocity);
    assert_eq!(after.sleep_timer.to_bits(), c.required.timer);
}

fn case(name: &str) -> &Case {
    CASES.iter().find(|c| c.name == name).unwrap()
}

fn world_body() -> RigidBody {
    let mut b = RigidBody::try_dynamic(
        Vec3::new(1.0, 2.0, 3.0),
        ColliderShape::Box {
            half_extents: Vec3::ONE,
        },
        0.5,
    )
    .unwrap();
    b.linear_damping = 0.0;
    b.angular_damping = 0.0;
    b.is_sleeping = true;
    b.sleep_timer = 0.75;
    b
}

fn isolated_world(b: RigidBody) -> PhysicsWorld {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    world.sleep_enabled = false;
    assert_eq!(world.add_body(b), BodyId(0));
    world
}

fn no_contacts(w: &PhysicsWorld) {
    assert_eq!(w.bodies().len(), 1);
    assert!(w.last_contacts().is_empty() && w.trigger_overlaps().is_empty());
}

#[test]
fn r97_impulse_rejected_world() {
    let original = world_body();
    let impulse = vec([0x7f00_0000, 0, 0]);
    let old = legacy(original, impulse);
    let old_expected = State {
        velocity: [INF, 0, 0],
        sleeping: false,
        timer: 0,
    };
    let required = State {
        velocity: [0; 3],
        sleeping: true,
        timer: 0x3f40_0000,
    };
    assert_eq!(state(&original), required);
    assert_eq!(state(&old), old_expected);
    assert_eq!(untouched(&old), untouched(&original));
    let mut world = isolated_world(original);
    world.body_mut(BodyId(0)).unwrap().apply_impulse(impulse);
    let actual = *world.body(BodyId(0)).unwrap();
    println!(
        "R97_IMPULSE_WORLD_BEFORE case=rejected_step impulse={:?} before={:?} legacy={:?} actual={:?} required={:?} other_before={:?} other_after={:?}",
        raw_words(impulse),
        state(&original),
        state(&old),
        state(&actual),
        required,
        untouched(&original),
        untouched(&actual),
    );
    assert_eq!(untouched(&actual), untouched(&original));
    assert_eq!(
        state(&actual),
        required,
        "R97_IMPULSE_REQUIRED rejected_world"
    );
    // Old failure stops before stepping a nonfinite legacy result. The
    // corrected path must retain the exact sleeper and no contacts.
    let mut control = isolated_world(original);
    world.step(0.25);
    control.step(0.25);
    no_contacts(&world);
    no_contacts(&control);
    let after = world.body(BodyId(0)).unwrap();
    let expected = control.body(BodyId(0)).unwrap();
    assert_eq!(state(after), required);
    assert_eq!(raw_words(after.velocity), [0; 3]);
    assert_eq!(state(after), state(expected));
    assert_eq!(untouched(after), untouched(expected));
    assert_eq!(untouched(after), untouched(&original));
    println!(
        "R97_IMPULSE_WORLD_AFTER case=rejected_step state={:?} other={:?} contacts=0 triggers=0 control_exact=true",
        state(after),
        untouched(after),
    );
}

#[test]
fn r97_impulse_retained_ordinary() {
    for name in [
        "ordinary",
        "signed_zero",
        "rounded_lost",
        "subnormal",
        "zero_wakes",
        "awake_timer",
    ] {
        check(case(name));
    }
}

#[test]
fn r97_impulse_retained_roles() {
    for name in [
        "fixed",
        "kinematic",
        "negative_mass_field",
        "nan_mass_field",
        "nan_impulse",
        "inf_impulse",
        "unrelated_invalid_public_bits",
        "sensor",
    ] {
        check(case(name));
    }
}

#[test]
fn r97_impulse_retained_world_ordinary() {
    let original = world_body();
    let impulse = Vec3::new(0.25, 0.5, 0.75);
    let expected_velocity = [0x3f00_0000, 0x3f80_0000, 0x3fc0_0000];
    let expected_position = [0x3f90_0000, 0x4010_0000, 0x4058_0000];
    let required = State {
        velocity: expected_velocity,
        sleeping: false,
        timer: 0,
    };
    let old = legacy(original, impulse);
    assert_eq!(state(&old), required);
    let mut point = original;
    point.apply_impulse_at_point(impulse, original.position);
    assert_eq!(state(&point), required);
    assert_eq!(raw_words(point.velocity), expected_velocity);
    assert_eq!(untouched(&point), untouched(&original));

    let mut world = isolated_world(original);
    world.body_mut(BodyId(0)).unwrap().apply_impulse(impulse);
    let actual = world.body(BodyId(0)).unwrap();
    assert_eq!(state(actual), required);
    assert_eq!(raw_words(actual.velocity), expected_velocity);
    assert_eq!(untouched(actual), untouched(&original));

    let mut manual = original;
    manual.velocity = vec(expected_velocity);
    manual.is_sleeping = false;
    manual.sleep_timer = 0.0;
    let mut control = isolated_world(manual);
    world.step(0.25);
    control.step(0.25);
    no_contacts(&world);
    no_contacts(&control);
    let after = world.body(BodyId(0)).unwrap();
    let expected = control.body(BodyId(0)).unwrap();
    assert_eq!(state(after), required);
    assert_eq!(raw_words(after.position), expected_position);
    assert_eq!(state(after), state(expected));
    assert_eq!(untouched(after), untouched(expected));
    assert_eq!(raw_words(after.angular_velocity), [0; 3]);
    println!(
        "R97_IMPULSE_WORLD_ORDINARY case=ordinary_step impulse={:?} velocity={:?} position={:?} point={:?} state={:?} other={:?} contacts=0 triggers=0 control_exact=true",
        raw_words(impulse),
        raw_words(after.velocity),
        raw_words(after.position),
        state(&point),
        state(after),
        untouched(after),
    );
}

#[test]
fn r97_impulse_recover_plus() {
    check(case("recover_plus"));
}

#[test]
fn r97_impulse_recover_minus() {
    check(case("recover_minus"));
}

#[test]
fn r97_impulse_max_plus() {
    check(case("max_plus"));
}

#[test]
fn r97_impulse_max_minus() {
    check(case("max_minus"));
}

#[test]
fn r97_impulse_midpoint_plus() {
    check(case("midpoint_plus"));
}

#[test]
fn r97_impulse_midpoint_minus() {
    check(case("midpoint_minus"));
}

#[test]
fn r97_impulse_uncertified_plus() {
    check(case("uncertified_plus"));
}

#[test]
fn r97_impulse_uncertified_minus() {
    check(case("uncertified_minus"));
}

#[test]
fn r97_impulse_product_overflow() {
    check(case("product_overflow"));
}

#[test]
fn r97_impulse_sum_overflow() {
    check(case("sum_overflow"));
}

#[test]
fn r97_impulse_invalid_inverse_mass() {
    check(case("invalid_inverse_mass"));
}

#[test]
fn r97_impulse_invalid_prior_linear() {
    check(case("invalid_prior_linear"));
}
