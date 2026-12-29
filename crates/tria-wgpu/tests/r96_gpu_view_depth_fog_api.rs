//! Compile-only test-first native explicit positive view-depth fog.
#![cfg(not(target_arch = "wasm32"))]
use tria_render::Frame;
use tria_wgpu::{
    GpuDrawViewDepthFog, GpuViewDepthFogError, GpuViewDepthFogProfile, Renderer, Stats, wgpu,
};

/// Type-check the selected original-draw native signature.
pub fn r96_view_depth_fog_api(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
) -> Result<Stats, GpuViewDepthFogError> {
    r.render_with_view_depth_fog(
        f,
        t,
        &[GpuDrawViewDepthFog {
            draw_index: 0,
            profile: GpuViewDepthFogProfile::Smoothstep {
                color: [1.0; 3],
                near: 1.0,
                far: 3.0,
            },
        }],
    )
}
