//! Actual ordinary authored normals and independent baked face normals.
#![cfg(not(target_arch = "wasm32"))]
mod r97_gpu_flat_shading_support;
#[test]
#[ignore = "requires native Full1/Full4 and forced Tier1"]
fn r97_gpu_flat_shading_legacy() {
    r97_gpu_flat_shading_support::run(None);
}
