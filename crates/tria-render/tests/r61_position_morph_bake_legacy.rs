//! Independently manual baked pose vs existing object transform.
mod r61_morph_bake_support;
use r61_morph_bake_support::*;
#[test]
fn r61_legacy_manual_affine_bake_matches_cpu_pose() {
    assert_render(&source(), &manual(), "legacy");
}
