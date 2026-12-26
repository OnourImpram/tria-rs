//! Supplemental R69 admission boundary: existing splat projection is perspective-only.
use super::*;

#[test]
fn r69_splat_projection_boundary_is_atomic() {
    let mut e = TriaEngine::new(96, 72).unwrap();
    let original_json = e.export_scene_json().unwrap();
    let eye = [0.0, 0.0, 4.0];
    let target = [0.0; 3];
    let up = [0.0, 1.0, 0.0];
    let packed = [
        0.0, 0.0, 0.0, 0.1, 0.1, 0.1, 0.0, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 1.0,
    ];
    assert_eq!(e.load_splats_packed(&packed).unwrap(), 1);
    assert_eq!(e.project_splats_batch().unwrap(), 1);
    let image = e.render_cpu().unwrap();
    let telemetry = e.telemetry_json();
    let camera = e.camera_values();
    let radius = e.stage.splat_batches[0].splats[0].radius_px;
    assert!(
        e.set_orthographic_camera(&eye, &target, &up, 2.0, 1.5, 0.5, 10.0)
            .is_err()
    );
    assert!(e.orthographic_camera_values().is_empty());
    assert_eq!(e.camera_values(), camera);
    assert_eq!(e.telemetry_json(), telemetry);
    assert_eq!(e.stage.splat_batches.len(), 1);
    assert_eq!(e.stage.splat_batches[0].splats[0].radius_px, radius);
    assert_eq!(e.render_cpu().unwrap(), image);

    // Import replaces the scene and retires the cloud and its projected batch.
    e.import_scene_json(&original_json).unwrap();
    e.set_orthographic_camera(&eye, &target, &up, 2.0, 1.5, 0.5, 10.0)
        .unwrap();
    assert_eq!(e.project_splats_batch().unwrap(), 0);
    assert_eq!(e.load_splats_packed(&packed).unwrap(), 1);
    let state = e.orthographic_camera_values();
    let before = e.telemetry_json();
    assert!(e.project_splats_batch().is_err());
    assert_eq!(e.orthographic_camera_values(), state);
    assert_eq!(e.telemetry_json(), before);
    assert!(e.stage.splat_batches.is_empty());
    e.set_camera_with_up(&eye, &target, &up, 0.9, 0.5, 10.0)
        .unwrap();
    assert!(e.orthographic_camera_values().is_empty());
    assert_eq!(e.project_splats_batch().unwrap(), 1);
    println!(
        "R69_RAW_SPLAT_CAMERA_BOUNDARY projected_adoption_denied=true loaded_ortho_projection_denied=true empty_control=true atomic=true perspective_restored=true"
    );
}
