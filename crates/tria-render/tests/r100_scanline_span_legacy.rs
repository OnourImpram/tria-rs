//! Frozen ordinary CPU output and independent coverage controls.
#![cfg(not(target_arch = "wasm32"))]
use tria_render as render_api;
#[path = "r100_scanline_span_support/mod.rs"]
mod support;
use support::*;
use tria_render::FrameError;

#[test]
fn r100_scanline_widened_integer_oracle() {
    for case in PRIMARY {
        let (old, _, covered, _) = expected_counts(case);
        assert_eq!(primary_oracle(case), (old, covered));
    }
    let values = [
        i64::MIN as i128,
        -65_537,
        -1,
        0,
        1,
        65_537,
        i64::MAX as i128,
    ];
    let mut seed = 0x1005_a11e_u32;
    for _ in 0..4096 {
        let mut draw = || {
            seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
            values[((seed >> 16) as usize) % values.len()]
        };
        let e = [draw(), draw(), draw()];
        let d = [draw(), draw(), draw()];
        for n in [0, 1, 7, 64] {
            let expected: Vec<_> = (0..n)
                .filter(|&k| (0..3).all(|i| e[i] + d[i] * k as i128 >= 0))
                .collect();
            assert_eq!(exact_interval(e, d, n).collect::<Vec<_>>(), expected);
        }
    }
}

#[test]
fn r100_scanline_span_legacy_observation() {
    for case in CASES {
        let f = chart(case);
        let mut prior = None;
        for w in WORKERS {
            let mut t = target(case);
            t.render_with_workers(&f, w).unwrap();
            check(case, &t);
            if let Some(p) = &prior {
                exact(p, &t);
            }
            record(&format!("legacy-{case}"), w, &t);
            println!("R100_SPAN_LEGACY case={case} workers={w}");
            prior = Some(t);
        }
    }
    let f = bad_frame();
    for w in WORKERS {
        let mut t = sentinel();
        assert_eq!(t.render_with_workers(&f, w), Err(FrameError::InvalidCamera));
        check_sentinel(&t);
        record("legacy-invalid-camera", w, &t);
    }
}
