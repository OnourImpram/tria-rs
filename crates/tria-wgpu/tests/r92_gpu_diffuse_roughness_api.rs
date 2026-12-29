//! Compile-only test-first explicit native independent direct diffuse roughness.
#![cfg(not(target_arch = "wasm32"))]
use tria_render::Frame;
use tria_wgpu::{
    GpuDiffuseRoughnessError, GpuDiffuseRoughnessMap, GpuDrawDiffuseRoughness, Renderer, Stats,
    wgpu,
};

/// Type-check the independent borrowed red map, represented scalar and native target.
pub fn r92_diffuse_roughness_api(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
    roughness: f32,
    map: Option<GpuDiffuseRoughnessMap<'_>>,
) -> Result<Stats, GpuDiffuseRoughnessError> {
    r.render_with_diffuse_roughness(
        f,
        t,
        &[GpuDrawDiffuseRoughness {
            draw_index: 0,
            roughness,
            map,
        }],
    )
}
