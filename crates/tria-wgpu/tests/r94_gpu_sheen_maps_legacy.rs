//! Genuine old ordinary native two-slot sheen scalar-baked chart controls.
#![cfg(not(target_arch = "wasm32"))]
mod r94_gpu_sheen_maps_support;
#[test]
#[ignore = "requires native Full1/Full4 and forced Tier1"]
fn r94_gpu_sheen_maps_legacy() {
    r94_gpu_sheen_maps_support::run(None);
}
