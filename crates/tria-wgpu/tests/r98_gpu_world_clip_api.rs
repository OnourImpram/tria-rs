//! Compile-only test-first native world-space section volumes.
#![cfg(not(target_arch = "wasm32"))]
use tria_render::Frame;
use tria_wgpu::{
    GpuClipKeep, GpuDrawClipVolume, GpuWorldClipPlane, GpuWorldClipVolumeError, Renderer, Stats,
    wgpu,
};

/// Type-check the explicit original-draw native section-volume signature.
pub fn r98_world_clip_api(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
) -> Result<Stats, GpuWorldClipVolumeError> {
    let planes = [GpuWorldClipPlane {
        normal: tria_math::Vec3::X,
        constant: 0.0,
    }];
    r.render_with_world_clip_volumes(
        f,
        t,
        &[GpuDrawClipVolume {
            draw_index: 0,
            planes: &planes,
            keep: GpuClipKeep::All,
        }],
    )
}
