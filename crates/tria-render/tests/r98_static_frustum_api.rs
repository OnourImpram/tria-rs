//! Compile-only public API probe: old source must have exactly E0599.
#![cfg(not(target_arch = "wasm32"))]
use tria_render::{Frame, SoftwareFramebuffer};

#[test]
fn compile_only_static_frustum_api() {
    let f = Frame::new(tria_math::Mat4::IDENTITY, tria_math::Vec3::Z);
    let mut t = SoftwareFramebuffer::new(1, 1).unwrap();
    let _ = t.render_with_static_frustum_culling(&f, 1);
}
