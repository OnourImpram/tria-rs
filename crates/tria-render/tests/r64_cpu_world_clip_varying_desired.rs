//! Proposed additive native world clipping must retain original interpolation.
mod r64_world_clip_varying_support;
use r64_world_clip_varying_support as support;
use tria_math::Vec3;
use tria_render::{CpuDrawClipPlane, CpuWorldClipError, Frame, SoftwareFramebuffer};

fn invoke(
    fb: &mut SoftwareFramebuffer,
    frame: &Frame,
    workers: usize,
) -> Result<(), CpuWorldClipError> {
    fb.render_with_world_clipping(
        frame,
        &[CpuDrawClipPlane {
            draw_index: 0,
            normal: Vec3::X,
            constant: 0.,
        }],
        workers,
    )
}
#[test]
fn r64_desired_world_cutaway_varying_w_continuity() {
    support::exercise(
        "desired",
        |frame, workers| {
            let mut fb = SoftwareFramebuffer::new(64, 64).unwrap();
            invoke(&mut fb, frame, workers).unwrap();
            fb
        },
        true,
    );
}
