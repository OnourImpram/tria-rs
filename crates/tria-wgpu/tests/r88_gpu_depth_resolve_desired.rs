//! Required explicit minimum of actual covered Full4 normalized depth samples.
#![cfg(not(target_arch = "wasm32"))]
mod r88_gpu_depth_resolve_support;

use tria_render::Frame;
use tria_wgpu::{GpuDepthCapture, GpuDepthCaptureError as E, GpuError, Renderer, Stats, wgpu};

fn request(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
) -> Result<(Stats, GpuDepthCapture), &'static str> {
    r.render_with_min_sample_depth_capture(f, t)
        .map_err(|e| match e {
            E::InvalidTarget => "InvalidTarget",
            E::UnsupportedTier => "UnsupportedTier",
            E::UnsupportedResolveSamples => "UnsupportedResolveSamples",
            E::UnsupportedFrame => "UnsupportedFrame",
            E::UnsupportedFormat => "UnsupportedFormat",
            E::CaptureBudget => "CaptureBudget",
            E::Gpu(GpuError::Frame(_)) => "Frame",
            E::Gpu(GpuError::Backend(_)) => "Backend",
            other => panic!("unexpected typed Full4 depth resolve error: {other}"),
        })
}

#[test]
#[ignore = "requires native software Full4/Full1 and forced Tier1"]
fn r88_actual_full4_depth_resolve_desired() {
    r88_gpu_depth_resolve_support::run(Some(request));
}
