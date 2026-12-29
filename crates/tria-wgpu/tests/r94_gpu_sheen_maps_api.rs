//! Compile-only test-first native two-slot fabric sheen map API.
#![cfg(not(target_arch = "wasm32"))]
use tria_render::Frame;
use tria_wgpu::{GpuDrawSheenMaps, GpuSheenMap, GpuSheenMapsError, Renderer, Stats, wgpu};

/// Type-check optional independent borrowed map slots and explicit native renderer signature.
pub fn r94_sheen_maps_api(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
    roughness: Option<GpuSheenMap<'_>>,
    color: Option<GpuSheenMap<'_>>,
) -> Result<Stats, GpuSheenMapsError> {
    r.render_with_sheen_maps(
        f,
        t,
        &[GpuDrawSheenMaps {
            draw_index: 0,
            roughness,
            color,
        }],
    )
}
