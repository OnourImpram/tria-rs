//! Prospective public API should reproduce the independent CPU reference exactly.
mod r60_normal_support;
use r60_normal_support::*;

#[test]
fn native_checked_normal_rebuild_matches_manual_render_and_old_queries() {
    let src = authored();
    let actual = src.recomputed_smooth_normals().unwrap();
    assert_render(&src, actual);
    println!("R60_BASE_NORMAL_RENDER public_rebuild=true");
}
