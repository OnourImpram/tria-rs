//! Separate selected compile sentinel: only the proposed method is referenced.
use tria_render::{Frame, SoftwareFramebuffer};

#[allow(dead_code)]
fn probe(target: &mut SoftwareFramebuffer, frame: &Frame) {
    let _ = target.render_with_depth_offsets(frame, &[], 1);
}
