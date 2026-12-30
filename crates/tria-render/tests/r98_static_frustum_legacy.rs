//! Genuine old ordinary renderer and deterministic failure chronology.
#![cfg(not(target_arch = "wasm32"))]
use tria_render as render_api;
#[path = "r98_static_frustum_support/mod.rs"]
mod support;
use support::*;

#[test]
fn r98_static_frustum_legacy_observation() {
    for case in CASES {
        let f = chart(case);
        let original = f.clone();
        let (draws, vertices) = inventory(case, &f);
        query(&f, case);
        let mut previous = None;
        for w in [1, 4] {
            let mut t = target();
            t.render_with_workers(&f, w).unwrap();
            check(case, &t);
            if let Some(prior) = &previous {
                exact(prior, &t);
            }
            record(&format!("legacy-{case}"), w, &t);
            println!(
                "R98_FRUSTUM_LEGACY case={case} workers={w} considered_input_draws={draws} original_input_vertices={vertices}"
            );
            unchanged(&f, &original);
            query(&f, case);
            previous = Some(t);
        }
    }
    for label in ERRORS {
        let (f, expected) = bad_frame(label);
        let mut previous = None;
        for w in [1, 4] {
            let mut t = sentinel();
            let err = t.render_with_workers(&f, w).unwrap_err();
            assert_eq!(err, expected);
            check_error(label, &t);
            if let Some(prior) = &previous {
                exact(prior, &t);
            }
            record(&format!("legacy-{label}"), w, &t);
            println!(
                "R98_FRUSTUM_LEGACY_ERROR case={label} workers={w} error={}",
                err.code()
            );
            previous = Some(t);
        }
    }
    println!(
        "R98_FRUSTUM_LEGACY_COMPLETE charts=13 errors=3 profiles_workers=2 old_new_api_not_called=true"
    );
}
