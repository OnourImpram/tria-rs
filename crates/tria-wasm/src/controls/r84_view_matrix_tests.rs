//! Desired raw immutable full/crop bridge; one intentionally absent native method.
use super::r84_view_matrix_controls::*;
use super::*;

fn query(e: &TriaEngine, r: &[u32]) -> Result<Vec<f32>> {
    e.camera_view_matrices(r)
}
fn verify(e: &TriaEngine, rolled: bool, ortho: bool) {
    let before = state(e);
    for (r, crop) in [
        (&[][..], false),
        (&region(e)[..], true),
        (&[0, 0, e.width(), e.height()][..], false),
    ] {
        let expected = reference(e, r);
        let v = query(e, r).unwrap();
        assert_eq!(v.len(), 48);
        assert_eq!(
            v.iter().map(|x| x.to_bits()).collect::<Vec<_>>(),
            packet(expected)
                .iter()
                .map(|x| x.to_bits())
                .collect::<Vec<_>>()
        );
        matrices(e, expected, rolled, ortho, crop);
    }
    let mut owned = query(e, &region(e)).unwrap();
    owned[0] = 99.;
    assert_eq!(
        query(e, &region(e)).unwrap(),
        packet(reference(e, &region(e)))
    );
    mathematical_controls(e, rolled, ortho);
    assert_eq!(state(e), before);
}
#[test]
fn r84_view_matrix_native_perspective_packet() {
    let mut e = engine();
    let json = e.export_scene_json().unwrap();
    let glb = e.export_scene_glb(false).unwrap();
    assert_eq!(e.render_cpu().unwrap(), literal(W));
    verify(&e, false, false);
    e.resize(W2, H).unwrap();
    verify(&e, false, false);
    assert_eq!(e.render_cpu().unwrap(), literal(W2));
    e.resize(W, H).unwrap();
    perspective(&mut e, ROLL);
    verify(&e, true, false);
    perspective(&mut e, UP);
    assert_eq!(e.export_scene_json().unwrap(), json);
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    assert_eq!(e.render_cpu().unwrap(), literal(W));
    println!(
        "R84_VIEW_MATRIX_NATIVE perspective=3 full_crop_packet48=true represented_exact=true near_far=true rolled=true resize=true owned=true complete_rgba=true no_render_query=true"
    );
}
#[test]
fn r84_view_matrix_native_asymmetric_orthographic_packet() {
    let mut e = engine();
    let glb = e.export_scene_glb(false).unwrap();
    assert_eq!(e.render_cpu().unwrap(), literal(W));
    ortho(&mut e, ROLL);
    verify(&e, true, true);
    let old = query(&e, &[]).unwrap();
    e.resize(W2, H).unwrap();
    verify(&e, true, true);
    assert_eq!(query(&e, &[]).unwrap(), old);
    e.resize(W, H).unwrap();
    perspective(&mut e, UP);
    verify(&e, false, false);
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    assert_eq!(e.render_cpu().unwrap(), literal(W));
    println!(
        "R84_VIEW_MATRIX_NATIVE ortho=2 asymmetric=true crop=true represented_exact=true depth_rows_exact=true resize_projection_fixed=true complete_rgba=true no_render_query=true"
    );
}
#[test]
fn r84_view_matrix_native_atomic_denials() {
    let mut e = engine();
    assert_eq!(e.render_cpu().unwrap(), literal(W));
    let before = state(&e);
    let invalid: [&[u32]; 11] = [
        &[1],
        &[1, 2],
        &[1, 2, 3],
        &[0, 0, 1, 1, 2],
        &[0, 0, 0, 1],
        &[0, 0, 1, 0],
        &[W, 0, 1, 1],
        &[0, H, 1, 1],
        &[W - 1, 0, 2, 1],
        &[0, H - 1, 1, 2],
        &[u32::MAX, 0, 2, 1],
    ];
    for r in invalid {
        assert!(query(&e, r).is_err());
    }
    assert_eq!(state(&e), before);
    let first = query(&e, &[0, 0, 1, 1]).unwrap();
    let last = query(&e, &[W - 1, H - 1, 1, 1]).unwrap();
    assert_eq!(first, packet(reference(&e, &[0, 0, 1, 1])));
    assert_eq!(last, packet(reference(&e, &[W - 1, H - 1, 1, 1])));
    for [w, h] in [[0, H], [W, 0]] {
        e.width = w;
        e.height = h;
        assert!(query(&e, &[]).is_err() && query(&e, &CROP).is_err());
        assert_eq!([e.width, e.height], [w, h]);
    }
    e.width = W;
    e.height = H;
    assert_eq!(state(&e), before);
    ortho(&mut e, ROLL);
    e.resize(10_000_000, 1).unwrap();
    let wide = state(&e);
    assert!(query(&e, &[0, 0, 1, 1]).is_err());
    assert_eq!(query(&e, &[]).unwrap(), packet(full(&e)));
    assert_eq!(state(&e), wide);
    e.resize(W, H).unwrap();
    perspective(&mut e, UP);
    verify(&e, false, false);
    assert_eq!(e.render_cpu().unwrap(), literal(W));
    println!(
        "R84_VIEW_MATRIX_NATIVE native_denials=11 zero_viewports=2 legal_edge_regions=2 representation_denial=true atomic=true complete_rgba=true"
    );
}
