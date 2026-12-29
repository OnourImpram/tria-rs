//! Compile-only test-first native two-slot dielectric specular map API.
#![cfg(not(target_arch = "wasm32"))]
use tria_render::Frame;
use tria_wgpu::{GpuDrawSpecularMaps, GpuSpecularMap, GpuSpecularMapsError, Renderer, Stats, wgpu};

/// Type-check optional independent borrowed map slots and explicit native renderer signature.
pub fn r90_specular_maps_api(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
    intensity: Option<GpuSpecularMap<'_>>,
    color: Option<GpuSpecularMap<'_>>,
) -> Result<Stats, GpuSpecularMapsError> {
    r.render_with_specular_maps(
        f,
        t,
        &[GpuDrawSpecularMaps {
            draw_index: 0,
            intensity,
            color,
        }],
    )
}
