//! Genuine old ordinary native coat charts and scalar-baked references.
#![cfg(not(target_arch = "wasm32"))]
mod r89_gpu_clearcoat_factors_support;

#[test]
#[ignore = "requires native Full1/Full4 and forced Tier1"]
fn r89_gpu_clearcoat_factors_legacy() {
    r89_gpu_clearcoat_factors_support::run(None);
}
