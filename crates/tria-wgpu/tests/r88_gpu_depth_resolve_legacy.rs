//! Genuine old Full4 color and existing R86 API compatibility; no unavailable depth is read.
#![cfg(not(target_arch = "wasm32"))]
mod r88_gpu_depth_resolve_support;

#[test]
#[ignore = "requires native software Full4/Full1 and forced Tier1"]
fn r88_actual_full4_depth_resolve_legacy() {
    r88_gpu_depth_resolve_support::run(None);
}
