//! Compile-only old API absence probe; no GPU execution or unrelated missing type.
#![cfg(not(target_arch = "wasm32"))]
use tria_render::Frame;
use tria_wgpu::{Renderer, wgpu};

/// The separately selected old compile target must report these two missing
/// native methods, rather than a dependent unresolved result type.
pub fn r74_display_capture_surface(renderer: &mut Renderer, frame: &Frame, target: &wgpu::Texture) {
    let _ = renderer.capture_display(frame, 8, 8);
    let _ = renderer.render_with_display_maps(frame, target, &[]);
}
