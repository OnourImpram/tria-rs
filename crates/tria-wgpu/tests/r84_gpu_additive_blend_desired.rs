//! Required explicit native straight-alpha additive mesh profile.
#![cfg(not(target_arch = "wasm32"))]
mod r84_gpu_additive_blend_support;
use tria_wgpu::{GpuAdditiveBlendError, GpuError};

#[test]
#[ignore = "requires actual native software Vulkan Full1/Full4/Tier1"]
fn r84_gpu_additive_blend_desired() {
    r84_gpu_additive_blend_support::run(false, |renderer, frame, target, requests| {
        renderer
            .render_with_additive_blended_draws(frame, target, requests)
            .map_err(|e| match e {
                GpuAdditiveBlendError::TooManyDraws { count } => {
                    assert_eq!(count, requests.len());
                    "TooManyDraws"
                }
                GpuAdditiveBlendError::InvalidDraw { draw_index } => {
                    assert_eq!(draw_index, usize::MAX);
                    "InvalidDraw"
                }
                GpuAdditiveBlendError::DuplicateDraw { draw_index } => {
                    assert_eq!(draw_index, 0);
                    "DuplicateDraw"
                }
                GpuAdditiveBlendError::UnsupportedDraw { draw_index } => {
                    assert_eq!(draw_index, 0);
                    "UnsupportedDraw"
                }
                GpuAdditiveBlendError::UnsupportedTier => "UnsupportedTier",
                GpuAdditiveBlendError::UnsupportedFrame => "UnsupportedFrame",
                GpuAdditiveBlendError::Gpu(GpuError::InvalidTarget) => "InvalidTarget",
                GpuAdditiveBlendError::Gpu(GpuError::Frame(_)) => "Frame",
                other => panic!("unexpected native additive blend error: {other}"),
            })
    });
}
