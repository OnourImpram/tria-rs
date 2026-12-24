//! Actual full/downlevel adapter regression for point-shadow face selection.
#![cfg(not(target_arch = "wasm32"))]
#[path = "../../tria-render/tests/support/r28_point_shadow_seam.rs"]
mod seam;

use tria_wgpu::{Options, Renderer};

#[test]
#[ignore = "requires a real adapter"]
fn biased_point_shadow_receiver_uses_the_face_that_covers_it() {
    let mut failures = Vec::new();
    for (force_tier1, sample_count) in [(false, 1), (false, 4), (true, 1)] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            shadow_size: seam::RESOLUTION,
            force_tier1,
            sample_count,
            ..Default::default()
        }))
        .unwrap();
        eprintln!("{} {:?}", gpu.backend_label(), gpu.adapter_info());
        for case in seam::CASES {
            let mut read = |blocked, shadow| {
                let frame = seam::frame(case, blocked, shadow);
                let rgba = gpu
                    .render_to_rgba(&frame, seam::SIZE, seam::SIZE)
                    .unwrap()
                    .rgba;
                let index = (4 * (seam::SIZE * (seam::SIZE / 2) + seam::SIZE / 2)) as usize;
                rgba[index..index + 4].try_into().unwrap()
            };
            seam::check_pixels(
                case,
                read(false, true),
                read(true, false),
                read(true, true),
                &mut failures,
            );
        }
    }
    assert!(
        failures.is_empty(),
        "Point-shadow controls failed: {failures:?}"
    );
}
