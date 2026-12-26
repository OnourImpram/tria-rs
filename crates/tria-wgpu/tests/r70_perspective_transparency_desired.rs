//! Separate compile-red target for the proposed opt-in, then actual native desired proof.
#![cfg(not(target_arch = "wasm32"))]
#[path = "r70_perspective_transparency_support/mod.rs"]
mod support;
use tria_render::{PerspectiveTransparencySortFallback, PerspectiveTransparencySortStatus};

fn label(status: PerspectiveTransparencySortStatus) -> &'static str {
    match status {
        PerspectiveTransparencySortStatus::Applied => "applied",
        PerspectiveTransparencySortStatus::NoTransparentDraws => "no-transparent",
        PerspectiveTransparencySortStatus::LegacyFallback(
            PerspectiveTransparencySortFallback::UnsupportedCamera,
        ) => "unsupported-camera",
        PerspectiveTransparencySortStatus::LegacyFallback(
            PerspectiveTransparencySortFallback::UnsupportedGroup,
        ) => "unsupported-group",
    }
}
#[test]
fn r70_requested_perspective_transparency_cpu() {
    support::exercise_cpu(
        true,
        |f| label(f.sort_with_perspective_transparency_depth()),
        |stage, camera, cull| {
            let (frame, status) = stage
                .extract_with_perspective_transparency_depth(
                    camera.view,
                    camera.projection,
                    camera.eye,
                    cull,
                )
                .unwrap();
            (frame, label(status))
        },
    );
}
#[test]
#[ignore = "requires a real native software Vulkan adapter"]
fn r70_requested_perspective_transparency_gpu() {
    support::exercise_gpu(true, |gpu, f| {
        let (image, status) = gpu
            .render_to_rgba_with_perspective_transparency_depth(
                f,
                support::IMAGE_SIZE,
                support::IMAGE_SIZE,
            )
            .unwrap();
        (image, label(status))
    });
}
