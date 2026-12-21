//! Camera controls and camera-to-geometry acceptance tests.

use tria_camera::{
    CameraError, OrbitControls, OrthographicCamera, PerspectiveCamera, screen_to_ndc,
};
use tria_geometry::{MeshBvh, MeshData};
use tria_math::{Mat4, Vec3};

fn camera() -> PerspectiveCamera {
    PerspectiveCamera::new(
        Vec3::Z * 5.0,
        Vec3::ZERO,
        Vec3::Y,
        std::f32::consts::FRAC_PI_2,
        2.0,
        1.0,
        10.0,
    )
    .unwrap()
}

fn near(a: Vec3, b: Vec3) {
    assert!((a - b).length() < 2e-5, "{a:?} and {b:?}");
}

#[test]
fn top_left_screen_coordinates_pick_an_interior_point_with_expected_uv() {
    assert_eq!(screen_to_ndc(0.0, 0.0, 800, 400).unwrap(), [-1.0, 1.0]);
    let [x, y] = screen_to_ndc(500.0, 100.0, 800, 400).unwrap();
    assert_eq!([x, y], [0.25, 0.5]);
    let ray = camera().ray_from_ndc(x, y).unwrap();
    near(ray.origin(), Vec3::new(0.5, 0.5, 4.0));
    let plane = MeshData::plane(10.0, 10.0).unwrap();
    let hit = MeshBvh::new(&plane)
        .intersect_world(ray, Mat4::IDENTITY)
        .unwrap();
    near(hit.position, Vec3::new(2.5, 2.5, 0.0));
    assert!((hit.uv[0] - 0.75).abs() < 1e-5);
    assert!((hit.uv[1] - 0.25).abs() < 1e-5);
    assert_eq!(
        screen_to_ndc(1.0, 1.0, 0, 10),
        Err(CameraError::InvalidViewport)
    );
    assert_eq!(
        camera().ray_from_ndc(f32::NAN, 0.0),
        Err(CameraError::InvalidViewport)
    );
}

#[test]
fn orthographic_rays_are_parallel_and_start_on_near_plane() {
    let camera = OrthographicCamera::new(
        Vec3::Z * 8.0,
        Vec3::ZERO,
        Vec3::Y,
        -2.0,
        4.0,
        -1.0,
        3.0,
        2.0,
        9.0,
    )
    .unwrap();
    let a = camera.ray_from_ndc(-1.0, -1.0).unwrap();
    let b = camera.ray_from_ndc(1.0, 1.0).unwrap();
    near(a.origin(), Vec3::new(-2.0, -1.0, 6.0));
    near(b.origin(), Vec3::new(4.0, 3.0, 6.0));
    near(a.direction(), b.direction());
    near(a.direction(), -Vec3::Z);
}

#[test]
fn orbit_pan_dolly_and_pole_clamp_preserve_a_valid_pose() {
    let mut camera = camera();
    let projection = camera.projection_matrix().unwrap();
    let mut controls = OrbitControls::new(camera.eye(), camera.target()).unwrap();
    controls.pan(1.0, -2.0).unwrap();
    near(controls.target(), Vec3::new(1.0, -2.0, 0.0));
    controls.set_limits(2.0, 6.0).unwrap();
    controls.dolly(0.01).unwrap();
    assert_eq!(controls.radius(), 2.0);
    controls.orbit(std::f32::consts::FRAC_PI_2, 0.0).unwrap();
    near(controls.eye(), Vec3::new(3.0, -2.0, 0.0));
    controls.orbit(0.0, 1000.0).unwrap();
    controls.apply_to(&mut camera).unwrap();
    assert!(camera.view_matrix().is_ok());
    assert_eq!(projection, camera.projection_matrix().unwrap());
    near(
        camera.ray_from_ndc(0.0, 0.0).unwrap().direction(),
        (camera.target() - camera.eye()).try_normalize().unwrap(),
    );
}

#[test]
fn invalid_edits_are_atomic_and_perspective_far_precision_does_not_break_picking() {
    let mut camera =
        PerspectiveCamera::new(Vec3::Z * 1000.0, Vec3::ZERO, Vec3::Y, 0.9, 1.7, 0.001, 1e10)
            .unwrap();
    near(camera.ray_from_ndc(0.0, 0.0).unwrap().direction(), -Vec3::Z);
    let old = camera;
    assert!(camera.set_view(Vec3::ZERO, Vec3::Y, Vec3::Y).is_err());
    assert!(camera.set_aspect(0.0).is_err());
    assert_eq!(old, camera);
    let mut controls = OrbitControls::new(camera.eye(), camera.target()).unwrap();
    let before = controls;
    assert!(controls.orbit(f32::NAN, 0.0).is_err());
    assert!(controls.pan(f32::INFINITY, 0.0).is_err());
    assert!(controls.dolly(-0.5).is_err());
    assert!(controls.set_limits(1.0, 0.0).is_err());
    assert_eq!(before, controls);
}
