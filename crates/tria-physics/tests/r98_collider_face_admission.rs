//! Represented static mesh face admission. Geometry is explicitly authored;
//! expected binary32 inputs/outputs come from a separate exact rational oracle.
//! Old successful face normals stay literal, even where geometrically inexact.
use tria_geometry::{MeshData, MeshError, Topology, Vertex};
use tria_math::{Quat, Vec3};
use tria_physics::{
    BodyId, ColliderShape, ContactManifold, Joint, JointId, MeshId, PhysicsWorld, RaycastHit,
    RigidBody,
};

const ABSENT: u32 = u32::MAX;
const MISSING: [u32; 8] = [ABSENT; 8];
const GOOD: [[u32; 3]; 3] = [
    [0xc1000000, 0xc1000000, 0],
    [0xc0800000, 0xc1000000, 0],
    [0xc1000000, 0xc0800000, 0],
];
const GOOD_HIT: [u32; 3] = [0xc0e00000, 0xc0e00000, 0];
const INITIAL_LEN: usize = 7;

#[derive(Clone, Copy)]
struct Probe {
    center: [u32; 3],
    outside: [u32; 3],
    front: [u32; 3],
    back: [u32; 3],
}
#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    points: [[u32; 3]; 3],
    old_cross: [u32; 3],
    old_some: bool,
    usable_edges: bool,
    required: bool,
    probe: Option<Probe>,
}
const CASES: [Case; 15] = [
    Case {
        name: "integer_sliver",
        points: [
            [0x00000000, 0x00000000, 0x00000000],
            [0x45800800, 0x45801000, 0x00000000],
            [0x45800000, 0x45800800, 0x00000000],
        ],
        old_cross: [0x00000000, 0x00000000, 0x00000000],
        old_some: false,
        usable_edges: true,
        required: true,
        probe: Some(Probe {
            center: [0x45000400, 0x45000c00, 0x00000000],
            outside: [0x45000400, 0x45001c00, 0x00000000],
            front: [0x00000000, 0x00000000, 0x3f800000],
            back: [0x00000000, 0x00000000, 0xbf800000],
        }),
    },
    Case {
        name: "reverse_sliver",
        points: [
            [0x00000000, 0x00000000, 0x00000000],
            [0x45800000, 0x45800800, 0x00000000],
            [0x45800800, 0x45801000, 0x00000000],
        ],
        old_cross: [0x00000000, 0x00000000, 0x00000000],
        old_some: false,
        usable_edges: true,
        required: true,
        probe: Some(Probe {
            center: [0x45000400, 0x45000c00, 0x00000000],
            outside: [0x45000400, 0x45001c00, 0x00000000],
            front: [0x00000000, 0x00000000, 0x3f800000],
            back: [0x00000000, 0x00000000, 0xbf800000],
        }),
    },
    Case {
        name: "translated_sliver",
        points: [
            [0x41000000, 0xc1800000, 0x42000000],
            [0x45804800, 0x457f2000, 0x42000000],
            [0x45804000, 0x457f1000, 0x42000000],
        ],
        old_cross: [0x00000000, 0x00000000, 0x00000000],
        old_some: false,
        usable_edges: true,
        required: true,
        probe: Some(Probe {
            center: [0x45008400, 0x44fe1800, 0x42000000],
            outside: [0x45008400, 0x44fe3800, 0x42000000],
            front: [0x00000000, 0x00000000, 0x3f800000],
            back: [0x00000000, 0x00000000, 0xbf800000],
        }),
    },
    Case {
        name: "mirrored_sliver",
        points: [
            [0x00000000, 0x00000000, 0x00000000],
            [0xc5800800, 0x45801000, 0x00000000],
            [0xc5800000, 0x45800800, 0x00000000],
        ],
        old_cross: [0x00000000, 0x00000000, 0x00000000],
        old_some: false,
        usable_edges: true,
        required: true,
        probe: Some(Probe {
            center: [0xc5000400, 0x45000c00, 0x00000000],
            outside: [0xc5000400, 0x45001c00, 0x00000000],
            front: [0x00000000, 0x00000000, 0x3f800000],
            back: [0x00000000, 0x00000000, 0xbf800000],
        }),
    },
    Case {
        name: "nonaxis_sliver",
        points: [
            [0x00000000, 0x00000000, 0x00000000],
            [0x45800800, 0x45801000, 0x46401400],
            [0x45800000, 0x45800800, 0x46400800],
        ],
        old_cross: [0x00000000, 0x00000000, 0x00000000],
        old_some: false,
        usable_edges: true,
        required: true,
        probe: Some(Probe {
            center: [0x45000400, 0x45000c00, 0x45c00e00],
            outside: [0x45000400, 0x45001c00, 0x45c00e00],
            front: [0xbed105ec, 0xbf5105ec, 0x3ed105ec],
            back: [0x3ed105ec, 0x3f5105ec, 0xbed105ec],
        }),
    },
    Case {
        name: "tiny_right",
        points: [
            [0x00000000, 0x00000000, 0x00000000],
            [0x17800000, 0x00000000, 0x00000000],
            [0x00000000, 0x17800000, 0x00000000],
        ],
        old_cross: [0x00000000, 0x00000000, 0x00000000],
        old_some: false,
        usable_edges: true,
        required: true,
        probe: Some(Probe {
            center: [0x16800000, 0x16800000, 0x00000000],
            outside: [0x17400000, 0x17400000, 0x00000000],
            front: [0x00000000, 0x00000000, 0x3f800000],
            back: [0x00000000, 0x00000000, 0xbf800000],
        }),
    },
    Case {
        name: "huge_right",
        points: [
            [0x00000000, 0x00000000, 0x00000000],
            [0x62800000, 0x00000000, 0x00000000],
            [0x00000000, 0x62800000, 0x00000000],
        ],
        old_cross: [0x00000000, 0x00000000, 0x7f800000],
        old_some: false,
        usable_edges: true,
        required: true,
        probe: Some(Probe {
            center: [0x61800000, 0x61800000, 0x00000000],
            outside: [0x62400000, 0x62400000, 0x00000000],
            front: [0x00000000, 0x00000000, 0x3f800000],
            back: [0x00000000, 0x00000000, 0xbf800000],
        }),
    },
    Case {
        name: "expanded_products",
        points: [
            [0x1c800000, 0x00000000, 0x00000000],
            [0x62800000, 0x62800000, 0x00000000],
            [0x63000000, 0x63000000, 0x00000000],
        ],
        old_cross: [0x00000000, 0x00000000, 0x7fc00000],
        old_some: false,
        usable_edges: true,
        required: true,
        probe: None,
    },
    Case {
        name: "ordinary",
        points: [
            [0x00000000, 0x00000000, 0x00000000],
            [0x40800000, 0x00000000, 0x00000000],
            [0x00000000, 0x40800000, 0x00000000],
        ],
        old_cross: [0x00000000, 0x00000000, 0x41800000],
        old_some: true,
        usable_edges: true,
        required: true,
        probe: Some(Probe {
            center: [0x3f800000, 0x3f800000, 0x00000000],
            outside: [0x40400000, 0x40400000, 0x00000000],
            front: [0x00000000, 0x00000000, 0x3f800000],
            back: [0x00000000, 0x00000000, 0xbf800000],
        }),
    },
    Case {
        name: "inexact_some",
        points: [
            [0x00000000, 0x00000000, 0x00000000],
            [0x45800800, 0x45801000, 0x46401000],
            [0x45800000, 0x45800800, 0x46400400],
        ],
        old_cross: [0xc0800000, 0x00000000, 0x00000000],
        old_some: true,
        usable_edges: true,
        required: true,
        probe: Some(Probe {
            center: [0x45000400, 0x45000c00, 0x45c00a00],
            outside: [0x45000400, 0x45001c00, 0x45c00a00],
            front: [0x3f800000, 0x00000000, 0x00000000],
            back: [0x3f800000, 0x00000000, 0x00000000],
        }),
    },
    Case {
        name: "collinear",
        points: [
            [0x00000000, 0x00000000, 0x00000000],
            [0x3f800000, 0x3f800000, 0x00000000],
            [0x40000000, 0x40000000, 0x00000000],
        ],
        old_cross: [0x00000000, 0x00000000, 0x00000000],
        old_some: false,
        usable_edges: true,
        required: false,
        probe: None,
    },
    Case {
        name: "overflow_collinear",
        points: [
            [0x00000000, 0x00000000, 0x00000000],
            [0x62800000, 0x62800000, 0x00000000],
            [0xe2800000, 0xe2800000, 0x00000000],
        ],
        old_cross: [0x00000000, 0x80000000, 0x7fc00000],
        old_some: false,
        usable_edges: true,
        required: false,
        probe: None,
    },
    Case {
        name: "duplicate",
        points: [
            [0x00000000, 0x00000000, 0x00000000],
            [0x00000000, 0x00000000, 0x00000000],
            [0x00000000, 0x3f800000, 0x00000000],
        ],
        old_cross: [0x00000000, 0x00000000, 0x00000000],
        old_some: false,
        usable_edges: false,
        required: false,
        probe: None,
    },
    Case {
        name: "overflow_edge",
        points: [
            [0xff000000, 0x00000000, 0x00000000],
            [0x7f000000, 0x00000000, 0x00000000],
            [0x00000000, 0x3f800000, 0x00000000],
        ],
        old_cross: [0x00000000, 0x7fc00000, 0x7f800000],
        old_some: false,
        usable_edges: false,
        required: false,
        probe: None,
    },
    Case {
        name: "uncertified_tail",
        points: [
            [0x00000001, 0x00000000, 0x00000000],
            [0x7f000000, 0x00000000, 0x00000000],
            [0x00000000, 0x7f000000, 0x00000000],
        ],
        old_cross: [0x00000000, 0x80000000, 0x7f800000],
        old_some: false,
        usable_edges: true,
        required: false,
        probe: None,
    },
];

fn case(name: &str) -> Case {
    CASES.into_iter().find(|c| c.name == name).unwrap()
}
fn vector(words: [u32; 3]) -> Vec3 {
    Vec3::from_array(words.map(f32::from_bits))
}
fn raw_words(v: Vec3) -> [u32; 3] {
    v.to_array().map(f32::to_bits)
}
fn observed_cross(v: Vec3) -> [u32; 3] {
    v.to_array()
        .map(|x| if x.is_nan() { 0x7fc00000 } else { x.to_bits() })
}
fn raw_hit(hit: Option<RaycastHit>) -> [u32; 8] {
    hit.map_or(MISSING, |h| {
        let [x, y, z] = raw_words(h.point);
        let [nx, ny, nz] = raw_words(h.normal);
        [
            u32::try_from(h.body.0).unwrap(),
            h.distance.to_bits(),
            x,
            y,
            z,
            nx,
            ny,
            nz,
        ]
    })
}
fn expected_hit(body: u32, point: [u32; 3], normal: [u32; 3]) -> [u32; 8] {
    let [x, y, z] = point;
    let [nx, ny, nz] = normal;
    [body, 0x3f800000, x, y, z, nx, ny, nz]
}
fn matches_hit(actual: [u32; 8], expected: [u32; 8]) -> bool {
    // New recovered zero normal component signs are not part of the contract.
    // The raw output always retains every bit; the corrected external guard
    // additionally requires literal equality for all previously successful rows.
    actual[..5] == expected[..5]
        && actual[5..]
            .iter()
            .zip(&expected[5..])
            .all(|(&a, &e)| a == e || (a == 0x80000000 && e == 0))
}

fn make_mesh(points: &[[u32; 3]], indices: Vec<u32>, topology: Topology) -> MeshData {
    let vertices = points
        .iter()
        .enumerate()
        .map(|(i, &p)| Vertex {
            position: vector(p),
            // Deliberately unrelated shading normals: collider faces must use positions.
            normal: Vec3::Y,
            uv: [if i % 2 == 0 { -0.0 } else { 1.0 }, 0.25],
        })
        .collect();
    let expected_indices = indices.clone();
    let result = MeshData::from_vertices_with_topology(vertices, indices, topology).unwrap();
    result.validate().unwrap();
    assert_eq!(result.topology(), topology);
    assert_eq!(result.indices(), expected_indices);
    assert_eq!(
        result
            .vertices()
            .iter()
            .map(|v| raw_words(v.position))
            .collect::<Vec<_>>(),
        points
    );
    result
}
fn triangle(points: [[u32; 3]; 3]) -> MeshData {
    make_mesh(&points, vec![0, 1, 2], Topology::TriangleList)
}

#[derive(Debug, PartialEq)]
struct Snap {
    bodies: Vec<RigidBody>,
    contacts: Vec<ContactManifold>,
    triggers: Vec<(BodyId, BodyId)>,
    joint: Option<Joint>,
    gravity: [u32; 3],
    accumulator: u32,
    sleep_thresholds: [u32; 3],
    solver_iterations: usize,
    sleep_enabled: bool,
}
fn snapshot(world: &PhysicsWorld) -> Snap {
    Snap {
        bodies: world.bodies().to_vec(),
        contacts: world.last_contacts().to_vec(),
        triggers: world.trigger_overlaps().to_vec(),
        joint: world.joint(JointId(0)).copied(),
        gravity: raw_words(world.gravity),
        accumulator: world.accumulator().to_bits(),
        sleep_thresholds: [
            world.sleep_linear_threshold.to_bits(),
            world.sleep_angular_threshold.to_bits(),
            world.sleep_time_threshold.to_bits(),
        ],
        solver_iterations: world.solver_iterations,
        sleep_enabled: world.sleep_enabled,
    }
}
// Previously accepted ordinary R74 setup plus one existing mesh at a distant pose.
// All contact/trigger/joint/accumulator snapshots are real, not mock values.
fn populated() -> PhysicsWorld {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    let sensor = world.add_body(RigidBody::sensor_sphere(Vec3::ZERO, 1.));
    let actor = world.add_body(RigidBody::dynamic_sphere(Vec3::X * 0.5, 0.25, 1.));
    let fixed = world.add_body(RigidBody::static_sphere(Vec3::X * 8., 0.5));
    let other = world.add_body(RigidBody::dynamic_sphere(Vec3::X * 8.75, 0.5, 1.));
    assert_eq!(world.step_fixed(3. / 128., 1. / 64., 4), 1);
    assert_eq!(world.accumulator().to_bits(), 0x3c000000);
    assert_eq!(world.trigger_overlaps(), &[(sensor, actor)]);
    assert!(world.last_contacts().iter().any(|c| {
        (c.body_a, c.body_b) == (fixed, other) || (c.body_a, c.body_b) == (other, fixed)
    }));
    let hook = world.add_body(RigidBody::static_sphere(Vec3::X * 32., 0.125));
    let bob = world.add_body(RigidBody::dynamic_sphere(Vec3::X * 33., 0.125, 1.));
    assert_eq!(
        world.join_ball(hook, bob, Vec3::X * 32.).unwrap(),
        JointId(0)
    );
    assert!(world.joint(JointId(0)).is_some());
    let first = world
        .add_static_mesh(&triangle(GOOD), Vec3::Z * 64., Quat::IDENTITY)
        .unwrap();
    assert_eq!(first, BodyId(6));
    assert_eq!(
        world.body(first).unwrap().shape,
        ColliderShape::Mesh(MeshId(0))
    );
    assert_eq!(world.bodies().len(), INITIAL_LEN);
    world
}
fn body_mesh(world: &PhysicsWorld, id: BodyId) -> u32 {
    let body = world.body(id).unwrap();
    let ColliderShape::Mesh(mesh) = body.shape else {
        panic!("not a mesh")
    };
    let mut expected = RigidBody::static_sphere(Vec3::ZERO, 1.0);
    expected.shape = ColliderShape::Mesh(mesh);
    assert_eq!(*body, expected);
    u32::try_from(mesh.0).unwrap()
}
fn unchanged_prefix(world: &PhysicsWorld, before: &Snap, added: usize) {
    let mut now = snapshot(world);
    assert_eq!(now.bodies.len(), before.bodies.len() + added);
    now.bodies.truncate(before.bodies.len());
    assert_eq!(&now, before);
    // Debug fingerprints also retain a distinction between +0 and -0.
    assert_eq!(format!("{now:?}"), format!("{before:?}"));
}
fn single_ray(
    world: &PhysicsWorld,
    id: Option<BodyId>,
    origin: Vec3,
    direction: Vec3,
    cutoff: f32,
) -> [u32; 8] {
    let hit = world.raycast_filtered(origin, direction, cutoff, |candidate, _| {
        Some(candidate) == id
    });
    let all = world.raycast_all_filtered(origin, direction, cutoff, |candidate, _| {
        Some(candidate) == id
    });
    assert_eq!(all.len(), usize::from(hit.is_some()));
    if let Some(first) = all.first() {
        assert_eq!(raw_hit(Some(*first)), raw_hit(hit));
    }
    raw_hit(hit)
}
fn registration(result: Result<BodyId, MeshError>) -> (u32, Option<BodyId>) {
    match result {
        Ok(id) => (0, Some(id)),
        Err(MeshError::InvalidPrimitive) => (1, None),
        Err(MeshError::InvalidIndexCount) => (2, None),
        Err(e) => panic!("unexpected mesh error {e:?}"),
    }
}

fn check(c: Case, mixed: bool) {
    let p = c.points.map(vector);
    let cross = (p[1] - p[0]).cross(p[2] - p[0]);
    let old = cross.try_normalize().is_some();
    let usable = (0..3).all(|k| {
        let e = p[(k + 1) % 3] - p[k];
        e.is_finite() && e != Vec3::ZERO && e.try_normalize().is_some()
    });
    assert_eq!(observed_cross(cross), c.old_cross);
    assert_eq!(old, c.old_some);
    assert_eq!(usable, c.usable_edges);

    let mut points = c.points.to_vec();
    let mut indices = vec![0, 1, 2];
    if mixed {
        points.extend(GOOD);
        indices.extend([3, 4, 5]);
    }
    let mesh = make_mesh(&points, indices, Topology::TriangleList);
    let original = mesh.clone();
    let mut world = populated();
    let before = snapshot(&world);
    let (status, id) = registration(world.add_static_mesh(&mesh, Vec3::ZERO, Quat::IDENTITY));
    let body = id.map_or(ABSENT, |x| u32::try_from(x.0).unwrap());
    let mesh_id = id.map_or(ABSENT, |x| body_mesh(&world, x));
    let added = usize::from(id.is_some());
    unchanged_prefix(&world, &before, added);
    assert_eq!(body, if id.is_some() { 7 } else { ABSENT });
    assert_eq!(mesh_id, if id.is_some() { 1 } else { ABSENT });
    let before_query = snapshot(&world);
    let mut rays = [MISSING; 5];
    if let Some(p) = c.probe {
        let center = vector(p.center);
        rays[0] = single_ray(&world, id, center + Vec3::Z, -Vec3::Z, 1.);
        rays[1] = single_ray(&world, id, center - Vec3::Z, Vec3::Z, 1.);
        rays[2] = single_ray(
            &world,
            id,
            center + Vec3::Z,
            -Vec3::Z,
            f32::from_bits(0x3f7fffff),
        );
        rays[3] = single_ray(&world, id, vector(p.outside) + Vec3::Z, -Vec3::Z, 1.);
    }
    if mixed {
        rays[4] = single_ray(&world, id, vector(GOOD_HIT) + Vec3::Z, -Vec3::Z, 1.);
    }
    unchanged_prefix(&world, &before_query, 0);
    assert_eq!(mesh, original);
    assert_eq!(format!("{mesh:?}"), format!("{original:?}"));
    let after_len = world.bodies().len();
    let next = world
        .add_static_mesh(&triangle(GOOD), Vec3::ZERO, Quat::IDENTITY)
        .unwrap();
    let next_mesh = body_mesh(&world, next);
    assert_eq!(next, BodyId(INITIAL_LEN + added));
    assert_eq!(next_mesh, 1 + u32::try_from(added).unwrap());
    unchanged_prefix(&world, &before_query, 1);
    println!(
        "R98_FACE|{}|{}|{:?}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{:?}|{:?}|source_exact=true|state_exact=true",
        c.name,
        mixed,
        observed_cross(cross),
        old,
        usable,
        c.probe.is_some(),
        status,
        body,
        mesh_id,
        after_len,
        next.0,
        next_mesh,
        before.accumulator,
        c.points,
        rays
    );

    // All genuine old desired failures reach this single named assertion only,
    // after recording their actual typed registration, complete rays and IDs.
    let wanted_present = c.required || mixed;
    let mut expected = [MISSING; 5];
    if c.required
        && let Some(p) = c.probe
    {
        expected[0] = expected_hit(7, p.center, p.front);
        expected[1] = expected_hit(7, p.center, p.back);
    }
    if mixed {
        expected[4] = expected_hit(7, GOOD_HIT, [0, 0, 0x3f800000]);
    }
    let required_status = u32::from(!wanted_present);
    let wanted_added = usize::from(wanted_present);
    let wanted_body = if wanted_present { 7 } else { ABSENT };
    let wanted_mesh = if wanted_present { 1 } else { ABSENT };
    let required_rays = rays
        .into_iter()
        .zip(expected)
        .all(|(a, e)| matches_hit(a, e));
    assert!(
        status == required_status
            && body == wanted_body
            && mesh_id == wanted_mesh
            && after_len == INITIAL_LEN + wanted_added
            && next.0 == INITIAL_LEN + wanted_added
            && next_mesh == 1 + u32::try_from(wanted_added).unwrap()
            && required_rays,
        "R98 required static face admission: {} mixed={}",
        c.name,
        mixed
    );
}

#[test]
fn r98_face_recover_integer_sliver() {
    check(case("integer_sliver"), false);
}

#[test]
fn r98_face_recover_reverse_sliver() {
    check(case("reverse_sliver"), false);
}

#[test]
fn r98_face_recover_translated_sliver() {
    check(case("translated_sliver"), false);
}

#[test]
fn r98_face_recover_mirrored_sliver() {
    check(case("mirrored_sliver"), false);
}

#[test]
fn r98_face_recover_nonaxis_sliver() {
    check(case("nonaxis_sliver"), false);
}

#[test]
fn r98_face_recover_tiny_right() {
    check(case("tiny_right"), false);
}

#[test]
fn r98_face_recover_huge_right() {
    check(case("huge_right"), false);
}

#[test]
fn r98_face_recover_expanded_products() {
    check(case("expanded_products"), false);
}

#[test]
fn r98_face_recover_mixed_sliver() {
    check(case("integer_sliver"), true);
}

#[test]
fn r98_face_retain_ordinary() {
    check(case("ordinary"), false);
}

#[test]
fn r98_face_retain_inexact_some() {
    // Geometric cross (-2,-1,1), old f32 cross (-4,0,0). Retain the
    // successful old normal and exact original two-sided public output.
    check(case("inexact_some"), false);
}

#[test]
fn r98_face_retain_lone_denials() {
    for c in CASES.into_iter().filter(|c| !c.required) {
        check(c, false);
    }
}
#[test]
fn r98_face_retain_mixed_denials() {
    for c in CASES.into_iter().filter(|c| !c.required) {
        check(c, true);
    }
}
#[test]
fn r98_face_retain_nontriangles_and_empty() {
    for (name, points, indices, topology, wanted) in [
        ("line", &GOOD[..2], vec![0, 1], Topology::LineList, 2),
        ("point", &GOOD[..1], vec![0], Topology::PointList, 2),
        ("empty", &GOOD[..0], vec![], Topology::TriangleList, 1),
    ] {
        let mesh = make_mesh(points, indices, topology);
        let original = mesh.clone();
        let mut world = populated();
        let before = snapshot(&world);
        let (status, id) = registration(world.add_static_mesh(&mesh, Vec3::ZERO, Quat::IDENTITY));
        let body = id.map_or(ABSENT, |x| u32::try_from(x.0).unwrap());
        let after_len = world.bodies().len();
        assert_eq!(id, None);
        unchanged_prefix(&world, &before, 0);
        assert_eq!(mesh, original);
        let next = world
            .add_static_mesh(&triangle(GOOD), Vec3::ZERO, Quat::IDENTITY)
            .unwrap();
        let next_mesh = body_mesh(&world, next);
        assert_eq!(next, BodyId(INITIAL_LEN));
        assert_eq!(next_mesh, 1);
        unchanged_prefix(&world, &before, 1);
        println!(
            "R98_FACE_TYPED|{}|{}|{}|{}|{}|{}|source_exact=true|state_exact=true",
            name, status, body, after_len, next.0, next_mesh
        );
        assert_eq!(status, wanted);
    }
}
