//! Compile-only witness for a new explicit displaced native frame snapshot.
use tria_render::Frame;

/// The exact old product has no such method.
pub fn probe(frame: &Frame) {
    let _ = frame.with_displacement_maps(&[]);
}
