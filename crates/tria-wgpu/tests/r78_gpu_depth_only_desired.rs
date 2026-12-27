//! Required bounded static native depth-only per-render option.
#![cfg(not(target_arch = "wasm32"))]
mod r78_gpu_depth_only_support;
use tria_wgpu::{GpuDepthOnlyError, GpuError};
#[test]
#[ignore = "requires native software Vulkan Full1/Full4/Tier1"]
fn r78_gpu_depth_only_desired() {
    r78_gpu_depth_only_support::run(false, |renderer, frame, target, requests| {
        renderer
            .render_with_depth_only_draws(frame, target, requests)
            .map_err(|e| match e {
                GpuDepthOnlyError::TooManyDraws { .. } => "TooManyDraws",
                GpuDepthOnlyError::InvalidDraw { .. } => "InvalidDraw",
                GpuDepthOnlyError::DuplicateDraw { .. } => "DuplicateDraw",
                GpuDepthOnlyError::UnsupportedDraw { .. } => "UnsupportedDraw",
                GpuDepthOnlyError::UnsupportedFrame => "UnsupportedFrame",
                GpuDepthOnlyError::Gpu(GpuError::InvalidTarget) => "InvalidTarget",
                GpuDepthOnlyError::Gpu(GpuError::Frame(_)) => "Frame",
                other => panic!("unexpected native depth-only error: {other}"),
            })
    });
}
