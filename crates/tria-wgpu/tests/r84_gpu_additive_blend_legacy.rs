//! Genuine ordinary source-over control. Only explicit old-red mode must fail.
#![cfg(not(target_arch = "wasm32"))]
mod r84_gpu_additive_blend_support;

#[test]
#[ignore = "requires actual native software Vulkan Full1/Full4/Tier1"]
fn r84_gpu_additive_blend_legacy() {
    r84_gpu_additive_blend_support::run(true, |renderer, frame, target, _| {
        Ok(renderer.render(frame, target).unwrap())
    });
}
