//! Separate selected compile sentinel. Only the proposed additive method is referenced.
use tria_render::{Frame, SoftwareFramebuffer};

#[allow(dead_code)]
fn probe(target: &mut SoftwareFramebuffer, frame: &Frame) {
    let _ = target.render_with_bump_maps(frame, &[], 1);
}
