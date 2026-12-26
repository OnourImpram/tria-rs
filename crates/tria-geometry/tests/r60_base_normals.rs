//! Prospective additive checked normal rebuild; compile-red on R59 until implementation.
mod r60_normal_support;
use r60_normal_support::*;
use tria_geometry::{MeshData, MeshError, MorphTarget, Topology, Vertex};
use tria_math::Vec3;

#[test]
fn checked_normal_rebuild_preserves_rich_authored_streams_and_queries() {
    let src = source(1.0);
    let before = src.clone();
    let actual = src.recomputed_smooth_normals().unwrap();
    let expected = manual_rebuild(&src, &expected_base());
    assert_unchanged(&actual, &expected);
    assert_non_normal_exact(&src, &actual);
    assert_eq!(src.active_skin_joints(), [0, 1, 2, 99]);
    assert!(!src.is_fully_weighted());
    assert!(!src.has_constant_vertex_alpha());
    assert_rest_queries(&src, &actual);
    assert_unchanged(&src, &before);
    print_used_words(&actual);
    println!(
        "R60_BASE_NORMALS area_weight_exact=true rich_streams_exact=true metadata_exact=true source_exact=true queries_exact=true"
    );
    for (joints, weights) in [(true, false), (false, true)] {
        let mut u = source(1.0);
        if !joints {
            u.set_joints(None).unwrap();
        }
        if !weights {
            u.set_weights(None).unwrap();
        }
        let old = u.clone();
        let rebuilt = u.recomputed_smooth_normals().unwrap();
        assert_non_normal_exact(&u, &rebuilt);
        assert_expected(&rebuilt, &expected_base());
        assert!(rebuilt.active_skin_joints().is_empty());
        assert_unchanged(&u, &old);
        println!("R60_NORMAL_UNPAIRED joints={joints} weights={weights} exact=true");
    }
}

#[test]
fn checked_normal_rebuild_respects_independent_expanded_face_corners() {
    let src = source(1.0);
    let corners = src.expanded_indices(6).unwrap();
    let before = corners.clone();
    let actual = corners.recomputed_smooth_normals().unwrap();
    assert_eq!(actual.indices(), [0, 1, 2, 3, 4, 5]);
    assert_non_normal_exact(&corners, &actual);
    assert_expected(&actual, &expected_flat());
    assert_rest_queries(&corners, &actual);
    assert_unchanged(&corners, &before);
    print_flat_words(&actual);
    println!(
        "R60_NORMAL_CORNERS independent_faces=true index_order=true attributes_exact=true source_exact=true"
    );
}

#[test]
fn cancellation_degenerate_unused_and_empty_retain_authored_normals() {
    let p = [
        Vec3::ZERO,
        Vec3::X,
        Vec3::Y,
        Vec3::Z,
        Vec3::ONE,
        Vec3::new(2., 3., 4.),
    ];
    let normals = [
        Vec3::new(-0., 1., 0.),
        Vec3::new(0., 0., -0.),
        Vec3::new(0., -1., 0.),
        Vec3::new(0.25, 0.5, 0.75),
        Vec3::new(0., 0., 1.),
        Vec3::new(-1., 0., -0.),
    ];
    // Equal and opposite face winding cancels, repeated endpoint degenerate,
    // and vertex5 unused. All authored normal bits must survive.
    let mesh = MeshData::from_vertices(
        p.into_iter()
            .zip(normals)
            .map(|(position, normal)| Vertex {
                position,
                normal,
                uv: [-0.0, 0.25],
            })
            .collect(),
        vec![0, 1, 2, 0, 2, 1, 3, 4, 4],
    )
    .unwrap();
    let before = mesh.clone();
    let actual = mesh.recomputed_smooth_normals().unwrap();
    assert_unchanged(&actual, &mesh);
    assert_unchanged(&mesh, &before);
    let mut empty = MeshData::from_vertices(Vec::new(), Vec::new()).unwrap();
    empty.set_uv1(Some(Vec::new())).unwrap();
    empty.set_colors(Some(Vec::new())).unwrap();
    empty
        .set_morph_targets(vec![MorphTarget {
            name: Some("empty".into()),
            ..Default::default()
        }])
        .unwrap();
    assert_unchanged(&empty.recomputed_smooth_normals().unwrap(), &empty);
    println!(
        "R60_NORMAL_FALLBACK canceled_vertices=3 degenerate_vertices=2 unused_vertices=1 empty=true authored_bits_exact=true"
    );
}

#[test]
fn binary64_checked_normal_rebuild_is_scale_invariant_for_dyadic_fixture() {
    for scale in [2_f32.powi(-60), 1.0, 2_f32.powi(60)] {
        let src = source(scale);
        let old = src.clone();
        let actual = src.recomputed_smooth_normals().unwrap();
        assert_expected(&actual, &expected_base());
        assert_non_normal_exact(&src, &actual);
        assert_unchanged(&src, &old);
        println!(
            "R60_NORMAL_SCALE scale_bits={:08x} normal_bits_exact=true authored_unused=true",
            scale.to_bits()
        );
    }
}

#[test]
fn dependent_streams_and_nontriangles_reject_without_source_changes() {
    let a = source(1.0);
    let mut refusal = Vec::new();
    for (topology, indices) in [
        (Topology::LineList, vec![0, 1, 1, 2, 2, 0]),
        (Topology::PointList, vec![0, 1, 2]),
    ] {
        refusal.push((
            "nontriangle",
            MeshData::from_vertices_with_topology(a.vertices().to_vec(), indices, topology)
                .unwrap(),
            MeshError::InvalidIndexCount,
        ));
    }
    let mut tangent = a.clone();
    tangent
        .set_tangents(Some(vec![[1., 0., 0., 1.]; tangent.vertices().len()]))
        .unwrap();
    refusal.push(("tangent", tangent, MeshError::InvalidPrimitive));
    for normal in [true, false] {
        let mut morph = a.clone();
        let mut targets = morph.morph_targets().to_vec();
        let deltas = vec![[0.; 3]; morph.vertices().len()];
        if normal {
            targets[0].normal_deltas = deltas;
        } else {
            targets[0].tangent_deltas = deltas;
        }
        morph.set_morph_targets(targets).unwrap();
        refusal.push((
            if normal {
                "normal_morph"
            } else {
                "tangent_morph"
            },
            morph,
            MeshError::InvalidPrimitive,
        ));
    }
    let mut empty_tangent = MeshData::from_vertices(Vec::new(), Vec::new()).unwrap();
    empty_tangent.set_tangents(Some(Vec::new())).unwrap();
    refusal.push((
        "empty_tangent_stream",
        empty_tangent,
        MeshError::InvalidPrimitive,
    ));
    for (case, m, err) in refusal {
        let before = m.clone();
        assert_eq!(m.recomputed_smooth_normals(), Err(err));
        assert_unchanged(&m, &before);
        println!("R60_NORMAL_REJECT case={case} error={err:?} source_exact=true");
    }
}
