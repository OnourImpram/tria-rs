//! Compile-only witness for the explicit native classic direct-light profile.
use tria_render::{Frame, SoftwareFramebuffer};

/// The old renderer has no such method; this target is never executed.
pub fn probe(target: &mut SoftwareFramebuffer, frame: &Frame) {
    let _ = target.render_with_classic_direct_lighting(frame, &[], 1);
}
