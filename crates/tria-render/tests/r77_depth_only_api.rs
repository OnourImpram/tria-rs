//! Strict old compile-only absence of one additive rendering entry point.
use tria_render::{Frame, SoftwareFramebuffer};

/// Compile the new empty-depth-only call without naming the proposed error type.
pub fn r77_depth_only_surface(target: &mut SoftwareFramebuffer, frame: &Frame) {
    let _ = target.render_with_depth_only_draws(frame, &[], 1);
}
