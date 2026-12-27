//! Strict old compile-only absence of one additive rendering entry point.
use tria_render::{Frame, SoftwareFramebuffer};

/// Compile the new empty-volume call independently of the proposed new types.
pub fn r76_world_clip_volume_surface(target: &mut SoftwareFramebuffer, frame: &Frame) {
    let _ = target.render_with_world_clip_volumes(frame, &[], 1);
}
