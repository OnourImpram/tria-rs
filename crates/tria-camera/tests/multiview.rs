//! Camera-rig geometry independent of a renderer or display.
use tria_camera::{CameraError, CubeCamera, CubeFace, PerspectiveCamera, StereoCamera, StereoEye};
use tria_math::Vec3;

fn close(a: f32, b: f32) {
    assert!((a - b).abs() < 2e-5, "{a} != {b}");
}

fn vector(a: Vec3, b: Vec3) {
    assert!((a - b).length() < 3e-5, "{a:?} != {b:?}");
}

#[test]
fn cubefaces_capture_all_axes_with_right_handed_bases_and_webgpu_depth() {
    let eye = Vec3::new(2.0, 3.0, -4.0);
    let cube = CubeCamera::new(eye, 0.5, 20.0).unwrap();
    let axes = [Vec3::X, -Vec3::X, Vec3::Y, -Vec3::Y, Vec3::Z, -Vec3::Z];
    let up = [-Vec3::Y, -Vec3::Y, Vec3::Z, -Vec3::Z, -Vec3::Y, -Vec3::Y];
    for ((face, axis), up) in CubeFace::ALL.into_iter().zip(axes).zip(up) {
        let view = cube.face(face);
        assert_eq!(view, cube.faces()[face.index()]);
        assert_eq!(view.eye(), eye);
        vector(view.view_matrix().transform_point(eye).unwrap(), Vec3::ZERO);
        let center = view.ray_from_ndc(0.0, 0.0).unwrap();
        vector(center.direction(), axis);
        vector(center.origin(), eye + axis * 0.5);
        let clip = |p| view.view_projection_matrix().transform_point(p).unwrap();
        vector(clip(eye + axis * 0.5), Vec3::ZERO);
        vector(clip(eye + axis * 20.0), Vec3::Z);
        let corner = view.ray_from_ndc(1.0, 1.0).unwrap();
        vector(
            corner.direction(),
            (axis + up + axis.cross(up)).try_normalize().unwrap(),
        );
        assert!(view.view_matrix().is_affine());
    }
}

#[test]
fn every_cube_edge_matches_a_neighbor_without_a_gap() {
    let cube = CubeCamera::new(Vec3::ZERO, 0.1, 25.0).unwrap();
    // Test the center and two asymmetric interior points on all 24 face edges.
    // Project each shared ray onto all other faces; one and only one is a
    // forward-facing adjacent view at the same geometric edge.
    for face in CubeFace::ALL {
        for edge in 0..4 {
            for t in [-0.7, 0.0, 0.4] {
                let (x, y) = match edge {
                    0 => (-1.0, t),
                    1 => (1.0, t),
                    2 => (t, -1.0),
                    _ => (t, 1.0),
                };
                let view = cube.face(face);
                let ray = view.ray_from_ndc(x, y).unwrap();
                let point = ray.direction() * 4.0;
                let neighbors: Vec<_> = CubeFace::ALL
                    .into_iter()
                    .filter(|other| *other != face)
                    .filter_map(|other| {
                        let v = cube.face(other);
                        let local = v.view_matrix().transform_point(point)?;
                        let clip = v.projection_matrix().transform_point(local)?;
                        (local.z < 0.0 && (clip.x.abs().max(clip.y.abs()) - 1.0).abs() < 2e-5)
                            .then_some((v, clip))
                    })
                    .collect();
                assert_eq!(neighbors.len(), 1, "{face:?} edge {edge}");
                let (other, clip) = neighbors[0];
                vector(
                    other.ray_from_ndc(clip.x, clip.y).unwrap().direction(),
                    ray.direction(),
                );
            }
        }
    }
}

#[test]
fn cube_supports_atomic_relocation_and_rejects_bad_geometry() {
    let mut cube = CubeCamera::new(Vec3::ZERO, 1.0, 2.0).unwrap();
    let original = cube;
    assert_eq!(
        cube.set_eye(Vec3::splat(f32::NAN)),
        Err(CameraError::InvalidView)
    );
    assert_eq!(cube, original);
    assert_eq!(
        CubeCamera::new(Vec3::ZERO, 2.0, 1.0),
        Err(CameraError::InvalidProjection)
    );
    // The axis basis doesn't rely on adding a unit direction to a large eye.
    assert!(cube.set_eye(Vec3::splat(1.0e10)).is_ok());
    vector(cube.face(CubeFace::PositiveX).eye(), Vec3::splat(1.0e10));
    assert_eq!(cube.clip_distances(), [1.0, 2.0]);
    assert_eq!(
        cube.face(CubeFace::PositiveX).ray_from_ndc(f32::NAN, 0.0),
        Err(CameraError::InvalidViewport)
    );
}

fn center() -> PerspectiveCamera {
    PerspectiveCamera::new(
        Vec3::new(4.0, 3.0, 7.0),
        Vec3::new(0.0, 1.0, -1.0),
        Vec3::new(0.1, 1.0, 0.2),
        std::f32::consts::FRAC_PI_2,
        1.5,
        0.2,
        100.0,
    )
    .unwrap()
}

#[test]
fn off_axis_stereo_keeps_parallel_views_and_equal_projection_at_convergence() {
    let center = center();
    let rig = StereoCamera::new(center, 0.064, Some(4.0)).unwrap();
    let f = (center.target() - center.eye()).try_normalize().unwrap();
    let r = f.cross(center.up()).try_normalize().unwrap();
    let u = r.cross(f);
    let l = rig.eye(StereoEye::Left);
    let right = rig.eye(StereoEye::Right);
    vector(l.eye(), center.eye() - r * 0.032);
    vector(right.eye(), center.eye() + r * 0.032);
    vector(
        l.view_matrix().transform_vector(f),
        right.view_matrix().transform_vector(f),
    );
    vector(l.view_matrix().transform_vector(f), -Vec3::Z);
    let clip = |view: tria_camera::CameraView, point| {
        view.view_projection_matrix()
            .transform_point(point)
            .unwrap()
    };
    // Whole plane at the convergence distance, not just its center.
    let on_plane = center.eye() + f * 4.0 + r * 0.8 + u * 0.6;
    vector(clip(l, on_plane), clip(right, on_plane));
    close(clip(l, on_plane).x, 0.8 / (4.0 * 1.5));
    close(clip(l, on_plane).y, 0.6 / 4.0);
    // Near and far relative to convergence have opposite signs of disparity,
    // with no vertical disparity even in a tilted pose.
    for distance in [1.0, 2.0, 8.0, 20.0] {
        let p = center.eye() + f * distance + r * 0.3 + u * 0.1;
        let a = clip(l, p);
        let b = clip(right, p);
        close(a.y, b.y);
        close(a.z, b.z);
        close(a.x - b.x, 0.064 / 1.5 * (1.0 / distance - 1.0 / 4.0));
    }
    for view in [l, right] {
        let ray = view.ray_from_ndc(0.0, 0.0).unwrap();
        let p = center.eye() + f * 4.0;
        vector(ray.direction(), (p - view.eye()).try_normalize().unwrap());
        close(clip(view, ray.origin()).z, 0.0);
        close(clip(view, view.eye() + f * 100.0).z, 1.0);
    }
}

#[test]
fn stereo_parallel_and_zero_baseline_modes_and_rejected_inputs() {
    let center = center();
    let rig = StereoCamera::new(center, 0.064, None).unwrap();
    assert_eq!(rig.convergence_distance(), None);
    let [l, r] = rig.views();
    assert_eq!(l.projection_matrix(), r.projection_matrix());
    vector(
        l.ray_from_ndc(0.0, 0.0).unwrap().direction(),
        r.ray_from_ndc(0.0, 0.0).unwrap().direction(),
    );
    for convergence in [None, Some(3.0)] {
        let mono = StereoCamera::new(center, 0.0, convergence).unwrap();
        assert_eq!(mono.views()[0], mono.views()[1]);
        assert_eq!(mono.views()[0].view_matrix(), center.view_matrix().unwrap());
        assert_eq!(
            mono.views()[0].projection_matrix(),
            center.projection_matrix().unwrap()
        );
    }
    for bad in [-1.0, f32::INFINITY, f32::NAN] {
        assert_eq!(
            StereoCamera::new(center, bad, None),
            Err(CameraError::InvalidProjection)
        );
    }
    for bad in [-1.0, 0.0, f32::INFINITY, f32::NAN] {
        assert_eq!(
            StereoCamera::new(center, 0.064, Some(bad)),
            Err(CameraError::InvalidProjection)
        );
    }
    let mut update = rig;
    assert_eq!(
        update.set_parameters(-0.1, None),
        Err(CameraError::InvalidProjection)
    );
    assert_eq!(update, rig);
    update.set_parameters(0.1, Some(2.0)).unwrap();
    assert_eq!(update.eye_separation(), 0.1);
    assert_eq!(update.convergence_distance(), Some(2.0));
}

#[test]
fn rig_updates_and_unrepresentable_parameters_do_not_leave_partial_views() {
    let mut cube = CubeCamera::new(Vec3::ZERO, 0.1, 10.0).unwrap();
    let initial = cube;
    assert_eq!(
        cube.set_clip_distances(0.0, 10.0),
        Err(CameraError::InvalidProjection)
    );
    assert_eq!(cube, initial);
    cube.set_clip_distances(2.0, 20.0).unwrap();
    for face in CubeFace::ALL {
        vector(
            cube.face(face).ray_from_ndc(0.0, 0.0).unwrap().origin(),
            face.forward() * 2.0,
        );
    }

    let mut stereo = StereoCamera::new(center(), 0.064, Some(4.0)).unwrap();
    let initial = stereo;
    let distant = PerspectiveCamera::new(
        Vec3::splat(1.0e12),
        Vec3::splat(1.0e12) - Vec3::Z * 1.0e6,
        Vec3::Y,
        1.0,
        1.0,
        0.1,
        10.0,
    )
    .unwrap();
    assert_eq!(stereo.set_center(distant), Err(CameraError::InvalidView));
    assert_eq!(stereo, initial);
    // A position can change by one f32 ULP but still be a badly distorted
    // binocular baseline. Reject that too rather than claim 64 mm.
    let coarse = PerspectiveCamera::new(
        Vec3::X * 1.0e6,
        Vec3::X * 1.0e6 - Vec3::Z,
        Vec3::Y,
        1.0,
        1.0,
        0.1,
        10.0,
    )
    .unwrap();
    assert_eq!(stereo.set_center(coarse), Err(CameraError::InvalidView));
    assert_eq!(stereo, initial);
    assert_eq!(
        stereo.set_parameters(0.064, Some(f32::from_bits(1))),
        Err(CameraError::InvalidProjection)
    );
    assert_eq!(stereo, initial);
    let mut new_center = center();
    new_center
        .set_view(Vec3::X * 3.0, Vec3::ZERO, Vec3::Y)
        .unwrap();
    stereo.set_center(new_center).unwrap();
    assert_eq!(stereo.center(), new_center);
    vector(
        stereo
            .eye(StereoEye::Left)
            .ray_from_ndc(0.0, 0.0)
            .unwrap()
            .direction(),
        (Vec3::new(-1.0, 0.0, 0.0) - stereo.eye(StereoEye::Left).eye())
            .try_normalize()
            .unwrap(),
    );
}
