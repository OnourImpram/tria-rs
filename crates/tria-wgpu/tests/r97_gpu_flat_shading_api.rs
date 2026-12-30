//! Compile-only test-first native indexed geometric flat normals.
#![cfg(not(target_arch = "wasm32"))]
use tria_render::Frame;
use tria_wgpu::{GpuDrawFlatShading, GpuFlatShadingError, Renderer, Stats, wgpu};

/// Type-check the explicit original-draw native signature.
pub fn r97_flat_shading_api(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
) -> Result<Stats, GpuFlatShadingError> {
    r.render_with_flat_shading(f, t, &[GpuDrawFlatShading { draw_index: 0 }])
}
