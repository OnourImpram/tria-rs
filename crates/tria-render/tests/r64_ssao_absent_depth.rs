//! Test-first native CPU reference: empty depth cannot obscure a tilted plate.
#[path = "r64_ssao_absent_depth_support/mod.rs"]
mod support;
use std::collections::BTreeMap;
use support::{BLACK, Case, Images, SIZE};
use tria_render::SoftwareFramebuffer;

#[test]
fn r64_ssao_absent_depth_analytic() {
    support::analytic_oracle();
}

fn depth_bytes(c: Case, values: &[f32]) -> Vec<u8> {
    assert_eq!(values.len(), SIZE * SIZE);
    let mut b = Vec::with_capacity(values.len() * 4);
    for (i, d) in values.iter().copied().enumerate() {
        let x = i % SIZE;
        if support::expected_mask(x, c.blocker) == BLACK {
            assert_eq!(
                d.to_bits(),
                1.0_f32.to_bits(),
                "actual empty depth must be exact clear one"
            );
        } else {
            let z = if c.blocker && (68..112).contains(&x) {
                -8.4
            } else {
                -9.0 - f64::from(c.slope) * support::world_x(x)
            };
            let expected = (-z - 0.1) / (f64::from(c.far) - 0.1);
            assert!(
                d.is_finite() && d > 0.0 && d < 0.99999 && (f64::from(d) - expected).abs() < 2.0e-5,
                "independent actual CPU depth geometry at {i}"
            );
        }
        b.extend(d.to_le_bytes());
    }
    b
}

#[test]
fn actual_ssao_absent_depth_cpu() {
    support::analytic_oracle();
    let mut previous: Option<(Images, BTreeMap<&'static str, Vec<u8>>)> = None;
    let mut total = 0;
    let mut red = 0;
    for (mode, workers) in [("cpu1", 1), ("cpu4", 4)] {
        let mut images = Images::new();
        let mut depths = BTreeMap::new();
        for c in support::CASES {
            let frame = support::build_frame(c);
            let mut fb = SoftwareFramebuffer::new(SIZE as u32, SIZE as u32).unwrap();
            fb.render_with_workers(&frame, workers).unwrap();
            let rgba = fb
                .pixels()
                .iter()
                .flat_map(|p| p.iter().copied())
                .collect::<Vec<_>>();
            let depth = depth_bytes(c, fb.depth());
            support::validate_image(&rgba, c.blocker, !c.enabled || c.intensity == 0.0);
            support::put_raw(mode, c.name, "rgba", &rgba);
            support::put_raw(mode, c.name, "f32le", &depth);
            let count = if c.blocker { 2 } else { 1 };
            assert_eq!(frame.draws.len(), count);
            println!(
                "R64_SSAO_ROW mode={mode} case={} far={:.1} slope={:.1} blocker={} enabled={} intensity={:.1} radius={:.1} bias={:.2} bytes={} depth_bytes={} instances={count} triangles={} color_draws={} shadow_draws=0 graph=cpu native_stats=false",
                c.name,
                c.far,
                c.slope,
                c.blocker,
                c.enabled,
                c.intensity,
                support::RADIUS,
                support::BIAS,
                rgba.len(),
                depth.len(),
                2 * count,
                count
            );
            assert!(images.insert(c.name, rgba).is_none());
            assert!(depths.insert(c.name, depth).is_none());
        }
        for (a, b) in [
            ("near-off", "near-empty"),
            ("near-off", "near-repeat"),
            ("near-off", "near-zero"),
            ("far-off", "far-empty"),
            ("parallel-off", "parallel-empty"),
            ("blocker-off", "blocker-active"),
            ("blocker-off", "blocker-repeat"),
            ("blocker-off", "blocker-zero"),
        ] {
            assert_eq!(
                depths[a], depths[b],
                "actual CPU complete source depth unchanged by post SSAO {a}/{b}"
            );
        }
        red += support::assess(mode, &images);
        total += images.len();
        if let Some((p, d)) = &previous {
            assert_eq!(&images, p, "complete exact CPU worker count RGBA");
            assert_eq!(&depths, d, "complete exact CPU worker count raw depth");
        } else {
            previous = Some((images, depths));
        }
    }
    assert_eq!(total, 24);
    println!("R64_SSAO_DONE backend=cpu rows={total} red={red} workers_exact=true");
    assert_eq!(red, 0, "R64 SSAO absent-depth occlusion gap");
}
