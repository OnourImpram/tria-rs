//! Corrected-only opt-in API. Complete raw attachments remain literal old
//! ordinary work; counts refer to actual traversals, not nominal light inputs.
#![cfg(not(target_arch = "wasm32"))]
use tria_render as render_api;
use tria_render::CpuLocalLightCullReport;
#[path = "r99_local_light_list_support/mod.rs"]
mod support;
use support::*;

fn work(r: &CpuLocalLightCullReport) -> (Counts, ListCounts) {
    (
        [
            r.visited_point_slots,
            r.visited_spot_slots,
            r.prepared_spot_distances,
        ],
        [r.classification_slots, r.restricted_lists],
    )
}
#[test]
fn r99_local_light_list_desired_observation() {
    for case in CASES {
        let f = chart(case);
        let original = f.clone();
        let mut previous = None;
        query(case, &f);
        for w in [1, 4] {
            let mut ordinary = target(case);
            ordinary.render_with_workers(&f, w).unwrap();
            let mut t = target(case);
            let report = t.render_with_conservative_local_light_lists(&f, w).unwrap();
            let (visited, lists) = work(&report);
            check(case, &t);
            if w == 1 {
                light_witness(case, &f, &t);
                if TRACE_CASES.contains(&case) {
                    assert_eq!(
                        (visited, lists),
                        corrected_counts(case),
                        "{case}: actual one-worker work"
                    );
                } else if matches!(
                    case,
                    "mask"
                        | "blend"
                        | "transmission"
                        | "posed"
                        | "shadow"
                        | "jitter"
                        | "styled"
                        | "skinned"
                        | "outline"
                ) {
                    assert_eq!(lists, [0, 0], "{case}: ordinary fallback");
                } else {
                    assert!(lists[0] > 0 && lists[1] > 0, "{case}: real restricted list");
                }
                assert!(visited[2] <= visited[1]);
                println!(
                    "R99_LOCAL_WORK case={case} point={} spot={} prepared_spot={} classifications={} restricted={}",
                    visited[0], visited[1], visited[2], lists[0], lists[1]
                );
            }
            exact(&ordinary, &t);
            if let Some(prior) = &previous {
                exact(prior, &t);
            }
            record(&format!("desired-{case}"), w, &t);
            println!("R99_LOCAL_DESIRED case={case} workers={w}");
            unchanged(&f, &original);
            query(case, &f);
            previous = Some(t);
        }
    }
    for case in ERRORS {
        let (f, expected) = bad_frame(case);
        let mut previous = None;
        for w in [1, 4] {
            let mut ordinary = sentinel(case);
            let mut t = sentinel(case);
            let e0 = ordinary.render_with_workers(&f, w).unwrap_err();
            let e1 = t
                .render_with_conservative_local_light_lists(&f, w)
                .unwrap_err();
            assert_eq!(e0, expected);
            assert_eq!(e1, expected);
            check_error(case, &t);
            exact(&ordinary, &t);
            if let Some(prior) = &previous {
                exact(prior, &t);
            }
            record(&format!("desired-{case}"), w, &t);
            println!(
                "R99_LOCAL_DESIRED_ERROR case={case} workers={w} error={}",
                e1.code()
            );
            previous = Some(t);
        }
    }
    let f = chart("sparse");
    let mut zero = target("sparse");
    let mut one = target("sparse");
    let r0 = zero
        .render_with_conservative_local_light_lists(&f, 0)
        .unwrap();
    let r1 = one
        .render_with_conservative_local_light_lists(&f, 1)
        .unwrap();
    exact(&zero, &one);
    assert_eq!(work(&r0), work(&r1));
    assert_eq!(work(&r0), corrected_counts("sparse"));
    println!("R99_LOCAL_ZERO_WORKER actual=one-equivalent");
    println!("R99_LOCAL_DESIRED_COMPLETE charts=31 errors=3 profiles_workers=2");
}
