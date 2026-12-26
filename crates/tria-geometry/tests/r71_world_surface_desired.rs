//! R71 additive one-off world-space closest static triangle surface query.
mod r71_world_surface_support;
use r71_world_surface_support::*;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};

// A single absent method call is the exact old compile-red. Do not import the
// new result type here: the public result's fields are checked by inference.
fn world(mesh: &MeshData, point: Vec3, cutoff: f32, model: Mat4) -> Option<HitFields> {
    let before = mesh.clone();
    let result = mesh
        .closest_surface_point_world(point, cutoff, model)
        .map(|h| (h.triangle, h.position, h.distance, h.barycentric));
    assert_eq!(mesh, &before, "read-only query changed source mesh");
    result
}

#[test]
fn r71_world_metric_nonuniform_winner_tie_and_closed_cutoff() {
    let source = mesh(&CANDIDATES, &ORDER)
        .with_tangents(vec![[1., 0., 0., 1.]; CANDIDATES.len()])
        .unwrap();
    let scaled_hit = (1, Vec3::Y * 2., 2., [0.25, 0.25, 0.5]);
    assert_eq!(world(&source, Vec3::ZERO, 2., scaled()), Some(scaled_hit));
    assert_eq!(
        world(&source, Vec3::ZERO, 2., scaled()),
        local(&mesh(&SCALE_FOUR_BAKED, &ORDER), Vec3::ZERO, 2.)
    );
    assert!(world(&source, Vec3::ZERO, below(2.), scaled()).is_none());
    assert_eq!(
        world(&source, Vec3::ZERO, 2., Mat4::IDENTITY),
        local(&source, Vec3::ZERO, 2.)
    );
    let tie = Mat4::from_scale(Vec3::new(2., 1., 1.));
    assert_eq!(
        world(&source, Vec3::ZERO, 2., tie),
        Some((0, Vec3::X * 2., 2., [0.25, 0.25, 0.5]))
    );
    let reordered = mesh(&CANDIDATES, &REVERSED_ORDER);
    assert_eq!(
        world(&reordered, Vec3::ZERO, 2., tie),
        Some((0, Vec3::Y * 2., 2., [0.25, 0.25, 0.5]))
    );
    println!(
        "R71_WORLD_METRIC triangle=1 distance=2 local_winner=0 inclusive=true below_ulp_miss=true identity_exact=true tie_forward=0 tie_reordered=0 source_exact=true"
    );
}

#[test]
fn r71_world_affine_rotation_reflection_translation_shear() {
    let source = mesh(&CANDIDATES, &ORDER);
    let query = Vec3::new(8., -3., 1.);
    let expected = (1, Vec3::new(10., -3., 1.), 2., [0.25, 0.25, 0.5]);
    assert_eq!(
        world(&source, query, 2., rotated_reflected()),
        Some(expected)
    );
    assert_eq!(
        world(&source, query, 2., rotated_reflected()),
        local(&mesh(&ROTATED_REFLECTED_BAKED, &ORDER), query, 2.)
    );
    assert!(world(&source, query, below(2.), rotated_reflected()).is_none());
    let source_sheet = mesh(&[[0., 0., 0.], [2., 0., 0.], [0., 2., 0.]], &[0, 1, 2]);
    let above = Vec3::new(1.5, 0.5, 3.);
    assert_eq!(
        world(&source_sheet, above, 3., shear()),
        Some((0, Vec3::new(1.5, 0.5, 0.), 3., [0.5, 0.25, 0.25]))
    );
    assert!(world(&source_sheet, above, below(3.), shear()).is_none());
    println!(
        "R71_WORLD_AFFINE rotation_reflection_translation=exact triangle=1 distance=2 shear_face=exact shear_distance=3 strict_ulp=true source_exact=true"
    );
}

#[test]
fn r71_world_collapsed_and_rational_closed_surface() {
    let collapsed = mesh(&[[0., 0., 0.], [4., 0., 0.], [0., 0., 4.]], &[0, 1, 2]);
    let collapse = Mat4::from_scale(Vec3::new(0., 1., 1.));
    let q = Vec3::new(1., 0., 1.);
    // AB collapses to a point; BC is the first boundary segment attaining
    // the exact closest position, tied with CA.
    assert_eq!(
        world(&collapsed, q, 1., collapse),
        Some((0, Vec3::Z, 1., [0., 0.75, 0.25]))
    );
    assert!(world(&collapsed, q, below(1.), collapse).is_none());
    assert_eq!(
        world(&collapsed, Vec3::ZERO, 0., Mat4::from_scale(Vec3::ZERO)),
        Some((0, Vec3::ZERO, 0., [1., 0., 0.]))
    );
    let model = Mat4::from_scale(Vec3::new(49., 49., 1.));
    let point = Vec3::new(1., 1., 0.);
    assert_ne!(49.0_f64 * (1.0_f64 / 49.0), 1.0);
    for indices in [[0, 1, 2], [0, 2, 1]] {
        let source = mesh(&[[0., 0., 0.], [1., 0., 0.], [0., 1., 0.]], &indices);
        assert_eq!(
            world(&source, point, 0., model),
            Some((0, point, 0., [47. / 49., 1. / 49., 1. / 49.]))
        );
        assert_eq!(
            world(&source, point, -0., model),
            world(&source, point, 0., model)
        );
        let above = Vec3::new(1., 1., f32::EPSILON);
        assert!(world(&source, above, 0., model).is_none());
        assert_eq!(
            world(&source, above, f32::EPSILON, model).unwrap().2,
            f32::EPSILON
        );
        assert!(world(&source, above, below(f32::EPSILON), model).is_none());
        let outside = Vec3::new(f32::from_bits(49.0_f32.to_bits() + 1), 0., 0.);
        assert!(world(&source, outside, 0., model).is_none());
    }
    println!(
        "R71_WORLD_CLOSED segment=exact first_boundary=BC point=exact rational_face=exact reverse=exact signed_zero=true positive_inclusive=true one_ulp_miss=true source_exact=true"
    );
}

#[test]
fn r71_world_invalid_domains_and_complete_referenced_preflight() {
    let source = mesh(&CANDIDATES, &ORDER);
    for (point, cutoff) in [
        (Vec3::new(f32::NAN, 0., 0.), 1.),
        (Vec3::new(f32::INFINITY, 0., 0.), 1.),
        (Vec3::ZERO, -1.),
        (Vec3::ZERO, f32::NAN),
        (Vec3::ZERO, f32::INFINITY),
    ] {
        assert!(world(&source, point, cutoff, Mat4::IDENTITY).is_none());
    }
    let mut projective = Mat4::IDENTITY;
    projective.elements[3] = 1.;
    let mut nonfinite = Mat4::IDENTITY;
    nonfinite.elements[0] = f32::INFINITY;
    assert!(world(&source, Vec3::ZERO, 2., projective).is_none());
    assert!(world(&source, Vec3::ZERO, 2., nonfinite).is_none());
    for unsupported in [
        mesh(&[], &[]),
        MeshData::from_lines(vertices(&[[0., 0., 0.], [1., 0., 0.]]), vec![0, 1]).unwrap(),
        MeshData::from_points(vertices(&[[0., 0., 0.]]), vec![0]).unwrap(),
    ] {
        assert!(world(&unsupported, Vec3::ZERO, 2., Mat4::IDENTITY).is_none());
    }
    let huge = Mat4::from_scale(Vec3::new(f32::MAX, 1., 1.));
    // The first triangle contains the query; the later referenced triangle
    // cannot be represented in world f32. An early exact hit must not
    // silently truncate complete input validation.
    let positions = [
        [0., -1., -1.],
        [0., 1., -1.],
        [0., 0., 1.],
        [2., -1., -1.],
        [2., 1., -1.],
        [2., 0., 1.],
    ];
    let invalid = mesh(&positions, &ORDER);
    assert!(world(&invalid, Vec3::ZERO, 0., huge).is_none());
    // The same vertices are harmless when they are not referenced.
    let unused = mesh(&positions, &[0, 1, 2]);
    assert_eq!(
        world(&unused, Vec3::ZERO, 0., huge),
        Some((0, Vec3::ZERO, 0., [0.25, 0.25, 0.5]))
    );
    println!(
        "R71_WORLD_INVALID query=5 matrices=2 topology=3 referenced_overflow_atomic=true unused_overflow_ignored=true source_exact=true"
    );
}
