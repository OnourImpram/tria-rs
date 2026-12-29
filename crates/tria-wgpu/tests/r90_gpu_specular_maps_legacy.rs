//! Genuine old ordinary native two-slot specular scalar-baked chart controls.
#![cfg(not(target_arch = "wasm32"))]
mod r90_gpu_specular_maps_support;
#[test]
#[ignore = "requires native Full1/Full4 and forced Tier1"]
fn r90_gpu_specular_maps_legacy() {
    r90_gpu_specular_maps_support::run(None);
}
