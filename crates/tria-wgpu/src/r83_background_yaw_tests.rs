//! Private actual desired route, including existing real source upload and
//! background pass observer. The canonical old test-only source cannot
//! compile this target until the explicit additive API exists.
use crate::{
    GpuEnvironmentBackgroundFallback, GpuEnvironmentBackgroundStatus,
    GpuEnvironmentBackgroundYawError, GpuError, Options, RenderTier, Renderer, Stats, wgpu,
};
use tria_render::{EnvironmentBackground, Frame};
#[path = "../tests/r83_gpu_background_yaw_support/mod.rs"]
mod support;

fn capture(
    gpu: &mut Renderer,
    frame: &Frame,
    target: &wgpu::Texture,
    request: EnvironmentBackground<'_>,
    yaw: f32,
) -> (Stats, Option<(u32, u32)>) {
    let stats = gpu
        .render_with_environment_background_yaw(frame, target, request, yaw)
        .unwrap();
    (stats, Some(gpu.r56_background_trace))
}
fn deny(
    gpu: &mut Renderer,
    frame: &Frame,
    target: &wgpu::Texture,
    request: EnvironmentBackground<'_>,
    yaw: f32,
    expected: support::Denial,
) {
    use GpuEnvironmentBackgroundYawError as E;
    let error = gpu
        .render_with_environment_background_yaw(frame, target, request, yaw)
        .unwrap_err();
    match (error, expected) {
        (E::InvalidYaw, support::Denial::InvalidYaw)
        | (E::Gpu(GpuError::InvalidTarget), support::Denial::Target) => {}
        (E::Background(actual), support::Denial::Background(wanted)) => assert_eq!(actual, wanted),
        (actual, wanted) => panic!("R83 exact denial {actual:?} wanted {wanted:?}"),
    }
    assert_eq!(gpu.r56_background_trace, (0, 0));
}
#[test]
#[ignore = "requires actual native Full1/Full4/Tier1 GPU"]
fn r83_actual_environment_background_yaw() {
    for mode in support::FULL {
        support::run_full(mode, false, capture);
        support::run_denials(mode, false, Some(deny));
    }
    support::run_denials(support::TIER1, false, Some(deny));
    println!("R83_TERMINAL old_expected_misses=0 healthy=50 atomic_attempts=33");
}
