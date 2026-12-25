//! Existing manual corner materialization renders the independent reference.
mod r59_corner_support;
use r59_corner_support::*;

#[test]
fn legacy_manual_corner_edit_has_exact_color_and_pick_reference() {
    let source = source();
    let expanded = manual(&source);
    assert_face_color(&source, expanded);
    println!("R59_LEGACY_RENDER manual_corner_copy=true");
}
#[test]
fn legacy_manual_pose_corner_copy_is_exact() {
    let source = posed_source();
    let expanded = manual_pose(&source);
    assert_pose(&source, expanded);
    println!("R59_LEGACY_RENDER_POSE manual_corner_copy=true");
}
