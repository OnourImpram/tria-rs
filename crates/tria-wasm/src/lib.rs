//! WebAssembly and JavaScript bindings for Tria.rs.

use wasm_bindgen::prelude::*;

/// Returns the semantic version string of the compiled `tria-wasm` package.
#[wasm_bindgen]
#[must_use]
pub fn tria_wasm_version() -> String {
    env!("CARGO_PKG_VERSION").to_string()
}

/// Evaluates a simple transform round-trip using `tria::math` to verify WASM bridge liveness.
#[wasm_bindgen]
#[must_use]
pub fn transform_point_identity(x: f32, y: f32, z: f32) -> Box<[f32]> {
    let p = tria::math::Mat4::IDENTITY
        .transform_point(tria::math::Vec3::new(x, y, z))
        .unwrap_or(tria::math::Vec3::ZERO);
    Box::new([p.x, p.y, p.z])
}
