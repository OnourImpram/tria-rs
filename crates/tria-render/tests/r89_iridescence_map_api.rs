//! Separate sole additive API compile sentinel; no desired public type imports.
use tria_render::{Frame, SoftwareFramebuffer};

#[allow(dead_code)]
fn probe(target: &mut SoftwareFramebuffer, frame: &Frame) {
    let _ = target.render_with_iridescence_maps(frame, &[], 1);
}
