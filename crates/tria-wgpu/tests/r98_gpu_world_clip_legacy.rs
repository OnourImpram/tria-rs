//! Actual ordinary unclipped images and independent authored sections.
#![cfg(not(target_arch = "wasm32"))]
mod r98_gpu_world_clip_support;
#[test]
#[ignore = "requires native Full1/Full4 and forced Tier1"]
fn r98_gpu_world_clip_legacy() {
    r98_gpu_world_clip_support::run(None);
}
