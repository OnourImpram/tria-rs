//! Genuine old GPU direct Physical diffuse coupled to GGX; no desired API call.
#![cfg(not(target_arch = "wasm32"))]
mod r92_gpu_diffuse_roughness_support;
#[test]
#[ignore = "requires native Full1/Full4 and forced Tier1"]
fn r92_gpu_diffuse_roughness_legacy() {
    r92_gpu_diffuse_roughness_support::run(None);
}
