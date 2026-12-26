//! Exact represented inputs for an additive closed swept-volume mesh query.
#![allow(dead_code)]
use tria_geometry::MeshData;
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ContactManifold, Joint, JointId, PhysicsWorld, RigidBody};

#[derive(Clone, Copy)]
pub struct Case {
    pub name: &'static str,
    pub start: [f32; 3],
    pub end: [f32; 3],
    pub radius: f32,
    pub hit: bool,
}
const fn case(name: &'static str, start: [f32; 3], end: [f32; 3], radius: f32, hit: bool) -> Case {
    Case {
        name,
        start,
        end,
        radius,
        hit,
    }
}
pub const CASES: [Case; 22] = [
    case(
        "face-radius-ulp-below",
        [-2., 1., 1.],
        [5., 1., 1.],
        f32::from_bits(0x3f7fffff),
        false,
    ),
    case("face-tangent", [-2., 1., 1.], [5., 1., 1.], 1., true),
    case(
        "face-radius-ulp-above",
        [-2., 1., 1.],
        [5., 1., 1.],
        f32::from_bits(0x3f800001),
        true,
    ),
    case("back-face-tangent", [-2., 1., -1.], [5., 1., -1.], 1., true),
    case(
        "parallel-edge-radius-ulp-below",
        [-2., -0.75, 1.],
        [6., -0.75, 1.],
        f32::from_bits(0x3f9fffff),
        false,
    ),
    case(
        "parallel-edge-tangent",
        [-2., -0.75, 1.],
        [6., -0.75, 1.],
        1.25,
        true,
    ),
    case(
        "parallel-edge-radius-ulp-above",
        [-2., -0.75, 1.],
        [6., -0.75, 1.],
        f32::from_bits(0x3fa00001),
        true,
    ),
    // Unique closest pair inside AB and the swept segment; neither endpoint
    // nor a triangle vertex attains the minimum. The 3-4-5 residual is exact.
    case(
        "skew-edge-radius-ulp-below",
        [2., -4.75, -2.],
        [2., 3.25, 4.],
        f32::from_bits(0x3f9fffff),
        false,
    ),
    case(
        "skew-edge-tangent",
        [2., -4.75, -2.],
        [2., 3.25, 4.],
        1.25,
        true,
    ),
    case(
        "skew-edge-radius-ulp-above",
        [2., -4.75, -2.],
        [2., 3.25, 4.],
        f32::from_bits(0x3fa00001),
        true,
    ),
    // Segment parameter 1/49. A rounded reconstructed point is not a
    // certificate of a closed tangent: use the represented exact inequality.
    case(
        "corner-radius-ulp-below",
        [-0.75, -1., -1.],
        [-0.75, -1., 48.],
        f32::from_bits(0x3f9fffff),
        false,
    ),
    case(
        "corner-rational-tangent",
        [-0.75, -1., -1.],
        [-0.75, -1., 48.],
        1.25,
        true,
    ),
    case(
        "corner-radius-ulp-above",
        [-0.75, -1., -1.],
        [-0.75, -1., 48.],
        f32::from_bits(0x3fa00001),
        true,
    ),
    case("zero-interior", [1., 1., -1.], [1., 1., 48.], 0., true),
    case("zero-closed-edge", [0., 2., -1.], [0., 2., 48.], 0., true),
    case("zero-closed-vertex", [0., 0., -1.], [0., 0., 48.], 0., true),
    case(
        "zero-diagonal-edge-ulp-miss",
        [2., f32::from_bits(0x40000001), -1.],
        [2., f32::from_bits(0x40000001), 48.],
        0.,
        false,
    ),
    case(
        "zero-vertex-offset-miss",
        [
            -f32::from_bits(0x35800000),
            -f32::from_bits(0x35800000),
            -1.,
        ],
        [
            -f32::from_bits(0x35800000),
            -f32::from_bits(0x35800000),
            48.,
        ],
        0.,
        false,
    ),
    case(
        "zero-coplanar-crossing",
        [-2., 1., 0.],
        [5., 1., 0.],
        0.,
        true,
    ),
    case(
        "aabb-only-miss",
        [2.75, 3., 0.25],
        [3., 2.75, 0.25],
        1.,
        false,
    ),
    case("endpoint-tangent", [1., 1., 1.], [1., 1., 4.], 1., true),
    case(
        "endpoint-radius-ulp-below",
        [1., 1., 1.],
        [1., 1., 4.],
        f32::from_bits(0x3f7fffff),
        false,
    ),
];
impl Case {
    pub fn path(self) -> (Vec3, Vec3) {
        (Vec3::from_array(self.start), Vec3::from_array(self.end))
    }
    pub fn emit(self, phase: &str) {
        let bits = |point: [f32; 3]| point.map(|v| format!("{:08x}", v.to_bits())).join(",");
        println!(
            "R74_MESH_SWEEP_{phase} case={} start={} end={} radius={:08x} hit={}",
            self.name,
            bits(self.start),
            bits(self.end),
            self.radius.to_bits(),
            self.hit
        );
    }
}
pub fn named(name: &str) -> Case {
    CASES.into_iter().find(|c| c.name == name).unwrap()
}
pub fn mesh(reverse: bool, populated: bool) -> MeshData {
    let mut positions = Vec::new();
    let mut indices = Vec::new();
    let mut append = |x: f32| {
        let a = positions.len() as u32;
        positions.extend([Vec3::X * x, Vec3::new(x + 4., 0., 0.), Vec3::new(x, 4., 0.)]);
        indices.extend(if reverse {
            [a, a + 2, a + 1]
        } else {
            [a, a + 1, a + 2]
        });
    };
    append(0.);
    if populated {
        // An actual multiple-leaf BVH: duplicate the near triangle and
        // isolate eight distant valid triangles in X, even for z=48 sweeps.
        append(0.);
        for i in 0..8 {
            append(64. + 16. * i as f32);
        }
        let a = positions.len() as u32;
        positions.extend([
            Vec3::new(0., 0., 12.),
            Vec3::new(1., 0., 12.),
            Vec3::new(2., 0., 12.),
            Vec3::new(1., 1., 10.),
        ]);
        indices.extend([a, a + 1, a + 2]); // degenerate; last position unused
    }
    MeshData::from_positions(positions, indices).unwrap()
}
pub fn add(world: &mut PhysicsWorld, reverse: bool, position: Vec3, rotation: Quat) -> BodyId {
    world
        .add_static_mesh(&mesh(reverse, true), position, rotation)
        .unwrap()
}
#[derive(Debug, PartialEq)]
pub struct Snapshot {
    bodies: Vec<RigidBody>,
    contacts: Vec<ContactManifold>,
    triggers: Vec<(BodyId, BodyId)>,
    joint: Option<Joint>,
    accumulator_bits: u32,
}
pub fn snapshot(world: &PhysicsWorld) -> Snapshot {
    Snapshot {
        bodies: world.bodies().to_vec(),
        contacts: world.last_contacts().to_vec(),
        triggers: world.trigger_overlaps().to_vec(),
        joint: world.joint(JointId(0)).copied(),
        accumulator_bits: world.accumulator().to_bits(),
    }
}
pub fn stepped() -> PhysicsWorld {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let sensor = world.add_body(RigidBody::sensor_sphere(Vec3::ZERO, 1.));
    let actor = world.add_body(RigidBody::dynamic_sphere(Vec3::X * 0.5, 0.25, 1.));
    let fixed = world.add_body(RigidBody::static_sphere(Vec3::X * 8., 0.5));
    let other = world.add_body(RigidBody::dynamic_sphere(Vec3::X * 8.75, 0.5, 1.));
    assert_eq!(world.step_fixed(3. / 128., 1. / 64., 4), 1);
    assert_eq!(world.accumulator().to_bits(), (1.0_f32 / 128.).to_bits());
    assert_eq!(world.trigger_overlaps(), &[(sensor, actor)]);
    assert!(
        world
            .last_contacts()
            .iter()
            .any(|c| (c.body_a, c.body_b) == (fixed, other)
                || (c.body_a, c.body_b) == (other, fixed))
    );
    // Add a disjoint valid joint after stepping, so the query must preserve
    // both pre-existing collision/trigger snapshots and the authored joint.
    let hook = world.add_body(RigidBody::static_sphere(Vec3::X * 32., 0.125));
    let bob = world.add_body(RigidBody::dynamic_sphere(Vec3::X * 33., 0.125, 1.));
    let joint = world.join_ball(hook, bob, Vec3::X * 32.).unwrap();
    assert_eq!(joint, JointId(0));
    assert!(world.joint(joint).is_some());
    world
}
