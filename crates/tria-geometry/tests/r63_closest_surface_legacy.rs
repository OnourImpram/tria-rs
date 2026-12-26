//! Existing ray/BVH behavior remains a distinct positive control. No desired API call.
mod r63_closest_surface_support;
use r63_closest_surface_support::*;
use tria_geometry::{MeshBvh, Ray};
use tria_math::Vec3;

#[test]
fn r63_legacy_analytic_reference_and_existing_ray() {
    for case in CASES {
        assert_analytic(case);
        emit(
            "REFERENCE",
            case,
            case.point,
            case.bary,
            case.distance2.sqrt() as f32,
            0,
        );
    }
    let model = triangle(CASES[0], [0, 1, 2]);
    let ray = Ray::new(v(CASES[0].query), -Vec3::Z).unwrap();
    let direct = model.intersect(ray).unwrap();
    assert_eq!(MeshBvh::new(&model).intersect(ray), Some(direct));
    assert_eq!(
        (
            direct.triangle,
            direct.position,
            direct.distance,
            direct.barycentric
        ),
        (0, v([1., 1., 0.]), 3., [0.5, 0.25, 0.25])
    );
    // The empty corner is in the bounding box, but not on the triangle.
    assert!(model.bounds().unwrap().contains(v([3., 3., 0.])));
    let miss = Ray::new(v([3., 3., 1.]), -Vec3::Z).unwrap();
    assert!(model.intersect(miss).is_none() && MeshBvh::new(&model).intersect(miss).is_none());
    println!(
        "R63_SURFACE_LEGACY ray_exact=true aabb_empty_corner_ray_miss=true analytic_certificates=13"
    );
}

#[test]
fn r63_legacy_branched_ray_and_unused_vertex() {
    for lower_positive in [false, true] {
        let model = stack_mesh(lower_positive);
        let prior = model.clone();
        let tree = MeshBvh::new(&model);
        assert!(tree.node_count() > 1);
        assert_eq!(model.vertices().len(), 25);
        assert_eq!(model.triangle_count(), 8);
        assert_eq!(model.indices().len(), 24);
        assert_eq!(model.vertices()[24].position, v([1., 1., 0.]));
        let ray = Ray::new(v([1., 1., 0.]), Vec3::Z).unwrap();
        let direct = model.intersect(ray).unwrap();
        assert_eq!(tree.intersect(ray), Some(direct));
        assert_eq!(
            (direct.triangle, direct.position, direct.distance),
            (if lower_positive { 0 } else { 7 }, v([1., 1., 1.]), 1.)
        );
        assert_eq!(model, prior);
    }
    println!(
        "R63_SURFACE_LEGACY_BVH branches=true ray_direction_distinct=true unused_not_queried=true source_exact=true"
    );
}
