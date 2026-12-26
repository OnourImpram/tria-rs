//! New immutable authored clip retiming desired contract, old API expected E0599.
mod r66_clip_retime_support;

use tria_animation::{AnimationError, Clip};

fn retime(clip: &Clip, scale: f32) -> Result<Clip, AnimationError> {
    clip.retimed(scale)
}

#[test]
fn r66_desired_retime_vectors() {
    r66_clip_retime_support::vectors("desired", retime);
}

#[test]
fn r66_desired_retime_rotations() {
    r66_clip_retime_support::rotations("desired", retime);
}

#[test]
fn r66_desired_retime_domain() {
    r66_clip_retime_support::domain(retime);
}
