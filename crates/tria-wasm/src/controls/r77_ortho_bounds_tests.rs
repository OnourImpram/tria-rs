use super::r77_ortho_bounds_controls::*;
use super::*;

// Exactly two missing-method diagnostics on old product source.
fn adopt(e: &mut TriaEngine, pose: [&[f32]; 3], bounds: [f32; 6]) -> Result<()> {
    let [eye, target, up] = pose;
    let [l, r, b, t, n, f] = bounds;
    e.set_orthographic_camera_bounds(eye, target, up, l, r, b, t, n, f)
}
fn state(e: &TriaEngine) -> Vec<f32> {
    e.orthographic_camera_bounds_values()
}
#[test]
fn r77_ortho_bounds_native_active_fixed_eye_and_resize() {
    let (mut e, ids) = scene();
    let old = e.camera_values();
    let before = e.render_cpu().unwrap();
    let glb = e.export_scene_glb(false).unwrap();
    assert!(state(&e).is_empty());
    let telemetry = e.telemetry_json();
    adopt(&mut e, [&EYE, &TARGET, &UP], BOUNDS).unwrap();
    assert_eq!(state(&e), packet(BOUNDS));
    assert_eq!(
        e.orthographic_camera_values(),
        [0., 0., 8., 0., 0., 0., 0., 1., 0., 2., 1.5, 0.5, 16.5]
    );
    assert_eq!(e.telemetry_json(), telemetry);
    let mut owned = state(&e);
    owned[0] = 99.;
    owned[9] = 7.;
    assert_eq!(state(&e), packet(BOUNDS));
    assert_eq!(e.render_cpu().unwrap(), literal(W, H, BOUNDS));
    for (ndc, x) in [(-0.5, 0.), (0.5, 2.)] {
        approx(&e.camera_ray(ndc, 0.).unwrap(), &[x, 1., 7.5, 0., 0., -1.]);
    }
    for (i, (x, y, px, py, nx, ny)) in [
        (0., 0., 24., 60., -0.5, -2. / 3.),
        (2., 1.5, 72., 24., 0.5, 1. / 3.),
    ]
    .into_iter()
    .enumerate()
    {
        approx(&e.project_point(x, y, 0.).unwrap(), &[px, py, 7.5 / 16.]);
        assert_eq!(
            e.pick_pixel(px as u32, py as u32).unwrap()[0],
            f64::from(ids[i])
        );
        assert_eq!(e.pick_ndc(nx, ny).unwrap()[0], f64::from(ids[i]));
    }
    assert!(e.pick_pixel(0, 0).unwrap().is_empty());
    assert!(e.project_point(0., 0., 8.5).unwrap().is_empty());
    approx(
        &e.project_point(-1.5, 1.5, 0.).unwrap(),
        &[-12., 24., 7.5 / 16.],
    );
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    assert!(e.export_scene_glb(true).is_err());
    let tele = e.telemetry_json();
    adopt(&mut e, [&EYE, &TARGET, &UP], BOUNDS).unwrap();
    assert_eq!(state(&e), packet(BOUNDS));
    assert_eq!(e.telemetry_json(), tele);
    e.resize(W2, H).unwrap();
    assert_eq!(state(&e), packet(BOUNDS));
    assert_eq!(e.render_cpu().unwrap(), literal(W2, H, BOUNDS));
    e.resize(W, H).unwrap();
    assert_eq!(e.render_cpu().unwrap(), literal(W, H, BOUNDS));
    symmetric(&mut e, false);
    assert_eq!(state(&e), packet(SYMMETRIC));
    assert!(e.export_scene_glb(true).is_ok());
    perspective(&mut e);
    assert!(state(&e).is_empty());
    assert_eq!(e.camera_values(), old);
    assert_eq!(e.render_cpu().unwrap(), before);
    assert_eq!(e.find_nodes(None, None).unwrap(), ids);
    println!(
        "R77_ORTHO_BOUNDS_NATIVE fixed_eye=true full_rgba=true parallel_rays=true project_pick=true resize_fixed=true owned=true legacy_packet=true camera_false_exact=true camera_true_denied=true symmetric_restored=true perspective_restored=true no_render=true"
    );
}
#[test]
fn r77_ortho_bounds_native_denials_are_atomic() {
    let (mut e, ids) = scene();
    let j = e.export_scene_json().unwrap();
    let old = e.camera_values();
    let img = e.render_cpu().unwrap();
    e.start_controls(0., 0., false, 0.1, 100., -1.5, 1.5)
        .unwrap();
    assert!(adopt(&mut e, [&EYE, &TARGET, &UP], BOUNDS).is_err());
    assert!(e.camera_controls_active());
    assert!(state(&e).is_empty());
    assert_eq!(e.camera_values(), old);
    e.stop_controls();
    assert_eq!(e.render_cpu().unwrap(), img);
    adopt(&mut e, [&EYE, &TARGET, &UP], BOUNDS).unwrap();
    let saved = state(&e);
    let image = e.render_cpu().unwrap();
    let g = e.export_scene_glb(false).unwrap();
    let tele = e.telemetry_json();
    for bounds in [
        [1., 1., -0.5, 2.5, 0.5, 16.5],
        [3., -1., -0.5, 2.5, 0.5, 16.5],
        [-1., 3., 2.5, -0.5, 0.5, 16.5],
        [-1., 3., 1., 1., 0.5, 16.5],
        [f32::NAN, 3., -0.5, 2.5, 0.5, 16.5],
        [-1., f32::INFINITY, -0.5, 2.5, 0.5, 16.5],
        [-1., 3., -0.5, 2.5, -1., 16.5],
        [-1., 3., -0.5, 2.5, 0.5, 0.5],
        [-f32::MAX, f32::MAX, -0.5, 2.5, 0.5, 16.5],
        [0., f32::from_bits(1), -0.5, 2.5, 0.5, 16.5],
    ] {
        assert!(adopt(&mut e, [&EYE, &TARGET, &UP], bounds).is_err());
        assert_eq!(state(&e), saved);
        assert_eq!(e.telemetry_json(), tele);
        assert_eq!(e.export_scene_glb(false).unwrap(), g);
    }
    for pose in [
        [&EYE[..2], &TARGET[..], &UP[..]],
        [&EYE[..], &EYE[..], &UP[..]],
        [&EYE[..], &TARGET[..], &[0., 0., 1.][..]],
    ] {
        assert!(adopt(&mut e, pose, BOUNDS).is_err());
        assert_eq!(state(&e), saved);
        assert_eq!(e.telemetry_json(), tele);
    }
    assert!(e.fit_camera(Some(ids[0]), 1.1).is_err());
    assert!(
        e.start_controls(0., 0., false, 0.1, 100., -1.5, 1.5)
            .is_err()
    );
    assert!(e.export_scene_json().is_err());
    assert!(e.import_scene_json("{").is_err());
    assert!(e.export_scene_glb(true).is_err());
    assert_eq!(state(&e), saved);
    assert_eq!(e.telemetry_json(), tele);
    assert_eq!(e.render_cpu().unwrap(), image);
    e.import_scene_json(&j).unwrap();
    assert!(state(&e).is_empty());
    assert_eq!(e.camera_values(), old);
    assert_eq!(e.export_scene_json().unwrap(), j);
    println!(
        "R77_ORTHO_BOUNDS_NATIVE invalid_native=13 atomic=true orbit_active_denied=true fit_denied=true json_denied=true invalid_import_retained=true camera_true_denied=true scene_restore=true"
    );
}
#[test]
fn r77_ortho_bounds_native_projected_splat_boundary() {
    let (mut e, _) = scene();
    let original = e.export_scene_json().unwrap();
    let old = e.camera_values();
    assert_eq!(e.load_splats_packed(&SPLAT).unwrap(), 1);
    assert_eq!(e.project_splats_batch().unwrap(), 1);
    let before = e.render_cpu().unwrap();
    let tele = e.telemetry_json();
    assert!(adopt(&mut e, [&EYE, &TARGET, &UP], BOUNDS).is_err());
    assert!(state(&e).is_empty());
    assert_eq!(e.camera_values(), old);
    assert_eq!(e.telemetry_json(), tele);
    assert_eq!(e.stage.splat_batches.len(), 1);
    assert_eq!(e.render_cpu().unwrap(), before);
    e.import_scene_json(&original).unwrap();
    adopt(&mut e, [&EYE, &TARGET, &UP], BOUNDS).unwrap();
    assert_eq!(e.project_splats_batch().unwrap(), 0);
    assert_eq!(e.load_splats_packed(&SPLAT).unwrap(), 1);
    let state0 = state(&e);
    let tele = e.telemetry_json();
    assert!(e.project_splats_batch().is_err());
    assert_eq!(state(&e), state0);
    assert_eq!(e.telemetry_json(), tele);
    assert!(e.stage.splat_batches.is_empty());
    perspective(&mut e);
    assert!(state(&e).is_empty());
    assert_eq!(e.project_splats_batch().unwrap(), 1);
    println!(
        "R77_ORTHO_BOUNDS_NATIVE projected_adoption_denied=true empty_control=true loaded_projection_denied=true atomic=true perspective_restored=true"
    );
}
