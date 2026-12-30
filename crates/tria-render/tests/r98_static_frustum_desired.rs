//! Corrected-only public API, real report counts and exact retained raw.
#![cfg(not(target_arch = "wasm32"))]
use tria_render as render_api;
use tria_render::CpuFrustumCullReport;
#[path = "r98_static_frustum_support/mod.rs"]
mod support;
use support::*;

fn read(r: CpuFrustumCullReport) -> Counts {
    Counts {
        considered_draws: r.considered_draws,
        retained_draws: r.retained_draws,
        culled_draws: r.culled_draws,
        culled_vertices: r.culled_vertices,
        culled_triangles: r.culled_triangles,
        prepared_draws: r.prepared_draws,
        prepared_vertices: r.prepared_vertices,
        prepared_corners: r.prepared_corners,
    }
}
#[test]
fn r98_static_frustum_desired_observation() {
    for case in CASES {
        let f = chart(case);
        let original = f.clone();
        let (draws, vertices) = inventory(case, &f);
        query(&f, case);
        let mut previous = None;
        for w in [1, 4] {
            let mut ordinary = target();
            ordinary.render_with_workers(&f, w).unwrap();
            let mut new = target();
            let r = read(new.render_with_static_frustum_culling(&f, w).unwrap());
            assert_eq!(r, expected(case), "{case}: actual work report");
            assert_eq!(r.considered_draws, draws);
            assert_eq!(r.culled_vertices + r.prepared_vertices, vertices);
            exact(&ordinary, &new);
            check(case, &new);
            if let Some(prior) = &previous {
                exact(prior, &new);
            }
            record(&format!("desired-{case}"), w, &new);
            println!(
                "R98_FRUSTUM_DESIRED case={case} workers={w} considered={} retained={} culled={} omitted_vertices={} omitted_triangles={} prepared_draws={} prepared_vertices={} prepared_corners={}",
                r.considered_draws,
                r.retained_draws,
                r.culled_draws,
                r.culled_vertices,
                r.culled_triangles,
                r.prepared_draws,
                r.prepared_vertices,
                r.prepared_corners
            );
            unchanged(&f, &original);
            query(&f, case);
            previous = Some(new);
        }
    }
    for label in ERRORS {
        let (f, expected) = bad_frame(label);
        let mut previous = None;
        for w in [1, 4] {
            let mut ordinary = sentinel();
            let mut new = sentinel();
            let old_error = ordinary.render_with_workers(&f, w).unwrap_err();
            let new_error = new.render_with_static_frustum_culling(&f, w).unwrap_err();
            assert_eq!(old_error, expected);
            assert_eq!(new_error, expected);
            check_error(label, &new);
            exact(&ordinary, &new);
            if let Some(prior) = &previous {
                exact(prior, &new);
            }
            record(&format!("desired-{label}"), w, &new);
            println!(
                "R98_FRUSTUM_DESIRED_ERROR case={label} workers={w} error={}",
                new_error.code()
            );
            previous = Some(new);
        }
    }
    // Worker zero retains the existing normalization to one; no extra
    // attachment files or duplicate worker identity in the archive.
    let f = chart("all-culled");
    let mut t = target();
    let r = read(t.render_with_static_frustum_culling(&f, 0).unwrap());
    assert_eq!(r, expected("all-culled"));
    check("all-culled", &t);
    println!("R98_FRUSTUM_ZERO_WORKER actual=one-equivalent");
    println!("R98_FRUSTUM_DESIRED_COMPLETE charts=13 errors=3 profiles_workers=2");
}
