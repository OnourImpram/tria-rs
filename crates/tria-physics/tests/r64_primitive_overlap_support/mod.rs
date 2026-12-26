//! Independent closed-volume sphere proximity witnesses, not contact/CCD logic.
use tria_geometry::Aabb;
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ContactManifold, PhysicsWorld, RigidBody};

#[derive(Clone, Copy)]
enum Basis {
    Identity,
    Cyclic,
    Oblique,
}

impl Basis {
    fn quaternion(self) -> Quat {
        match self {
            Self::Identity => Quat::IDENTITY,
            // Exactly represented 120-degree cyclic axis permutation.
            Self::Cyclic => Quat::new(0.5, 0.5, 0.5, 0.5),
            Self::Oblique => Quat::from_axis_angle(Vec3::Z, core::f32::consts::FRAC_PI_4).unwrap(),
        }
    }

    fn reference_local(self, [x, y, z]: [f64; 3]) -> [f64; 3] {
        match self {
            Self::Identity => [x, y, z],
            // Local X -> world Y, local Y -> world Z, local Z -> world X.
            Self::Cyclic => [y, z, x],
            // Independent ideal 45-degree basis; oblique cases have a
            // strict margin, not a fragile exact-tangent comparison.
            Self::Oblique => {
                let s = core::f64::consts::FRAC_1_SQRT_2;
                [(x + y) * s, (y - x) * s, z]
            }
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
    fn label(self) -> &'static str {
        match self {
            Self::Sphere(_) => "sphere",
            Self::Box(..) => "box",
            Self::Capsule(..) => "capsule",
        }
    }

    fn body(self, position: Vec3) -> RigidBody {
        match self {
            Self::Sphere(radius) => RigidBody::static_sphere(position, radius),
            Self::Box(h, basis) => {
                let mut body = RigidBody::static_box(position, vec(h));
                body.rotation = basis.quaternion();
                body
            }
            Self::Capsule(radius, half, basis) => {
                let mut body = RigidBody::dynamic_capsule(position, radius, half, 0.0);
                body.rotation = basis.quaternion();
                body
            }
        }
    }

    // Independent geometric oracle: distance to sphere center, clamped
    // solid box, or closed central capsule segment. No engine collision,
    // raycast, AABB or quaternion inverse is used to compute this result.
    fn reference(self, delta: [f64; 3], radius: f32) -> (f64, f64) {
        let r = f64::from(radius);
        let square = |a: [f64; 3]| a.into_iter().map(|x| x * x).sum::<f64>();
        match self {
            Self::Sphere(body_radius) => (square(delta), (r + f64::from(body_radius)).powi(2)),
            Self::Box(half, basis) => {
                let local = basis.reference_local(delta);
                let outside =
                    core::array::from_fn(|i| (local[i].abs() - f64::from(half[i])).max(0.0));
                (square(outside), r * r)
            }
            Self::Capsule(body_radius, half, basis) => {
                let [x, y, z] = basis.reference_local(delta);
                let excess = (y.abs() - f64::from(half)).max(0.0);
                (square([x, excess, z]), (r + f64::from(body_radius)).powi(2))
            }
        }
    }

    fn oblique(self) -> bool {
        matches!(
            self,
            Self::Box(_, Basis::Oblique) | Self::Capsule(_, _, Basis::Oblique)
        )
    }
}

#[derive(Clone, Copy)]
pub struct Case {
    pub name: &'static str,
    offset: [f32; 3],
    geometry: Geometry,
    pub radius: f32,
    pub expected: bool,
    pub aabb_touch: bool,
}

const fn case(
    name: &'static str,
    geometry: Geometry,
    offset: [f32; 3],
    radius: f32,
    expected: bool,
    aabb_touch: bool,
) -> Case {
    Case {
        name,
        geometry,
        offset,
        radius,
        expected,
        aabb_touch,
    }
}

const fn sphere(r: f32) -> Geometry {
    Geometry::Sphere(r)
}
const CYCLIC_BOX: Geometry = Geometry::Box([2.0, 0.5, 0.5], Basis::Cyclic);
const OBLIQUE_BOX: Geometry = Geometry::Box([2.0, 0.25, 0.25], Basis::Oblique);
const CYCLIC_CAP: Geometry = Geometry::Capsule(0.25, 2.0, Basis::Cyclic);
const OBLIQUE_CAP: Geometry = Geometry::Capsule(0.25, 2.0, Basis::Oblique);
const ZERO_CAP: Geometry = Geometry::Capsule(0.5, 0.0, Basis::Identity);
const fn next(v: f32) -> f32 {
    f32::from_bits(v.to_bits() + 1)
}
const fn prev(v: f32) -> f32 {
    f32::from_bits(v.to_bits() - 1)
}
const WIDE: f32 = f32::from_bits(0x6780_0000); // 2^80, f32 squared distance overflows.

pub const CASES: [Case; 28] = [
    case("sphere-inside", sphere(0.5), [0.25, 0., 0.], 1., true, true),
    case("sphere-tangent", sphere(0.5), [1.5, 0., 0.], 1., true, true),
    case(
        "sphere-ulp-in",
        sphere(0.5),
        [prev(1.5), 0., 0.],
        1.,
        true,
        true,
    ),
    case(
        "sphere-ulp-out",
        sphere(0.5),
        [next(1.5), 0., 0.],
        1.,
        false,
        false,
    ),
    case(
        "sphere-aabb-corner",
        sphere(0.5),
        [1.125, 1.125, 0.],
        1.,
        false,
        true,
    ),
    case(
        "sphere-point-boundary",
        sphere(0.5),
        [0.5, 0., 0.],
        0.,
        true,
        true,
    ),
    case(
        "sphere-point-out",
        sphere(0.5),
        [next(0.5), 0., 0.],
        0.,
        false,
        false,
    ),
    case(
        "box-rotated-tangent",
        CYCLIC_BOX,
        [1.5, 0., 0.],
        1.,
        true,
        true,
    ),
    case(
        "box-rotated-ulp-out",
        CYCLIC_BOX,
        [next(1.5), 0., 0.],
        1.,
        false,
        false,
    ),
    case(
        "box-rotated-corner",
        CYCLIC_BOX,
        [1.375, 0., 1.375],
        1.,
        false,
        true,
    ),
    case(
        "box-point-boundary",
        CYCLIC_BOX,
        [0.5, 0., 0.],
        0.,
        true,
        true,
    ),
    case(
        "box-point-out",
        CYCLIC_BOX,
        [next(0.5), 0., 0.],
        0.,
        false,
        false,
    ),
    case(
        "box-rotated-long-axis",
        CYCLIC_BOX,
        [0., 2.75, 0.],
        1.,
        true,
        true,
    ),
    case(
        "box-oblique-positive",
        OBLIQUE_BOX,
        [1.5, 1.5, 0.],
        0.25,
        true,
        true,
    ),
    case(
        "box-oblique-corner",
        OBLIQUE_BOX,
        [1.25, -1.25, 0.],
        0.25,
        false,
        true,
    ),
    case(
        "capsule-end-tangent",
        CYCLIC_CAP,
        [0., 0., 3.25],
        1.,
        true,
        true,
    ),
    case(
        "capsule-end-ulp-out",
        CYCLIC_CAP,
        [0., 0., next(3.25)],
        1.,
        false,
        false,
    ),
    case(
        "capsule-side-tangent",
        CYCLIC_CAP,
        [1.25, 0., 0.],
        1.,
        true,
        true,
    ),
    case(
        "capsule-side-ulp-out",
        CYCLIC_CAP,
        [next(1.25), 0., 0.],
        1.,
        false,
        false,
    ),
    case(
        "capsule-aabb-corner",
        CYCLIC_CAP,
        [1.125, 1.125, 0.],
        1.,
        false,
        true,
    ),
    case(
        "capsule-point-boundary",
        CYCLIC_CAP,
        [0.25, 0., 0.],
        0.,
        true,
        true,
    ),
    case(
        "capsule-point-out",
        CYCLIC_CAP,
        [next(0.25), 0., 0.],
        0.,
        false,
        false,
    ),
    case(
        "capsule-oblique-positive",
        OBLIQUE_CAP,
        [1.5, -1.5, 0.],
        0.25,
        true,
        true,
    ),
    case(
        "capsule-oblique-corner",
        OBLIQUE_CAP,
        [1.25, 1.25, 0.],
        0.25,
        false,
        true,
    ),
    case(
        "capsule-zero-height-tangent",
        ZERO_CAP,
        [1.5, 0., 0.],
        1.,
        true,
        true,
    ),
    case(
        "capsule-zero-height-ulp-out",
        ZERO_CAP,
        [next(1.5), 0., 0.],
        1.,
        false,
        false,
    ),
    case(
        "wide-sphere-tangent",
        sphere(WIDE * 0.5),
        [WIDE, 0., 0.],
        WIDE * 0.5,
        true,
        true,
    ),
    case(
        "wide-sphere-ulp-out",
        sphere(WIDE * 0.5),
        [next(WIDE), 0., 0.],
        WIDE * 0.5,
        false,
        false,
    ),
];

pub fn vec([x, y, z]: [f32; 3]) -> Vec3 {
    Vec3::new(x, y, z)
}

impl Case {
    pub fn body_at(self, center: Vec3) -> RigidBody {
        self.geometry.body(center + vec(self.offset))
    }

    pub fn assert_reference(self, center: Vec3, body: &RigidBody) {
        let q = center.to_array().map(f64::from);
        let b = body.position.to_array().map(f64::from);
        let delta = core::array::from_fn(|i| q[i] - b[i]);
        let (separation2, limit2) = self.geometry.reference(delta, self.radius);
        assert_eq!(separation2 <= limit2, self.expected, "{}", self.name);
        if self.geometry.oblique() {
            assert!((separation2 - limit2).abs() > 1.0 / 32.0, "{}", self.name);
        }
        let extent = Vec3::splat(self.radius);
        let query = Aabb::new(center - extent, center + extent).unwrap();
        assert_eq!(
            body.world_aabb().unwrap().touches(query),
            self.aabb_touch,
            "{}",
            self.name
        );
        if self.name.starts_with("wide-") {
            assert!((WIDE * WIDE).is_infinite() && separation2.is_finite());
        }
    }

    pub fn emit(self, phase: &str) {
        println!(
            "R64_PRIMITIVE_OVERLAP_{phase} case={} shape={} overlap={} aabb_touch={}",
            self.name,
            self.geometry.label(),
            self.expected,
            self.aabb_touch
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

pub fn trigger_world() -> (PhysicsWorld, BodyId, BodyId) {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let sensor = world.add_body(RigidBody::sensor_sphere(Vec3::ZERO, 1.0));
    let actor = world.add_body(RigidBody::dynamic_sphere(Vec3::X * 0.5, 0.25, 1.0));
    world.step(1.0 / 60.0);
    assert_eq!(world.trigger_overlaps(), &[(sensor, actor)]);
    assert!(world.last_contacts().is_empty());
    (world, sensor, actor)
}
