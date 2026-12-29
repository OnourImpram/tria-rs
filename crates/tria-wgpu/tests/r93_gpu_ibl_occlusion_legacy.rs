//! Genuine old native IBL scalar-occlusion image, never the desired API.
#![cfg(not(target_arch = "wasm32"))]
mod r93_gpu_ibl_occlusion_support;

#[test]
#[ignore = "requires native Full1/Full4 and forced Tier1"]
fn r93_gpu_ibl_occlusion_legacy() {
    r93_gpu_ibl_occlusion_support::run(None);
}
