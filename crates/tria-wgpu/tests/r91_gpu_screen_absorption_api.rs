//! Compile-only test-first explicit native GPU screen absorption.
#![cfg(not(target_arch = "wasm32"))]
use tria_render::{Frame, ScreenRefractionSettings};
use tria_wgpu::{
    GpuScreenRefractionAbsorptionError, GpuScreenRefractionStatus, Renderer, Stats, wgpu,
};

/// Type-check the native Full1 screen-transmitted RGB absorption signature.
pub fn r91_screen_absorption_api(
    renderer: &mut Renderer,
    frame: &Frame,
    target: &wgpu::Texture,
    settings: ScreenRefractionSettings,
    color: [f32; 3],
    distance: f32,
) -> Result<(Stats, GpuScreenRefractionStatus), GpuScreenRefractionAbsorptionError> {
    renderer.render_with_screen_refraction_absorption(frame, target, settings, color, distance)
}
