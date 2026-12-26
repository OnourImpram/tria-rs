//! Native Stage controls use only existing APIs and an independent visibility reference.
use super::*;
use tria::assets::{Limits, load_gltf_with_sampler_filters};
use tria::serialize::SceneDocument;

pub(super) const HIGH: u32 = 0x8000_0000;
pub(super) const ALL: u32 = u32::MAX;
const W: u32 = 96;
const H: u32 = 72;
pub(super) struct Fixture {
    pub engine: TriaEngine,
    pub group: u32,
    pub left: u32,
    pub right: u32,
    pub geometry: u32,
    pub red: u32,
}
fn trs(x: f32) -> [f32; 10] {
    [x, 0., 0., 0., 0., 0., 1., 1., 1., 1.]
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
    let green = engine
        .set_material(None, "unlit,baseColor", &[1., 0., 1., 0., 1.])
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
    let group = engine
        .add_node("parent", None, None, None, &trs(0.), true)
        .unwrap();
    let left = engine
        .add_node(
            "left",
            Some(group),
            Some(geometry),
            Some(red),
            &trs(-0.9),
            true,
        )
        .unwrap();
    let right = engine
        .add_node(
            "right",
            Some(group),
            Some(geometry),
            Some(green),
            &trs(0.9),
            true,
        )
        .unwrap();
    Fixture {
        engine,
        group,
        left,
        right,
        geometry,
        red,
    }
}
pub(super) fn picked(e: &mut TriaEngine, x: f32) -> Option<u32> {
    e.pick_ndc(x, 0.).unwrap().first().map(|&id| id as u32)
}
pub(super) fn masks(e: &TriaEngine, id: u32) -> Vec<u32> {
    e.stage
        .node_bindings(*e.nodes.get(id).unwrap())
        .iter()
        .map(|b| b.layer_mask)
        .collect()
}
pub(super) fn set_native(e: &mut TriaEngine, id: u32, mask: u32) {
    e.stage.set_node_layer_mask(*e.nodes.get(id).unwrap(), mask);
}
pub(super) fn glb_mesh_names(e: &TriaEngine) -> Vec<String> {
    let b = e.export_scene_glb(false).unwrap();
    assert_eq!(&b[..4], b"glTF");
    let parsed = load_gltf_with_sampler_filters(&b, Limits::default(), |_| {
        panic!("all resources must be embedded")
    })
    .unwrap();
    let mut names: Vec<_> = parsed
        .asset()
        .nodes
        .iter()
        .filter(|node| node.mesh.is_some())
        .map(|node| node.name.clone())
        .collect();
    names.sort();
    names
}
pub(super) fn visibility_reference(f: &mut Fixture, active: u32) -> Vec<u8> {
    let left = active & 1 != 0;
    let right = active & HIGH != 0;
    f.engine.set_node_visible(f.left, left).unwrap();
    f.engine.set_node_visible(f.right, right).unwrap();
    let rgba = f.engine.render_cpu().unwrap();
    assert_eq!(rgba.len(), (W * H * 4) as usize);
    for (x, shown, color) in [(31, left, [255, 0, 0, 255]), (65, right, [0, 255, 0, 255])] {
        let offset = ((36 * W + x) * 4) as usize;
        assert_eq!(
            &rgba[offset..offset + 4],
            &if shown { color } else { [0, 0, 0, 255] }
        );
    }
    assert_eq!(picked(&mut f.engine, -0.35), left.then_some(f.left));
    assert_eq!(picked(&mut f.engine, 0.35), right.then_some(f.right));
    rgba
}
pub(super) fn assert_selection(f: &mut Fixture, reference: &mut Fixture, active: u32) {
    let left = active & 1 != 0;
    let right = active & HIGH != 0;
    assert_eq!(
        f.engine.render_cpu().unwrap(),
        visibility_reference(reference, active)
    );
    assert_eq!(picked(&mut f.engine, -0.35), left.then_some(f.left));
    assert_eq!(picked(&mut f.engine, 0.35), right.then_some(f.right));
    assert!(f.engine.node_visible(f.group).unwrap());
    assert!(f.engine.node_visible(f.left).unwrap());
    assert!(f.engine.node_visible(f.right).unwrap());
    let expected: Vec<String> = [(left, "left"), (right, "right")]
        .into_iter()
        .filter(|(on, _)| *on)
        .map(|(_, name)| name.to_owned())
        .collect();
    assert_eq!(glb_mesh_names(&f.engine), expected);
}
pub(super) fn assert_json_loss(e: &TriaEngine) {
    let (doc, warnings) = SceneDocument::from_stage_with_left_out(&e.stage, e.camera).unwrap();
    let mut expected: Vec<_> = doc
        .nodes
        .iter()
        .enumerate()
        .filter(|(_, n)| n.name == "left" || n.name == "right")
        .map(|(i, _)| format!("nodes[{i}]"))
        .collect();
    expected.push("stage".into());
    expected.sort();
    let mut actual: Vec<_> = warnings
        .into_iter()
        .filter(|w| w.code == "layers")
        .map(|w| w.path)
        .collect();
    actual.sort();
    assert_eq!(actual, expected);
    assert_eq!(actual.len(), 3);
}
#[test]
fn r71_draw_layer_native_existing_controls() {
    let mut f = fixture();
    let mut reference = fixture();
    let json = f.engine.export_scene_json().unwrap();
    let bounds = f.engine.world_bounds(None).unwrap();
    let ids = f.engine.find_nodes(None, None).unwrap();
    assert_eq!(f.engine.stage.layer_mask, ALL);
    assert_eq!(masks(&f.engine, f.left), [ALL]);
    set_native(&mut f.engine, f.left, 1);
    set_native(&mut f.engine, f.right, HIGH);
    for active in [ALL, 1, HIGH, 0, ALL, 1] {
        f.engine.stage.layer_mask = active;
        assert_selection(&mut f, &mut reference, active);
        assert_eq!(f.engine.export_scene_json().unwrap(), json);
        assert_eq!(f.engine.world_bounds(None).unwrap(), bounds);
        assert_eq!(f.engine.find_nodes(None, None).unwrap(), ids);
    }
    assert_json_loss(&f.engine);
    let mut reopened = fixture();
    reopened.engine.import_scene_json(&json).unwrap();
    assert_eq!(reopened.engine.stage.layer_mask, ALL);
    let left = reopened
        .engine
        .find_nodes(Some("left".into()), None)
        .unwrap()[0];
    assert_eq!(masks(&reopened.engine, left), [ALL]);
    assert_eq!(
        reopened.engine.render_cpu().unwrap(),
        visibility_reference(&mut reference, ALL)
    );
    println!(
        "R71_DRAW_LAYERS native_existing=true full_rgba_visibility_reference=true picks=true high_zero_all=true authored_visibility_bounds_and_ids=true glb_active_meshes=true json_omitted_three_warnings=true reopen_all=true"
    );
}
