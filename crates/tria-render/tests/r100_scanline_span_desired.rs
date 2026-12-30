//! Corrected-only explicit CPU path; candidate work and attachment identity.
#![cfg(not(target_arch = "wasm32"))]
use tria_render as render_api;
#[path = "r100_scanline_span_support/mod.rs"]
mod support;
use support::*;
use tria_render::FrameError;

#[test]
fn r100_scanline_span_desired_observation() {
    for case in CASES {
        let f = chart(case);
        let mut prior = None;
        for w in WORKERS {
            let mut ordinary = target(case);
            ordinary.render_with_workers(&f, w).unwrap();
            let mut t = target(case);
            let r = t.render_with_conservative_scanline_spans(&f, w).unwrap();
            check(case, &t);
            exact(&ordinary, &t);
            if let Some(p) = &prior {
                exact(p, &t);
            }
            if PRIMARY.contains(&case) {
                let (_, wanted, covered, rows) = expected_counts(case);
                assert_eq!(r.candidate_edge_visits, wanted, "{case}, workers={w}");
                assert_eq!(r.covered_edge_visits, covered, "{case}, workers={w}");
                assert_eq!(r.classified_rows, rows, "{case}, workers={w}");
                assert!(r.edge_constraints >= rows && r.edge_constraints <= 3 * rows);
            } else if matches!(
                case,
                "small"
                    | "culled"
                    | "textured"
                    | "masked"
                    | "blended"
                    | "jitter"
                    | "wide-one-row"
                    | "tall-one-col"
            ) {
                assert_eq!(r.classified_rows, 0, "{case}: ordinary fallback");
                assert_eq!(r.edge_constraints, 0, "{case}: ordinary fallback");
            }
            assert!(r.covered_edge_visits <= r.candidate_edge_visits);
            println!(
                "R100_SPAN_WORK case={case} workers={w} candidates={} covered={} classified={} constraints={}",
                r.candidate_edge_visits,
                r.covered_edge_visits,
                r.classified_rows,
                r.edge_constraints
            );
            record(&format!("ordinary-{case}"), w, &ordinary);
            record(&format!("desired-{case}"), w, &t);
            prior = Some(t);
        }
    }
    let f = bad_frame();
    for w in WORKERS {
        let mut ordinary = sentinel();
        let mut t = sentinel();
        let old = ordinary.render_with_workers(&f, w).unwrap_err();
        let new = t
            .render_with_conservative_scanline_spans(&f, w)
            .unwrap_err();
        assert_eq!(old, FrameError::InvalidCamera);
        assert_eq!(new, old);
        exact(&ordinary, &t);
        check_sentinel(&t);
        record("ordinary-invalid-camera", w, &ordinary);
        record("desired-invalid-camera", w, &t);
    }
}
