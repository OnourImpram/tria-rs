//! Mathematical primitives for Tria.rs.
//!
//! Includes vectors (`Vec2`, `Vec3`, `Vec4`), rotations (`Quat`, `Euler`),
//! matrices (`Mat3`, `Mat4`), linear color (`Color`), curves (`CatmullRomCurve3`,
//! `CubicBezierCurve3`), planes (`Plane`), and bounding spheres (`BoundingSphere`).

mod color;
mod curve;
mod error;
mod euler;
mod mat3;
mod mat4;
mod quat;
mod vec2;
mod vec3;
mod vec4;

pub use color::Color;
pub use curve::{BoundingSphere, CatmullRomCurve3, CatmullRomType, CubicBezierCurve3, Plane};
pub use error::MathError;
pub use euler::{Euler, EulerOrder};
pub use mat3::Mat3;
pub use mat4::Mat4;
pub use quat::Quat;
pub use vec2::Vec2;
pub use vec3::Vec3;
pub use vec4::Vec4;
