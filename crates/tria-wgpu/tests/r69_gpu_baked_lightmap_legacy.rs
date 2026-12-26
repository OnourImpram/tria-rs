//! Executable old API baseline; native render ignores explicit baked requests.
//! The actual old red must occur only at the terminal assertion after all
//! independent GPU references, same-mode images and unchanged controls.
#![cfg(not(target_arch = "wasm32"))]
#[path = "r69_gpu_baked_lightmap_support/mod.rs"]
mod support;

#[test]
fn r69_baked_lightmap_cpu_reference() {
    support::exercise_cpu();
}

#[test]
#[ignore = "requires a real native GPU adapter"]
fn r69_gpu_baked_lightmap_legacy() {
    support::exercise_gpu(false, |gpu, fixture, _mode| {
        (
            gpu.render_to_rgba(&fixture.ordinary, support::SIZE, support::SIZE)
                .unwrap(),
            "legacy",
        )
    });
}
