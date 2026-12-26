//! Actual legacy positives and intentional old API rejection.
mod r61_morph_bake_support;
use r61_morph_bake_support::*;
use tria_geometry::{MeshError, MorphTarget};

#[test]
fn r61_legacy_manual_bake_preserves_pose_and_old_base_transform() {
    let src = source();
    let before = src.clone();
    for reflected in [false, true] {
        let expected = manual(reflected);
        let base = plain(&src).transformed(matrix(reflected)).unwrap();
        same(&base, &plain(&expected));
        assert_bake(&expected, reflected);
        print_words(&expected, reflected);
    }
    same(&src, &before);
    println!("R61_AFFINE_LEGACY manual=true old_base_exact=true source_exact=true");
}
#[test]
fn r61_legacy_rejects_present_morphs_even_when_empty() {
    let mut src = source();
    let before = src.clone();
    assert_eq!(
        src.transformed(matrix(false)),
        Err(MeshError::InvalidPrimitive)
    );
    same(&src, &before);
    src.set_morph_targets(vec![MorphTarget {
        name: Some("empty".into()),
        ..Default::default()
    }])
    .unwrap();
    let before = src.clone();
    assert_eq!(
        src.transformed(matrix(true)),
        Err(MeshError::InvalidPrimitive)
    );
    same(&src, &before);
    println!("R61_AFFINE_OLD_REJECT position=true named_empty=true unchanged=true");
}
