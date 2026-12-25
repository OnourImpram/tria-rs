//! R44: immutable cropped camera views maintain the full-image camera geometry.
use tria_camera::{
    CameraError, CameraView, CubeCamera, CubeFace, OrthographicCamera, PerspectiveCamera,
    StereoCamera, StereoEye,
};
use tria_math::{Mat4, Vec3};

fn p_snapshot(camera: PerspectiveCamera) -> CameraView {
    camera.snapshot().unwrap()
}

fn o_snapshot(camera: OrthographicCamera) -> CameraView {
    camera.snapshot().unwrap()
}

fn crop(
    view: CameraView,
    full: [u32; 2],
    offset: [u32; 2],
    size: [u32; 2],
) -> Result<CameraView, CameraError> {
    view.sub_view(full, offset, size)
}

fn perspective(eye: Vec3, target: Vec3, aspect: f32) -> PerspectiveCamera {
    PerspectiveCamera::new(
        eye,
        target,
        Vec3::Y,
        core::f32::consts::FRAC_PI_2,
        aspect,
        1.,
        16.,
    )
    .unwrap()
}

fn close(a: Vec3, b: Vec3) {
    assert!((a - b).length() < 8e-5, "{a:?} != {b:?}");
}

fn close_scalar(a: f32, b: f32) {
    assert!((a - b).abs() < 2e-5, "{a} != {b}");
}

fn exact_matrix(a: Mat4, b: Mat4) {
    assert_eq!(a.elements.map(f32::to_bits), b.elements.map(f32::to_bits));
}

fn same_pose_and_depth(base: CameraView, tile: CameraView) {
    assert_eq!(base.eye(), tile.eye());
    exact_matrix(base.view_matrix(), tile.view_matrix());
    let a = base.projection_matrix().elements;
    let b = tile.projection_matrix().elements;
    for index in [2, 3, 6, 7, 10, 11, 14, 15] {
        assert_eq!(a[index].to_bits(), b[index].to_bits(), "depth row {index}");
    }
    exact_matrix(
        tile.view_projection_matrix(),
        tile.projection_matrix().mul_mat4(tile.view_matrix()),
    );
}

// Independent image-coordinate oracle. Local NDC -> global continuous pixel
// coordinate -> full NDC, with top-left origin and pixel centers as usual.
fn full_ndc(full: [u32; 2], offset: [u32; 2], size: [u32; 2], xy: [f32; 2]) -> [f64; 2] {
    let px = f64::from(offset[0]) + (1. + f64::from(xy[0])) * 0.5 * f64::from(size[0]);
    let py = f64::from(offset[1]) + (1. - f64::from(xy[1])) * 0.5 * f64::from(size[1]);
    [
        2. * px / f64::from(full[0]) - 1.,
        1. - 2. * py / f64::from(full[1]),
    ]
}

#[test]
fn immutable_snapshots_and_full_rectangle_are_exact_mono_controls() {
    let p = perspective(Vec3::new(3., 4., 5.), Vec3::new(-1., 0.25, 0.), 1.7);
    let o = OrthographicCamera::new(
        Vec3::new(3., 4., 5.),
        Vec3::new(-1., 0.25, 0.),
        Vec3::Y,
        -2.,
        4.,
        -1.,
        3.,
        2.,
        9.,
    )
    .unwrap();
    let a = p_snapshot(p);
    let b = o_snapshot(o);
    exact_matrix(a.view_matrix(), p.view_matrix().unwrap());
    exact_matrix(a.projection_matrix(), p.projection_matrix().unwrap());
    exact_matrix(
        a.view_projection_matrix(),
        p.view_projection_matrix().unwrap(),
    );
    exact_matrix(b.view_matrix(), o.view_matrix().unwrap());
    exact_matrix(b.projection_matrix(), o.projection_matrix().unwrap());
    exact_matrix(
        b.view_projection_matrix(),
        o.view_projection_matrix().unwrap(),
    );
    for xy in [[-1., -1.], [0.125, -0.625], [1., 1.], [1.25, -1.5]] {
        assert_eq!(
            a.ray_from_ndc(xy[0], xy[1]).unwrap(),
            p.ray_from_ndc(xy[0], xy[1]).unwrap()
        );
        assert_eq!(
            b.ray_from_ndc(xy[0], xy[1]).unwrap(),
            o.ray_from_ndc(xy[0], xy[1]).unwrap()
        );
    }
    for v in [a, b] {
        let same = crop(v, [801, 607], [0, 0], [801, 607]).unwrap();
        exact_matrix(v.projection_matrix(), same.projection_matrix());
        exact_matrix(v.view_matrix(), same.view_matrix());
        exact_matrix(v.view_projection_matrix(), same.view_projection_matrix());
        assert_eq!(v.eye(), same.eye());
    }
    println!("R44_SUBVIEW mono_controls=8 full_tiles=2 exact=true");
}

#[test]
fn dyadic_top_right_perspective_crop_has_analytic_edges_and_depth() {
    let p = p_snapshot(perspective(Vec3::ZERO, -Vec3::Z, 1.));
    let t = crop(p, [64, 64], [32, 0], [32, 32]).unwrap();
    same_pose_and_depth(p, t);
    let a = p.projection_matrix().elements;
    let b = t.projection_matrix().elements;
    assert_eq!((b[0], b[5], b[8], b[9]), (2. * a[0], 2. * a[5], 1., 1.));
    let mut checked = 0;
    for xy in [
        [-1., -1.],
        [-1., 1.],
        [1., -1.],
        [1., 1.],
        [0., 0.],
        [0.5, -0.25],
    ] {
        // This subrectangle spans original NDC X=[0,1], Y=[0,1].
        let x = (xy[0] + 1.) * 0.5;
        let y = (xy[1] + 1.) * 0.5;
        let expected_near = Vec3::new(x / a[0], y / a[5], -1.);
        let ray = t.ray_from_ndc(xy[0], xy[1]).unwrap();
        close(ray.origin(), expected_near);
        close(ray.direction(), expected_near.try_normalize().unwrap());
        close(
            t.view_projection_matrix()
                .transform_point(expected_near)
                .unwrap(),
            Vec3::new(xy[0], xy[1], 0.),
        );
        close(
            t.view_projection_matrix()
                .transform_point(expected_near * 16.)
                .unwrap(),
            Vec3::new(xy[0], xy[1], 1.),
        );
        checked += 1;
    }
    // All four quadrants meet at precisely the same central full-image ray.
    for (offset, corner) in [
        ([0, 0], [1., -1.]),
        ([32, 0], [-1., -1.]),
        ([0, 32], [1., 1.]),
        ([32, 32], [-1., 1.]),
    ] {
        let tile = crop(p, [64, 64], offset, [32, 32]).unwrap();
        let r = tile.ray_from_ndc(corner[0], corner[1]).unwrap();
        close(r.origin(), -Vec3::Z);
        close(r.direction(), -Vec3::Z);
        checked += 1;
    }
    println!("R44_SUBVIEW dyadic_edges_and_centers={checked} depth_rows=exact");
}

#[test]
fn odd_asymmetric_pixel_regions_keep_rotated_perspective_rays_and_shared_seams() {
    let eye = Vec3::new(19., -12., 7.);
    let target = Vec3::new(17., -10., 2.);
    let c = perspective(eye, target, 1.7); // Deliberately not the full viewport aspect.
    let base = p_snapshot(c);
    let proj = base.projection_matrix().elements;
    let forward = (target - eye).try_normalize().unwrap();
    let right = forward.cross(Vec3::Y).try_normalize().unwrap();
    let up = right.cross(forward);
    let full = [801, 607];
    let mut checks = 0;
    for (offset, size) in [
        ([123, 67], [251, 199]),
        ([0, 0], [1, 1]),
        ([374, 67], [103, 199]),
    ] {
        let tile = crop(base, full, offset, size).unwrap();
        same_pose_and_depth(base, tile);
        for xy in [
            [-1., -1.],
            [-1., 1.],
            [1., -1.],
            [1., 1.],
            [0., 0.],
            [-0.375, 0.625],
        ] {
            let [x, y] = full_ndc(full, offset, size, xy);
            let analytic = forward
                + right * (x / f64::from(proj[0])) as f32
                + up * (y / f64::from(proj[5])) as f32;
            let ray = tile.ray_from_ndc(xy[0], xy[1]).unwrap();
            close(ray.origin(), eye + analytic);
            close(ray.direction(), analytic.try_normalize().unwrap());
            let original = c.ray_from_ndc(x as f32, y as f32).unwrap();
            close(ray.origin(), original.origin());
            close(ray.direction(), original.direction());
            // For this translated/rotated pose use the independent ray-plane geometry,
            // not f32 cancellation at an extreme tiny-tile boundary projection.
            checks += 1;
        }
    }
    let l = crop(base, full, [123, 67], [251, 199]).unwrap();
    let r = crop(base, full, [374, 67], [103, 199]).unwrap();
    for y in [-1., -0.375, 0., 0.625, 1.] {
        let a = l.ray_from_ndc(1., y).unwrap();
        let b = r.ray_from_ndc(-1., y).unwrap();
        close(a.origin(), b.origin());
        close(a.direction(), b.direction());
        checks += 1;
    }
    println!("R44_SUBVIEW odd_rotated_samples_and_seams={checks} authored_aspect=unchanged");
}

#[test]
fn orthographic_regions_preserve_parallel_rays_and_authored_axis_flips() {
    let full = [80, 64];
    let offset = [10, 24];
    let size = [20, 16];
    let mut checks = 0;
    for [left, right, bottom, top] in [
        [-2., 4., -1., 3.],
        [4., -2., -1., 3.],
        [-2., 4., 3., -1.],
        [4., -2., 3., -1.],
    ] {
        let c = OrthographicCamera::new(
            Vec3::Z * 8.,
            Vec3::ZERO,
            Vec3::Y,
            left,
            right,
            bottom,
            top,
            2.,
            9.,
        )
        .unwrap();
        let base = o_snapshot(c);
        let tile = crop(base, full, offset, size).unwrap();
        same_pose_and_depth(base, tile);
        for xy in [
            [-1., -1.],
            [-1., 1.],
            [1., -1.],
            [1., 1.],
            [0., 0.],
            [0.375, -0.625],
        ] {
            let [x, y] = full_ndc(full, offset, size, xy);
            let [left, right, bottom, top] = [left, right, bottom, top].map(f64::from);
            let p = Vec3::new(
                (left + (right - left) * (x + 1.) * 0.5) as f32,
                (bottom + (top - bottom) * (y + 1.) * 0.5) as f32,
                6.,
            );
            let ray = tile.ray_from_ndc(xy[0], xy[1]).unwrap();
            close(ray.origin(), p);
            close(ray.direction(), -Vec3::Z);
            close(
                tile.view_projection_matrix().transform_point(p).unwrap(),
                Vec3::new(xy[0], xy[1], 0.),
            );
            close(
                tile.view_projection_matrix()
                    .transform_point(p - Vec3::Z * 7.)
                    .unwrap(),
                Vec3::new(xy[0], xy[1], 1.),
            );
            let original = c.ray_from_ndc(x as f32, y as f32).unwrap();
            close(ray.origin(), original.origin());
            checks += 1;
        }
    }
    println!("R44_SUBVIEW orthographic_parallel_and_flipped={checks} depth_rows=exact");
}

#[test]
fn nested_subviews_compose_with_off_axis_stereo_and_cube_views() {
    let center = perspective(Vec3::new(2., 3., -4.), Vec3::new(0., 1., -8.), 1.25);
    let stereo = StereoCamera::new(center, 0.125, Some(2.)).unwrap();
    let cube = CubeCamera::new(center.eye(), 1., 16.).unwrap();
    let mut checks = 0;
    for base in [
        p_snapshot(center),
        stereo.eye(StereoEye::Left),
        stereo.eye(StereoEye::Right),
        cube.face(CubeFace::PositiveX),
        cube.face(CubeFace::PositiveY),
    ] {
        let first = crop(base, [64, 64], [8, 16], [32, 32]).unwrap();
        let nested = crop(first, [32, 32], [8, 8], [16, 16]).unwrap();
        let direct = crop(base, [64, 64], [16, 24], [16, 16]).unwrap();
        same_pose_and_depth(base, nested);
        same_pose_and_depth(base, direct);
        for (a, b) in nested
            .projection_matrix()
            .elements
            .into_iter()
            .zip(direct.projection_matrix().elements)
        {
            close_scalar(a, b);
        }
        for xy in [
            [-1., -1.],
            [-1., 1.],
            [1., -1.],
            [1., 1.],
            [0., 0.],
            [0.5, -0.25],
        ] {
            let old = full_ndc([64, 64], [16, 24], [16, 16], xy);
            let expected = base.ray_from_ndc(old[0] as f32, old[1] as f32).unwrap();
            for view in [nested, direct] {
                let ray = view.ray_from_ndc(xy[0], xy[1]).unwrap();
                close(ray.origin(), expected.origin());
                close(ray.direction(), expected.direction());
                checks += 1;
            }
        }
    }
    println!("R44_SUBVIEW nested_pose_stereo_cube_rays={checks}");
}

#[test]
fn invalid_and_unrepresentable_regions_do_not_mutate_the_snapshot() {
    let p = p_snapshot(perspective(Vec3::ZERO, -Vec3::Z, 1.));
    for (full, offset, size) in [
        ([0, 64], [0, 0], [1, 1]),
        ([64, 0], [0, 0], [1, 1]),
        ([64, 64], [0, 0], [0, 1]),
        ([64, 64], [0, 0], [1, 0]),
        ([64, 64], [64, 0], [1, 1]),
        ([64, 64], [0, 64], [1, 1]),
        ([64, 64], [63, 63], [2, 2]),
        ([u32::MAX, 64], [u32::MAX - 1, 0], [2, 1]),
        // Distinct integer edges cannot be represented as distinct f32 full NDC.
        ([u32::MAX, 64], [0, 0], [1, 64]),
        ([u32::MAX, 64], [u32::MAX - 1, 0], [1, 64]),
        // Endpoints are distinct, but narrowing old NDC amplified by a one-pixel crop
        // produces an error much larger than the documented 1/1024 local NDC limit.
        ([1_000_003, 64], [0, 0], [1, 64]),
    ] {
        assert_eq!(
            crop(p, full, offset, size),
            Err(CameraError::InvalidViewport),
            "{full:?} {offset:?} {size:?}"
        );
    }
    // Legal boundary touching crop and full copy remain stable after rejection.
    let t = crop(p, [64, 64], [63, 63], [1, 1]).unwrap();
    same_pose_and_depth(p, t);
    exact_matrix(
        p.projection_matrix(),
        crop(p, [64, 64], [0, 0], [64, 64])
            .unwrap()
            .projection_matrix(),
    );
    close(p.ray_from_ndc(0., 0.).unwrap().direction(), -Vec3::Z);
    println!("R44_SUBVIEW rejected_rectangles=11 boundary_control=accepted unchanged=true");
}
