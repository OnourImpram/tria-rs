//! Separate additive API compile sentinel, no desired public type imports.
use tria_render::{Frame, SoftwareFramebuffer};

/// Compile-only probe of the new exact native method.
pub fn probe(target: &mut SoftwareFramebuffer, frame: &Frame) {
    let _ = target.render_with_diffuse_roughness(frame, &[], 1);
}
