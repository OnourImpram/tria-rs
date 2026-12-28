//! Desired supplemental raw bridge, deliberately absent from the old source.
use super::r85_draw_surface_controls::*;
use super::*;

fn query(e: &mut TriaEngine, o: &[f32], d: &[f32], cap: u32) -> Result<Vec<f64>> {
    e.pick_draw_surface_hits(o, d, cap)
}
fn exact(e: &mut TriaEngine, o: [f32; 3], cap: u32, abc: [f64; 3]) -> Vec<f64> {
    let want = surface_reference(e, o, cap, abc);
    let actual = query(e, &o, &DIRECTION, cap).unwrap();
    assert_eq!(actual, want);
    let legacy = e.pick_draw_hits(&o, &DIRECTION, cap).unwrap();
    let first9: Vec<u64> = actual
        .as_chunks::<15>()
        .0
        .iter()
        .flat_map(|row| row[..9].iter().map(|x| x.to_bits()))
        .collect();
    assert_eq!(
        first9,
        legacy.iter().map(|x| x.to_bits()).collect::<Vec<_>>()
    );
    actual
}
#[test]
fn r85_draw_surface_native_order_vertices_weights() {
    let mut f = fixture();
    assert_eq!(f.e.render_cpu().unwrap(), literal());
    let before = state(&f.e);
    let want = ordered(&mut f);
    let mut got = exact(&mut f.e, ORIGIN, CAP, WEIGHTS);
    assert_eq!(got, want);
    got[9] = 9.;
    got[12] = 0.;
    assert_eq!([got[9], got[12]], [9., 0.]);
    assert_eq!(exact(&mut f.e, ORIGIN, CAP, WEIGHTS), want);
    for (o, w) in [
        ([12., 0., 8.], [1., 0., 0.]),
        ([13., 0., 8.], [0.5, 0.5, 0.]),
        ([12., 1., 8.], [0.5, 0., 0.5]),
        ([20.5, 0.25, 8.], WEIGHTS),
        ([30., 0.25, 8.], WEIGHTS),
        ([12.5, 0.25, 0.], WEIGHTS),
    ] {
        let _ = exact(&mut f.e, o, CAP, w);
    }
    legacy_picks(&mut f);
    assert_eq!(state(&f.e), before);
    f.e.set_orthographic_camera(&EYE, &[0.; 3], &[0., 1., 0.], 2., 1.5, 0.25, 32.)
        .unwrap();
    let orthographic = state(&f.e);
    assert_eq!(exact(&mut f.e, ORIGIN, CAP, WEIGHTS), want);
    assert_eq!(state(&f.e), orthographic);
    perspective(&mut f.e);
    assert_eq!(f.e.render_cpu().unwrap(), literal());
    f.e.set_active_draw_layer_mask(2);
    let layer = exact(&mut f.e, ORIGIN, 1, WEIGHTS);
    assert_eq!([layer[0], layer[2]], [f64::from(f.masked), 2.]);
    f.e.set_active_draw_layer_mask(0);
    assert!(exact(&mut f.e, ORIGIN, 1, WEIGHTS).is_empty());
    f.e.set_active_draw_layer_mask(1);
    assert_eq!(f.e.render_cpu().unwrap(), literal());
    println!(
        "R85_DRAW_SURFACE_NATIVE ordered=true packet15=true old_raw9_first_words_exact=true original_vertices=true barycentric=true near_per_draw=true same_node=true tie=true edge_vertex=true off_camera=true zero_distance=true both_projections=true active_layers=true owned=true complete_rgba=true no_render_query=true"
    );
}
#[test]
fn r85_draw_surface_native_reflection_and_pose() {
    let (mut r, n) = reflected();
    let prior = state(&r);
    let got = exact(&mut r, [15., 0.125, 8.], 1, WEIGHTS);
    assert_eq!(got.len(), 15);
    assert_eq!([got[0], got[2]], [f64::from(n), 8.]);
    assert_eq!(&got[9..], &[1., 2., 0., 0.125, 0.25, 0.625]);
    assert_eq!(state(&r), prior);
    let (mut p, n) = super::r85_draw_surface_controls::posed();
    let prior = p.telemetry_json();
    let ids = p.find_nodes(None, None).unwrap();
    let got = exact(&mut p, [13., 0.5, 8.], 1, WEIGHTS);
    assert_eq!(got.len(), 15);
    assert_eq!([got[0], got[2], got[5]], [f64::from(n), 7.5, 0.5]);
    assert_eq!(&got[9..], &[1., 2., 0., 0.125, 0.25, 0.625]);
    assert_eq!(p.telemetry_json(), prior);
    assert_eq!(p.find_nodes(None, None).unwrap(), ids);
    println!(
        "R85_DRAW_SURFACE_NATIVE reflected_nonuniform=true parent_transform=true morph_then_skin=true posed_not_rest=true exact_source_vertex_order=true exact_weights=true old_raw9_first_words_exact=true no_render_query=true"
    );
}
#[test]
fn r85_draw_surface_native_atomic_denials() {
    let mut f = fixture();
    assert_eq!(f.e.render_cpu().unwrap(), literal());
    let before = state(&f.e);
    let bad: [(&[f32], &[f32], u32); 9] = [
        (&ORIGIN[..2], &DIRECTION, CAP),
        (&ORIGIN, &DIRECTION[..2], CAP),
        (&[f32::NAN, 0., 8.], &DIRECTION, CAP),
        (&ORIGIN, &[0., 0., f32::INFINITY], CAP),
        (&ORIGIN, &[0.; 3], CAP),
        (&ORIGIN, &DIRECTION, 0),
        (&ORIGIN, &DIRECTION, 4097),
        (&ORIGIN, &DIRECTION, CAP - 1),
        (&[30., 0.25, 8.], &DIRECTION, CAP - 1),
    ];
    for (o, d, cap) in bad {
        assert!(query(&mut f.e, o, d, cap).is_err());
        assert_eq!(state(&f.e), before);
    }
    assert_eq!(exact(&mut f.e, ORIGIN, 4096, WEIGHTS), ordered(&mut f));
    legacy_picks(&mut f);
    assert_eq!(state(&f.e), before);
    assert_eq!(f.e.render_cpu().unwrap(), literal());
    let mut invalid = invalid_pose();
    let prior = invalid.telemetry_json();
    let ids = invalid.find_nodes(None, None).unwrap();
    assert!(query(&mut invalid, &[30., 0., 8.], &DIRECTION, 1).is_err());
    assert_eq!(invalid.telemetry_json(), prior);
    assert_eq!(invalid.find_nodes(None, None).unwrap(), ids);
    println!(
        "R85_DRAW_SURFACE_NATIVE native_denials=9 invalid_full_pose=true max_inclusive=true atomic=true old_raw9_first_words_exact=true complete_rgba=true no_render_query=true"
    );
}
