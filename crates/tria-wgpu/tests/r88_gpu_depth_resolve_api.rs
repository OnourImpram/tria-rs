//! Compile-only test-first contract; old source must reject precisely the absent method.
#![cfg(not(target_arch = "wasm32"))]
use tria_render::Frame;
use tria_wgpu::{GpuDepthCapture, GpuDepthCaptureError, Renderer, Stats, wgpu};

/// Type-check the explicit Full4 minimum-depth capture signature.
pub fn r88_min_sample_depth_api(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
) -> Result<(Stats, GpuDepthCapture), GpuDepthCaptureError> {
    r.render_with_min_sample_depth_capture(f, t)
}
