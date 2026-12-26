//! Old documented compatibility and explicit independently assembled positive control.
mod r62_compatible_merge_support;
use r62_compatible_merge_support::*;
use tria_geometry::{MeshError, merge_meshes};
#[test]
fn r62_legacy_rejects_morphs_and_manual_join_is_exact() {
    let (a, b) = (source(false), source(true));
    let (aa, bb) = (a.clone(), b.clone());
    assert_eq!(merge_meshes(&[&a, &b]), Err(MeshError::InvalidPrimitive));
    let combined = manual(&a, &b);
    assert_join(&combined, &a, &b);
    print_words(&combined);
    same(
        &merge_meshes(&[&plain(&a), &plain(&b)]).unwrap(),
        &plain(&combined),
    );
    same(&a, &aa);
    same(&b, &bb);
    println!(
        "R62_MERGE_LEGACY old_morph_reject=true manual_exact=true old_plain_exact=true source_exact=true"
    );
}
#[test]
fn r62_legacy_mixed_attribute_defaults_and_drop_are_unchanged() {
    let a = plain(&source(false));
    let mut b = plain(&source(true));
    b.set_colors(None).unwrap();
    b.set_uv1(None).unwrap();
    b.set_source_uv0(None).unwrap();
    b.set_tangents(None).unwrap();
    let (aa, bb) = (a.clone(), b.clone());
    let merged = merge_meshes(&[&a, &b]).unwrap();
    assert_eq!(
        merged.colors().unwrap(),
        [a.colors().unwrap(), &[[1.; 4]; 3]].concat()
    );
    assert_eq!(&merged.uv1().unwrap()[..4], a.uv1().unwrap());
    let expected_uv: Vec<_> = b.vertices().iter().map(|x| x.uv).collect();
    assert_eq!(&merged.uv1().unwrap()[4..], expected_uv.as_slice());
    assert!(merged.source_uv0().is_none() && merged.tangents().is_none());
    assert_eq!(merged.indices(), [0, 1, 2, 6, 4, 5]);
    same(&a, &aa);
    same(&b, &bb);
    println!("R62_MERGE_OLD_MIXED documented_fill=true documented_drop=true source_exact=true");
}
