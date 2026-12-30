//! Compile-only old absence witness. Do not execute this target in the old phase.
#![cfg(not(target_arch = "wasm32"))]
use tria_render::{Frame, SoftwareFramebuffer};

#[test]
fn compile_only_local_light_list_api() {
    let f = Frame::new(tria_math::Mat4::IDENTITY, tria_math::Vec3::Z);
    let mut t = SoftwareFramebuffer::new(1, 1).unwrap();
    let _ = t.render_with_conservative_local_light_lists(&f, 1);
}
