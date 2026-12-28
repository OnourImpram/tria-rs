//! Desired static closest-surface bridge, deliberately missing from old source.
use super::r86_closest_surface_controls::*;
use super::*;
use std::sync::Arc;
use tria::geometry::MorphTarget;
fn query(e: &TriaEngine, id: u32, p: &[f32], d: f32, cap: u32, model: &[f32]) -> Result<Vec<f64>> {
    e.geometry_closest_surface_point(id, p, d, cap, model)
}
fn exact(e: &TriaEngine, s: &Sample, cap: u32) -> Vec<f64> {
    let matrix = s.matrix.map(|m| m.elements);
    let got = query(
        e,
        s.id,
        &s.point,
        s.cutoff,
        cap,
        matrix.as_ref().map_or(&[][..], |m| &m[..]),
    )
    .unwrap();
    assert_eq!(existing(e, s), s.expected);
    assert_eq!(got, s.expected);
    got
}
#[test]
fn r86_closest_surface_native_metric_and_owned() {
    let mut f = fixture();
    assert_eq!(f.e.render_cpu().unwrap(), literal());
    let prior = state(&f.e);
    let m = allocation(&f.e, f.candidate);
    let snapshot =
        f.e.geometry_mesh_snapshot(f.candidate, 64 * 1024 * 1024)
            .unwrap();
    let all = samples(&f);
    for s in &all {
        let _ = exact(&f.e, s, CAP);
    }
    let mut first = exact(&f.e, &all[0], 2);
    assert_eq!(first.len(), 11);
    first[5] = 99.;
    first[8] = 0.;
    assert_eq!([first[5], first[8]], [99., 0.]);
    assert_eq!(exact(&f.e, &all[0], 2), all[0].expected);
    assert!(Arc::ptr_eq(&m, &allocation(&f.e, f.candidate)));
    assert_eq!(
        f.e.geometry_mesh_snapshot(f.candidate, 64 * 1024 * 1024)
            .unwrap(),
        snapshot
    );
    assert_eq!(state(&f.e), prior);
    assert_eq!(f.e.render_cpu().unwrap(), literal());
    println!(
        "R86_CLOSEST_SURFACE_NATIVE packet11=true direct_existing_exact=17 original_vertices=true analytic_weights=true inclusive_cutoff=true lower_triangle_tie=true owned=true hidden_placement_ignored=true no_render_query=true complete_rgba=true"
    );
}
#[test]
fn r86_closest_surface_native_atomic_denials() {
    let mut f = fixture();
    // Deliberate private-only invalid streams and stale private handle. They are
    // unattached, so healthy scene export and renderer remain independent.
    let skinned = triangle(&CANDIDATES, &ORDER)
        .with_skinning(vec![[0; 4]; 6], vec![[1., 0., 0., 0.]; 6])
        .unwrap();
    let skin = install(&mut f.e, skinned);
    let mut morphed = triangle(&CANDIDATES, &ORDER);
    morphed
        .set_morph_targets(vec![MorphTarget {
            position_deltas: vec![[0., 0., 1.]; 6],
            ..Default::default()
        }])
        .unwrap();
    let morph = install(&mut f.e, morphed);
    let stale = install(&mut f.e, triangle(&CANDIDATES, &ORDER));
    let handle = f.e.geometries.get(stale).unwrap().handle;
    assert!(f.e.stage.meshes.remove(handle).is_some());
    let retired = install(&mut f.e, triangle(&CANDIDATES, &ORDER));
    f.e.remove_geometry(retired).unwrap();
    assert_eq!(f.e.render_cpu().unwrap(), literal());
    let prior = state(&f.e);
    let m = allocation(&f.e, f.candidate);
    let q = [0.; 3];
    let mut projective = Mat4::IDENTITY.elements;
    projective[3] = 1.;
    let mut nonfinite = Mat4::IDENTITY.elements;
    nonfinite[0] = f32::INFINITY;
    type InvalidCase<'a> = (u32, &'a [f32], f32, u32, &'a [f32]);
    let invalid: [InvalidCase<'_>; 15] = [
        (f.candidate, &q[..2], 1., 2, &[]),
        (f.candidate, &[f32::NAN, 0., 0.], 1., 2, &[]),
        (f.candidate, &[0., f32::INFINITY, 0.], 1., 2, &[]),
        (f.candidate, &q, -1., 2, &[]),
        (f.candidate, &q, f32::NAN, 2, &[]),
        (f.candidate, &q, f32::INFINITY, 2, &[]),
        (f.candidate, &q, 1., 0, &[]),
        (f.candidate, &q, 1., CAP + 1, &[]),
        (f.candidate, &q, 1., 1, &[]),
        (f.candidate, &q, 0., 1, &[]),
        (f.candidate, &q, 1., 2, &[1.; 15]),
        (f.candidate, &q, 1., 2, &projective),
        (f.candidate, &q, 1., 2, &nonfinite),
        (skin, &q, 1., 2, &[]),
        (morph, &q, 1., 2, &[]),
    ];
    for (id, q, d, cap, model) in invalid {
        assert!(query(&f.e, id, q, d, cap, model).is_err());
        assert_eq!(state(&f.e), prior);
    }
    for id in [stale, retired, u32::MAX] {
        assert!(query(&f.e, id, &q, 1., 2, &[]).is_err());
        assert_eq!(state(&f.e), prior);
    }
    assert_eq!(exact(&f.e, &samples(&f)[0], CAP).len(), 11);
    assert!(Arc::ptr_eq(&m, &allocation(&f.e, f.candidate)));
    assert_eq!(state(&f.e), prior);
    let new = install(&mut f.e, triangle(&CANDIDATES, &ORDER));
    assert_eq!(new, retired + 1);
    assert_eq!(f.e.render_cpu().unwrap(), literal());
    println!(
        "R86_CLOSEST_SURFACE_NATIVE native_denials=18 full_scan_cap_before_miss=true ordinary_static_only=true stale_retired_missing=true bound_inclusive=true read_only_identity=true next_id_exact=true complete_rgba=true"
    );
}
