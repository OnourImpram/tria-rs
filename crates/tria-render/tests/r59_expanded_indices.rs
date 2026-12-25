//! Public corner expansion replaces the manual multi-stream copy.
mod r59_corner_support;
use r59_corner_support::*;

#[test]
fn expanded_corner_face_edit_has_exact_color_and_pick_reference() {
    let source = source();
    let expanded = source.expanded_indices(6).unwrap();
    assert_eq!(expanded, manual(&source));
    assert_face_color(&source, expanded);
    println!("R59_RENDER public_corner_copy=true");
}
#[test]
fn expanded_corner_pose_copy_preserves_geometry_queries() {
    let source = posed_source();
    let expanded = source.expanded_indices(6).unwrap();
    assert_eq!(expanded, manual_pose(&source));
    assert_pose(&source, expanded);
    println!("R59_RENDER_POSE public_corner_copy=true");
}
