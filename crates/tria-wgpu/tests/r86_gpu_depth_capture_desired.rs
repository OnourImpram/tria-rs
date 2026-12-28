//! Required native completed sampled opaque depth capture API.
#![cfg(not(target_arch = "wasm32"))]
mod r86_gpu_depth_capture_support;

use tria_render::Frame;
use tria_wgpu::{GpuDepthCapture, GpuDepthCaptureError as E, GpuError, Renderer, Stats, wgpu};

fn request(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
) -> Result<(Stats, GpuDepthCapture), &'static str> {
    let (stats, capture) = r.render_with_depth_capture(f, t).map_err(|e| match e {
        E::InvalidTarget => "InvalidTarget",
        E::UnsupportedTier => "UnsupportedTier",
        E::UnsupportedSamples => "UnsupportedSamples",
        E::UnsupportedFrame => "UnsupportedFrame",
        E::Gpu(GpuError::Frame(_)) => "Frame",
        E::Gpu(GpuError::Backend(_)) => "Backend",
        other => panic!("unexpected typed depth capture error: {other}"),
    })?;
    assert_eq!([capture.width(), capture.height()], [t.width(), t.height()]);
    Ok((stats, capture))
}
fn view(capture: &GpuDepthCapture) -> &wgpu::TextureView {
    capture.view()
}
#[test]
#[ignore = "requires native software or physical Full1; ordinary Full4/Tier1 controls"]
fn r86_actual_opaque_depth_capture_desired() {
    r86_gpu_depth_capture_support::run(Some(request), Some(view));
}
