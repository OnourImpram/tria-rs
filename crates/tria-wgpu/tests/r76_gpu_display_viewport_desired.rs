//! Required future explicit native GPU viewport route, absent from the old source.
mod r76_display_viewport_support;
use tria_wgpu::{GpuDisplayViewportError, GpuError};
#[test]
#[ignore = "requires native software Vulkan Full1/Full4/Tier1"]
fn r76_gpu_display_viewport_desired() {
    r76_display_viewport_support::run(false, |renderer, frame, target, origin, size| {
        renderer
            .render_display_viewport(frame, target, origin, size)
            .map_err(|e| match e {
                GpuDisplayViewportError::InvalidTarget => "InvalidTarget",
                GpuDisplayViewportError::InvalidRectangle => "InvalidRectangle",
                GpuDisplayViewportError::ScratchLimit => "ScratchLimit",
                GpuDisplayViewportError::UnsupportedFrame => "UnsupportedFrame",
                GpuDisplayViewportError::Gpu(GpuError::Frame(_)) => "Frame",
                other => panic!("unexpected native viewport error: {other}"),
            })
    });
}
