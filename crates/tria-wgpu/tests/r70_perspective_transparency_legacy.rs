//! Executable legacy baseline; its terminal can deliberately require the absent opt-in.
#![cfg(not(target_arch = "wasm32"))]
#[path = "r70_perspective_transparency_support/mod.rs"]
mod support;

#[test]
fn r70_legacy_perspective_transparency_cpu() {
    support::exercise_cpu(
        false,
        |f| {
            f.sort();
            "legacy"
        },
        |stage, camera, cull| {
            (
                stage
                    .extract_with_camera(camera.view, camera.projection, camera.eye, cull)
                    .unwrap(),
                "legacy",
            )
        },
    );
}

#[test]
#[ignore = "requires a real native software Vulkan adapter"]
fn r70_legacy_perspective_transparency_gpu() {
    support::exercise_gpu(false, |gpu, f| {
        (
            gpu.render_to_rgba(f, support::IMAGE_SIZE, support::IMAGE_SIZE)
                .unwrap(),
            "legacy",
        )
    });
}
