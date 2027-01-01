//! Independent old full/cropped camera math and retained rendering controls.
use super::*;
use tria::camera::CameraView;

pub(super) const W: u32 = 96;
pub(super) const H: u32 = 72;
pub(super) const W2: u32 = 144;
pub(super) const CROP: [u32; 4] = [24, 0, 48, 36];
pub(super) const EYE: [f32; 3] = [0., 0., 8.];
pub(super) const UP: [f32; 3] = [0., 1., 0.];
pub(super) const ROLL: [f32; 3] = [1., 0., 0.];

pub(super) fn perspective(e: &mut TriaEngine, up: [f32; 3]) {
    e.set_camera_with_up(&EYE, &[0.; 3], &up, core::f32::consts::FRAC_PI_2, 1., 17.)
        .unwrap();
}
pub(super) fn ortho(e: &mut TriaEngine, up: [f32; 3]) {
    e.set_orthographic_camera_bounds(&EYE, &[0.; 3], &up, -1., 3., -0.5, 2.5, 1., 17.)
        .unwrap();
}
pub(super) fn engine() -> TriaEngine {
    let mut e = TriaEngine::new(W, H).unwrap();
    perspective(&mut e, UP);
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    let g = e
        .create_geometry(
            vec![0., 0., 6.],
            Some(vec![0]),
            None,
            None,
            None,
            None,
            None,
            Some("points".into()),
        )
        .unwrap();
    let m = e
        .set_material(None, "unlit,baseColor", &[1., 1., 0., 0., 1.])
        .unwrap();
    e.add_node(
        "red center point",
        None,
        Some(g),
        Some(m),
        &[0., 0., 0., 0., 0., 0., 1., 1., 1., 1.],
        true,
    )
    .unwrap();
    e
}
pub(super) fn literal(w: u32) -> Vec<u8> {
    let mut rgba = [0u8, 0, 0, 255].repeat((w * H) as usize);
    let i = (4 * (H / 2 * w + w / 2)) as usize;
    rgba[i..i + 4].copy_from_slice(&[255, 0, 0, 255]);
    rgba
}
#[derive(Debug, PartialEq)]
pub(super) struct State {
    camera: Vec<f32>,
    bounds: Vec<f32>,
    up: Vec<f32>,
    viewport: [u32; 2],
    glb: Vec<u8>,
    json: Option<String>,
    cached_png: Option<Vec<u8>>,
    telemetry: String,
}
pub(super) fn state(e: &TriaEngine) -> State {
    State {
        camera: e.camera_values(),
        bounds: e.orthographic_camera_bounds_values(),
        up: e.camera_up(),
        viewport: [e.width(), e.height()],
        glb: e.export_scene_glb(false).unwrap(),
        json: e
            .orthographic_camera
            .is_none()
            .then(|| e.export_scene_json().unwrap()),
        cached_png: e.export_png().ok(),
        telemetry: e.telemetry_json(),
    }
}
pub(super) fn close(a: &[f32], b: &[f32], tolerance: f32) {
    assert_eq!(a.len(), b.len());
    for (&x, &y) in a.iter().zip(b) {
        assert!(x.is_finite() && (x - y).abs() <= tolerance, "{x} vs {y}");
    }
}
pub(super) fn full(e: &TriaEngine) -> CameraView {
    if let Some(c) = e.orthographic_camera {
        c.snapshot().unwrap()
    } else {
        e.camera.snapshot().unwrap()
    }
}
pub(super) fn reference(e: &TriaEngine, r: &[u32]) -> CameraView {
    let v = full(e);
    if r.is_empty() {
        return v;
    }
    let &[x, y, w, h] = r else {
        panic!("only valid oracle regions")
    };
    v.sub_view([e.width(), e.height()], [x, y], [w, h]).unwrap()
}
pub(super) fn packet(v: CameraView) -> Vec<f32> {
    [
        v.view_matrix().elements,
        v.projection_matrix().elements,
        v.view_projection_matrix().elements,
    ]
    .concat()
}
// Independent clip-row expectations for the selected camera orientations.
pub(super) fn matrices(e: &TriaEngine, v: CameraView, rolled: bool, ortho: bool, crop: bool) {
    let expected_view = if rolled {
        [
            0., 1., 0., 0., -1., 0., 0., 0., 0., 0., 1., 0., 0., 0., -8., 1.,
        ]
    } else {
        [
            1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1., 0., 0., 0., -8., 1.,
        ]
    };
    let sx = H as f32 / e.width() as f32;
    let expected_projection = if ortho {
        if crop {
            [
                1.,
                0.,
                0.,
                0.,
                0.,
                4. / 3.,
                0.,
                0.,
                0.,
                0.,
                -1. / 16.,
                0.,
                -1.,
                -7. / 3.,
                -1. / 16.,
                1.,
            ]
        } else {
            [
                0.5,
                0.,
                0.,
                0.,
                0.,
                2. / 3.,
                0.,
                0.,
                0.,
                0.,
                -1. / 16.,
                0.,
                -0.5,
                -2. / 3.,
                -1. / 16.,
                1.,
            ]
        }
    } else if crop {
        [
            2. * sx,
            0.,
            0.,
            0.,
            0.,
            2.,
            0.,
            0.,
            0.,
            1.,
            -17. / 16.,
            -1.,
            0.,
            0.,
            -17. / 16.,
            0.,
        ]
    } else {
        [
            sx,
            0.,
            0.,
            0.,
            0.,
            1.,
            0.,
            0.,
            0.,
            0.,
            -17. / 16.,
            -1.,
            0.,
            0.,
            -17. / 16.,
            0.,
        ]
    };
    close(&v.view_matrix().elements, &expected_view, 2e-6);
    close(&v.projection_matrix().elements, &expected_projection, 2e-6);
    // Multiply the independently specified column-major matrices, not the library.
    let expected_vp: [f32; 16] = core::array::from_fn(|i| {
        let c = i / 4;
        let r = i % 4;
        (0..4)
            .map(|k| expected_projection[4 * k + r] * expected_view[4 * c + k])
            .sum()
    });
    close(&v.view_projection_matrix().elements, &expected_vp, 4e-6);
    let (view, projection, _) = e.active_camera_matrices().unwrap();
    assert_eq!(v.view_matrix(), view);
    if crop {
        // Existing crop policy leaves depth and homogeneous rows bit-exact.
        for col in 0..4 {
            for row in [2, 3] {
                let i = 4 * col + row;
                assert_eq!(
                    v.projection_matrix().elements[i].to_bits(),
                    projection.elements[i].to_bits()
                );
            }
        }
    } else {
        assert_eq!(v.projection_matrix(), projection);
        assert_eq!(
            v.view_projection_matrix(),
            e.active_view_projection().unwrap()
        );
    }
}
pub(super) fn point(v: CameraView, world: [f32; 3], expected: [f32; 3]) {
    let q = v
        .view_projection_matrix()
        .transform_point(Vec3::new(world[0], world[1], world[2]))
        .unwrap();
    close(&q.to_array(), &expected, 2e-6);
}
pub(super) fn region(e: &TriaEngine) -> [u32; 4] {
    if e.width() == W && e.height() == H {
        CROP
    } else {
        [e.width() / 4, 0, e.width() / 2, e.height() / 2]
    }
}
pub(super) fn mathematical_controls(e: &TriaEngine, rolled: bool, ortho: bool) {
    let before = state(e);
    let f = full(e);
    let crop = reference(e, &region(e));
    assert_eq!(packet(f).len(), 48);
    matrices(e, f, rolled, ortho, false);
    matrices(e, crop, rolled, ortho, true);
    assert_eq!(reference(e, &[0, 0, e.width(), e.height()]), f);
    // Near/far world z are 7/-9, unchanged by the crop or roll.
    let world = |x: f32, y: f32, z: f32| if rolled { [y, -x, z] } else { [x, y, z] };
    for z in [7., -9.] {
        let depth = if z == 7. { 0. } else { 1. };
        if ortho {
            point(crop, world(0., 1., z), [-1., -1., depth]);
            point(crop, world(2., 2.5, z), [1., 1., depth]);
            point(f, world(1., 1., z), [0., 0., depth]);
        } else {
            let d = 8. - z;
            let half = d * e.width() as f32 / H as f32 / 2.;
            point(crop, world(-half, 0., z), [-1., -1., depth]);
            point(crop, world(half, d, z), [1., 1., depth]);
            point(f, world(0., 0., z), [0., 0., depth]);
        }
    }
    let p = e.project_point(0., 0., 6.).unwrap();
    assert_eq!(p.len(), 3);
    let ndc_x = p[0] * 2. / e.width() as f32 - 1.;
    let ndc_y = 1. - p[1] * 2. / e.height() as f32;
    let ray = e.camera_ray(ndc_x, ndc_y).unwrap();
    let [x, y, z, dx, dy, dz] = <[f32; 6]>::try_from(ray).unwrap();
    let delta = Vec3::new(-x, -y, 6. - z);
    let dir = Vec3::new(dx, dy, dz);
    assert!(delta.cross(dir).length() < 2e-4 && delta.dot(dir) >= -1e-5);
    close(
        &e.unproject_point(p[0], p[1], p[2]).unwrap(),
        &[0., 0., 6.],
        2e-5,
    );
    assert!(e.project_point(0., 0., 9.).unwrap().is_empty());
    assert_eq!(state(e), before);
}

#[test]
fn r84_view_matrix_native_existing_camera_controls() {
    let mut e = engine();
    assert_eq!(e.render_cpu().unwrap(), literal(W));
    mathematical_controls(&e, false, false);
    let json = e.export_scene_json().unwrap();
    e.resize(W2, H).unwrap();
    mathematical_controls(&e, false, false);
    assert_eq!(e.render_cpu().unwrap(), literal(W2));
    e.resize(W, H).unwrap();
    perspective(&mut e, ROLL);
    mathematical_controls(&e, true, false);
    // Orthographic full projection does not change on resize.
    ortho(&mut e, ROLL);
    mathematical_controls(&e, true, true);
    let projection = full(&e).projection_matrix();
    e.resize(W2, H).unwrap();
    mathematical_controls(&e, true, true);
    assert_eq!(full(&e).projection_matrix(), projection);
    e.resize(10_000_000, 1).unwrap();
    assert!(full(&e).sub_view([10_000_000, 1], [0, 0], [1, 1]).is_err());
    e.resize(W, H).unwrap();
    perspective(&mut e, UP);
    assert_eq!(e.export_scene_json().unwrap(), json);
    assert_eq!(e.render_cpu().unwrap(), literal(W));
    println!(
        "R84_VIEW_MATRIX_NATIVE controls=5 full_crop_exact=true near_far=true rolled=true resize=true complete_rgba=true json_exact=true representation_denial=true no_render_query=true"
    );
}
