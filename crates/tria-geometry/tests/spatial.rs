//! Independent geometry validation, BVH-vs-brute-force and culling tests.

use tria_geometry::{Aabb, Frustum, MeshBvh, MeshData, MeshError, Ray, Vertex};
use tria_math::{Mat4, Quat, Vec3};

#[test]
fn all_shapes_have_outward_winding_visible_seams_and_nondegenerate_faces() {
    let meshes = [
        (MeshData::plane(2.0, 3.0), 2),
        (MeshData::cuboid(1.0, 2.0, 3.0), 12),
        (MeshData::uv_sphere(1.0, 16, 8), 224),
        (MeshData::uv_sphere(1.0, 3, 2), 6),
        (MeshData::torus(1.2, 0.35, 16, 8), 256),
        (MeshData::cylinder(1.0, 2.0, 16), 64),
        (MeshData::cone(1.0, 2.0, 16), 32),
    ];
    for (mesh, count) in meshes {
        let mesh = mesh.unwrap();
        assert_eq!(mesh.triangle_count(), count);
        let bounds = mesh.bounds().unwrap();
        for v in mesh.vertices() {
            assert!((v.normal.length() - 1.0).abs() < 1e-5);
            assert!(v.uv.iter().all(|v| (0.0..=1.0).contains(v)));
            assert!(bounds.contains(v.position));
        }
        for tri in mesh.indices().as_chunks::<3>().0 {
            let [a, b, c] = [tri[0], tri[1], tri[2]].map(|id| mesh.vertices()[id as usize]);
            let face = (b.position - a.position).cross(c.position - a.position);
            assert!(face.dot(a.normal + b.normal + c.normal) > 1.0e-8);
        }
    }
    let sphere = MeshData::uv_sphere(1.0, 16, 8).unwrap();
    let seam = &sphere.vertices()[17..34];
    assert_eq!(seam[0].position, seam[16].position);
    assert_eq!(seam[0].normal, seam[16].normal);
    assert_eq!((seam[0].uv[0], seam[16].uv[0]), (0.0, 1.0));
}

#[test]
fn dimensions_and_tessellation_are_checked_before_allocation() {
    for invalid in [
        MeshData::plane(0.0, 2.0),
        MeshData::cuboid(1.0, -1.0, 2.0),
        MeshData::uv_sphere(f32::NAN, 16, 8),
        MeshData::uv_sphere(1.0, 2, 8),
        MeshData::torus(0.5, 0.5, 8, 8),
        MeshData::cylinder(1.0, f32::INFINITY, 8),
        MeshData::cone(1.0, 2.0, 2),
    ] {
        assert_eq!(invalid, Err(MeshError::InvalidPrimitive));
    }
    for oversized in [
        MeshData::torus(2.0, 0.5, u32::MAX, u32::MAX),
        MeshData::uv_sphere(1.0, u32::MAX, 2),
        MeshData::cone(1.0, 1.0, u32::MAX),
    ] {
        assert_eq!(oversized, Err(MeshError::TooManyVertices));
    }
}

#[test]
fn vertex_attributes_are_preserved_and_all_finite_even_outside_the_index_buffer() {
    let v = Vertex {
        position: Vec3::ONE,
        normal: Vec3::X * 2.0,
        uv: [-1.0, 5.0],
    };
    let mesh = MeshData::from_vertices(vec![v], vec![]).unwrap();
    assert_eq!(mesh.vertices(), &[v]);
    for bad in [
        Vertex {
            position: Vec3::Y * f32::NAN,
            ..v
        },
        Vertex {
            normal: Vec3::Y * f32::INFINITY,
            ..v
        },
        Vertex {
            uv: [1.0, f32::NAN],
            ..v
        },
    ] {
        assert_eq!(
            MeshData::from_vertices(vec![bad], vec![]),
            Err(MeshError::NonFiniteVertex)
        );
    }
}

#[test]
fn tiny_triangles_and_near_parallel_slabs_are_not_discarded() {
    let t = 1.0e-24;
    let mesh = MeshData::from_positions(vec![Vec3::ZERO, Vec3::X * t, Vec3::Y * t], vec![0, 1, 2])
        .unwrap();
    assert_eq!(mesh.vertices()[0].normal, Vec3::Z);
    let ray = Ray::new(Vec3::new(0.25 * t, 0.25 * t, 1.0), -Vec3::Z).unwrap();
    assert_eq!(
        MeshBvh::new(&mesh).intersect(ray).unwrap().barycentric,
        [0.5, 0.25, 0.25]
    );
    let long = Ray::new(Vec3::ZERO, Vec3::new(1e-9, 0.0, 1.0)).unwrap();
    let bounds = Aabb::new(Vec3::new(0.9, -1.0, 9.0e8), Vec3::new(1.1, 1.0, 1.1e9)).unwrap();
    assert!(long.intersect_aabb(bounds).is_some());
    assert!(
        long.intersect_triangle(Vec3::ONE * f32::NAN, Vec3::Y, Vec3::Z)
            .is_none()
    );
}

#[test]
fn bvh_matches_brute_force_for_seeded_oblique_rays_hit_and_miss() {
    let mesh = MeshData::torus(1.25, 0.4, 23, 11).unwrap();
    let tree = MeshBvh::new(&mesh);
    assert!(tree.node_count() > 1);
    let mut state = 0x91dc_ab42_u32;
    let mut next = || {
        state = state.wrapping_mul(1664525).wrapping_add(1013904223);
        state as f32 / u32::MAX as f32 * 2.0 - 1.0
    };
    let mut hits = 0;
    for _ in 0..384 {
        let origin = Vec3::new(next(), next(), next()) * 4.0;
        let target = Vec3::new(next(), next(), next()) * 1.6;
        let ray = Ray::new(origin, target - origin).unwrap();
        let reference = mesh.intersect(ray);
        let fast = tree.intersect(ray);
        assert_eq!(reference, fast, "{ray:?}");
        hits += usize::from(reference.is_some());
    }
    assert!((1..384).contains(&hits));
}

#[test]
fn ties_empty_mesh_and_transformed_hit_coordinates_are_stable() {
    let plane = MeshData::plane(2.0, 2.0).unwrap();
    let ray = Ray::new(Vec3::Z * 5.0, -Vec3::Z).unwrap();
    let tree = MeshBvh::new(&plane);
    let center = tree.intersect(ray).unwrap();
    assert_eq!(center.triangle, 0);
    assert_eq!(center.uv, [0.5, 0.5]);
    let world =
        Mat4::from_translation(Vec3::Z * 2.0).mul_mat4(Mat4::from_scale(Vec3::new(0.5, 2.0, 4.0)));
    let hit = tree.intersect_world(ray, world).unwrap();
    assert_eq!(hit.distance, 3.0);
    assert_eq!(hit.position, Vec3::Z * 2.0);
    assert_eq!(hit.normal, Vec3::Z);
    assert!(
        tree.intersect_world(ray, Mat4::from_scale(Vec3::ZERO))
            .is_none()
    );
    let empty = MeshData::from_vertices(Vec::new(), Vec::new()).unwrap();
    assert_eq!(MeshBvh::new(&empty).intersect(ray), None);
}

#[test]
fn webgpu_frustum_uses_zero_near_depth_and_conservative_boxes() {
    let frustum = Frustum::from_view_projection(Mat4::IDENTITY).unwrap();
    assert!(frustum.contains(Vec3::ZERO));
    assert!(frustum.contains(Vec3::ONE));
    assert!(!frustum.contains(-Vec3::Z * 0.2));
    assert!(!frustum.contains(Vec3::Z * 1.01));
    let perspective = Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1.0, 1.0, 11.0).unwrap();
    let frustum = Frustum::from_view_projection(perspective).unwrap();
    assert!(frustum.contains(Vec3::new(2.0, 2.0, -2.0)));
    assert!(!frustum.contains(Vec3::new(2.5, 2.0, -2.0)));
    assert!(!frustum.contains(Vec3::new(0.0, 0.0, -0.9)));
    assert!(!frustum.contains(Vec3::new(0.0, 0.0, -11.5)));
    assert!(frustum.intersects_aabb(Aabb::new(-Vec3::ONE * 100.0, Vec3::ONE * 100.0).unwrap()));
    assert!(Frustum::from_view_projection(Mat4::from_scale(Vec3::ZERO)).is_none());
}

#[test]
fn transformed_bounds_cover_all_corners_and_reject_projection() {
    let mesh = MeshData::cuboid(2.0, 3.0, 5.0).unwrap();
    let world = Mat4::from_translation(Vec3::X * 3.0)
        .mul_mat4(Mat4::from_quat(Quat::from_axis_angle(Vec3::ONE, 0.38).unwrap()).unwrap())
        .mul_mat4(Mat4::from_scale(Vec3::new(-2.0, 3.0, 0.25)));
    let bounds = mesh.bounds().unwrap().transformed(world).unwrap();
    for v in mesh.vertices() {
        assert!(bounds.contains(world.transform_point(v.position).unwrap()));
    }
    assert!(
        bounds
            .transformed(Mat4::perspective_rh_zo(1.0, 1.0, 1.0, 2.0).unwrap())
            .is_none()
    );
}

#[test]
fn bounds_hierarchy_prunes_far_groups_and_ignores_invalid_callback_distances() {
    use tria_geometry::BoundsBvh;
    let bounds = (0..1024).map(|id| {
        let z = id as f32 + 1.0;
        (
            id,
            Aabb::new(Vec3::Z * z, Vec3::new(1.0, 1.0, z + 0.5)).unwrap(),
        )
    });
    let tree = BoundsBvh::new(bounds);
    let ray = Ray::new(Vec3::new(0.5, 0.5, 0.0), Vec3::Z).unwrap();
    let mut visits = 0;
    let result = tree.nearest(ray, |id| {
        visits += 1;
        let distance = match id {
            0 => f32::NAN,
            1 => -1.0,
            _ => id as f32 + 1.0,
        };
        Some((distance, distance))
    });
    assert_eq!(result, Some((2, 3.0)));
    assert!(visits <= 4);
}

#[test]
fn bvh_group_pairs_match_filtered_unrestricted_traversal() {
    use tria_geometry::{Aabb, BoundsBvh};
    use tria_math::Vec3;
    for n in [0, 1, 4, 8, 101, 300] {
        let bounds = |id: usize| {
            let center = Vec3::new((id % 13) as f32, (id % 7) as f32, (id % 9) as f32) * 0.5;
            Aabb::new(center - Vec3::ONE, center + Vec3::ONE).unwrap()
        };
        let groups = |id: usize| {
            // Deliberately asymmetric and overlapping group memberships.
            let i = id % 11;
            if i == 0 {
                (0, 0)
            } else {
                (
                    (1_u64 << (i % 4)) | (1_u64 << ((i + 1) % 5)),
                    1_u64 << ((i + 2) % 5),
                )
            }
        };
        let tree = BoundsBvh::new((0..n).map(|id| (id, bounds(id))));
        let mut expected = Vec::new();
        tree.pairs(|a, b| {
            let (ma, pa) = groups(a);
            let (mb, pb) = groups(b);
            if ma & pb != 0 || mb & pa != 0 {
                expected.push((a.min(b), a.max(b)));
            }
        });
        let mut actual = Vec::new();
        tree.pairs_with_groups(groups, |a, b| actual.push((a.min(b), a.max(b))));
        actual.sort_unstable();
        expected.sort_unstable();
        assert_eq!(actual, expected, "count {n}");
        assert!(actual.windows(2).all(|pair| pair[0] != pair[1]));
        tree.pairs_with_groups(
            |_| (1, 0),
            |_, _| panic!("incompatible groups must never visit"),
        );
    }
}

#[test]
fn precise_bvh_entry_orders_true_parameters_and_prunes_far_branches() {
    use tria_geometry::{Aabb, BoundsBvh};
    use tria_math::Vec3;
    let mut positions = vec![0.03_f32, -0.02, -0.02];
    positions.extend((1..130).map(|i| i as f32));
    let tree = BoundsBvh::new(positions.iter().enumerate().map(|(id, &x)| {
        let a = Vec3::new(x, -1., -1.);
        let b = Vec3::new(x, 1., 1.);
        (id, Aabb::new(a, b).unwrap())
    }));
    let mut evaluated = 0;
    let hit = tree.nearest_by_entry(
        |b| Some(1_000_000.0 + f64::from(b.min().x)),
        |id| {
            evaluated += 1;
            Some((1_000_000.0 + f64::from(positions[id]), id))
        },
    );
    assert_eq!(hit, Some((1, 1)));
    assert!(
        evaluated < 20,
        "evaluated {evaluated} of {} leaves",
        positions.len()
    );
    assert!(
        tree.nearest_by_entry(|_| None, |_| Some((0., ())))
            .is_none()
    );
    assert!(
        tree.nearest_by_entry(|_| Some(0.), |_| Some((f64::NAN, ())))
            .is_none()
    );
}
