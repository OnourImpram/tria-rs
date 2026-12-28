//! Separate desired API compilation sentinel; no unresolved desired-type imports.
use tria_render::{Frame, SoftwareFramebuffer};

#[allow(dead_code)]
fn probe(target: &mut SoftwareFramebuffer, frame: &Frame) {
    let _ = target.render_with_clearcoat_normal_maps(frame, &[], 1);
}
