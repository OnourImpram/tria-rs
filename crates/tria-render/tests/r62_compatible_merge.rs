//! Prospective strict compatible join versus independent CPU reference.
mod r62_compatible_merge_support;
use r62_compatible_merge_support::*;
#[test]
fn r62_additive_compatible_join_matches_separate_draws() {
    let (a, b) = (source(false), source(true));
    let joined = tria_geometry::merge_meshes_compatible(&[&a, &b], 7, 6).unwrap();
    assert_render(&a, &b, &joined, "desired");
}
