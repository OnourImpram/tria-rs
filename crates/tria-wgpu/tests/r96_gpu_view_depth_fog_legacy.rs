//! Genuine old native radial/unlit and independent baked references.
#![cfg(not(target_arch = "wasm32"))]
mod r96_gpu_view_depth_fog_support;
#[test]
#[ignore = "requires native Full1/Full4 and forced Tier1"]
fn r96_gpu_view_depth_fog_legacy() {
    r96_gpu_view_depth_fog_support::run(None);
}
