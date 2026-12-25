//! Supplemental selection-invariant controls: uncertainty on one or more
//! planes must never override a different, provably separating plane.
use tria_geometry::{Aabb, Frustum, MeshBvh, MeshData, Vertex};
use tria_math::{Mat4, Vec3};

#[test]
fn conservative_multi_plane_uncertainty_keeps_only_nonseparated_regions() {
    let frustum = Frustum::from_view_projection(Mat4::IDENTITY).unwrap();
    let h = 1e15_f32;
    let positive = [
        Vec3::new(1.5, 1.5, 0.5),
        Vec3::new(h, 1.5, 0.5),
        Vec3::new(1.5, h, 0.5),
    ];
    let reflected = positive.map(|v| Vec3::new(-v.x, -v.y, v.z));
    // Every positive is exactly outside both incident clip planes, but their
    // enormous spans make the narrow wide-arithmetic margin conservative.
    // The first two negatives retain the same X/Y uncertainty yet all of
    // their vertices lie strictly beyond the far or near plane, respectively.
    let far = positive.map(|v| Vec3::new(v.x, v.y, 2.));
    let near = positive.map(|v| Vec3::new(v.x, v.y, -1.));
    // One huge incident-axis span, yet a different side plane is decisive.
    let top = [
        Vec3::new(1.5, 2., 0.5),
        Vec3::new(h, 2., 0.5),
        Vec3::new(h, 3., 0.5),
    ];
    let left = [
        Vec3::new(-2., -1.5, 0.5),
        Vec3::new(-2., -h, 0.5),
        Vec3::new(-3., -h, 0.5),
    ];
    let mut triangles = vec![positive, far, near, reflected, top, left];
    for i in 0..24 {
        let x = i as f32 + 8.;
        triangles.push([
            Vec3::new(x, 0., 2.),
            Vec3::new(x + 1., 0., 2.),
            Vec3::new(x, 1., 2.),
        ]);
    }
    let direct: Vec<_> = triangles
        .iter()
        .enumerate()
        .filter_map(|(i, &t)| frustum.intersects_triangle(t).then_some(i))
        .collect();
    assert_eq!(direct, vec![0, 3]);
    for tri in [positive, reflected] {
        let [a, b, c] = tri;
        assert!(!frustum.intersects_aabb(Aabb::new(a.min(b).min(c), a.max(b).max(c)).unwrap()));
        assert!(frustum.intersects_triangle(tri));
        assert!(frustum.intersects_triangle([tri[2], tri[0], tri[1]]));
    }
    for tri in [far, near, top, left] {
        assert!(!frustum.intersects_triangle(tri));
        assert!(!frustum.intersects_triangle([tri[2], tri[1], tri[0]]));
    }
    let vertices: Vec<_> = triangles
        .into_iter()
        .flatten()
        .map(|position| Vertex {
            position,
            normal: Vec3::Z,
            uv: [0.; 2],
        })
        .collect();
    let indices = (0..vertices.len() as u32).collect();
    let mesh = MeshData::from_vertices(vertices, indices).unwrap();
    let tree = MeshBvh::new(&mesh);
    assert!(tree.node_count() > 4);
    assert_eq!(tree.triangles_in_frustum(frustum), direct);
    assert_eq!(
        MeshBvh::from_owned(mesh).triangles_in_frustum(frustum),
        direct
    );
    println!(
        "R45_FRUSTUM_MULTIPLANE uncertainty_positive=2 decisive_negative=4 ordinary_negative=24 original_ids=0,3"
    );
}
