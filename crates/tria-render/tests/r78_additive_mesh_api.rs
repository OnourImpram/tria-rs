//! Strict old compile-only absence of one additive CPU mesh blend entry point.
use tria_render::{Frame, SoftwareFramebuffer};

/// Compile the new empty-binding call without naming the proposed error type.
pub fn r78_additive_mesh_surface(target: &mut SoftwareFramebuffer, frame: &Frame) {
    let _ = target.render_with_additive_blended_draws(frame, &[], 1);
}
