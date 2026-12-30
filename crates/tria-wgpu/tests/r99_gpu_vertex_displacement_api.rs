//! Compile-only test-first native authored vertex displacement map API.
#![cfg(not(target_arch = "wasm32"))]
use tria_render::{Frame, Texture, TextureTransform};
use tria_wgpu::{
    GpuDisplacementMapError, GpuDisplacementMapUv, GpuDrawDisplacementMap, Renderer, Stats, wgpu,
};

/// Type-check borrowed original-draw native displacement signature.
pub fn r99_gpu_vertex_displacement_api(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
    source: &std::sync::Arc<Texture>,
) -> Result<Stats, GpuDisplacementMapError> {
    r.render_with_displacement_maps(
        f,
        t,
        &[GpuDrawDisplacementMap {
            draw_index: 0,
            source,
            uv: GpuDisplacementMapUv::Primary,
            transform: TextureTransform::default(),
            scale: 0.25,
            bias: 0.0,
        }],
    )
}
