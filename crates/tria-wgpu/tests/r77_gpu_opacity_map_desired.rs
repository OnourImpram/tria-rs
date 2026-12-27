//! Required future bounded native independent decoded green MASK route.
#![cfg(not(target_arch = "wasm32"))]
mod r77_gpu_opacity_support;
use tria_wgpu::{GpuDrawOpacityMask, GpuError, GpuOpacityMaskError};
#[test]
#[ignore = "requires native software Vulkan Full1/Full4/Tier1"]
fn r77_gpu_opacity_map_desired() {
    r77_gpu_opacity_support::run(false, |renderer, frame, target, source| {
        let requests: Vec<_> = source
            .iter()
            .map(|r| GpuDrawOpacityMask {
                draw_index: r.draw_index,
                source: r.source,
                uv: r.uv,
                transform: r.transform,
            })
            .collect();
        renderer
            .render_with_opacity_masks(frame, target, &requests)
            .map_err(|e| match e {
                GpuOpacityMaskError::UnsupportedTier => "UnsupportedTier",
                GpuOpacityMaskError::InvalidDraw(_) => "InvalidDraw",
                GpuOpacityMaskError::DuplicateDraw(_) => "DuplicateDraw",
                GpuOpacityMaskError::MissingSecondaryUv(_) => "MissingSecondaryUv",
                GpuOpacityMaskError::UnsupportedSource(_) => "UnsupportedSource",
                GpuOpacityMaskError::UnsupportedSurface(_) => "UnsupportedSurface",
                GpuOpacityMaskError::InvalidTransform(_) => "InvalidTransform",
                GpuOpacityMaskError::Gpu(GpuError::InvalidTarget) => "InvalidTarget",
                GpuOpacityMaskError::Gpu(GpuError::Frame(_)) => "Frame",
                other => panic!("unexpected native opacity error: {other}"),
            })
    });
}
