//! Compile-only witness for explicit per-draw view-depth fog.
use tria_render::{Frame, SoftwareFramebuffer};

/// The old renderer has no such method; this target is not executed.
pub fn probe(target: &mut SoftwareFramebuffer, frame: &Frame) {
    let _ = target.render_with_view_depth_fog(frame, &[], 1);
}
