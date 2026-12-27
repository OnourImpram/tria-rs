//! The world-space wrappers must not collapse representably distinct surface points
//! to the point reconstructed from an already narrowed public ray distance.
use tria_geometry::{MeshBvh, MeshData, MeshHit, Ray, Vertex};
use tria_math::{Mat4, Vec3};

const NEAR: f32 = 1.0 + 1.0 / 65536.0;
const RESOLVED: f32 = 1.125;
const BARY: [f32; 3] = [0.25, 0.25, 0.5];

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    sign: f32,
    scale: Vec3,
    translation: Vec3,
}

const CASES: [Case; 6] = [
    Case {
        name: "identity-positive",
        sign: 1.0,
        scale: Vec3::ONE,
        translation: Vec3::ZERO,
    },
    Case {
        name: "identity-negative",
        sign: -1.0,
        scale: Vec3::ONE,
        translation: Vec3::ZERO,
    },
    Case {
        name: "translated",
        sign: 1.0,
        scale: Vec3::ONE,
        translation: Vec3::new(0.0, 0.0, 16.0),
    },
    Case {
        name: "scaled",
        sign: 1.0,
        scale: Vec3::new(2.0, 0.5, 4.0),
        translation: Vec3::new(0.0, 0.0, 16.0),
    },
    Case {
        name: "reflected",
        sign: 1.0,
        scale: Vec3::new(0.5, 2.0, -4.0),
        translation: Vec3::new(0.0, 0.0, 16.0),
    },
    Case {
        name: "anisotropic-negative",
        sign: -1.0,
        scale: Vec3::new(2.0, 0.5, 2.0),
        translation: Vec3::new(3.0, -4.0, -8.0),
    },
];

// Non-dyadic inverse direction. A wide reconstruction must not introduce a
// false residual on these exactly resolved, previously correct world points.
const ORDINARY: Case = Case {
    name: "ordinary-nondyadic",
    sign: 1.0,
    scale: Vec3::new(3.0, 2.0, 3.0),
    translation: Vec3::ZERO,
};

#[derive(Clone, Copy)]
enum Surface {
    Far,
    Near,
}

impl Surface {
    const fn normal(self) -> Vec3 {
        match self {
            Self::Far => Vec3::Z,
            Self::Near => Vec3::X,
        }
    }

    const fn uvs(self) -> [[f32; 2]; 3] {
        match self {
            Self::Far => [[0.0, 0.0], [0.25, 0.0], [0.0, 0.25]],
            Self::Near => [[0.5, 0.25], [0.75, 0.25], [0.5, 0.75]],
        }
    }

    const fn uv(self) -> [f32; 2] {
        match self {
            Self::Far => [0.0625, 0.125],
            Self::Near => [0.5625, 0.5],
        }
    }
}

fn vertices(z: f32, x: f32, surface: Surface, reverse: bool) -> [Vertex; 3] {
    let positions = [
        Vec3::new(x - 1.0, -1.0, z),
        Vec3::new(x + 1.0, -1.0, z),
        Vec3::new(x, 1.0, z),
    ];
    let uv = surface.uvs();
    let mut out = std::array::from_fn(|i| Vertex {
        position: positions[i],
        normal: surface.normal(),
        uv: uv[i],
    });
    if reverse {
        out.swap(0, 1);
    }
    out
}

fn layers(sign: f32, depth: f32) -> MeshData {
    let mut v = Vec::new();
    v.extend(vertices(sign, 0.0, Surface::Far, sign < 0.0));
    v.extend(vertices(sign * depth, 0.0, Surface::Near, sign < 0.0));
    // These eight decoy triangles split the BVH by depth but cannot intersect
    // the axis ray. The two selected layers are original ordinals 0 and 1.
    for z in [-64.0, -48.0, -32.0, -16.0, 16.0, 32.0, 48.0, 64.0] {
        v.extend(vertices(z, 4.0, Surface::Far, false));
    }
    let indices = (0..u32::try_from(v.len()).unwrap()).collect();
    MeshData::from_vertices(v, indices).unwrap()
}

fn word(x: f32) -> String {
    format!("{:08x}", if x == 0.0 { 0 } else { x.to_bits() })
}

fn words<const N: usize>(a: [f32; N]) -> String {
    a.map(word).join(",")
}

fn record(kind: &str, case: &str, variant: &str, route: &str, h: MeshHit) {
    println!(
        "R81_{kind} case={case} variant={variant} route={route} triangle={} distance={} point={} bary={} normal={} uv={}",
        h.triangle,
        word(h.distance),
        words(h.position.to_array()),
        words(h.barycentric),
        words(h.normal.to_array()),
        words(h.uv)
    );
}

impl Case {
    fn model(self) -> Mat4 {
        Mat4::from_translation(self.translation).mul_mat4(Mat4::from_scale(self.scale))
    }

    fn ray(self) -> Ray {
        // The authored world origin is independent of either transform routine.
        let origin = Vec3::new(
            self.translation.x,
            self.translation.y,
            self.translation.z + self.scale.z * self.sign * 1024.0,
        );
        Ray::new(origin, -Vec3::Z * (self.scale.z * self.sign).signum()).unwrap()
    }

    fn expected(self, depth: f32, surface: Surface, triangle: usize) -> MeshHit {
        // Axis-aligned authored geometry. Promote the independent exact input
        // values before subtracting/multiplying, then narrow distance and
        // point separately; do not call the library's ray or transform here.
        let z = (f64::from(self.translation.z)
            + f64::from(self.scale.z) * f64::from(self.sign) * f64::from(depth))
            as f32;
        let distance = (f64::from(self.scale.z).abs() * (1024.0 - f64::from(depth))) as f32;
        let normal = match surface {
            Surface::Far => Vec3::Z * self.scale.z.signum(),
            Surface::Near => Vec3::X,
        };
        MeshHit {
            triangle,
            distance,
            position: Vec3::new(self.translation.x, self.translation.y, z),
            barycentric: BARY,
            normal,
            uv: surface.uv(),
        }
    }
}

type Query = (&'static str, Option<MeshHit>);

fn world_queries(mesh: &MeshData, ray: Ray, model: Mat4, inverse: Mat4) -> [Query; 7] {
    let borrowed = MeshBvh::new(mesh);
    let owned = MeshBvh::from_owned(mesh.clone());
    [
        ("brute", mesh.intersect_world(ray, model)),
        ("borrowed", borrowed.intersect_world(ray, model)),
        ("owned", owned.intersect_world(ray, model)),
        (
            "borrowed-both",
            borrowed.intersect_with_world_inverse(ray, model, inverse),
        ),
        (
            "owned-both",
            owned.intersect_with_world_inverse(ray, model, inverse),
        ),
        (
            "borrowed-inverse",
            borrowed.intersect_with_inverse(ray, inverse),
        ),
        ("owned-inverse", owned.intersect_with_inverse(ray, inverse)),
    ]
}

fn check_world(case: Case, variant: &str, depth: f32, surface: Surface, triangle: usize) -> bool {
    let mesh = layers(case.sign, depth);
    let before = mesh.clone();
    assert_eq!(mesh.triangle_count(), 10);
    assert!(MeshBvh::new(&mesh).node_count() > 1);
    let world = case.model();
    let inverse = world.inverse().unwrap();
    let ray = case.ray();
    let expected = case.expected(depth, surface, triangle);
    let mut point_matches = 0;
    for (route, value) in world_queries(&mesh, ray, world, inverse) {
        let hit = value.expect("represented world layer is intersected");
        record("WORLD", case.name, variant, route, hit);
        // Already-correct prior properties must remain unchanged, even when
        // the point fails. A successful wrong-point hit is the old witness.
        assert_eq!(hit.triangle, expected.triangle);
        assert_eq!(hit.distance, expected.distance);
        assert_eq!(hit.barycentric, expected.barycentric);
        assert_eq!(hit.normal, expected.normal);
        assert_eq!(hit.uv, expected.uv);
        point_matches += usize::from(hit.position == expected.position);
    }
    assert_eq!(mesh, before);
    println!(
        "R81_RESULT case={} variant={variant} routes=7 point_matches={point_matches}",
        case.name
    );
    point_matches == 7
}

fn desired(case: Case) {
    assert!(
        check_world(case, "near", NEAR, Surface::Near, 1),
        "R81 intended world point mismatch case={}",
        case.name
    );
}

#[test]
fn r81_desired_identity_positive() {
    desired(CASES[0]);
}

#[test]
fn r81_desired_identity_negative() {
    desired(CASES[1]);
}

#[test]
fn r81_desired_translated() {
    desired(CASES[2]);
}

#[test]
fn r81_desired_scaled() {
    desired(CASES[3]);
}

#[test]
fn r81_desired_reflected() {
    desired(CASES[4]);
}

#[test]
fn r81_desired_anisotropic_negative() {
    desired(CASES[5]);
}

#[test]
fn r81_prior_world_ties_and_resolvable_layers() {
    for case in CASES {
        assert!(check_world(case, "tie", 1.0, Surface::Far, 0));
        assert!(check_world(case, "resolved", RESOLVED, Surface::Near, 1));
    }
}

#[test]
fn r81_prior_non_dyadic_exact_local_parameter() {
    assert!(check_world(ORDINARY, "tie", 1.0, Surface::Far, 0));
    assert!(check_world(
        ORDINARY,
        "resolved",
        RESOLVED,
        Surface::Near,
        1
    ));
}

#[test]
fn r81_prior_object_space_nearest_and_all() {
    for sign in [1.0, -1.0] {
        let mesh = layers(sign, NEAR);
        let before = mesh.clone();
        let borrowed = MeshBvh::new(&mesh);
        let owned = MeshBvh::from_owned(mesh.clone());
        let ray = Ray::new(Vec3::Z * (1024.0 * sign), -Vec3::Z * sign).unwrap();
        let case = if sign > 0.0 { CASES[0] } else { CASES[1] };
        let near = case.expected(NEAR, Surface::Near, 1);
        let far = case.expected(1.0, Surface::Far, 0);
        for (route, hit, all) in [
            ("brute", mesh.intersect(ray), mesh.intersect_all(ray)),
            (
                "borrowed",
                borrowed.intersect(ray),
                borrowed.intersect_all(ray),
            ),
            ("owned", owned.intersect(ray), owned.intersect_all(ray)),
        ] {
            let hit = hit.unwrap();
            record("LOCAL", case.name, "nearest", route, hit);
            assert_eq!(hit, near);
            assert_eq!(all, vec![near, far]);
            record("LOCAL", case.name, "all-near", route, all[0]);
            record("LOCAL", case.name, "all-far", route, all[1]);
        }
        assert_eq!(mesh, before);
    }
}

fn deny(case: &str, mesh: &MeshData, ray: Ray, model: Mat4, inverse: Mat4) {
    let before = mesh.clone();
    for (route, hit) in world_queries(mesh, ray, model, inverse) {
        println!("R81_DENIAL case={case} route={route} hit={}", hit.is_some());
        assert!(hit.is_none());
    }
    assert_eq!(mesh, &before);
}

#[test]
fn r81_prior_misses_and_invalid_transforms() {
    let case = CASES[0];
    let mesh = layers(case.sign, NEAR);
    let ray = case.ray();
    let id = Mat4::IDENTITY;
    let miss = Ray::new(Vec3::new(8.0, 0.0, 1024.0), -Vec3::Z).unwrap();
    deny("miss", &mesh, miss, id, id);
    let empty = MeshData::from_vertices(Vec::new(), Vec::new()).unwrap();
    deny("empty", &empty, ray, id, id);
    let v = vertices(NEAR, 0.0, Surface::Near, false);
    let lines = MeshData::from_lines(v.to_vec(), vec![0, 1]).unwrap();
    let points = MeshData::from_points(v.to_vec(), vec![0, 1, 2]).unwrap();
    deny("lines", &lines, ray, id, id);
    deny("points", &points, ray, id, id);
    let singular = Mat4::from_scale(Vec3::ZERO);
    deny("singular", &mesh, ray, singular, singular);
    let projective = Mat4::perspective_rh_zo(1.0, 1.0, 1.0, 8.0).unwrap();
    deny(
        "projective",
        &mesh,
        ray,
        projective,
        projective.inverse().unwrap(),
    );
    let nonfinite = Mat4::from_translation(Vec3::new(f32::INFINITY, 0.0, 0.0));
    deny("nonfinite", &mesh, ray, nonfinite, nonfinite);
}
