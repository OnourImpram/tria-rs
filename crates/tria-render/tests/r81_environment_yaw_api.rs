//! Separate compile-only missing-method witness. No invented type is imported.
use tria_render::{Frame, SoftwareFramebuffer};

#[allow(dead_code)]
fn probe(target: &mut SoftwareFramebuffer, frame: &Frame) {
    let _ = target.render_with_environment_yaw(frame, Default::default(), 1);
}
