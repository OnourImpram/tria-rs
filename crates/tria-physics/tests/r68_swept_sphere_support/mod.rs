//! Independent convex-distance certificates for finite closed swept volumes.
#![allow(dead_code)]
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ContactManifold, PhysicsWorld, RigidBody};

#[derive(Clone, Copy)]
enum Basis {
    Identity,
    Cyclic,
}
impl Basis {
    fn rotation(self) -> Quat {
        match self {
            Self::Identity => Quat::IDENTITY,
            Self::Cyclic => Quat::new(0.5, 0.5, 0.5, 0.5),
        }
    }
    fn world(self, [x, y, z]: [f32; 3]) -> Vec3 {
        match self {
            Self::Identity => Vec3::new(x, y, z),
            // Exact 120-degree cyclic axis permutation: local X -> world Y.
            Self::Cyclic => Vec3::new(z, x, y),
        }
    }
    fn local(self, [x, y, z]: [f64; 3]) -> [f64; 3] {
        match self {
            Self::Identity => [x, y, z],
            Self::Cyclic => [y, z, x],
        }
    }
}
#[derive(Clone, Copy)]
enum Geometry {
    Sphere(f32),
    Box([f32; 3], Basis),
    Capsule(f32, f32, Basis),
}
impl Geometry {
    fn basis(self) -> Basis {
        match self {
            Self::Sphere(_) => Basis::Identity,
            Self::Box(_, basis) | Self::Capsule(_, _, basis) => basis,
        }
    }
    fn label(self) -> &'static str {
        match self {
            Self::Sphere(_) => "sphere",
            Self::Box(..) => "box",
            Self::Capsule(..) => "capsule",
        }
    }
    fn body(self, position: Vec3) -> RigidBody {
        let mut body = match self {
            Self::Sphere(r) => RigidBody::static_sphere(position, r),
            Self::Box(h, _) => RigidBody::static_box(position, Vec3::from_array(h)),
            Self::Capsule(r, h, _) => RigidBody::dynamic_capsule(position, r, h, 0.0),
        };
        body.rotation = self.basis().rotation();
        body
    }
    // Point-to-AABB exterior distance. A sphere uses a point core, a
    // capsule uses a closed Y-axis segment core. No engine query used.
    fn core(self) -> ([f64; 3], f64) {
        match self {
            Self::Sphere(r) => ([0.; 3], f64::from(r)),
            Self::Box(h, _) => (h.map(f64::from), 0.),
            Self::Capsule(r, h, _) => ([0., f64::from(h), 0.], f64::from(r)),
        }
    }
}
#[derive(Clone, Copy)]
pub struct Case {
    pub name: &'static str,
    geometry: Geometry,
    local_start: [f32; 3],
    local_end: [f32; 3],
    center: [f32; 3],
    pub radius: f32,
    // Hand-authored exact minimizing t=n/d; a separate Fraction proof
    // verifies the global minimum and both endpoint orders independently.
    witness: [u32; 2],
    pub expected: bool,
}
const fn case(
    name: &'static str,
    geometry: Geometry,
    local_start: [f32; 3],
    local_end: [f32; 3],
    radius: f32,
    witness: [u32; 2],
    expected: bool,
) -> Case {
    Case {
        name,
        geometry,
        local_start,
        local_end,
        center: [0.; 3],
        radius,
        witness,
        expected,
    }
}
const fn next(v: f32) -> f32 {
    f32::from_bits(v.to_bits() + 1)
}
const fn prev(v: f32) -> f32 {
    f32::from_bits(v.to_bits() - 1)
}
const BOX: Geometry = Geometry::Box([1.; 3], Basis::Identity);
const SPHERE: Geometry = Geometry::Sphere(0.5);
const CAP: Geometry = Geometry::Capsule(0.5, 1., Basis::Identity);
const ZERO_CAP: Geometry = Geometry::Capsule(0.5, 0., Basis::Identity);
const ROT_BOX: Geometry = Geometry::Box([1., 0.5, 0.25], Basis::Cyclic);
const ROT_CAP: Geometry = Geometry::Capsule(0.5, 1., Basis::Cyclic);

pub const CASES: [Case; 24] = [
    case(
        "box-edge-crossing",
        BOX,
        [-3., 1.25, 1.25],
        [3., 1.25, 1.25],
        0.5,
        [1, 2],
        true,
    ),
    case(
        "box-inflated-corner-miss",
        BOX,
        [-3., 1.375, 1.375],
        [3., 1.375, 1.375],
        0.5,
        [1, 2],
        false,
    ),
    case(
        "box-interior-minimizer",
        BOX,
        [2., 1.5, 0.],
        [1.5, 2., 0.],
        17. / 16.,
        [1, 2],
        true,
    ),
    case(
        "box-interior-minimizer-miss",
        BOX,
        [2., 1.5, 0.],
        [1.5, 2., 0.],
        1.,
        [1, 2],
        false,
    ),
    case(
        "box-edge-tangent",
        BOX,
        [-3., 1.375, 1.5],
        [3., 1.375, 1.5],
        0.625,
        [1, 2],
        true,
    ),
    case(
        "box-edge-ulp-in",
        BOX,
        [-3., prev(1.375), 1.5],
        [3., prev(1.375), 1.5],
        0.625,
        [1, 2],
        true,
    ),
    case(
        "box-edge-ulp-out",
        BOX,
        [-3., next(1.375), 1.5],
        [3., next(1.375), 1.5],
        0.625,
        [1, 2],
        false,
    ),
    case(
        "box-end-tangent",
        BOX,
        [-3., 0., 0.],
        [-1.5, 0., 0.],
        0.5,
        [1, 1],
        true,
    ),
    case(
        "box-end-ulp-out",
        BOX,
        [-3., 0., 0.],
        [-next(1.5), 0., 0.],
        0.5,
        [1, 1],
        false,
    ),
    case(
        "point-box-through",
        BOX,
        [-3., 0., 0.],
        [3., 0., 0.],
        0.,
        [1, 2],
        true,
    ),
    case(
        "point-box-face",
        BOX,
        [-3., 1., 0.],
        [3., 1., 0.],
        0.,
        [1, 2],
        true,
    ),
    case(
        "point-box-ulp-out",
        BOX,
        [-3., next(1.), 0.],
        [3., next(1.), 0.],
        0.,
        [1, 2],
        false,
    ),
    case(
        "sphere-tangent",
        SPHERE,
        [-3., 0.75, 0.],
        [3., 0.75, 0.],
        0.25,
        [1, 2],
        true,
    ),
    case(
        "sphere-ulp-out",
        SPHERE,
        [-3., next(0.75), 0.],
        [3., next(0.75), 0.],
        0.25,
        [1, 2],
        false,
    ),
    case(
        "sphere-rational-tangent",
        SPHERE,
        [0., 1.25, 0.],
        [-3., -2.75, 0.],
        0.25,
        [1, 5],
        true,
    ),
    case(
        "sphere-initial-inside",
        SPHERE,
        [0., 0., 0.],
        [2., 0., 0.],
        0.,
        [0, 1],
        true,
    ),
    case(
        "capsule-cylinder-tangent",
        CAP,
        [-3., 0., 0.75],
        [3., 0., 0.75],
        0.25,
        [1, 2],
        true,
    ),
    case(
        "capsule-cap-tangent",
        CAP,
        [-3., 1.375, 0.5],
        [3., 1.375, 0.5],
        0.125,
        [1, 2],
        true,
    ),
    case(
        "capsule-cap-ulp-out",
        CAP,
        [-3., next(1.375), 0.5],
        [3., next(1.375), 0.5],
        0.125,
        [1, 2],
        false,
    ),
    case(
        "zero-height-capsule-tangent",
        ZERO_CAP,
        [-3., 0.75, 0.],
        [3., 0.75, 0.],
        0.25,
        [1, 2],
        true,
    ),
    Case {
        center: [8., -4., 2.],
        ..case(
            "rotated-translated-box-hit",
            ROT_BOX,
            [-3., 0.75, 0.5],
            [3., 0.75, 0.5],
            0.5,
            [1, 2],
            true,
        )
    },
    Case {
        center: [8., -4., 2.],
        ..case(
            "rotated-translated-box-miss",
            ROT_BOX,
            [-3., 0.875, 0.625],
            [3., 0.875, 0.625],
            0.5,
            [1, 2],
            false,
        )
    },
    Case {
        center: [-8., 4., -2.],
        ..case(
            "rotated-translated-capsule-hit",
            ROT_CAP,
            [-3., 1.25, 0.5],
            [3., 1.25, 0.5],
            0.125,
            [1, 2],
            true,
        )
    },
    Case {
        center: [-8., 4., -2.],
        ..case(
            "rotated-translated-capsule-miss",
            ROT_CAP,
            [-3., 1.5, 0.5],
            [3., 1.5, 0.5],
            0.125,
            [1, 2],
            false,
        )
    },
];

impl Case {
    pub fn body(self) -> RigidBody {
        self.geometry.body(Vec3::from_array(self.center))
    }
    pub fn path(self) -> (Vec3, Vec3) {
        let center = Vec3::from_array(self.center);
        let b = self.geometry.basis();
        (
            center + b.world(self.local_start),
            center + b.world(self.local_end),
        )
    }
    pub fn assert_reference(self) {
        let center = self.center.map(f64::from);
        let basis = self.geometry.basis();
        let (start, end) = self.path();
        let local = |p: Vec3| {
            let v = p.to_array().map(f64::from);
            basis.local(std::array::from_fn(|i| v[i] - center[i]))
        };
        let s = local(start);
        let e = local(end);
        assert_eq!(s, self.local_start.map(f64::from));
        assert_eq!(e, self.local_end.map(f64::from));
        let (half, dilation) = self.geometry.core();
        let [n, d] = self.witness.map(f64::from);
        assert!(d > 0. && (0.0..=d).contains(&n));
        // Convex differentiable squared distance to the axis-aligned
        // solid core. Scale by denominator *before* division, so the
        // rational 1/5 stationary point is exact on this dyadic input.
        // A zero derivative in the interior or the inward derivative
        // sign at an endpoint certifies a global minimum. This is a
        // certificate at an independently chosen point, not a search.
        let q: [f64; 3] = std::array::from_fn(|i| (d - n) * s[i] + n * e[i]);
        let excess: [f64; 3] =
            std::array::from_fn(|i| q[i] - q[i].clamp(-d * half[i], d * half[i]));
        let derivative = (0..3).map(|i| excess[i] * (e[i] - s[i])).sum::<f64>();
        assert!(
            if n == 0. {
                derivative >= 0.
            } else if n == d {
                derivative <= 0.
            } else {
                derivative == 0.
            },
            "{}",
            self.name
        );
        let distance2 = excess.into_iter().map(|v| v * v).sum::<f64>();
        let limit = (f64::from(self.radius) + dilation) * d;
        assert_eq!(distance2 <= limit * limit, self.expected, "{}", self.name);
    }
    pub fn emit(self, phase: &str) {
        println!(
            "R68_SWEEP_{phase} case={} shape={} overlap={} witness={}/{} analytic=exact",
            self.name,
            self.geometry.label(),
            self.expected,
            self.witness[0],
            self.witness[1]
        );
    }
}
#[derive(Debug, PartialEq)]
pub struct Snapshot {
    bodies: Vec<RigidBody>,
    contacts: Vec<ContactManifold>,
    triggers: Vec<(BodyId, BodyId)>,
    accumulator_bits: u32,
}
pub fn snapshot(world: &PhysicsWorld) -> Snapshot {
    Snapshot {
        bodies: world.bodies().to_vec(),
        contacts: world.last_contacts().to_vec(),
        triggers: world.trigger_overlaps().to_vec(),
        accumulator_bits: world.accumulator().to_bits(),
    }
}
pub fn stepped_world() -> (PhysicsWorld, BodyId, BodyId) {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let sensor = world.add_body(RigidBody::sensor_sphere(Vec3::ZERO, 1.));
    let actor = world.add_body(RigidBody::dynamic_sphere(Vec3::X * 0.5, 0.25, 1.));
    let fixed = world.add_body(RigidBody::static_sphere(Vec3::X * 8., 0.5));
    let solid = world.add_body(RigidBody::dynamic_sphere(Vec3::X * 8.75, 0.5, 1.));
    assert_eq!(world.step_fixed(3. / 128., 1. / 64., 4), 1);
    assert_eq!(world.accumulator().to_bits(), (1.0_f32 / 128.).to_bits());
    assert_eq!(world.trigger_overlaps(), &[(sensor, actor)]);
    assert!(
        world
            .last_contacts()
            .iter()
            .any(|c| (c.body_a, c.body_b) == (fixed, solid)
                || (c.body_a, c.body_b) == (solid, fixed))
    );
    (world, sensor, actor)
}
