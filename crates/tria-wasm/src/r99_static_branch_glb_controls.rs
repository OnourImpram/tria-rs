//! Actual raw old writer controls, both base and asset-capable native WASM crates.
use super::*;
#[allow(dead_code)]
#[path = "../../tria/tests/support/r99_static_branch_glb.rs"]
mod support;
pub(super) use support::*;
pub(super) fn register(mut e: TriaEngine, f: Chart) -> (TriaEngine, u32) {
    e.stage = f.stage;
    let order = e.stage.scene.world_nodes().unwrap();
    let mut geometries = HashSet::new();
    let mut materials = HashSet::new();
    let mut target = None;
    for w in order {
        let id = e.register_node(w.id);
        if w.id == f.selected {
            target = Some(id);
        }
        for b in e.stage.node_bindings(w.id) {
            if geometries.insert(b.mesh) {
                e.geometries.insert(Geometry::imported(b.mesh));
            }
            if materials.insert(b.material) {
                e.materials.insert(b.material);
            }
        }
    }
    (e, target.unwrap())
}
pub(super) fn engine(reference: bool, textured: bool) -> (TriaEngine, u32) {
    let mut e = TriaEngine::new(64, 48).unwrap();
    e.set_orthographic_camera(
        &[0., 0., 8.],
        &[0., 0., 0.],
        &[0., 1., 0.],
        2.,
        1.5,
        0.25,
        32.,
    )
    .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    register(e, chart(reference, textured))
}
pub(super) fn raw_stamp(e: &TriaEngine) -> (String, String, [usize; 4]) {
    (
        snapshot(&e.stage),
        e.telemetry_json(),
        [
            e.nodes.len(),
            e.geometries.len(),
            e.materials.len(),
            e.textures.len(),
        ],
    )
}
#[test]
fn r99_raw_existing_whole_reference_and_branch() {
    for (tag, textured) in [("plain", false), ("texture", true)] {
        let (mut e, id) = engine(false, textured);
        let before_img = e.render_cpu().unwrap();
        let before = raw_stamp(&e);
        let node = *e.nodes.get(id).unwrap();
        let b = legacy(&e.stage, node);
        let old = e.export_scene_glb(false).unwrap();
        assert_ne!(old, b);
        let (mut reference, _) = engine(true, textured);
        reference.clear_sun();
        assert_eq!(reference.export_scene_glb(false).unwrap(), b);
        round_trip(&b, &reference.stage, tag);
        assert_eq!(raw_stamp(&e), before);
        assert_eq!(old, e.export_scene_glb(false).unwrap());
        assert_eq!(e.render_cpu().unwrap(), before_img);
        wire(tag, "whole", &old);
    }
}
