//! Raw one-pixel MASK coverage must be decided before scene color or depth.
#[path = "support/r29_raw_mask.rs"]
mod raw_mask;

use raw_mask::{ALPHAS, Alpha, Raw, SHAPES, SIZE, Shape, count_diff, frame};
use tria_render::{Frame, SoftwareFramebuffer};

fn image(frame: &Frame) -> SoftwareFramebuffer {
    let mut out = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    out.render_with_workers(frame, 1).unwrap();
    out
}

fn differences(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> (usize, usize) {
    (
        count_diff(a.pixels(), b.pixels()),
        a.depth()
            .iter()
            .zip(b.depth())
            .filter(|(a, b)| a != b)
            .count(),
    )
}

#[test]
fn constant_raw_mask_is_exact_and_discards_before_color_and_depth() {
    let back_frame = frame(None, false);
    let blue_frame = frame(None, true);
    let back = image(&back_frame);
    let blue = image(&blue_frame);
    let mut failures = Vec::new();
    for shape in SHAPES {
        for alpha in ALPHAS {
            let effective = alpha.effective();
            let raw = Raw::masked(shape, alpha, effective);
            let lower = image(&frame(
                Some(raw.with_cutoff(Some(effective * 0.5))),
                false,
            ));
            let equal_frame = frame(Some(raw), false);
            let equal = image(&equal_frame);
            let zero = image(&frame(Some(raw.with_cutoff(Some(0.))), false));
            let above_raw = raw.with_cutoff(Some(effective.next_up()));
            let above_frame = frame(Some(above_raw), false);
            let above = image(&above_frame);
            let equal_with_blue = image(&frame(Some(raw), true));
            let above_with_blue_frame = frame(Some(above_raw), true);
            let above_with_blue = image(&above_with_blue_frame);
            let whole = image(&frame(
                Some(raw.with_cutoff(Some(1.0_f32.next_up()))),
                false,
            ));
            let visible = differences(&equal, &back);
            let uncovered = differences(&above, &back);
            let witness = differences(&above_with_blue, &blue);
            let equality = differences(&lower, &equal);
            let zero_equality = differences(&zero, &equal);
            println!(
                "R29 CPU {shape:?} {} effective={effective:?} visible={visible:?} lower_equal={equality:?} zero_equal={zero_equality:?} above={uncovered:?} witness={witness:?}",
                alpha.name
            );
            assert!(visible.0 > 0 && visible.1 > 0, "{shape:?} {alpha:?}");
            let sampled = equal
                .pixels()
                .iter()
                .zip(back.pixels())
                .position(|(a, b)| a != b)
                .unwrap();
            assert_eq!(equal.pixels()[sampled], [255, 0, 0, 255]);
            assert_eq!(equal_with_blue.pixels()[sampled], [255, 0, 0, 255]);
            assert_ne!(blue.pixels()[sampled], equal.pixels()[sampled]);
            assert_eq!(differences(&whole, &back), (0, 0));
            // Raw primitives remain outside the geometric pixel picker.
            let sampled = sampled as u32;
            let pixel = [sampled % SIZE, sampled / SIZE];
            let pick = |frame: &Frame| frame.pick_pixel(pixel, [SIZE; 2]).unwrap();
            assert!(pick(&back_frame).is_some() && pick(&blue_frame).is_some());
            assert_eq!(pick(&equal_frame), pick(&back_frame));
            assert_eq!(pick(&above_frame), pick(&back_frame));
            assert_eq!(pick(&above_with_blue_frame), pick(&blue_frame));
            if matches!(shape, Shape::Line | Shape::Point) {
                let behind = Raw {
                    behind: true,
                    ..raw
                };
                assert_eq!(
                    differences(&image(&frame(Some(behind), false)), &back),
                    (0, 0)
                );
            }
            if equality != (0, 0)
                || zero_equality != (0, 0)
                || uncovered != (0, 0)
                || witness != (0, 0)
            {
                failures.push(format!("{shape:?} {}", alpha.name));
            }
        }
    }
    assert!(
        failures.is_empty(),
        "R29 raw MASK coverage failures: {failures:?}"
    );
}

#[test]
fn explicit_zero_mask_is_not_opaque_and_varying_alpha_still_cuts_out() {
    let back = image(&frame(None, false));
    for shape in [Shape::Line, Shape::Point] {
        // Vertex colors accept finite signed values. An ordinary Opaque
        // primitive still ignores alpha; explicit zero MASK does not.
        let alpha = Alpha {
            name: "negative",
            factor: 1.,
            vertex: Some([-0.25; 2]),
        };
        let raw = Raw::masked(shape, alpha, 0.);
        let opaque = image(&frame(Some(raw.with_cutoff(None)), false));
        assert!(differences(&opaque, &back).0 > 0);
        let masked = image(&frame(Some(raw), false));
        assert_eq!(differences(&masked, &back), (0, 0));
    }
    for shape in [Shape::Line, Shape::NearClipped, Shape::NearClippedReversed] {
        let alpha = Alpha {
            name: "gradient",
            factor: 1.,
            vertex: Some([0.2, 0.8]),
        };
        let raw = Raw::masked(shape, alpha, 0.);
        let full = image(&frame(Some(raw), false));
        let mid = image(&frame(Some(raw.with_cutoff(Some(0.35))), false));
        let empty = image(&frame(Some(raw.with_cutoff(Some(1.))), false));
        let full_count = differences(&full, &back).0;
        let mid_count = differences(&mid, &back).0;
        assert!(
            mid_count > 0 && mid_count < full_count,
            "{shape:?} full={full_count}, mid={mid_count}"
        );
        assert_eq!(differences(&empty, &back), (0, 0));
        assert!(
            mid.pixels()
                .iter()
                .zip(full.pixels())
                .zip(back.pixels())
                .all(|((m, f), b)| m == f || m == b)
        );
    }
}
