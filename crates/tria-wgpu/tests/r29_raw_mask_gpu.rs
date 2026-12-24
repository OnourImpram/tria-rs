//! Actual adapter witness for ordinary one-pixel MASK coverage.
#![cfg(not(target_arch = "wasm32"))]
#[path = "../../tria-render/tests/support/r29_raw_mask.rs"]
mod raw_mask;

use raw_mask::{ALPHAS, Alpha, Raw, SHAPES, SIZE, Shape, count_diff, frame};
use tria_render::Frame;
use tria_wgpu::{Options, RenderTier, Renderer};

fn image(gpu: &mut Renderer, frame: &Frame) -> Vec<[u8; 4]> {
    gpu.render_to_rgba(frame, SIZE, SIZE)
        .unwrap()
        .rgba
        .as_chunks::<4>()
        .0
        .to_vec()
}

#[test]
#[ignore = "requires a real adapter"]
fn raw_points_and_lines_apply_explicit_mask_before_color_and_depth() {
    let mut failures = Vec::new();
    for (force_tier1, sample_count, tier) in [
        (false, 1, RenderTier::WebGpuFull),
        (false, 4, RenderTier::WebGpuFull),
        (true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            sample_count,
            shadow_size: 0,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), sample_count);
        eprintln!(
            "R29 {tier:?} samples={sample_count} {:?}",
            gpu.adapter_info()
        );
        let back = image(&mut gpu, &frame(None, false));
        let blue = image(&mut gpu, &frame(None, true));
        assert!(count_diff(&back, &blue) > 0);
        for shape in SHAPES {
            for alpha in ALPHAS {
                let effective = alpha.effective();
                let raw = Raw::masked(shape, alpha, effective);
                let lower = image(
                    &mut gpu,
                    &frame(Some(raw.with_cutoff(Some(effective * 0.5))), false),
                );
                let equal = image(&mut gpu, &frame(Some(raw), false));
                let zero = image(&mut gpu, &frame(Some(raw.with_cutoff(Some(0.))), false));
                // A normal positive cutoff for zero avoids requiring GPU
                // preservation of subnormal constants. Fractional above
                // thresholds are exactly one f32 ULP, not an epsilon.
                let high = if effective == 0. {
                    0.125
                } else {
                    effective.next_up()
                };
                let above_raw = raw.with_cutoff(Some(high));
                let above = image(&mut gpu, &frame(Some(above_raw), false));
                let above_with_blue = image(&mut gpu, &frame(Some(above_raw), true));
                let whole = image(
                    &mut gpu,
                    &frame(Some(raw.with_cutoff(Some(1.0_f32.next_up()))), false),
                );
                let visible = count_diff(&equal, &back);
                let equality = count_diff(&lower, &equal);
                let zero_equality = count_diff(&zero, &equal);
                let uncovered = count_diff(&above, &back);
                let witness = count_diff(&above_with_blue, &blue);
                eprintln!(
                    "R29 GPU {tier:?} samples={sample_count} {shape:?} {} effective={effective:?} visible={visible} lower_equal={equality} zero_equal={zero_equality} above={uncovered} witness={witness}",
                    alpha.name
                );
                assert!(
                    visible > 0,
                    "empty positive-control {tier:?} {shape:?} {alpha:?}"
                );
                assert_eq!(count_diff(&whole, &back), 0, "whole-draw MASK control");
                if matches!(shape, Shape::Line | Shape::Point) {
                    let behind = Raw {
                        behind: true,
                        ..raw
                    };
                    assert_eq!(
                        count_diff(&image(&mut gpu, &frame(Some(behind), false)), &back),
                        0
                    );
                }
                if equality != 0 || zero_equality != 0 || uncovered != 0 || witness != 0 {
                    failures.push(format!(
                        "{tier:?} {sample_count}× {shape:?} {}",
                        alpha.name
                    ));
                }
            }
        }
        for shape in [Shape::Line, Shape::Point] {
            let alpha = Alpha {
                name: "negative",
                factor: 1.,
                vertex: Some([-0.25; 2]),
            };
            let raw = Raw::masked(shape, alpha, 0.);
            let opaque = image(&mut gpu, &frame(Some(raw.with_cutoff(None)), false));
            let masked = image(&mut gpu, &frame(Some(raw), false));
            assert!(
                count_diff(&opaque, &back) > 0,
                "Opaque must ignore vertex alpha"
            );
            if count_diff(&masked, &back) != 0 {
                failures.push(format!("{tier:?} {sample_count}× {shape:?} explicit zero mask"));
            }
        }
        for shape in [Shape::Line, Shape::NearClipped, Shape::NearClippedReversed] {
            let alpha = Alpha {
                name: "gradient",
                factor: 1.,
                vertex: Some([0.2, 0.8]),
            };
            let raw = Raw::masked(shape, alpha, 0.);
            let full = image(&mut gpu, &frame(Some(raw), false));
            let mid = image(&mut gpu, &frame(Some(raw.with_cutoff(Some(0.35))), false));
            let empty = image(&mut gpu, &frame(Some(raw.with_cutoff(Some(1.))), false));
            let full_count = count_diff(&full, &back);
            let mid_count = count_diff(&mid, &back);
            let empty_count = count_diff(&empty, &back);
            eprintln!(
                "R29 GPU {tier:?} samples={sample_count} {shape:?} gradient full={full_count} mid={mid_count} empty={empty_count}"
            );
            if !(mid_count > 0 && mid_count < full_count && empty_count == 0) {
                failures.push(format!("{tier:?} {sample_count}× {shape:?} gradient"));
            }
        }
        gpu.check_errors().unwrap();
    }
    assert!(
        failures.is_empty(),
        "R29 raw MASK coverage failures: {failures:?}"
    );
}

#[test]
#[ignore = "temporary native sample interpolation diagnostic"]
fn raw_mask_msaa_sample_alpha_observation() {
    use std::sync::Arc;
    for (force_tier1, sample_count, tier) in [
        (false, 1, RenderTier::WebGpuFull),
        (false, 4, RenderTier::WebGpuFull),
        (true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            sample_count,
            shadow_size: 0,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), sample_count);
        eprintln!("R29_SAMPLE_DIAG {tier:?} {sample_count}x {:?}", gpu.adapter_info());
        for shape in [Shape::Line, Shape::NearClipped, Shape::NearClippedReversed] {
            let alpha = Alpha {
                name: "gradient",
                factor: 1.,
                vertex: Some([0.2, 0.8]),
            };
            let raw = Raw::masked(shape, alpha, 0.);
            let back = image(&mut gpu, &frame(None, false));
            let full = image(&mut gpu, &frame(Some(raw), false));
            let mid = image(&mut gpu, &frame(Some(raw.with_cutoff(Some(0.35))), false));
            let empty = image(&mut gpu, &frame(Some(raw.with_cutoff(Some(1.))), false));
            let mut solo = |factor: f32, probe: Option<u32>| {
                let mut f = frame(Some(raw.with_cutoff(None)), false);
                f.draws.remove(0);
                f.clear = [0.; 4];
                let mut material = (*f.draws[0].material).clone();
                material.base_color[3] = factor;
                material.blend = factor < 1.;
                material.occlusion_strength = probe.map_or(1., |sample| (sample + 1) as f32 / 8.);
                f.draws[0].material = Arc::new(material);
                image(&mut gpu, &f)
            };
            let opaque = solo(1., None);
            let center25 = solo(0.25, None);
            let center50 = solo(0.5, None);
            let samples = if sample_count == 4 {
                (0..4).map(|sample| solo(0.5, Some(sample))).collect::<Vec<_>>()
            } else {
                Vec::new()
            };
            let leaks = empty.iter().zip(&back).filter(|(a, b)| a != b).count();
            let tail = opaque.iter().enumerate().rev().find(|(_, a)| a[3] > 0).unwrap().0;
            assert!(count_diff(&full, &back) > 0);
            eprintln!(
                "R29_SAMPLE_DIAG {tier:?} {sample_count}x {shape:?} full={} mid={} cutoff1_leaks={leaks}",
                count_diff(&full, &back), count_diff(&mid, &back)
            );
            for (i, ((e, b), f)) in empty.iter().zip(&back).zip(&full).enumerate() {
                if e != b || i == tail {
                    let coverage = f64::from(opaque[i][3]);
                    assert!(coverage > 0.);
                    let probe_alpha_bytes = samples.iter().map(|s| s[i][3]).collect::<Vec<_>>();
                    let estimated = probe_alpha_bytes
                        .iter()
                        .map(|&a| f64::from(a) * 8. / 255.)
                        .collect::<Vec<_>>();
                    eprintln!(
                        "R29_SAMPLE_PIXEL {tier:?} {sample_count}x {shape:?} x={} y={} leak={} back={b:?} full={f:?} cutoff1={e:?} opaque={:?} center25={:?} center50={:?} selected_sample_alpha_bytes={probe_alpha_bytes:?} estimated_sample_alpha={estimated:?}",
                        i as u32 % SIZE, i as u32 / SIZE, e != b, opaque[i], center25[i], center50[i]
                    );
                }
            }
        }
        gpu.check_errors().unwrap();
    }
}
