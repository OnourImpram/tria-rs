//! Separate compile-only witness for the additive native indirect AO operation.
use tria_render::{Frame, SoftwareFramebuffer};

/// This method is absent on the exact old product.
pub fn probe(target: &mut SoftwareFramebuffer, frame: &Frame) {
    let _ = target.render_with_ibl_occlusion(frame, &[], 1);
}
