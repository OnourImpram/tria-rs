//! Actual existing whole-target native renderer; explicit old baseline expects the gap.
mod r76_display_viewport_support;
use tria_wgpu::GpuError;
#[test]
#[ignore = "requires native software Vulkan Full1/Full4/Tier1"]
fn r76_gpu_display_viewport_legacy() {
    r76_display_viewport_support::run(true, |renderer, frame, target, _, _| {
        renderer.render(frame, target).map_err(|e| match e {
            GpuError::InvalidTarget => "InvalidTarget",
            other => panic!("unexpected legacy native viewport error: {other}"),
        })
    });
}
