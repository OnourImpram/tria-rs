//! Test-first explicit legacy normal generation and manual rich-copy positives.
mod r60_normal_support;
use r60_normal_support::*;
use tria_geometry::{MeshData, compute_smooth_normals};
use tria_math::Vec3;

#[test]
fn legacy_base_only_rebuild_and_explicit_rich_manual_copy_are_valid() {
    let src = source(1.0);
    let before = src.clone();
    assert_eq!(src.active_skin_joints(), [0, 1, 2, 99]);
    assert!(!src.is_fully_weighted());
    assert!(!src.has_constant_vertex_alpha());
    let old = compute_smooth_normals(&src).unwrap();
    assert_eq!(old.indices(), src.indices());
    for (a, b) in old.vertices().iter().zip(src.vertices()) {
        assert_eq!(a.position, b.position);
        assert_eq!(a.uv.map(f32::to_bits), b.uv.map(f32::to_bits));
    }
    assert_eq!(old.bounds(), src.bounds());
    assert!(old.uv1().is_none() && old.source_uv0().is_none());
    assert!(old.colors().is_none() && old.joints().is_none() && old.weights().is_none());
    assert!(old.morph_targets().is_empty());
    for (v, n) in old.vertices().iter().zip(expected_base()) {
        assert!((v.normal - n).length() < 2e-7);
    }
    let manual = manual_rebuild(&src, &expected_base());
    assert_non_normal_exact(&src, &manual);
    assert_expected(&manual, &expected_base());
    assert_rest_queries(&src, &manual);
    assert_unchanged(&src, &before);
    print_used_words(&manual);
    println!(
        "R60_LEGACY_BASE base_only_documented=true manual_rich_copy=true source_exact=true queries_exact=true"
    );
}

#[test]
fn legacy_corner_expansion_and_manual_face_normals_are_valid() {
    let src = source(1.0);
    let corners = src.expanded_indices(6).unwrap();
    assert_eq!(corners.indices(), [0, 1, 2, 3, 4, 5]);
    let manual = manual_rebuild(&corners, &expected_flat());
    assert_non_normal_exact(&corners, &manual);
    assert_expected(&manual, &expected_flat());
    assert_rest_queries(&corners, &manual);
    print_flat_words(&manual);
    println!("R60_LEGACY_CORNERS expansion=true independent_faces=true attributes_exact=true");
}

#[test]
fn existing_binary64_position_constructor_matches_analytic_used_normals() {
    for scale in [2_f32.powi(-60), 1.0, 2_f32.powi(60)] {
        let src = source(scale);
        let generated = MeshData::from_positions(
            src.vertices().iter().map(|v| v.position).collect(),
            src.indices().to_vec(),
        )
        .unwrap();
        let n = expected_used();
        assert_expected(&generated, &[n[0], n[1], n[2], n[3], Vec3::ZERO]);
        assert!(generated.vertices().iter().all(|v| v.uv == [0.0; 2]));
        println!(
            "R60_LEGACY_SCALE scale_bits={:08x} generated_exact=true unused_zero=true",
            scale.to_bits()
        );
    }
}
