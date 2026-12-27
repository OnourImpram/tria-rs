//! Separate compile sentinel: only the proposed additive method is referenced.
use tria_render::{Frame, SoftwareFramebuffer};

#[allow(dead_code)]
fn probe(target: &mut SoftwareFramebuffer, frame: &Frame) {
    let _ = target.render_with_object_normal_maps(frame, &[], 1);
}
