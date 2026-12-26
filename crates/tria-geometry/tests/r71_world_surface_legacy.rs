//! R71 positive controls on the unchanged local query and manual world geometry.
//! The missing world-metric API is an additive gap, not a defect in the local query.
mod r71_world_surface_support;
use r71_world_surface_support::*;
use tria_geometry::MeshBvh;
use tria_math::{Mat4, Vec3};

#[test]
fn r71_legacy_nonuniform_inverse_query_uses_local_metric() {
    let source = mesh(&CANDIDATES, &ORDER)
        .with_tangents(vec![[1., 0., 0., 1.]; CANDIDATES.len()])
        .unwrap();
    let before = source.clone();
    let model = scaled();
    let local_hit = local(&source, Vec3::ZERO, 2.).unwrap();
    assert_eq!(local_hit, (0, Vec3::X, 1., [0.25, 0.25, 0.5]));
    let tree = MeshBvh::new(&source);
    assert_eq!(
        tree.closest_surface_point(Vec3::ZERO, 2.).unwrap().triangle,
        0
    );
    // The old local metric correctly selected the X face, but mapping that
    // result into world space cannot substitute for a nonuniform metric.
    assert_eq!(model.transform_point(local_hit.1), Some(Vec3::X * 4.));
    for (vertex, expected) in source.vertices().iter().zip(SCALE_FOUR_BAKED) {
        assert_eq!(
            model.transform_point(vertex.position),
            Some(Vec3::new(expected[0], expected[1], expected[2]))
        );
    }
    let independent_baked = mesh(&SCALE_FOUR_BAKED, &ORDER);
    assert_eq!(
        local(&independent_baked, Vec3::ZERO, 2.),
        Some((1, Vec3::Y * 2., 2., [0.25, 0.25, 0.5]))
    );
    assert!(local(&independent_baked, Vec3::ZERO, below(2.)).is_none());
    assert_eq!(source, before);
    println!(
        "R71_WORLD_LEGACY metric local_triangle=0 local_distance=1 mapped_world_distance=4 baked_triangle=1 baked_distance=2 strict_ulp=true source_exact=true"
    );
}

#[test]
fn r71_legacy_manual_world_affine_geometry_controls() {
    let source = mesh(&CANDIDATES, &ORDER);
    let model = rotated_reflected();
    for (vertex, expected) in source.vertices().iter().zip(ROTATED_REFLECTED_BAKED) {
        assert_eq!(
            model.transform_point(vertex.position),
            Some(Vec3::new(expected[0], expected[1], expected[2]))
        );
    }
    let independent_baked = mesh(&ROTATED_REFLECTED_BAKED, &ORDER);
    let query = Vec3::new(8., -3., 1.);
    assert_eq!(
        local(&independent_baked, query, 2.),
        Some((1, Vec3::new(10., -3., 1.), 2., [0.25, 0.25, 0.5]))
    );
    assert!(local(&independent_baked, query, below(2.)).is_none());
    let sheet = mesh(&[[0., 0., 0.], [2., 0., 0.], [4., 2., 0.]], &[0, 1, 2]);
    assert_eq!(
        local(&sheet, Vec3::new(1.5, 0.5, 3.), 3.),
        Some((0, Vec3::new(1.5, 0.5, 0.), 3., [0.5, 0.25, 0.25]))
    );
    let identity = Mat4::IDENTITY;
    assert_eq!(
        identity.transform_point(Vec3::new(1.5, 0.5, 3.)),
        Some(Vec3::new(1.5, 0.5, 3.))
    );
    assert_eq!(
        shear().transform_point(Vec3::Y),
        Some(Vec3::new(2., 1., 0.))
    );
    // Reversing the pair order changes the original ordinal tie consistently.
    let tie_baked = [
        [2., -1., -1.],
        [2., 1., -1.],
        [2., 0., 1.],
        [-2., 2., -1.],
        [2., 2., -1.],
        [0., 2., 1.],
    ];
    assert_eq!(
        local(&mesh(&tie_baked, &ORDER), Vec3::ZERO, 2.),
        Some((0, Vec3::X * 2., 2., [0.25, 0.25, 0.5]))
    );
    assert_eq!(
        local(&mesh(&tie_baked, &REVERSED_ORDER), Vec3::ZERO, 2.),
        Some((0, Vec3::Y * 2., 2., [0.25, 0.25, 0.5]))
    );
    println!(
        "R71_WORLD_LEGACY affine reflected_world=exact shear_face=exact tie_original_order=true strict_ulp=true"
    );
}
