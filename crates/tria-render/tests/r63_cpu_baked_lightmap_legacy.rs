//! Positive legacy actual contract, independent of the proposed API.
#[path = "r63_baked_lightmap_support/mod.rs"]
mod support;
use tria_render::SoftwareFramebuffer;

#[test]
fn r63_legacy_baked_lightmap_gap() {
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
