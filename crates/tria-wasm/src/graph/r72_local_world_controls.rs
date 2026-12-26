//! Test-first reference: authored local/world position, not directions or normals.
use super::*;

pub(super) const W: u32 = 96;
pub(super) const H: u32 = 72;
pub(super) const P: [f32; 3] = [1., -2., 4.];
pub(super) const MIRROR_POINT: [f32; 3] = [9., -14., -7.];
pub(super) const SHEAR_POINT: [f32; 3] = [13.24, 5.36, 41.];
pub(super) const EDITED_POINT: [f32; 3] = [17.24, 4.36, 42.];
const MATRIX: [f32; 16] = [
    0., -4., 0., 0., 0., 0., 16., 0., 1., 0., 0., 0., 5., -10., 25., 1.,
];
const SHEAR_MATRIX: [f32; 16] = [
    0.56, 3.84, 0., 0., -3.84, 2.24, 0., 0., 0., 0., 4., 0., 5., 6., 25., 1.,
];
pub(super) struct Fixture {
    pub engine: TriaEngine,
    pub parent: u32,
    pub child: u32,
    pub shear_parent: u32,
    pub shear_child: u32,
    pub mesh: u32,
}
fn trs(t: [f32; 3], q: [f32; 4], s: [f32; 3]) -> [f32; 10] {
    [t[0], t[1], t[2], q[0], q[1], q[2], q[3], s[0], s[1], s[2]]
}
pub(super) fn add_group(
    e: &mut TriaEngine,
    name: &str,
    parent: Option<u32>,
    t: [f32; 3],
    q: [f32; 4],
    s: [f32; 3],
) -> u32 {
    e.add_node(name, parent, None, None, &trs(t, q, s), true)
        .unwrap()
}
pub(super) fn fixture() -> Fixture {
    let mut engine = TriaEngine::new(W, H).unwrap();
    engine
        .set_camera_with_up(&[0., 0., 4.], &[0.; 3], &[0., 1., 0.], 0.9, 0.25, 32.)
        .unwrap();
    engine.set_clear_color(0., 0., 0., 1.).unwrap();
    engine.set_post_process("toneMap", &[5.]).unwrap();
    let red = engine
        .set_material(None, "unlit,baseColor", &[1., 1., 0., 0., 1.])
        .unwrap();
    let geometry = engine
        .create_geometry(
            vec![-0.65, -0.65, 0., 0.65, -0.65, 0., 0., 0.65, 0.],
            Some(vec![0, 1, 2]),
            None,
            None,
            None,
            None,
            None,
            None,
        )
        .unwrap();
    let mesh = engine
        .add_node(
            "visible reference",
            None,
            Some(geometry),
            Some(red),
            &trs([0.; 3], [0., 0., 0., 1.], [1.; 3]),
            true,
        )
        .unwrap();
    let parent = add_group(
        &mut engine,
        "reflected parent",
        None,
        [3., -2., 1.],
        [0., 0., 1., 0.],
        [-2., 4., 8.],
    );
    let child = add_group(
        &mut engine,
        "cyclic child",
        Some(parent),
        [1., 2., 3.],
        [0.5; 4],
        [1., 2., 0.5],
    );
    let shear_parent = add_group(
        &mut engine,
        "nonuniform parent",
        None,
        [3., -2., 1.],
        [0., 0., 0., 1.],
        [2., 4., 8.],
    );
    let shear_child = add_group(
        &mut engine,
        "rotated child",
        Some(shear_parent),
        [1., 2., 3.],
        [0., 0., 0.6, 0.8],
        [1., 2., 0.5],
    );
    Fixture {
        engine,
        parent,
        child,
        shear_parent,
        shear_child,
        mesh,
    }
}
pub(super) fn near(actual: &[f32], expected: &[f32]) {
    assert_eq!(actual.len(), expected.len());
    for (&a, &b) in actual.iter().zip(expected) {
        assert!(
            a.is_finite() && (a - b).abs() <= 2e-5 * b.abs().max(1.),
            "{a} != {b}"
        );
    }
}
// Independent scalar application of public column-major result; no native
// Mat4 point operation or inverse is used as the expected value.
fn apply(m: &[f32], p: [f32; 3]) -> [f32; 3] {
    std::array::from_fn(|i| m[i] * p[0] + m[i + 4] * p[1] + m[i + 8] * p[2] + m[i + 12])
}
pub(super) fn matrix_controls(f: &Fixture) {
    let m = f.engine.node_world(f.child).unwrap();
    near(&m, &MATRIX);
    near(&apply(&m, P), &MIRROR_POINT);
    let m = f.engine.node_world(f.shear_child).unwrap();
    near(&m, &SHEAR_MATRIX);
    near(&apply(&m, P), &SHEAR_POINT);
    let m = f.engine.node_world(f.parent).unwrap();
    near(&m[12..15], &[3., -2., 1.]);
}
pub(super) fn frame_control(f: &mut Fixture) -> Vec<u8> {
    let rgba = f.engine.render_cpu().unwrap();
    assert_eq!(rgba.len(), (W * H * 4) as usize);
    let center = ((H / 2 * W + W / 2) * 4) as usize;
    assert_eq!(&rgba[center..center + 4], &[255, 0, 0, 255]);
    assert_eq!(&rgba[..4], &[0, 0, 0, 255]);
    assert_eq!(f.engine.pick_ndc(0., 0.).unwrap()[0] as u32, f.mesh);
    rgba
}
#[test]
fn r72_local_world_native_existing_controls() {
    let mut f = fixture();
    let frame = frame_control(&mut f);
    let json = f.engine.export_scene_json().unwrap();
    let telemetry = f.engine.telemetry_json();
    let ids = f.engine.find_nodes(None, None).unwrap();
    assert_eq!(ids.len(), 5);
    matrix_controls(&f);
    assert_eq!(f.engine.export_scene_json().unwrap(), json);
    assert_eq!(f.engine.telemetry_json(), telemetry);
    f.engine
        .set_node_position(f.shear_parent, 7., -3., 2.)
        .unwrap();
    near(
        &apply(&f.engine.node_world(f.shear_child).unwrap(), P),
        &EDITED_POINT,
    );
    f.engine
        .set_node_position(f.shear_parent, 3., -2., 1.)
        .unwrap();
    assert_eq!(f.engine.export_scene_json().unwrap(), json);
    assert_eq!(frame_control(&mut f), frame);
    assert_eq!(f.engine.find_nodes(None, None).unwrap(), ids);
    println!(
        "R72_LOCAL_WORLD native_existing=true authored_reflection=true authored_shear=true current_edit=true render_pick_json_ids_retained=true"
    );
}
