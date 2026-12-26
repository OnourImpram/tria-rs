use super::r69_orthographic_controls::*;
use super::*;

// Exactly two deliberate missing raw API diagnostics on old source.
fn adopt(e: &mut TriaEngine, pose: [&[f32]; 3], projection: [f32; 4]) -> Result<()> {
    let [eye, target, up] = pose;
    let [x, y, near, far] = projection;
    e.set_orthographic_camera(eye, target, up, x, y, near, far)
}
fn state(e: &TriaEngine) -> Vec<f32> {
    e.orthographic_camera_values()
}

#[test]
fn r69_orthographic_active_snapshot_and_switch_back() {
    let (mut e, ids) = scene();
    let old = e.camera_values();
    let before = e.render_cpu().unwrap();
    let static_glb = e.export_scene_glb(false).unwrap();
    assert!(state(&e).is_empty());
    adopt(&mut e, [&EYE, &TARGET, &UP], [XMAG, YMAG, NEAR, FAR]).unwrap();
    assert_eq!(state(&e), explicit_values());
    assert_eq!(e.camera_up(), UP);
    let expected = native_reference(&e, W, H);
    assert_eq!(expected, literal(W, H));
    assert_eq!(e.render_cpu().unwrap(), expected);
    approx(
        &e.camera_ray(-0.5, 0.25).unwrap(),
        &[-1., 0.375, 3.5, 0., 0., -1.],
    );
    approx(
        &e.camera_ray(0.5, 0.25).unwrap(),
        &[1., 0.375, 3.5, 0., 0., -1.],
    );
    for (i, (x, z, px)) in [(-0.75, 0.5, 30.), (0.75, -0.5, 66.)]
        .into_iter()
        .enumerate()
    {
        let p = e.project_point(x, 0., z).unwrap();
        approx(&p, &[px, 36., (4. - z - NEAR) / (FAR - NEAR)]);
        let hit = e.pick_ndc(x / XMAG, 0.).unwrap();
        assert_eq!(hit[0], f64::from(ids[i]));
        assert_eq!(e.pick_pixel(px as u32, 36).unwrap()[0], f64::from(ids[i]));
    }
    assert!(e.pick_pixel(0, 0).unwrap().is_empty());
    assert!(e.project_point(0., 0., 4.5).unwrap().is_empty());
    assert_eq!(e.find_nodes(None, None).unwrap(), ids);
    assert_eq!(e.export_scene_glb(false).unwrap(), static_glb);
    let rig = e.resolved_export_lights().unwrap();
    let authored = tria::export::GlbExport::new(&e.stage)
        .lighting_rig(&rig)
        .orthographic_camera(camera())
        .to_bytes()
        .unwrap();
    assert_eq!(e.export_scene_glb(true).unwrap(), authored);
    e.resize(W2, H).unwrap();
    assert_eq!(
        state(&e),
        explicit_values(),
        "resize keeps authored magnification"
    );
    assert_eq!(e.render_cpu().unwrap(), literal(W2, H));
    e.resize(W, H).unwrap();
    assert_eq!(e.render_cpu().unwrap(), expected);
    e.set_camera_with_up(&EYE, &TARGET, &UP, 0.9, NEAR, FAR)
        .unwrap();
    assert!(state(&e).is_empty());
    assert_eq!(e.camera_values(), old);
    assert_eq!(e.render_cpu().unwrap(), before);
    assert_eq!(e.find_nodes(None, None).unwrap(), ids);
    println!(
        "R69_RAW_ORTHOGRAPHIC active_snapshot=true exact_full_rgba=true parallel_rays=true project_pick=true behind_rejected=true unchanged_ids=true resize_fixed_bounds=true symmetric_glb=true perspective_restored=true"
    );
}

#[test]
fn r69_orthographic_denials_and_legacy_restore_atomic() {
    let (mut e, ids) = scene();
    let old = e.camera_values();
    let original = e.export_scene_json().unwrap();
    let frame = e.render_cpu().unwrap();
    e.start_controls(0., 0., false, 0.1, 100., -1.5, 1.5)
        .unwrap();
    assert!(adopt(&mut e, [&EYE, &TARGET, &UP], [XMAG, YMAG, NEAR, FAR]).is_err());
    assert!(e.camera_controls_active());
    assert!(state(&e).is_empty());
    assert_eq!(e.camera_values(), old);
    assert_eq!(e.render_cpu().unwrap(), frame);
    e.stop_controls();
    adopt(&mut e, [&EYE, &TARGET, &UP], [XMAG, YMAG, NEAR, FAR]).unwrap();
    let packet = state(&e);
    let glb = e.export_scene_glb(true).unwrap();
    let frame = e.render_cpu().unwrap();
    for (eye, target, up, x, y, near, far) in [
        (&EYE[..], &TARGET[..], &UP[..], 0., YMAG, NEAR, FAR),
        (&EYE[..], &TARGET[..], &UP[..], -1., YMAG, NEAR, FAR),
        (&EYE[..], &TARGET[..], &UP[..], XMAG, f32::NAN, NEAR, FAR),
        (&EYE[..], &TARGET[..], &UP[..], XMAG, YMAG, -1., FAR),
        (&EYE[..], &TARGET[..], &UP[..], XMAG, YMAG, NEAR, NEAR),
        (&EYE[..], &EYE[..], &UP[..], XMAG, YMAG, NEAR, FAR),
        (
            &EYE[..],
            &TARGET[..],
            &[0., 0., 1.][..],
            XMAG,
            YMAG,
            NEAR,
            FAR,
        ),
        (&EYE[..2], &TARGET[..], &UP[..], XMAG, YMAG, NEAR, FAR),
    ] {
        let t = e.telemetry_json();
        assert!(adopt(&mut e, [eye, target, up], [x, y, near, far]).is_err());
        assert_eq!(state(&e), packet);
        assert_eq!(e.telemetry_json(), t);
        assert_eq!(e.export_scene_glb(true).unwrap(), glb);
    }
    assert!(e.fit_camera(Some(ids[0]), 1.1).is_err());
    assert!(
        e.start_controls(0., 0., false, 0.1, 100., -1.5, 1.5)
            .is_err()
    );
    assert!(!e.camera_controls_active());
    assert!(e.export_scene_json().is_err());
    assert!(e.import_scene_json("{").is_err());
    assert!(
        e.set_camera_with_up(&EYE, &EYE, &UP, 0.9, NEAR, FAR)
            .is_err()
    );
    assert_eq!(state(&e), packet);
    assert_eq!(e.render_cpu().unwrap(), frame);
    assert_eq!(e.find_nodes(None, None).unwrap(), ids);
    e.import_scene_json(&original).unwrap();
    assert!(state(&e).is_empty());
    assert_eq!(e.camera_values(), old);
    assert_eq!(e.export_scene_json().unwrap(), original);
    println!(
        "R69_RAW_ORTHOGRAPHIC invalid_native=8 invalid_atomic=true orbit_rejected_atomic=true fit_rejected=true json_export_rejected=true malformed_import_retained=true invalid_perspective_retained=true valid_json_restores_perspective=true"
    );
}
