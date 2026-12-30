//! Genuine old public ordinary renderer, all immutable attachments and controls.
#![cfg(not(target_arch = "wasm32"))]
use tria_render as render_api;
#[path = "r99_local_light_list_support/mod.rs"]
mod support;
use support::*;

#[test]
fn r99_local_light_list_legacy_observation() {
    for case in CASES {
        let f = chart(case);
        let original = f.clone();
        let mut previous = None;
        query(case, &f);
        for w in [1, 4] {
            let mut t = target(case);
            t.render_with_workers(&f, w).unwrap();
            check(case, &t);
            if w == 1 {
                light_witness(case, &f, &t);
            }
            if let Some(prior) = &previous {
                exact(prior, &t);
            }
            record(&format!("legacy-{case}"), w, &t);
            println!("R99_LOCAL_LEGACY case={case} workers={w}");
            unchanged(&f, &original);
            query(case, &f);
            previous = Some(t);
        }
    }
    for case in ERRORS {
        let (f, expected) = bad_frame(case);
        let mut previous = None;
        for w in [1, 4] {
            let mut t = sentinel(case);
            let err = t.render_with_workers(&f, w).unwrap_err();
            assert_eq!(err, expected);
            check_error(case, &t);
            if let Some(prior) = &previous {
                exact(prior, &t);
            }
            record(&format!("legacy-{case}"), w, &t);
            println!(
                "R99_LOCAL_LEGACY_ERROR case={case} workers={w} error={}",
                err.code()
            );
            previous = Some(t);
        }
    }
    println!("R99_LOCAL_LEGACY_COMPLETE charts=31 errors=3 profiles_workers=2");
}
