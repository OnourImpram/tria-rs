//! Independent authored hierarchy and existing point/normal/render references.
use super::*;

pub(super) const W: u32 = 80;
pub(super) const H: u32 = 60;
pub(super) const IDENTITY: [f32; 4] = [0., 0., 0., 1.];
pub(super) const MIRROR_NORMAL: [f32; 3] = [9., -48., 2.];
pub(super) const SHEAR_NORMAL: [f32; 3] = [1., 2., 3.];
pub(super) const MIRROR_WORLD: [f32; 3] = [2. / 7., 3. / 7., 6. / 7.];
pub(super) const MIRROR_POINT: [f32; 3] = [6., 7., -19.];
pub(super) const SHEAR_POINT: [f32; 3] = [-2.12, 14.32, 37.];
pub(super) const EDIT_POINT: [f32; 3] = [-15.12, 21.32, 43.];
pub(super) const INPUT_POINT: [f32; 3] = [1., 2., 3.];
const MIRROR_MATRIX: [f32; 16] = [
    0., 3., 0., 0., 0., 0., -8., 0., 1., 0., 0., 0., 3., 4., -3., 1.,
];
const SHEAR_MATRIX: [f32; 16] = [
    0.56, 3.84, 0., 0., -3.84, 2.24, 0., 0., 0., 0., 4., 0., 5., 6., 25., 1.,
];
pub(super) fn unit(v: [f32; 3]) -> [f32; 3] {
    let [x, y, z] = v.map(f64::from);
    let length = (x * x + y * y + z * z).sqrt();
    assert!(length > 0. && length.is_finite());
    [
        (x / length) as f32,
        (y / length) as f32,
        (z / length) as f32,
    ]
}
pub(super) fn shear_world() -> [f32; 3] {
    unit([-34., 31., 75.])
}
pub(super) fn near(a: &[f32], b: &[f32]) {
    assert_eq!(a.len(), b.len());
    for (&a, &b) in a.iter().zip(b) {
        assert!(a.is_finite() && (a - b).abs() <= 2e-5, "{a} != {b}");
    }
}
fn trs(t: [f32; 3], q: [f32; 4], s: [f32; 3]) -> [f32; 10] {
    [t[0], t[1], t[2], q[0], q[1], q[2], q[3], s[0], s[1], s[2]]
}
pub(super) fn group(
    e: &mut TriaEngine,
    name: &str,
    parent: Option<u32>,
    t: [f32; 3],
    q: [f32; 4],
    s: [f32; 3],
    visible: bool,
) -> u32 {
    e.add_node(name, parent, None, None, &trs(t, q, s), visible)
        .unwrap()
}
pub(super) struct Fixture {
    pub engine: TriaEngine,
    pub marker: u32,
    pub mirror: u32,
    pub shear_parent: u32,
    pub shear: u32,
}
pub(super) fn fixture() -> Fixture {
    let mut e = TriaEngine::new(W, H).unwrap();
    e.set_camera_with_up(&[0., 0., 8.], &[0.; 3], &[0., 1., 0.], 0.9, 0.25, 16.)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    let g = e
        .create_geometry(
            vec![0.; 3],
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
        .set_material(None, "unlit,baseColor", &[1., 0., 1., 0., 1.])
        .unwrap();
    let marker = e
        .add_node(
            "one green raw point",
            None,
            Some(g),
            Some(m),
            &trs([0.; 3], IDENTITY, [1.; 3]),
            true,
        )
        .unwrap();
    let mirror_parent = group(
        &mut e,
        "reflected parent",
        None,
        [5., -2., 9.],
        IDENTITY,
        [2., 3., -4.],
        true,
    );
    let mirror = group(
        &mut e,
        "hidden cyclic child",
        Some(mirror_parent),
        [-1., 2., 3.],
        [0.5; 4],
        [1., 2., 0.5],
        false,
    );
    let shear_parent = group(
        &mut e,
        "nonuniform parent",
        None,
        [3., -2., 1.],
        IDENTITY,
        [2., 4., 8.],
        true,
    );
    let shear = group(
        &mut e,
        "rotated child",
        Some(shear_parent),
        [1., 2., 3.],
        [0., 0., 0.6, 0.8],
        [1., 2., 0.5],
        true,
    );
    Fixture {
        engine: e,
        marker,
        mirror,
        shear_parent,
        shear,
    }
}
#[derive(Debug, PartialEq, Eq)]
pub(super) struct State {
    pub json: String,
    pub glb: Vec<u8>,
    pub ids: Vec<u32>,
    pub telemetry: String,
}
pub(super) fn state(e: &TriaEngine) -> State {
    State {
        json: e.export_scene_json().unwrap(),
        glb: e.export_scene_glb(false).unwrap(),
        ids: e.find_nodes(None, None).unwrap(),
        telemetry: e.telemetry_json(),
    }
}
pub(super) fn literal() -> Vec<u8> {
    let mut b = [0u8, 0, 0, 255].repeat((W * H) as usize);
    let i = (4 * (H / 2 * W + W / 2)) as usize;
    b[i..i + 4].copy_from_slice(&[0, 255, 0, 255]);
    b
}
pub(super) fn frame(f: &mut Fixture) -> Vec<u8> {
    let b = f.engine.render_cpu().unwrap();
    assert_eq!(b, literal());
    assert_eq!(
        f.engine.pick_raw_point_pixel(W / 2, H / 2).unwrap()[0],
        f64::from(f.marker)
    );
    b
}
pub(super) fn old_controls(f: &Fixture) {
    let e = &f.engine;
    assert_eq!(e.find_nodes(None, None).unwrap().len(), 5);
    assert!(!e.node_visible(f.mirror).unwrap());
    for (id, matrix, point, n, reference) in [
        (
            f.mirror,
            MIRROR_MATRIX,
            MIRROR_POINT,
            MIRROR_NORMAL,
            MIRROR_WORLD,
        ),
        (
            f.shear,
            SHEAR_MATRIX,
            SHEAR_POINT,
            SHEAR_NORMAL,
            shear_world(),
        ),
    ] {
        let m = e.node_world(id).unwrap();
        near(&m, &matrix);
        near(&e.node_local_to_world(id, &INPUT_POINT).unwrap(), &point);
        near(&e.node_world_to_local(id, &point).unwrap(), &INPUT_POINT);
        // Existing native math, independently judged against analytic rational
        // normal rows rather than the desired node bridge.
        let m = Mat4::from_cols(<[f32; 16]>::try_from(m).unwrap());
        near(
            &m.transform_normal(Vec3::from_array(n)).unwrap().to_array(),
            &reference,
        );
        near(
            &m.inverse()
                .unwrap()
                .transform_normal(Vec3::from_array(reference))
                .unwrap()
                .to_array(),
            &unit(n),
        );
    }
    let m = Mat4::from_cols(MIRROR_MATRIX);
    let n = Vec3::from_array(MIRROR_WORLD);
    for tangent in [Vec3::new(16., 3., 0.), Vec3::new(2., 0., -9.)] {
        assert!(n.dot(m.transform_vector(tangent)).abs() < 1e-5);
    }
}
#[test]
fn r82_normal_world_native_existing_controls() {
    let mut f = fixture();
    let initial = frame(&mut f);
    let before = state(&f.engine);
    old_controls(&f);
    assert_eq!(state(&f.engine), before);
    f.engine
        .set_node_position(f.shear_parent, -10., 5., 7.)
        .unwrap();
    near(
        &f.engine.node_local_to_world(f.shear, &INPUT_POINT).unwrap(),
        &EDIT_POINT,
    );
    let m = Mat4::from_cols(<[f32; 16]>::try_from(f.engine.node_world(f.shear).unwrap()).unwrap());
    near(
        &m.transform_normal(Vec3::from_array(SHEAR_NORMAL))
            .unwrap()
            .to_array(),
        &shear_world(),
    );
    f.engine
        .set_node_position(f.shear_parent, 3., -2., 1.)
        .unwrap();
    assert_eq!(f.engine.export_scene_json().unwrap(), before.json);
    assert_eq!(f.engine.export_scene_glb(false).unwrap(), before.glb);
    assert_eq!(f.engine.find_nodes(None, None).unwrap(), before.ids);
    assert_eq!(frame(&mut f), initial);
    println!(
        "R82_NORMAL_WORLD_NATIVE legacy_points=5 native_normal_reference=5 hidden_group=true tangent_dots=2 translation_edit=true raw_point_pick=true complete_rgba=true glb_json_exact=true no_render_query=true"
    );
}
