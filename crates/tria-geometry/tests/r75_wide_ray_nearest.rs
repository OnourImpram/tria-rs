//! Object-space ray hits and triangle selection at distances sharing one f32 word.
//!
//! The axis ray intersects these horizontal authored triangles exactly. For the
//! close layers the public distance is identical after narrowing, but the
//! nearer triangle and its independently representable position are distinct.

use tria_geometry::{Aabb, BoundsBvh, MeshBvh, MeshData, MeshHit, Ray, RayTriangleHit, Vertex};
use tria_math::Vec3;

const NEAR_Z: f32 = 1.0 + 1.0 / 65536.0;
const FAR_DISTANCE: f32 = 1023.0;
const WEIGHTS: [f32; 3] = [0.25, 0.25, 0.5];

#[derive(Clone, Copy)]
enum Tag {
    Far,
    Near,
}

impl Tag {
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

    const fn interpolated_uv(self) -> [f32; 2] {
        match self {
            Self::Far => [0.0625, 0.125],
            Self::Near => [0.5625, 0.5],
        }
    }
}

fn word(v: f32) -> String {
    // The query contract does not distinguish the two representations of zero.
    format!("{:08x}", if v == 0.0 { 0 } else { v.to_bits() })
}

fn words<const N: usize>(v: [f32; N]) -> String {
    v.map(word).join(",")
}

fn sign_label(sign: f32) -> &'static str {
    if sign > 0.0 { "positive" } else { "negative" }
}

fn axis_ray(sign: f32) -> Ray {
    Ray::new(Vec3::Z * (1024.0 * sign), -Vec3::Z * sign).unwrap()
}

fn triangle(z: f32, x: f32, reversed: bool) -> [Vec3; 3] {
    let mut p = [
        Vec3::new(x - 1.0, -1.0, z),
        Vec3::new(x + 1.0, -1.0, z),
        Vec3::new(x, 1.0, z),
    ];
    if reversed {
        p.swap(0, 1);
    }
    p
}

fn vertices(z: f32, x: f32, tag: Tag, reversed: bool) -> [Vertex; 3] {
    let p = triangle(z, x, false);
    let uv = tag.uvs();
    let mut v = std::array::from_fn(|i| Vertex {
        position: p[i],
        normal: tag.normal(),
        uv: uv[i],
    });
    if reversed {
        v.swap(0, 1);
    }
    v
}

fn layers(
    sign: f32,
    near_z: f32,
    near_first: bool,
    split: bool,
    reversed: bool,
) -> MeshData {
    let mut planes = [
        (sign, 0.0, Tag::Far),
        (sign * near_z, 0.0, Tag::Near),
    ];
    if near_first {
        planes.swap(0, 1);
    }
    let mut v = Vec::new();
    for (z, x, tag) in planes {
        v.extend(vertices(z, x, tag, reversed));
    }
    if split {
        // Eight misses on either side of the two critical depth centers. The
        // widest centroid spread is Z; the two layers lie in opposite root
        // branches under the median split. No decoy intersects the axis ray.
        for z in [-64.0, -48.0, -32.0, -16.0, 16.0, 32.0, 48.0, 64.0] {
            v.extend(vertices(z, 4.0, Tag::Far, reversed));
        }
    }
    let indices = (0..u32::try_from(v.len()).unwrap()).collect();
    MeshData::from_vertices(v, indices).unwrap()
}

fn print_direct(label: &str, hit: RayTriangleHit) {
    println!(
        "R75 direct {label} distance={} p={} bary={}",
        word(hit.distance),
        words(hit.position.to_array()),
        words(hit.barycentric),
    );
}

fn print_mesh(label: &str, hit: MeshHit) {
    println!(
        "R75 mesh {label} tri={} distance={} p={} bary={} normal={} uv={}",
        hit.triangle,
        word(hit.distance),
        words(hit.position.to_array()),
        words(hit.barycentric),
        words(hit.normal.to_array()),
        words(hit.uv),
    );
}

fn expected_mesh(ordinal: usize, z: f32, distance: f32, tag: Tag) -> MeshHit {
    MeshHit {
        triangle: ordinal,
        distance,
        position: Vec3::Z * z,
        normal: tag.normal(),
        barycentric: WEIGHTS,
        uv: tag.interpolated_uv(),
    }
}

#[test]
fn r75_widened_direct_point_on_near_layer() {
    let mut exact = true;
    for sign in [1.0, -1.0] {
        for reversed in [false, true] {
            let [a, b, c] = triangle(sign * NEAR_Z, 0.0, reversed);
            let hit = axis_ray(sign).intersect_triangle(a, b, c).unwrap();
            let winding = if reversed { "reverse" } else { "forward" };
            print_direct(&format!("{}-{winding}", sign_label(sign)), hit);
            // The public distance and barycentrics are already correct in
            // both versions. The represented intersection point must be on
            // the authored plane, not recomputed from the rounded distance.
            assert_eq!(hit.distance, FAR_DISTANCE);
            assert_eq!(hit.barycentric, WEIGHTS);
            exact &= hit.position == Vec3::Z * (sign * NEAR_Z);
        }
    }
    assert!(exact, "R75_CONTRACT direct-point");
}

#[test]
fn r75_bruteforce_selects_true_nearer_triangle_before_narrowing() {
    let mut exact = true;
    for sign in [1.0, -1.0] {
        let mesh = layers(sign, NEAR_Z, false, false, sign < 0.0);
        let original = mesh.clone();
        let hit = mesh.intersect(axis_ray(sign)).unwrap();
        print_mesh(&format!("brute-{}", sign_label(sign)), hit);
        assert_eq!(mesh, original);
        assert_eq!(hit.distance, FAR_DISTANCE);
        exact &= hit == expected_mesh(1, sign * NEAR_Z, FAR_DISTANCE, Tag::Near);
    }
    assert!(exact, "R75_CONTRACT brute-ranking");
}

#[test]
fn r75_split_bvh_selects_true_nearer_triangle_before_narrowing() {
    let mut exact = true;
    for sign in [1.0, -1.0] {
        let mesh = layers(sign, NEAR_Z, false, true, sign < 0.0);
        let original = mesh.clone();
        let ray = axis_ray(sign);
        let borrowed = MeshBvh::new(&mesh);
        let owned = MeshBvh::from_owned(mesh.clone());
        assert_eq!(mesh.triangle_count(), 10);
        assert!(borrowed.node_count() > 1);
        assert_eq!(borrowed.node_count(), owned.node_count());
        for (label, tree) in [("borrowed", &borrowed), ("owned", &owned)] {
            let hit = tree.intersect(ray).unwrap();
            print_mesh(&format!("bvh-{label}-{}", sign_label(sign)), hit);
            assert_eq!(hit.distance, FAR_DISTANCE);
            exact &= hit == expected_mesh(1, sign * NEAR_Z, FAR_DISTANCE, Tag::Near);
        }
        assert_eq!(mesh, original);
    }
    assert!(exact, "R75_CONTRACT bvh-ranking");
}

#[test]
fn r75_near_first_preserves_selected_attributes_and_true_point() {
    let mut exact = true;
    for sign in [1.0, -1.0] {
        let mesh = layers(sign, NEAR_Z, true, true, sign > 0.0);
        let original = mesh.clone();
        let ray = axis_ray(sign);
        let tree = MeshBvh::new(&mesh);
        for (label, hit) in [
            ("brute", mesh.intersect(ray).unwrap()),
            ("bvh", tree.intersect(ray).unwrap()),
        ] {
            print_mesh(&format!("near-first-{label}-{}", sign_label(sign)), hit);
            // Reordering the same physical layers makes the previous ordinal
            // rule choose the right face. The hit point still exposes the
            // independent distance-narrowing problem.
            assert_eq!(hit.triangle, 0);
            assert_eq!(hit.distance, FAR_DISTANCE);
            assert_eq!(hit.normal, Tag::Near.normal());
            assert_eq!(hit.uv, Tag::Near.interpolated_uv());
            exact &= hit == expected_mesh(0, sign * NEAR_Z, FAR_DISTANCE, Tag::Near);
        }
        assert_eq!(mesh, original);
    }
    assert!(exact, "R75_CONTRACT near-first-point");
}

#[test]
fn r75_healthy_true_ties_and_resolvable_depth() {
    for sign in [1.0, -1.0] {
        for (label, z, ordinal, tag, distance) in [
            ("true-tie", 1.0, 0, Tag::Far, FAR_DISTANCE),
            ("separated", 1.125, 1, Tag::Near, 1022.875),
        ] {
            let mesh = layers(sign, z, false, true, sign < 0.0);
            let original = mesh.clone();
            let ray = axis_ray(sign);
            let tree = MeshBvh::new(&mesh);
            let expected = expected_mesh(ordinal, sign * z, distance, tag);
            for (kind, hit) in [
                ("brute", mesh.intersect(ray).unwrap()),
                ("bvh", tree.intersect(ray).unwrap()),
            ] {
                print_mesh(&format!("{label}-{kind}-{}", sign_label(sign)), hit);
                assert_eq!(hit, expected);
            }
            assert_eq!(mesh, original);
        }
    }
}

#[test]
fn r75_healthy_closed_triangle_contacts() {
    let [a, b, c] = triangle(1.0, 0.0, false);
    for (label, x, y, barycentric) in [
        ("ordinary", 0.0, 0.0, WEIGHTS),
        ("edge", 0.0, -1.0, [0.5, 0.5, 0.0]),
        ("vertex", -1.0, -1.0, [1.0, 0.0, 0.0]),
    ] {
        let ray = Ray::new(Vec3::new(x, y, 8.0), -Vec3::Z).unwrap();
        let hit = ray.intersect_triangle(a, b, c).unwrap();
        print_direct(label, hit);
        assert_eq!(hit.distance, 7.0);
        assert_eq!(hit.position, Vec3::new(x, y, 1.0));
        assert_eq!(hit.position, ray.at(hit.distance));
        assert_eq!(hit.barycentric, barycentric);
    }
}

#[test]
fn r75_healthy_misses_and_generic_bounds_callback() {
    let [a, b, c] = triangle(1.0, 0.0, false);
    let ray = axis_ray(1.0);
    let miss = [
        Ray::new(Vec3::new(2.0, 0.0, 8.0), -Vec3::Z)
            .unwrap()
            .intersect_triangle(a, b, c)
            .is_none(),
        Ray::new(Vec3::ZERO, -Vec3::Z)
            .unwrap()
            .intersect_triangle(a, b, c)
            .is_none(),
        Ray::new(Vec3::Z * 8.0, Vec3::X)
            .unwrap()
            .intersect_triangle(a, b, c)
            .is_none(),
        ray.intersect_triangle(a, a, a).is_none(),
        ray.intersect_triangle(Vec3::new(f32::NAN, 0.0, 1.0), b, c)
            .is_none(),
        Ray::new(Vec3::ZERO, Vec3::ZERO).is_none(),
        Ray::new(Vec3::new(f32::INFINITY, 0.0, 0.0), Vec3::Z).is_none(),
    ];
    let empty = MeshData::from_vertices(Vec::new(), Vec::new()).unwrap();
    let line = MeshData::from_lines(vertices(1.0, 0.0, Tag::Far, false).to_vec(), vec![0, 1])
        .unwrap();
    let no_triangles = [
        empty.intersect(ray).is_none(),
        MeshBvh::new(&empty).intersect(ray).is_none(),
        line.intersect(ray).is_none(),
        MeshBvh::new(&line).intersect(ray).is_none(),
    ];
    // The public generic BoundsBvh callback remains f32-valued: genuine
    // equal callback distances are still resolved by the original ID.
    let bounds = Aabb::new(Vec3::new(-1.0, -1.0, 0.0), Vec3::ONE).unwrap();
    let tree = BoundsBvh::new([(5, bounds), (2, bounds)]);
    let (id, distance) = tree.nearest(ray, |_| Some((FAR_DISTANCE, FAR_DISTANCE))).unwrap();
    let misses = miss.into_iter().filter(|v| *v).count();
    let absent = no_triangles.into_iter().filter(|v| *v).count();
    println!(
        "R75 controls misses={misses} no_triangles={absent} generic_id={id} generic_distance={}",
        word(distance)
    );
    assert_eq!((misses, absent, id, distance), (7, 4, 2, FAR_DISTANCE));
}
