//! Desired separate CPU-only opacity mask binding, not a legacy behavior change.
//! The old product must first produce the healthy legacy proof and missing API
//! diagnostic, before the narrowly admitted feature is implemented.
#[path = "r69_opacity_mask_support/mod.rs"]
mod support;
use std::sync::Arc;
use support::*;
use tria_render::{
    ColorSpace, CompressedFormat, CompressedMip, CpuDrawOpacityMask, CpuOpacityMaskError,
    CpuOpacityMaskUv, Frame, SoftwareFramebuffer, Texture,
};

fn render_masked(
    output: &mut SoftwareFramebuffer,
    frame: &Frame,
    requests: &[CpuDrawOpacityMask<'_>],
    workers: usize,
) -> Result<(), CpuOpacityMaskError> {
    output.render_with_opacity_masks(frame, requests, workers)
}

#[test]
fn r69_opacity_masks_full_images_and_empty_binding() {
    let mut rows = 0;
    let mut changed = 0;
    for case in CASES {
        let source = source(case);
        let frame = frame(case);
        let request = CpuDrawOpacityMask {
            draw_index: 2,
            source: &source,
            uv: if case.complementary {
                CpuOpacityMaskUv::Complementary
            } else {
                CpuOpacityMaskUv::Primary
            },
            transform: transform(case),
        };
        for workers in [1, 4] {
            let name = format!("cpu{workers}--{}", case.name);
            let mut actual = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
            render_masked(&mut actual, &frame, &[request], workers).unwrap();
            let independent = rendered(&reference(case.desired), workers);
            capture(&actual, &format!("{name}--actual"), case.desired);
            capture(&independent, &format!("{name}--reference"), case.desired);
            assert_eq!(buffers(&actual), buffers(&independent));

            let ordinary = rendered(&frame, workers);
            let mut empty = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
            render_masked(&mut empty, &frame, &[], workers).unwrap();
            capture(&empty, &format!("{name}--empty"), case.legacy);
            assert_eq!(buffers(&empty), buffers(&ordinary));
            let before = buffers(&empty);
            let after = buffers(&actual);
            let rgba_diff = before
                .0
                .as_chunks::<4>()
                .0
                .iter()
                .zip(after.0.as_chunks::<4>().0)
                .filter(|(a, b)| a != b)
                .count();
            let depth_diff = before
                .1
                .as_chunks::<4>()
                .0
                .iter()
                .zip(after.1.as_chunks::<4>().0)
                .filter(|(a, b)| a != b)
                .count();
            assert_eq!(rgba_diff, desired_difference(case));
            assert_eq!(depth_diff, rgba_diff);
            for pixel in [[20, 24], [43, 39]] {
                // These are geometric picks; independent opacity is a color
                // admission only, not a new query/selection contract.
                assert_eq!(frame.pick_pixel(pixel, [SIZE; 2]).unwrap().unwrap().draw, 2);
            }
            changed += rgba_diff;
            rows += 1;
            println!(
                "R69_OPACITY_CULLED mode=cpu{workers} case={} old_red={} masked_red={} changed_pixels={rgba_diff} rgba_depth=exact empty_legacy=exact geometry_pick=exact",
                case.name,
                red_count(case.legacy),
                red_count(case.desired)
            );
        }
    }
    println!("R69_OPACITY_CULLED_SUMMARY rows={rows} changed_pixels={changed}");
    assert_eq!(rows, 20);
    assert_eq!(changed, 7168);
}

#[test]
fn r69_opacity_mask_admission_is_atomic() {
    let case = CASES[0];
    let frame = frame(case);
    let source = source(case);
    let request = CpuDrawOpacityMask {
        draw_index: 2,
        source: &source,
        uv: CpuOpacityMaskUv::Primary,
        transform: transform(case),
    };
    let mut output = rendered(&frame, 1);
    let before = buffers(&output);
    let wrong_color = source.clone().with_color_space(ColorSpace::Srgb);
    let compressed = Texture::from_compressed(
        4,
        4,
        CompressedFormat::Bc7RgbaUnorm,
        vec![CompressedMip {
            width: 4,
            height: 4,
            data: vec![0; 16],
        }],
    )
    .unwrap();
    let mut cast = frame.clone();
    cast.draws[2].shadows.cast = true;
    let mut selected = frame.clone();
    selected.draws[2].selected = true;
    let mut opaque = frame.clone();
    Arc::make_mut(&mut opaque.draws[2].material).alpha_cutoff = None;
    let mut blended = frame.clone();
    Arc::make_mut(&mut blended.draws[2].material).blend = true;
    let mut nonfinite = request;
    nonfinite.transform.scale[0] = f32::NAN;
    let mut overflow = request;
    overflow.transform.scale[0] = f32::MAX;
    overflow.transform.offset[0] = f32::MAX;
    let invalid = [
        (
            "ordinal",
            &frame,
            vec![CpuDrawOpacityMask {
                draw_index: usize::MAX,
                ..request
            }],
            CpuOpacityMaskError::InvalidDraw {
                draw_index: usize::MAX,
            },
        ),
        (
            "duplicate",
            &frame,
            vec![request, request],
            CpuOpacityMaskError::DuplicateDraw { draw_index: 2 },
        ),
        (
            "missing-chart",
            &frame,
            vec![CpuDrawOpacityMask {
                uv: CpuOpacityMaskUv::Complementary,
                ..request
            }],
            CpuOpacityMaskError::MissingSecondaryUv { draw_index: 2 },
        ),
        (
            "srgb",
            &frame,
            vec![CpuDrawOpacityMask {
                source: &wrong_color,
                ..request
            }],
            CpuOpacityMaskError::UnsupportedSource { draw_index: 2 },
        ),
        (
            "compressed",
            &frame,
            vec![CpuDrawOpacityMask {
                source: &compressed,
                ..request
            }],
            CpuOpacityMaskError::UnsupportedSource { draw_index: 2 },
        ),
        (
            "cast",
            &cast,
            vec![request],
            CpuOpacityMaskError::UnsupportedSurface { draw_index: 2 },
        ),
        (
            "selected",
            &selected,
            vec![request],
            CpuOpacityMaskError::UnsupportedSurface { draw_index: 2 },
        ),
        (
            "no-cutoff",
            &opaque,
            vec![request],
            CpuOpacityMaskError::UnsupportedSurface { draw_index: 2 },
        ),
        (
            "authored-blend",
            &blended,
            vec![request],
            CpuOpacityMaskError::UnsupportedSurface { draw_index: 2 },
        ),
        (
            "nonfinite-transform",
            &frame,
            vec![nonfinite],
            CpuOpacityMaskError::InvalidTransform { draw_index: 2 },
        ),
        (
            "finite-overflow-transform",
            &frame,
            vec![overflow],
            CpuOpacityMaskError::InvalidTransform { draw_index: 2 },
        ),
    ];
    // The first valid draw precedes invalid entries in some requests to
    // ensure whole-slice prevalidation, not a partial framebuffer update.
    for (name, source_frame, requests, expected) in invalid {
        assert_eq!(
            render_masked(&mut output, source_frame, &requests, 4),
            Err(expected)
        );
        assert_eq!(buffers(&output), before, "{name} mutated the framebuffer");
        println!("R69_OPACITY_REJECT case={name} atomic_rgba_depth=exact");
    }
    println!("R69_OPACITY_REJECT_SUMMARY cases=11 atomic=true");
}
