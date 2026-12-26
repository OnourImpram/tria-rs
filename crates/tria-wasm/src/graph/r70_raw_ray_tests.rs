use super::r70_raw_ray_controls::*;
use super::*;

// The only deliberate missing raw method diagnostic on old source.
fn query(
    e: &mut TriaEngine,
    origin: &[f32],
    direction: &[f32],
    settings: [f32; 3],
) -> Result<Vec<f64>> {
    let [radius, near, far] = settings;
    e.pick_raw_ray(origin, direction, radius, near, far)
}

#[test]
fn r70_raw_ray_source_identity_and_active_pose() {
    let mut f = fixture();
    analytic(&f);
    let frame = f.engine.render_cpu().unwrap();
    let before = f.engine.telemetry_json();
    let ids = f.engine.find_nodes(None, None).unwrap();
    let json = f.engine.export_scene_json().unwrap();
    for (origin, settings) in [
        (ORIGIN, [0.125, 0., 4.]),
        (ORIGIN, [0., 4., 4.]),
        ([10., 0., 0.], [0., 2., 2.]),
        (ORIGIN, [0.124, 2., 2.]),
        (ORIGIN, [0., 0., 1.]),
    ] {
        let expected = reference(&f.engine, origin, DIRECTION, settings)
            .map_or_else(Vec::new, |h| expected_packet(&f.engine, h));
        assert_eq!(
            query(&mut f.engine, &origin, &DIRECTION, settings).unwrap(),
            expected
        );
    }
    assert_eq!(f.engine.telemetry_json(), before);
    assert_eq!(f.engine.find_nodes(None, None).unwrap(), ids);
    assert_eq!(f.engine.export_scene_json().unwrap(), json);
    assert_eq!(f.engine.render_cpu().unwrap(), frame);
    f.engine
        .set_orthographic_camera(&[0., 0., 8.], &[0.; 3], &[0., 1., 0.], 2., 1.5, 0.25, 32.)
        .unwrap();
    let prior = f.engine.telemetry_json();
    for settings in [[0.125, 0., 4.], [0., 4., 4.]] {
        let expected = expected_packet(
            &f.engine,
            reference(&f.engine, ORIGIN, DIRECTION, settings).unwrap(),
        );
        assert_eq!(
            query(&mut f.engine, &ORIGIN, &DIRECTION, settings).unwrap(),
            expected
        );
    }
    assert_eq!(f.engine.telemetry_json(), prior);
    println!(
        "R70_RAW_RAY active_identity=true exact_packet=true nearest_ray_not_separation=true repeat_index_identity=true ordered_endpoints_uv=true closed_bounds=true off_camera=true both_projections=true complete_rgba_retained=true no_frame_or_scene_mutation=true"
    );
}

#[test]
fn r70_raw_ray_malformed_atomic_and_legacy_unchanged() {
    let mut f = fixture();
    let original = f.engine.export_scene_json().unwrap();
    let frame = f.engine.render_cpu().unwrap();
    let telemetry = f.engine.telemetry_json();
    let ids = f.engine.find_nodes(None, None).unwrap();
    let malformed: [(&[f32], &[f32], [f32; 3]); 8] = [
        (&ORIGIN[..2], &DIRECTION, [0., 0., 4.]),
        (&ORIGIN, &DIRECTION[..2], [0., 0., 4.]),
        (&[f32::NAN, 0., 0.], &DIRECTION, [0., 0., 4.]),
        (&ORIGIN, &[0.; 3], [0., 0., 4.]),
        (&ORIGIN, &DIRECTION, [-1., 0., 4.]),
        (&ORIGIN, &DIRECTION, [0., -1., 4.]),
        (&ORIGIN, &DIRECTION, [0., 5., 4.]),
        (&ORIGIN, &DIRECTION, [0., 0., f32::INFINITY]),
    ];
    for (origin, direction, settings) in malformed {
        assert!(query(&mut f.engine, origin, direction, settings).is_err());
        assert_eq!(f.engine.telemetry_json(), telemetry);
        assert_eq!(f.engine.export_scene_json().unwrap(), original);
        assert_eq!(f.engine.find_nodes(None, None).unwrap(), ids);
    }
    let expected = expected_packet(
        &f.engine,
        reference(&f.engine, ORIGIN, DIRECTION, [0., 4., 4.]).unwrap(),
    );
    assert_eq!(
        query(&mut f.engine, &ORIGIN, &DIRECTION, [0., 4., 4.]).unwrap(),
        expected
    );
    assert_eq!(f.engine.pick_ndc(0., 0.).unwrap()[0], f64::from(f.triangle));
    assert_eq!(f.engine.pick_pixel(48, 36).unwrap()[0], f64::from(f.styled));
    assert_eq!(f.engine.telemetry_json(), telemetry);
    assert_eq!(f.engine.render_cpu().unwrap(), frame);
    println!(
        "R70_RAW_RAY invalid_native=8 invalid_atomic=true healthy_after_denials=true legacy_triangle_styled=true complete_rgba_retained=true"
    );
}
