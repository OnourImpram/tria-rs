//! Actual old route: all positive references use currently available APIs.
//! Explicit desired API is independently compile-red, never claimed called here.
use tria_wgpu::{
    GpuEnvironmentBackgroundFallback, GpuEnvironmentBackgroundStatus, Options, RenderTier,
    Renderer, Stats, wgpu,
};
#[path = "r83_gpu_background_yaw_support/mod.rs"]
mod support;

#[test]
#[ignore = "requires actual native GPU; old-red only with explicit R83 proof environment"]
fn r83_actual_legacy_background_yaw() {
    for mode in support::FULL {
        support::run_full(mode, true, support::legacy_capture);
        support::run_denials(mode, true, None);
    }
    support::run_denials(support::TIER1, true, None);
    println!("R83_TERMINAL old_expected_misses=34 healthy=16 atomic_attempts=0");
    assert!(
        std::env::var_os("TRIA_R83_GPU_YAW_EXPECT_OLD_RED").is_none(),
        "R83 actual old missing visible background yaw: 34 full-image targets"
    );
}
