//! Genuine ordinary legacy control, deliberately red only by explicit old flag.
#![cfg(not(target_arch = "wasm32"))]
mod r78_gpu_depth_only_support;
#[test]
#[ignore = "requires native software Vulkan Full1/Full4/Tier1"]
fn r78_gpu_depth_only_legacy() {
    r78_gpu_depth_only_support::run(true, |renderer, frame, target, _| {
        Ok(renderer.render(frame, target).unwrap())
    });
}
