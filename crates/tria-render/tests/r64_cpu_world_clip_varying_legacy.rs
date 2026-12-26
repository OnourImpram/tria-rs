//! Old ordinary native rendering: genuine varying-W cutaway capability gap.
mod r64_world_clip_varying_support;
use r64_world_clip_varying_support as support;
use tria_render::SoftwareFramebuffer;

#[test]
fn r64_legacy_world_cutaway_varying_w_gap() {
    support::exercise(
        "legacy",
        |frame, workers| {
            let mut fb = SoftwareFramebuffer::new(64, 64).unwrap();
            fb.render_with_workers(frame, workers).unwrap();
            fb
        },
        false,
    );
}
