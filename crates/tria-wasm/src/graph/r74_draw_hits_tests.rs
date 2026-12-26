use super::r74_draw_hits_controls::*;
use super::*;

fn query(e: &mut TriaEngine, o: &[f32], d: &[f32], cap: u32) -> Result<Vec<f64>> {
    e.pick_draw_hits(o, d, cap)
}

#[test]
fn r74_draw_hits_native_order_identity_pose() {
    let mut f = fixture();
    analytic(&f);
    let rgba = f.engine.render_cpu().unwrap();
    let before = f.engine.telemetry_json();
    let ids = f.engine.find_nodes(None, None).unwrap();
    let json = f.engine.export_scene_json().unwrap();
    for origin in [ORIGIN, [12., 0., 8.], [20., 0., 8.], [0., 0., 0.]] {
        let expected = packet(&f.engine, &reference(&f.engine, origin, DIRECTION));
        assert_eq!(
            query(&mut f.engine, &origin, &DIRECTION, CAP).unwrap(),
            expected
        );
    }
    assert_eq!(f.engine.telemetry_json(), before);
    assert_eq!(f.engine.find_nodes(None, None).unwrap(), ids);
    assert_eq!(f.engine.export_scene_json().unwrap(), json);
    assert_eq!(f.engine.render_cpu().unwrap(), rgba);
    f.engine
        .set_orthographic_camera(&ORIGIN, &[0.; 3], &[0., 1., 0.], 2., 1.5, 0.25, 32.)
        .unwrap();
    let before = f.engine.telemetry_json();
    let expected = packet(&f.engine, &reference(&f.engine, ORIGIN, DIRECTION));
    assert_eq!(
        query(&mut f.engine, &ORIGIN, &DIRECTION, CAP).unwrap(),
        expected
    );
    assert_eq!(f.engine.telemetry_json(), before);
    // A disabled layer can be explicitly activated without changing hierarchy.
    f.engine.set_active_draw_layer_mask(2);
    let expected = packet(&f.engine, &reference(&f.engine, ORIGIN, DIRECTION));
    assert_eq!(expected.len(), 9);
    assert_eq!(expected[0], f64::from(f.masked));
    assert_eq!(
        query(&mut f.engine, &ORIGIN, &DIRECTION, 1).unwrap(),
        expected
    );
    f.engine.set_active_draw_layer_mask(0);
    assert!(
        query(&mut f.engine, &ORIGIN, &DIRECTION, 1)
            .unwrap()
            .is_empty()
    );
    let (mut e, id) = posed_fixture();
    let expected = packet(&e, &reference(&e, ORIGIN, DIRECTION));
    assert_eq!(expected[0], f64::from(id));
    assert_eq!(expected[2], 7.);
    let before = e.telemetry_json();
    assert_eq!(query(&mut e, &ORIGIN, &DIRECTION, 1).unwrap(), expected);
    assert_eq!(e.telemetry_json(), before);
    println!(
        "R74_DRAW_HITS native_order=true exact_packet=true same_node=true both_projections=true active_layers=true posed=true complete_rgba_retained=true scene_telemetry_unchanged=true"
    );
}

#[test]
fn r74_draw_hits_native_denials() {
    let mut f = fixture();
    let rgba = f.engine.render_cpu().unwrap();
    let before = f.engine.telemetry_json();
    let ids = f.engine.find_nodes(None, None).unwrap();
    let json = f.engine.export_scene_json().unwrap();
    let bad: [(&[f32], &[f32], u32); 9] = [
        (&ORIGIN[..2], &DIRECTION, CAP),
        (&ORIGIN, &DIRECTION[..2], CAP),
        (&[f32::NAN, 0., 0.], &DIRECTION, CAP),
        (&ORIGIN, &[0., 0., f32::INFINITY], CAP),
        (&ORIGIN, &[0.; 3], CAP),
        (&ORIGIN, &DIRECTION, 0),
        (&ORIGIN, &DIRECTION, 4097),
        (&ORIGIN, &DIRECTION, CAP - 1),
        (&[20., 0., 8.], &DIRECTION, CAP - 1),
    ];
    for (o, d, cap) in bad {
        assert!(query(&mut f.engine, o, d, cap).is_err());
        assert_eq!(f.engine.telemetry_json(), before);
        assert_eq!(f.engine.find_nodes(None, None).unwrap(), ids);
        assert_eq!(f.engine.export_scene_json().unwrap(), json);
    }
    let expected = packet(&f.engine, &reference(&f.engine, ORIGIN, DIRECTION));
    assert_eq!(
        query(&mut f.engine, &ORIGIN, &DIRECTION, 4096).unwrap(),
        expected
    );
    assert_eq!(f.engine.pick_ndc(0., 0.).unwrap()[0], f64::from(f.front));
    assert_eq!(
        f.engine.pick_pixel(W / 2, H / 2).unwrap()[0],
        f64::from(f.styled)
    );
    assert_eq!(
        f.engine
            .pick_raw_ray(&ORIGIN, &DIRECTION, 0., 0., 8.)
            .unwrap()[0],
        f64::from(f.point)
    );
    assert_eq!(f.engine.telemetry_json(), before);
    assert_eq!(f.engine.render_cpu().unwrap(), rgba);
    let mut invalid = invalid_pose();
    let invalid_before = invalid.telemetry_json();
    let ids = invalid.find_nodes(None, None).unwrap();
    assert!(query(&mut invalid, &[20., 0., 8.], &DIRECTION, 1).is_err());
    assert_eq!(invalid.telemetry_json(), invalid_before);
    assert_eq!(invalid.find_nodes(None, None).unwrap(), ids);
    println!(
        "R74_DRAW_HITS native_denials=true malformed=7 retained_budget=2 inclusive_max=true invalid_full_snapshot=true no_partial_hits=true legacy_unchanged=true complete_rgba_retained=true"
    );
}
