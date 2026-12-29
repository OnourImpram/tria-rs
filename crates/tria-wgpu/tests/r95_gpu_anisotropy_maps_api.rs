//! Compile-only test-first native authored anisotropy map API.
#![cfg(not(target_arch = "wasm32"))]
use tria_render::{CpuAnisotropyMapUv, Frame, Texture, TextureTransform};
use tria_wgpu::{GpuAnisotropyMapsError, GpuDrawAnisotropyMap, Renderer, Stats, wgpu};

/// Type-check borrowed immutable source and explicit original-draw renderer signature.
pub fn r95_anisotropy_maps_api(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
    source: &std::sync::Arc<Texture>,
) -> Result<Stats, GpuAnisotropyMapsError> {
    r.render_with_anisotropy_maps(
        f,
        t,
        &[GpuDrawAnisotropyMap {
            draw_index: 0,
            source,
            uv: CpuAnisotropyMapUv::Primary,
            transform: TextureTransform::default(),
        }],
    )
}
