//! Genuine old native scalar-baked anisotropy reference, never calls missing API.
#![cfg(not(target_arch = "wasm32"))]
mod r95_gpu_anisotropy_maps_support;
#[test]
#[ignore = "requires native Full1/Full4 and forced Tier1"]
fn r95_gpu_anisotropy_maps_legacy() {
    r95_gpu_anisotropy_maps_support::run(None);
}
