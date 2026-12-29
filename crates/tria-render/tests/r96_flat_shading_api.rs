//! Compile-only witness: old renderer has no indexed flat-shading route.
use tria_render::{Frame, SoftwareFramebuffer};

/// Compile this target, never run it as evidence.
pub fn probe(target: &mut SoftwareFramebuffer, frame: &Frame) {
    let _ = target.render_with_flat_shading(frame, &[], 1);
}
