//! Compile-only test-first explicit native indirect IBL visibility.
#![cfg(not(target_arch = "wasm32"))]
use tria_render::Frame;
use tria_wgpu::{GpuIblOcclusionError, Renderer, Stats, wgpu};

/// Type-check the explicit original draw ordinals and native target.
pub fn r93_ibl_occlusion_api(
    renderer: &mut Renderer,
    frame: &Frame,
    target: &wgpu::Texture,
    ordinals: &[usize],
) -> Result<Stats, GpuIblOcclusionError> {
    renderer.render_with_ibl_occlusion(frame, target, ordinals)
}
