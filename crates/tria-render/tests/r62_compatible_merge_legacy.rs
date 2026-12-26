//! Existing separate draws versus manually joined literal streams.
mod r62_compatible_merge_support;
use r62_compatible_merge_support::*;
#[test]
fn r62_legacy_manual_join_matches_separate_draws() {
    let (a, b) = (source(false), source(true));
    let m = manual(&a, &b);
    assert_render(&a, &b, &m, "legacy");
}
