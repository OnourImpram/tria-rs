//! Actual ordinary images, independent position-only bake and CPU snapshot.
#![cfg(not(target_arch = "wasm32"))]
mod r99_gpu_vertex_displacement_support;
#[test]
#[ignore = "requires native Full1/Full4 and forced Tier1"]
fn r99_gpu_vertex_displacement_legacy() {
    r99_gpu_vertex_displacement_support::run(None);
}
