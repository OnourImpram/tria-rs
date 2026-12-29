//! Separate sole additive API compile sentinel; no new error or medium type imports.
use tria_render::{Frame, ScreenRefractionSettings, SoftwareFramebuffer};

#[allow(dead_code)]
fn probe(target: &mut SoftwareFramebuffer, frame: &Frame) {
    let _ = target.render_with_screen_refraction_absorption(
        frame,
        ScreenRefractionSettings { ray_length: 1. },
        [0.25, 0.5, 1.],
        1.,
        1,
    );
}
