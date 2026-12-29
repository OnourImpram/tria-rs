//! Actual explicit native smooth screen-transmitted absorption and atomic denials.
#![cfg(not(target_arch = "wasm32"))]
mod r91_gpu_screen_absorption_support;
use tria_render::{Frame, ScreenRefractionSettings};
use tria_wgpu::{
    GpuError, GpuScreenRefractionAbsorptionError as E, GpuScreenRefractionStatus, Renderer, Stats,
    wgpu,
};
fn request(
    renderer: &mut Renderer,
    frame: &Frame,
    target: &wgpu::Texture,
    settings: ScreenRefractionSettings,
    color: [f32; 3],
    distance: f32,
) -> Result<(Stats, GpuScreenRefractionStatus), &'static str> {
    renderer
        .render_with_screen_refraction_absorption(frame, target, settings, color, distance)
        .map_err(|e| match e {
            E::InvalidAttenuationColor => "InvalidAttenuationColor",
            E::InvalidAttenuationDistance => "InvalidAttenuationDistance",
            E::InvalidRayLength => "InvalidRayLength",
            E::Gpu(GpuError::InvalidTarget) => "InvalidTarget",
            E::Gpu(GpuError::Frame(_)) => "Frame",
            E::Gpu(GpuError::Backend(_)) => "Backend",
            other => panic!("unexpected typed native screen absorption error: {other}"),
        })
}

#[test]
#[ignore = "requires genuine software Vulkan Full1/Full4 and forced Tier1"]
fn r91_gpu_screen_absorption_desired() {
    r91_gpu_screen_absorption_support::run(Some(request));
}
