//! An admitted ray/triangle hit must retain its geometric winding normal
//! when no usable authored shading normal exists. Only that payload field
//! may recover; the existing hit admission, ordering and attributes stay put.
use tria_geometry::{MeshBvh, MeshData, MeshHit, Ray, Vertex};
use tria_math::{Mat4, Vec3};

const LARGE: f32 = f32::from_bits(254 << 23);
const TINY: f32 = f32::from_bits(27 << 23);
const N: f32 = 16384.0;
const BARY: [f32; 3] = [0.5, 0.25, 0.25];
const UV: [f32; 2] = [0.25, 0.25];
const H: f64 = std::f64::consts::FRAC_1_SQRT_2;

#[derive(Clone, Copy)]
enum Shape {
    Sliver,
    Huge,
    TiltedHuge,
    Ordinary,
    Tiny,
    TiltedOrdinary,
}

impl Shape {
    fn geometry(self) -> ([Vec3; 3], Vec3, f32, [f64; 3]) {
        let l = LARGE;
        match self {
            Self::Sliver => (
                [
                    Vec3::ZERO,
                    Vec3::new(N, N - 1.0, 0.0),
                    Vec3::new(N - 1.0, N - 2.0, 0.0),
                ],
                Vec3::new(8191.75, 8191.25, 0.0),
                1.0,
                [0.0, 0.0, -1.0],
            ),
            Self::Huge => (
                [
                    Vec3::new(-l, -l, 0.0),
                    Vec3::new(l, -l, 0.0),
                    Vec3::new(-l, l, 0.0),
                ],
                Vec3::new(-0.5 * l, -0.5 * l, 0.0),
                1.0,
                [0.0, 0.0, 1.0],
            ),
            Self::TiltedHuge => (
                [
                    Vec3::new(-l, -l, -l),
                    Vec3::new(l, -l, l),
                    Vec3::new(-l, l, -l),
                ],
                Vec3::splat(-0.5 * l),
                0.5 * l,
                [-H, 0.0, H],
            ),
            Self::Ordinary => (
                [Vec3::ZERO, Vec3::X * 2.0, Vec3::Y * 2.0],
                Vec3::new(0.5, 0.5, 0.0),
                1.0,
                [0.0, 0.0, 1.0],
            ),
            Self::Tiny => (
                [Vec3::ZERO, Vec3::X * TINY, Vec3::Y * TINY],
                Vec3::new(0.25 * TINY, 0.25 * TINY, 0.0),
                1.0,
                [0.0, 0.0, 1.0],
            ),
            Self::TiltedOrdinary => (
                [
                    Vec3::ZERO,
                    Vec3::new(2.0, 0.0, 2.0),
                    Vec3::new(0.0, 2.0, 0.0),
                ],
                Vec3::new(0.5, 0.5, 0.5),
                1.0,
                [-H, 0.0, H],
            ),
        }
    }
}

#[derive(Clone, Copy)]
struct Expected {
    triangle: usize,
    distance: f32,
    point: Vec3,
    bary: [f32; 3],
    normal: [f64; 3],
    uv: [f32; 2],
}

fn words<const K: usize>(values: [f32; K]) -> String {
    // Keep signed zeros and every other raw float word in the evidence.
    values.map(|v| format!("{:08x}", v.to_bits())).join(",")
}

fn record(case: &str, route: &str, slot: usize, h: MeshHit) {
    println!(
        "R83_PAYLOAD case={case} route={route} slot={slot} triangle={} distance={} point={} bary={} normal={} uv={}",
        h.triangle,
        words([h.distance]),
        words(h.position.to_array()),
        words(h.barycentric),
        words(h.normal.to_array()),
        words(h.uv),
    );
}

fn source_words(mesh: &MeshData) -> String {
    let vertices = mesh
        .vertices()
        .iter()
        .map(|v| {
            format!(
                "{}/{}/{}",
                words(v.position.to_array()),
                words(v.normal.to_array()),
                words(v.uv),
            )
        })
        .collect::<Vec<_>>()
        .join(";");
    let indices = mesh
        .indices()
        .iter()
        .map(u32::to_string)
        .collect::<Vec<_>>()
        .join(",");
    let colors = mesh.colors().map_or_else(
        || "none".to_owned(),
        |v| v.iter().map(|x| words(*x)).collect::<Vec<_>>().join(";"),
    );
    let uv1 = mesh.uv1().map_or_else(
        || "none".to_owned(),
        |v| v.iter().map(|x| words(*x)).collect::<Vec<_>>().join(";"),
    );
    let bounds = mesh.bounds().map_or_else(
        || "none".to_owned(),
        |b| {
            format!(
                "{}/{}",
                words(b.min().to_array()),
                words(b.max().to_array())
            )
        },
    );
    format!(
        "topology={:?} vertices={vertices} indices={indices} colors={colors} uv1={uv1} bounds={bounds}",
        mesh.topology()
    )
}

fn decorated(vertices: Vec<Vertex>, indices: Vec<u32>) -> MeshData {
    let count = vertices.len();
    MeshData::from_vertices(vertices, indices)
        .unwrap()
        .with_colors(vec![[0.25, 0.5, 0.75, 1.0]; count])
        .unwrap()
        .with_uv1(vec![[0.5, -0.0]; count])
        .unwrap()
}

fn decoys(vertices: &mut Vec<Vertex>, indices: &mut Vec<u32>) {
    // Enough spatially disjoint triangles to force real BVH traversal.
    // Their XY coordinates never contain any authored query point.
    for z in [-8.0, -6.0, -4.0, -2.0, 2.0, 4.0, 6.0, 8.0] {
        let start = u32::try_from(vertices.len()).unwrap();
        vertices.extend(
            [
                Vec3::new(-8.0, -8.0, z),
                Vec3::new(-7.0, -8.0, z),
                Vec3::new(-8.0, -7.0, z),
            ]
            .map(|position| Vertex {
                position,
                normal: Vec3::Z,
                uv: [0.0, -0.0],
            }),
        );
        indices.extend([start, start + 1, start + 2]);
    }
}

fn chart(
    shape: Shape,
    reverse: bool,
    from_below: bool,
    authored: [Vec3; 3],
    shading: Option<[f64; 3]>,
) -> (MeshData, Ray, Expected) {
    let (positions, point, distance, mut normal) = shape.geometry();
    let mut vertices: Vec<Vertex> = positions
        .into_iter()
        .zip(authored)
        .zip([[0.0, 0.0], [1.0, 0.0], [0.0, 1.0]])
        .map(|((position, normal), uv)| Vertex {
            position,
            normal,
            uv,
        })
        .collect();
    let mut indices = if reverse {
        vec![0, 2, 1]
    } else {
        vec![0, 1, 2]
    };
    if reverse {
        normal = normal.map(|v| -v);
    }
    decoys(&mut vertices, &mut indices);
    if let Some(shading) = shading {
        normal = shading;
    }
    let direction = if from_below { Vec3::Z } else { -Vec3::Z };
    // These literal dyadic center/depth pairs reconstruct exactly. In
    // particular the huge tilted chart starts at z=0, not at z=point.z+1.
    let origin = point - direction * distance;
    (
        decorated(vertices, indices),
        Ray::new(origin, direction).unwrap(),
        Expected {
            triangle: 0,
            distance,
            point,
            bary: BARY,
            normal,
            uv: UV,
        },
    )
}

type Route = (&'static str, Vec<MeshHit>);

fn routes(mesh: &MeshData, ray: Ray) -> [Route; 13] {
    let borrowed = MeshBvh::new(mesh);
    let owned = MeshBvh::from_owned(mesh.clone());
    let identity = Mat4::IDENTITY;
    let one = |v: Option<MeshHit>| v.into_iter().collect::<Vec<_>>();
    [
        ("brute-near", one(mesh.intersect(ray))),
        ("borrow-near", one(borrowed.intersect(ray))),
        ("owned-near", one(owned.intersect(ray))),
        ("brute-all", mesh.intersect_all(ray)),
        ("borrow-all", borrowed.intersect_all(ray)),
        ("owned-all", owned.intersect_all(ray)),
        ("world-brute", one(mesh.intersect_world(ray, identity))),
        ("world-borrow", one(borrowed.intersect_world(ray, identity))),
        ("world-owned", one(owned.intersect_world(ray, identity))),
        (
            "world-borrow-both",
            one(borrowed.intersect_with_world_inverse(ray, identity, identity)),
        ),
        (
            "world-owned-both",
            one(owned.intersect_with_world_inverse(ray, identity, identity)),
        ),
        (
            "world-borrow-inverse",
            one(borrowed.intersect_with_inverse(ray, identity)),
        ),
        (
            "world-owned-inverse",
            one(owned.intersect_with_inverse(ray, identity)),
        ),
    ]
}

fn normal_matches(normal: Vec3, expected: [f64; 3]) -> bool {
    let actual = normal.to_array().map(f64::from);
    if expected.iter().all(|x| x.abs() == 1.0 || *x == 0.0) {
        // Axis directions are exact; signed zero words stay visible above.
        actual == expected
    } else {
        actual
            .iter()
            .zip(expected)
            .all(|(a, b)| (a - b).abs() <= 2.0e-6)
            && (actual.iter().map(|x| x * x).sum::<f64>() - 1.0).abs() <= 4.0e-6
    }
}

fn observe(case: &str, mesh: &MeshData, ray: Ray, expected: &[Expected]) -> (usize, usize) {
    let before = mesh.clone();
    let signature = source_words(mesh);
    println!("R83_SOURCE case={case} {signature}");
    assert!(MeshBvh::new(mesh).node_count() > 1);
    let mut matches = 0;
    let mut hits = 0;
    for (route, values) in routes(mesh, ray) {
        let wanted = if route.ends_with("-all") {
            expected
        } else {
            &expected[..1]
        };
        assert_eq!(values.len(), wanted.len(), "{case}/{route}");
        for (slot, (value, want)) in values.into_iter().zip(wanted).enumerate() {
            record(case, route, slot, value);
            // All non-normal properties are literal independent geometry.
            assert_eq!(value.triangle, want.triangle);
            assert_eq!(value.distance.to_bits(), want.distance.to_bits());
            assert_eq!(value.position, want.point);
            assert_eq!(value.barycentric, want.bary);
            assert_eq!(value.uv, want.uv);
            assert!(value.normal.is_finite());
            hits += 1;
            matches += usize::from(normal_matches(value.normal, want.normal));
        }
    }
    assert_eq!(mesh, &before);
    assert_eq!(source_words(mesh), signature);
    println!(
        "R83_RESULT case={case} routes=13 hits={hits} normal_matches={matches} source_exact=true"
    );
    (matches, hits)
}

fn desired(case: &str, shape: Shape, reverse: bool) {
    let (mesh, ray, expected) = chart(shape, reverse, false, [Vec3::ZERO; 3], None);
    let (matches, hits) = observe(case, &mesh, ray, &[expected]);
    assert_eq!(hits, 13);
    assert_eq!(
        matches, hits,
        "R83 intended geometric face normal mismatch case={case}"
    );
}

#[test]
fn r83_desired_sliver_forward() {
    desired("sliver-forward", Shape::Sliver, false);
}

#[test]
fn r83_desired_sliver_reverse() {
    desired("sliver-reverse", Shape::Sliver, true);
}

#[test]
fn r83_desired_huge_forward() {
    desired("huge-forward", Shape::Huge, false);
}

#[test]
fn r83_desired_huge_reverse() {
    desired("huge-reverse", Shape::Huge, true);
}

#[test]
fn r83_desired_tilted_huge_forward() {
    desired("tilted-huge-forward", Shape::TiltedHuge, false);
}

#[test]
fn r83_desired_tilted_huge_reverse() {
    desired("tilted-huge-reverse", Shape::TiltedHuge, true);
}

#[test]
fn r83_prior_face_fallback_and_winding() {
    for (case, shape, reverse, below) in [
        ("ordinary-front", Shape::Ordinary, false, false),
        ("ordinary-back", Shape::Ordinary, false, true),
        ("ordinary-reverse", Shape::Ordinary, true, false),
        ("tiny-face", Shape::Tiny, false, false),
        ("ordinary-tilted", Shape::TiltedOrdinary, false, false),
    ] {
        let (mesh, ray, expected) = chart(shape, reverse, below, [Vec3::ZERO; 3], None);
        assert_eq!(observe(case, &mesh, ray, &[expected]), (13, 13));
    }
}

#[test]
fn r83_prior_shading_precedes_fallback() {
    for (case, shape, authored, shading) in [
        (
            "sliver-authored",
            Shape::Sliver,
            [Vec3::Y; 3],
            Some([0.0, 1.0, 0.0]),
        ),
        (
            "huge-authored",
            Shape::Huge,
            [Vec3::X; 3],
            Some([1.0, 0.0, 0.0]),
        ),
        (
            "ordinary-cancel",
            Shape::Ordinary,
            [Vec3::X, -Vec3::X, -Vec3::X],
            None,
        ),
    ] {
        let (mesh, ray, expected) = chart(shape, false, false, authored, shading);
        assert_eq!(observe(case, &mesh, ray, &[expected]), (13, 13));
    }
}

fn ties() {
    let mut vertices: Vec<_> = [
        Vec3::ZERO,
        Vec3::new(2.0, 0.0, 0.0),
        Vec3::new(2.0, 2.0, 0.0),
        Vec3::new(0.0, 2.0, 0.0),
    ]
    .into_iter()
    .zip([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]])
    .map(|(position, uv)| Vertex {
        position,
        normal: Vec3::ZERO,
        uv,
    })
    .collect();
    // Shared diagonal and opposite-winding duplicate; retain original
    // equal-distance ordinal order and never merge these triangle hits.
    let mut indices = vec![0, 1, 2, 0, 2, 3, 0, 2, 1];
    decoys(&mut vertices, &mut indices);
    let mesh = decorated(vertices, indices);
    let point = Vec3::new(1.0, 1.0, 0.0);
    let ray = Ray::new(point + Vec3::Z, -Vec3::Z).unwrap();
    let expected = [
        Expected {
            triangle: 0,
            distance: 1.0,
            point,
            bary: [0.5, 0.0, 0.5],
            normal: [0.0, 0.0, 1.0],
            uv: [0.5, 0.5],
        },
        Expected {
            triangle: 1,
            distance: 1.0,
            point,
            bary: [0.5, 0.5, 0.0],
            normal: [0.0, 0.0, 1.0],
            uv: [0.5, 0.5],
        },
        Expected {
            triangle: 2,
            distance: 1.0,
            point,
            bary: [0.5, 0.5, 0.0],
            normal: [0.0, 0.0, -1.0],
            uv: [0.5, 0.5],
        },
    ];
    assert_eq!(observe("shared-tie", &mesh, ray, &expected), (19, 19));
}

fn deny(case: &str, mesh: &MeshData, ray: Ray) {
    let before = mesh.clone();
    let signature = source_words(mesh);
    println!("R83_SOURCE case={case} {signature}");
    for (route, values) in routes(mesh, ray) {
        assert!(values.is_empty(), "{case}/{route}");
        println!("R83_MISS case={case} route={route} hits=0");
    }
    assert_eq!(mesh, &before);
    assert_eq!(source_words(mesh), signature);
    println!("R83_DENIED case={case} routes=13 hits=0 source_exact=true");
}

#[test]
fn r83_prior_shared_ties_and_denials() {
    ties();
    let ray = Ray::new(Vec3::Z, -Vec3::Z).unwrap();
    let vertices = [Vec3::ZERO, Vec3::X, Vec3::X * 2.0]
        .map(|position| Vertex {
            position,
            normal: Vec3::ZERO,
            uv: [0.0, -0.0],
        })
        .to_vec();
    deny(
        "degenerate",
        &MeshData::from_vertices(vertices.clone(), vec![0, 1, 2, 0, 1, 1]).unwrap(),
        ray,
    );
    deny(
        "empty",
        &MeshData::from_vertices(Vec::new(), Vec::new()).unwrap(),
        ray,
    );
    deny(
        "lines",
        &MeshData::from_lines(vertices.clone(), vec![0, 1]).unwrap(),
        ray,
    );
    deny(
        "points",
        &MeshData::from_points(vertices, vec![0, 1, 2]).unwrap(),
        ray,
    );
    let (mesh, _, _) = chart(Shape::Ordinary, false, false, [Vec3::ZERO; 3], None);
    deny(
        "ordinary-miss",
        &mesh,
        Ray::new(Vec3::new(3.0, 3.0, 1.0), -Vec3::Z).unwrap(),
    );
    for (case, origin, direction) in [
        ("zero-direction", Vec3::ZERO, Vec3::ZERO),
        (
            "infinite-origin",
            Vec3::new(f32::INFINITY, 0.0, 0.0),
            Vec3::Z,
        ),
        ("nan-direction", Vec3::ZERO, Vec3::new(f32::NAN, 0.0, 1.0)),
    ] {
        assert!(Ray::new(origin, direction).is_none());
        println!("R83_INVALID_RAY case={case} rejected=true");
    }
}
