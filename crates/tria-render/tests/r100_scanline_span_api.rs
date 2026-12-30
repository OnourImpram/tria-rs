//! Compile-only old absence witness, not run on the old product source.
#![cfg(not(target_arch = "wasm32"))]
use tria_render::{Frame, SoftwareFramebuffer};

#[test]
fn compile_only_scanline_span_api() {
    let f = Frame::new(tria_math::Mat4::IDENTITY, tria_math::Vec3::Z);
    let mut t = SoftwareFramebuffer::new(1, 1).unwrap();
    let _ = t.render_with_conservative_scanline_spans(&f, 1);
}
