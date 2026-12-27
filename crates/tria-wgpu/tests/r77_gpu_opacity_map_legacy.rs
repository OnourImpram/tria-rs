//! Genuine old unbound ordinary MASK behavior, permanently healthy by default.
#![cfg(not(target_arch = "wasm32"))]
mod r77_gpu_opacity_support;
#[test]
#[ignore = "requires native software Vulkan Full1/Full4/Tier1"]
fn r77_gpu_opacity_map_legacy() {
    r77_gpu_opacity_support::run(true, |renderer, frame, target, _| {
        Ok(renderer.render(frame, target).unwrap())
    });
}
