//! Supplemental rational zero-distance controls; original R63 fixtures unchanged.
use tria_geometry::{MeshBvh, MeshClosestPoint, MeshData, Vertex};
use tria_math::Vec3;

fn mesh(vertices: [[f32; 3]; 3], indices: [u32; 3]) -> MeshData {
    MeshData::from_vertices(
        vertices
            .into_iter()
            .map(|[x, y, z]| Vertex {
                position: Vec3::new(x, y, z),
                normal: Vec3::Z,
                uv: [0.0; 2],
            })
            .collect(),
        indices.to_vec(),
    )
    .unwrap()
}

fn query(mesh: &MeshData, point: Vec3, limit: f32) -> Option<MeshClosestPoint> {
    let hit = mesh.closest_surface_point(point, limit);
    assert_eq!(hit, MeshBvh::new(mesh).closest_surface_point(point, limit));
    hit
}

#[test]
fn r63_surface_rational_zero_face_and_strict_adjacent_misses() {
    let vertices = [[0.0, 0.0, 0.0], [49.0, 0.0, 0.0], [0.0, 49.0, 0.0]];
    let point = Vec3::new(1.0, 1.0, 0.0);
    // Ordinary exact plane membership; reconstructing a 1/49 weight need
    // not recover 1 in f64. The closest distance is analytically zero.
    assert_ne!(49.0_f64 * (1.0_f64 / 49.0), 1.0);
    for indices in [[0, 1, 2], [0, 2, 1]] {
        let mesh = mesh(vertices, indices);
        let hit = query(&mesh, point, 0.0).unwrap();
        assert_eq!((hit.triangle, hit.position, hit.distance), (0, point, 0.0));
        assert_eq!(hit.barycentric, [47.0 / 49.0, 1.0 / 49.0, 1.0 / 49.0]);
        let above = Vec3::new(1.0, 1.0, f32::EPSILON);
        assert!(query(&mesh, above, 0.0).is_none());
        let limit = f32::EPSILON;
        assert_eq!(query(&mesh, above, limit).unwrap().distance, limit);
        assert!(query(&mesh, above, f32::from_bits(limit.to_bits() - 1)).is_none());
        let beyond = Vec3::new(f32::from_bits(49.0_f32.to_bits() + 1), 0.0, 0.0);
        assert!(query(&mesh, beyond, 0.0).is_none());
    }
    // The represented query is one unit off this diagonal plane, but
    // subtracting its distant origin rounds the two components together
    // in f64. A computed zero must not bypass exact membership.
    let h = 2.0_f32.powi(56);
    let large = mesh([[-h, -h, 0.0], [h, h, 0.0], [h, h, 1.0]], [0, 1, 2]);
    assert!(query(&large, Vec3::new(1.0, 0.0, 0.25), 0.0).is_none());
    println!(
        "R63_SURFACE_RATIONAL face_zero=exact reverse=exact positive_inclusive=true below_ulp_miss=true outside_miss=true ambiguous_outside_miss=true"
    );
}

#[test]
fn r63_surface_rational_zero_segment_and_strict_adjacent_misses() {
    let vertices = [[0.0, 0.0, 0.0], [49.0, 49.0, 0.0], [98.0, 98.0, 0.0]];
    let point = Vec3::new(1.0, 1.0, 0.0);
    for indices in [[0, 1, 2], [2, 1, 0]] {
        let mesh = mesh(vertices, indices);
        let hit = query(&mesh, point, 0.0).unwrap();
        assert_eq!((hit.triangle, hit.position, hit.distance), (0, point, 0.0));
        let off = Vec3::new(1.0, f32::from_bits(1.0_f32.to_bits() + 1), 0.0);
        assert!(query(&mesh, off, 0.0).is_none());
        let expected = f32::EPSILON / 2.0_f32.sqrt();
        assert_eq!(query(&mesh, off, f32::EPSILON).unwrap().distance, expected);
        let beyond = Vec3::new(-f32::EPSILON, -f32::EPSILON, 0.0);
        assert!(query(&mesh, beyond, 0.0).is_none());
    }
    let h = 2.0_f32.powi(56);
    let large = mesh([[-h, -h, 0.0], [h, h, 0.0], [0.0, 0.0, 0.0]], [0, 1, 2]);
    assert!(query(&large, Vec3::new(1.0, 0.0, 0.0), 0.0).is_none());
    println!(
        "R63_SURFACE_RATIONAL segment_zero=exact reverse=exact positive_radius=true one_ulp_off_miss=true outside_miss=true ambiguous_outside_miss=true"
    );
}
