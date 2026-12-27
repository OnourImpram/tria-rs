//! Independent existing project/ray controls and analytic screen/depth fixtures.
use super::*;

pub(super) const W: u32 = 96;
pub(super) const H: u32 = 72;
pub(super) const W2: u32 = 144;
pub(super) const EYE: [f32; 3] = [0., 0., 8.];
pub(super) const UP: [f32; 3] = [0., 1., 0.];
pub(super) const ROLL: [f32; 3] = [1., 0., 0.];

#[derive(Clone, Copy)]
pub(super) struct Case {
    pub screen: [f32; 3],
    pub world: [f32; 3],
}
pub(super) const PERSPECTIVE: [Case; 3] = [
    Case {
        screen: [48., 36., 0.],
        world: [0., 0., 7.],
    },
    Case {
        screen: [24., 18., 0.5],
        world: [-1., 0.75, 6.5],
    },
    Case {
        screen: [48., 36., 1.],
        world: [0., 0., 5.],
    },
];
pub(super) const WIDE: Case = Case {
    screen: [36., 18., 0.5],
    world: [-1.5, 0.75, 6.5],
};
pub(super) const ROLLED: Case = Case {
    screen: [24., 18., 0.5],
    world: [0.75, 1., 6.5],
};
pub(super) const SYMMETRIC: Case = Case {
    screen: [48., 36., 0.5],
    world: [0., 0., -0.5],
};
pub(super) const ASYMMETRIC: [Case; 2] = [
    Case {
        screen: [48., 36., 0.5],
        world: [1., 1., -0.5],
    },
    Case {
        screen: [-24., 36., 0.5],
        world: [-2., 1., -0.5],
    },
];
pub(super) const ASYM_WIDE: [Case; 2] = [
    Case {
        screen: [72., 36., 0.5],
        world: [1., 1., -0.5],
    },
    Case {
        screen: [-36., 36., 0.5],
        world: [-2., 1., -0.5],
    },
];

pub(super) fn perspective(e: &mut TriaEngine, up: [f32; 3], near: f32, far: f32) {
    e.set_camera_with_up(&EYE, &[0.; 3], &up, core::f32::consts::FRAC_PI_2, near, far)
        .unwrap();
}
pub(super) fn orthographic(e: &mut TriaEngine, asymmetric: bool) {
    if asymmetric {
        e.set_orthographic_camera_bounds(&EYE, &[0.; 3], &UP, -1., 3., -0.5, 2.5, 0.5, 16.5)
            .unwrap();
    } else {
        e.set_orthographic_camera(&EYE, &[0.; 3], &UP, 2., 1.5, 0.5, 16.5)
            .unwrap();
    }
}
pub(super) fn engine() -> TriaEngine {
    let mut e = TriaEngine::new(W, H).unwrap();
    perspective(&mut e, UP, 1., 3.);
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    let g = e
        .create_geometry(
            vec![0., 0., 6.5],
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
        "one known red raw point",
        None,
        Some(g),
        Some(m),
        &[0., 0., 0., 0., 0., 0., 1., 1., 1., 1.],
        true,
    )
    .unwrap();
    e
}
#[derive(Debug, PartialEq)]
pub(super) struct State {
    camera: Vec<f32>,
    bounds: Vec<f32>,
    up: Vec<f32>,
    viewport: [u32; 2],
    glb: Vec<u8>,
    telemetry: String,
}
pub(super) fn state(e: &TriaEngine) -> State {
    State {
        camera: e.camera_values(),
        bounds: e.orthographic_camera_bounds_values(),
        up: e.camera_up(),
        viewport: [e.width(), e.height()],
        glb: e.export_scene_glb(false).unwrap(),
        telemetry: e.telemetry_json(),
    }
}
pub(super) fn literal(w: u32) -> Vec<u8> {
    let mut rgba = [0u8, 0, 0, 255].repeat((w * H) as usize);
    let i = (4 * (H / 2 * w + w / 2)) as usize;
    rgba[i..i + 4].copy_from_slice(&[255, 0, 0, 255]);
    rgba
}
pub(super) fn close(a: &[f32], b: &[f32], tolerance: f32) {
    assert_eq!(a.len(), b.len());
    for (&a, &b) in a.iter().zip(b) {
        assert!(a.is_finite() && (a - b).abs() <= tolerance, "{a} vs {b}");
    }
}
pub(super) fn projection(e: &TriaEngine, case: Case) {
    let [x, y, z] = case.world;
    let p = e.project_point(x, y, z).unwrap();
    assert_eq!(p.len(), 3);
    close(&p[..2], &case.screen[..2], 5e-4);
    close(&p[2..], &case.screen[2..], 1e-6);
    let ray = e
        .camera_ray(
            2. * case.screen[0] / e.width() as f32 - 1.,
            1. - 2. * case.screen[1] / e.height() as f32,
        )
        .unwrap();
    let [ox, oy, oz, dx, dy, dz] = <[f32; 6]>::try_from(ray).unwrap();
    let d = Vec3::new(dx, dy, dz);
    let delta = Vec3::new(x - ox, y - oy, z - oz);
    assert!((d.dot(d) - 1.).abs() < 1e-5);
    assert!(delta.cross(d).length() < 2e-4 && delta.dot(d) >= -2e-5);
}
pub(super) fn project_cases(e: &TriaEngine, cases: &[Case]) {
    let before = state(e);
    for &c in cases {
        projection(e, c);
    }
    assert_eq!(state(e), before);
}
#[test]
fn r81_screen_world_native_existing_projection_controls() {
    let mut e = engine();
    let glb = e.export_scene_glb(false).unwrap();
    project_cases(&e, &PERSPECTIVE);
    assert_eq!(e.render_cpu().unwrap(), literal(W));
    e.resize(W2, H).unwrap();
    project_cases(&e, &[WIDE]);
    assert_eq!(e.render_cpu().unwrap(), literal(W2));
    e.resize(W, H).unwrap();
    perspective(&mut e, ROLL, 1., 3.);
    project_cases(&e, &[ROLLED]);
    assert_eq!(e.render_cpu().unwrap(), literal(W));
    orthographic(&mut e, false);
    project_cases(&e, &[SYMMETRIC]);
    orthographic(&mut e, true);
    project_cases(&e, &ASYMMETRIC);
    e.resize(W2, H).unwrap();
    project_cases(&e, &ASYM_WIDE);
    e.resize(W, H).unwrap();
    perspective(&mut e, UP, 1., 3.);
    assert_eq!(e.render_cpu().unwrap(), literal(W));
    perspective(&mut e, UP, 1., 1e8);
    let ray = e.camera_ray(0., 0.).unwrap();
    close(&ray, &[0., 0., 7., 0., 0., -1.], 1e-6);
    perspective(&mut e, UP, 1., 3.);
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    println!(
        "R81_SCREEN_WORLD_NATIVE legacy_projection_rows=10 existing_rays=true both_projections=true resize=true rolled=true complete_rgba=true glb_exact=true no_render_query=true"
    );
}
