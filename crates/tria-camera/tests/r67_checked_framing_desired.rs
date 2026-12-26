//! R67 additive checked perspective framing on the real camera rig.
use tria_camera::{CameraError, CameraRig};
use tria_geometry::Aabb;
use tria_math::Vec3;

mod r67_checked_framing_support;

fn checked(
    rig: &mut CameraRig,
    bounds: Aabb,
    direction: Vec3,
    padding: f32,
) -> Result<(), CameraError> {
    rig.frame_aabb_checked(bounds, direction, padding)
}

#[test]
fn r67_desired_checked_ordinary_and_clipped_bounds() {
    r67_checked_framing_support::checked_ordinary(checked);
}

#[test]
fn r67_desired_checked_pose_padding_and_degenerate() {
    r67_checked_framing_support::checked_pose(checked);
}

#[test]
fn r67_desired_checked_rejects_invalid_and_impossible_atomically() {
    r67_checked_framing_support::rejected(checked);
}
