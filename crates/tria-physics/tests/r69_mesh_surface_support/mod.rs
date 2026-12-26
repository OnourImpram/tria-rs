//! Shared exact represented input rows for the R69 closed mesh-surface query.
#![allow(dead_code)]
use tria_geometry::MeshData;
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ContactManifold, PhysicsWorld, RigidBody};

#[derive(Clone, Copy)]
pub struct Case {
    pub name: &'static str,
    pub extent: [f32; 2],
    pub center: [f32; 3],
    pub radius: f32,
    pub hit: bool,
}
const fn case(
    name: &'static str,
    extent: [f32; 2],
    center: [f32; 3],
    radius: f32,
    hit: bool,
) -> Case {
    Case {
        name,
        extent,
        center,
        radius,
        hit,
    }
}
pub const CASES: [Case; 17] = [
    case("front-face-tangent", [49., 4.], [1., 1., 1.], 1., true),
    case("back-face-tangent", [49., 4.], [1., 1., -1.], 1., true),
    case(
        "face-ulp-miss",
        [49., 4.],
        [1., 1., f32::from_bits(0x3f800001)],
        1.,
        false,
    ),
    case("rational-face-zero", [49., 4.], [1., 1., 0.], 0., true),
    case(
        "face-subnormal-zero-miss",
        [49., 4.],
        [1., 1., f32::from_bits(1)],
        0.,
        false,
    ),
    case(
        "edge-three-four-five",
        [49., 4.],
        [1., -0.75, 1.],
        1.25,
        true,
    ),
    case(
        "edge-radius-ulp-miss",
        [49., 4.],
        [1., -0.75, 1.],
        f32::from_bits(0x3f9fffff),
        false,
    ),
    case(
        "corner-three-four-five",
        [49., 4.],
        [-0.75, -1., 0.],
        1.25,
        true,
    ),
    case(
        "corner-radius-ulp-miss",
        [49., 4.],
        [-0.75, -1., 0.],
        f32::from_bits(0x3f9fffff),
        false,
    ),
    case(
        "rational-hypotenuse-tangent",
        [4., 3.],
        [3., 2., 0.],
        1.,
        true,
    ),
    case(
        "hypotenuse-radius-ulp-miss",
        [4., 3.],
        [3., 2., 0.],
        f32::from_bits(0x3f7fffff),
        false,
    ),
    case("aabb-only-miss", [4., 3.], [3., 3., 0.], 0.5, false),
    case("vertex-zero", [4., 3.], [4., 0., 0.], 0., true),
    case("hypotenuse-zero", [4., 3.], [2., 1.5, 0.], 0., true),
    case(
        "vertex-subnormal-zero-miss",
        [4., 3.],
        [4., 0., f32::from_bits(1)],
        0.,
        false,
    ),
    case("face-inside-radius", [49., 4.], [1., 1., 0.5], 1., true),
    case(
        "coplanar-outside-zero-miss",
        [4., 3.],
        [-0.25, 1., 0.],
        0.,
        false,
    ),
];

pub fn point([x, y, z]: [f32; 3]) -> Vec3 {
    Vec3::new(x, y, z)
}

pub fn mesh(extent: [f32; 2], reverse: bool, populated: bool) -> MeshData {
    let mut positions = Vec::new();
    let mut indices = Vec::new();
    let mut append = |z: f32| {
        let a = positions.len() as u32;
        positions.extend([
            Vec3::Z * z,
            Vec3::new(extent[0], 0., z),
            Vec3::new(0., extent[1], z),
        ]);
        indices.extend(if reverse {
            [a, a + 2, a + 1]
        } else {
            [a, a + 1, a + 2]
        });
    };
    append(0.);
    if populated {
        // Duplicate the selected triangle and add spatially disjoint valid
        // triangles, so the result cannot be a per-triangle hit list.
        append(0.);
        for i in 0..8 {
            append(16. + i as f32);
        }
        let a = positions.len() as u32;
        // This degenerate face and unused vertex are not admitted triangles
        // in TriangleMesh::new, despite being finite source mesh positions.
        positions.extend([
            Vec3::new(0., 0., 12.),
            Vec3::new(1., 0., 12.),
            Vec3::new(2., 0., 12.),
            Vec3::new(1., 1., 10.),
        ]);
        indices.extend([a, a + 1, a + 2]);
    }
    MeshData::from_positions(positions, indices).unwrap()
}

#[derive(Debug, PartialEq)]
pub struct Snapshot {
    bodies: Vec<RigidBody>,
    contacts: Vec<ContactManifold>,
    triggers: Vec<(BodyId, BodyId)>,
    time: u32,
}
pub fn snapshot(world: &PhysicsWorld) -> Snapshot {
    Snapshot {
        bodies: world.bodies().to_vec(),
        contacts: world.last_contacts().to_vec(),
        triggers: world.trigger_overlaps().to_vec(),
        time: world.accumulator().to_bits(),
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
                || (c.body_b, c.body_a) == (fixed, other))
    );
    world
}

pub fn add(
    world: &mut PhysicsWorld,
    extent: [f32; 2],
    reverse: bool,
    populated: bool,
    position: Vec3,
    rotation: Quat,
) -> BodyId {
    world
        .add_static_mesh(&mesh(extent, reverse, populated), position, rotation)
        .unwrap()
}
