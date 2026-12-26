//! Test-first desired public local-space query. Old baseline expects missing methods only.
mod r63_closest_surface_support;
use r63_closest_surface_support::*;
use tria_geometry::{MeshBvh, MeshData, Topology};
use tria_math::Vec3;

#[derive(Clone, Copy, Debug, PartialEq)]
struct Observed {
    triangle: usize,
    position: Vec3,
    bary: [f32; 3],
    distance: f32,
}

// Only these two sites call the prospective additive methods. No missing
// result type import or product-side test hook is needed on the old baseline.
fn observe(model: &MeshData, q: Vec3, limit: f32) -> Option<Observed> {
    let direct = model.closest_surface_point(q, limit);
    let tree = MeshBvh::new(model);
    let accelerated = tree.closest_surface_point(q, limit);
    assert_eq!(direct, accelerated);
    direct.map(|h| Observed {
        triangle: h.triangle,
        position: h.position,
        bary: h.barycentric,
        distance: h.distance,
    })
}
fn require(
    model: &MeshData,
    q: Vec3,
    limit: f32,
    triangle: usize,
    position: Vec3,
    bary: [f32; 3],
    distance: f32,
) -> Observed {
    let h = observe(model, q, limit).unwrap();
    assert_eq!(
        h,
        Observed {
            triangle,
            position,
            bary,
            distance
        }
    );
    h
}
const ORDERS: [[u32; 3]; 6] = [
    [0, 1, 2],
    [0, 2, 1],
    [1, 0, 2],
    [1, 2, 0],
    [2, 0, 1],
    [2, 1, 0],
];

#[test]
fn r63_surface_face_edge_vertex_winding_and_cutoff() {
    for case in CASES {
        assert_analytic(case);
        let distance = case.distance2.sqrt() as f32;
        for order in ORDERS {
            let model = triangle(case, order);
            let prior = model.clone();
            let expected = order.map(|i| case.bary[i as usize]);
            let h = require(
                &model,
                v(case.query),
                100.,
                0,
                v(case.point),
                expected,
                distance,
            );
            if order == [0, 1, 2] {
                emit(
                    "RESULT",
                    case,
                    h.position.to_array(),
                    h.bary,
                    h.distance,
                    h.triangle,
                );
            }
            assert_eq!(model, prior);
        }
        println!(
            "R63_SURFACE_PERMUTE case={} permutations=6 direct_bvh=true position_bary_exact=true",
            case.name
        );
    }
    let model = triangle(CASES[0], [0, 1, 2]);
    let before = f32::from_bits(3f32.to_bits() - 1);
    require(
        &model,
        v([1., 1., 3.]),
        3.,
        0,
        v([1., 1., 0.]),
        [0.5, 0.25, 0.25],
        3.,
    );
    assert!(observe(&model, v([1., 1., 3.]), before).is_none());
    require(
        &model,
        v([1., 1., 0.]),
        0.,
        0,
        v([1., 1., 0.]),
        [0.5, 0.25, 0.25],
        0.,
    );
    assert!(observe(&model, v([1., 1., 2f32.powi(-20)]), 0.).is_none());
    assert!(model.bounds().unwrap().contains(v([3., 3., 0.])));
    assert!(observe(&model, v([3., 3., 0.]), 1.).is_none());
    println!(
        "R63_SURFACE_CUTOFF inclusive=true below_ulp=true zero_exact=true positive_dyadic_miss=true aabb_empty_corner_miss=true"
    );
}

#[test]
fn r63_surface_branched_ties_precise_nearer_and_unused() {
    for lower_positive in [false, true] {
        let model = stack_mesh(lower_positive);
        let prior = model.clone();
        assert!(MeshBvh::new(&model).node_count() > 1);
        let sign = if lower_positive { 1. } else { -1. };
        require(
            &model,
            v([1., 1., 0.]),
            1.,
            0,
            v([1., 1., sign]),
            [0.5, 0.25, 0.25],
            1.,
        );
        assert!(observe(&model, v([1., 1., 0.]), f32::from_bits(1f32.to_bits() - 1)).is_none());
        for z in [-0.125, 0.125] {
            let side = if z > 0. { 1. } else { -1. };
            let id = if side == sign { 0 } else { 7 };
            require(
                &model,
                v([1., 1., z]),
                1.,
                id,
                v([1., 1., side]),
                [0.5, 0.25, 0.25],
                0.875,
            );
        }
        assert_eq!(model.vertices()[24].position, v([1., 1., 0.]));
        assert_eq!(model, prior);
        println!(
            "R63_SURFACE_TIE lower_positive={lower_positive} original_lower_id=true nearer_not_tie=true cutoff=true unused_exact=true source_exact=true"
        );
    }
}

#[test]
fn r63_surface_degenerate_segments_and_points() {
    let points = [[0., 0., 0.], [4., 0., 0.], [2., 0., 0.]];
    let model = mesh(&points, vec![0, 1, 2]);
    require(
        &model,
        v([1., 1., 0.]),
        1.,
        0,
        v([1., 0., 0.]),
        [0.75, 0.25, 0.],
        1.,
    );
    require(
        &model,
        v([1., 0., 0.]),
        0.,
        0,
        v([1., 0., 0.]),
        [0.75, 0.25, 0.],
        0.,
    );
    let reversed = mesh(&points, vec![2, 1, 0]);
    let h = observe(&reversed, v([1., 1., 0.]), 1.).unwrap();
    assert_eq!(
        (h.triangle, h.position, h.distance),
        (0, v([1., 0., 0.]), 1.)
    );
    let p = mesh(&[[2., 3., 4.]], vec![0, 0, 0]);
    require(
        &p,
        v([2., 3., 5.]),
        1.,
        0,
        v([2., 3., 4.]),
        [1., 0., 0.],
        1.,
    );
    require(
        &p,
        v([2., 3., 4.]),
        0.,
        0,
        v([2., 3., 4.]),
        [1., 0., 0.],
        0.,
    );
    println!("R63_SURFACE_DEGENERATE segment=true repeated=true reversed_position=true zero=true");
}

#[test]
fn r63_surface_domain_translation_scale_and_wide() {
    let model = triangle(CASES[0], [0, 1, 2]);
    let q = v([1., 1., 3.]);
    for invalid in [v([f32::NAN, 0., 0.]), v([0., f32::INFINITY, 0.])] {
        assert!(observe(&model, invalid, 1.).is_none());
    }
    for limit in [-1., f32::NAN, f32::INFINITY] {
        assert!(observe(&model, q, limit).is_none());
    }
    let empty = mesh(&[], Vec::new());
    assert!(observe(&empty, q, 100.).is_none());
    for (topology, indices) in [
        (Topology::PointList, vec![0]),
        (Topology::LineList, vec![0, 1]),
    ] {
        let raw =
            MeshData::from_vertices_with_topology(model.vertices().to_vec(), indices, topology)
                .unwrap();
        assert!(observe(&raw, q, 100.).is_none());
    }
    require(
        &model,
        q,
        f32::MAX,
        0,
        v([1., 1., 0.]),
        [0.5, 0.25, 0.25],
        3.,
    );
    println!(
        "R63_SURFACE_DOMAIN invalid_point=true invalid_limit=true empty=true raw_topologies=true finite_max=true"
    );
    for (name, shift) in [
        ("translation-pos", Vec3::splat(1048576.)),
        ("translation-neg", Vec3::splat(-1048576.)),
    ] {
        let positions = CASES[0].vertices.map(|p| (v(p) + shift).to_array());
        let model = mesh(&positions, vec![0, 1, 2]);
        require(
            &model,
            q + shift,
            3.,
            0,
            v([1., 1., 0.]) + shift,
            [0.5, 0.25, 0.25],
            3.,
        );
        println!("R63_SURFACE_TRANSFORM name={name} exact=true");
    }
    let scale = 2f32.powi(-8);
    let positions = CASES[0].vertices.map(|p| (v(p) * scale).to_array());
    let model = mesh(&positions, vec![0, 1, 2]);
    require(
        &model,
        q * scale,
        3. * scale,
        0,
        v([1., 1., 0.]) * scale,
        [0.5, 0.25, 0.25],
        3. * scale,
    );
    println!("R63_SURFACE_TRANSFORM name=scale-small exact=true");
    let wide = 2f32.powi(80);
    let model = mesh(
        &[[-wide, 0., 0.], [wide, 0., 0.], [0., wide, 0.]],
        vec![0, 1, 2],
    );
    assert!((wide * wide).is_infinite());
    let q = v([0., wide * 0.25, wide]);
    require(
        &model,
        q,
        wide,
        0,
        v([0., wide * 0.25, 0.]),
        [0.375, 0.375, 0.25],
        wide,
    );
    assert!(observe(&model, q, f32::from_bits(wide.to_bits() - 1)).is_none());
    println!("R63_SURFACE_TRANSFORM name=wide-finite exact=true");
}
