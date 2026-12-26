//! Old ordinary CPU rendering intentionally has no per-draw world clipping option.
mod r64_world_clip_support;
use r64_world_clip_support as support;
use tria_render::SoftwareFramebuffer;

#[test]
fn r64_legacy_world_cutaway_gap() {
    support::exercise(
        "legacy",
        |frame, _request, workers| {
            let mut fb = SoftwareFramebuffer::new(64, 64).unwrap();
            fb.render_with_workers(frame, workers).unwrap();
            fb
        },
        false,
    );
}
