//! Actual old API control: manually authored geometric normals reproduce a visible CPU reference.
mod r60_normal_support;
use r60_normal_support::*;

#[test]
fn explicit_manual_normal_rebuild_matches_independent_render_reference() {
    let src = authored();
    let rebuilt = manual(&src);
    assert_render(&src, rebuilt);
    println!("R60_LEGACY_NORMAL_RENDER explicit_manual=true");
}
