//! Old control: actual ordinary render only. No unavailable depth is read.
#![cfg(not(target_arch = "wasm32"))]
mod r86_gpu_depth_capture_support;

#[test]
#[ignore = "requires native Full1/Full4/Tier1; old-red only with explicit R86 evidence environment"]
fn r86_actual_ordinary_depth_capture_legacy() {
    r86_gpu_depth_capture_support::run::<()>(None, None);
    assert!(
        std::env::var_os("TRIA_R86_GPU_DEPTH_EXPECT_OLD_RED").is_none(),
        "R86 actual old has no public sampled opaque depth capture route; ordinary controls completed"
    );
}
