//! Genuine old native screen-refraction and independent baked absorption references.
#![cfg(not(target_arch = "wasm32"))]
mod r91_gpu_screen_absorption_support;

#[test]
#[ignore = "requires genuine software Vulkan Full1/Full4 and forced Tier1"]
fn r91_gpu_screen_absorption_legacy() {
    r91_gpu_screen_absorption_support::run(None);
}
