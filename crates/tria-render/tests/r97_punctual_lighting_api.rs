//! Compile-only witness: old native CPU renderer has no explicit punctual-light profile.
use tria_render::{Frame, SoftwareFramebuffer};

/// Compile this target, never run it as evidence.
pub fn probe(target: &mut SoftwareFramebuffer, frame: &Frame) {
    let _ = target.render_with_punctual_lighting(frame, &[], 1);
}
