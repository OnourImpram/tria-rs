//! Genuine old native GPU completed display copy and analytically different target.
#![cfg(not(target_arch = "wasm32"))]
mod r74_display_lut_support;

#[test]
#[ignore = "requires actual software Vulkan; old expected capability gap"]
fn r74_gpu_display_lut_legacy() {
    r74_display_lut_support::exercise("legacy", None);
}
