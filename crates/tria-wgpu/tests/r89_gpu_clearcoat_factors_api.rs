//! Compile-only test-first contract for explicit native packed coat factors.
#![cfg(not(target_arch = "wasm32"))]
use tria_render::Frame;
use tria_wgpu::{GpuClearcoatFactorsError, GpuDrawClearcoatFactors, Renderer, Stats, wgpu};

/// Type-check the clearcoat factors signature without running a renderer.
pub fn r89_clearcoat_factors_api(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
    requests: &[GpuDrawClearcoatFactors<'_>],
) -> Result<Stats, GpuClearcoatFactorsError> {
    r.render_with_clearcoat_factors(f, t, requests)
}
