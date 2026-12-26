//! Prospective additive bake vs independent manually authored pose.
mod r61_morph_bake_support;
use r61_morph_bake_support::*;
#[test]
fn r61_additive_affine_bake_matches_cpu_pose() {
    let src = source();
    let baked = src.transformed_with_position_morphs(matrix()).unwrap();
    assert_render(&src, &baked, "desired");
}
