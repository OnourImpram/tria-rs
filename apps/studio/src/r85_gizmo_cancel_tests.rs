//! R85 test-only native reference: existing core cancellation and normal history commit.
//! Browser interruption is the separate intended gap, not a new core drag primitive.
use super::*;

const PARENT: &str = "R85CancelParent";
const CHILD: &str = "R85CancelChild";
const BEFORE: Vec3 = Vec3::new(0.75, 0.125, 0.0);
const EDITED: Vec3 = Vec3::new(0.75, 0.375, 0.0);
const PARENT_POS: Vec3 = Vec3::new(-0.75, 0.0, 0.0);
const ROWS: [&str; 9] = [
    "before",
    "history-edited",
    "prior",
    "in-progress",
    "canceled",
    "normal-in-progress",
    "normal-committed",
    "normal-undo",
    "normal-redo",
];

fn fixture() -> Vec<u8> {
    let mut bin = Vec::new();
    for v in [-0.25_f32, -0.25, 0.0, 0.25, -0.25, 0.0, 0.0, 0.375, 0.0] {
        bin.extend_from_slice(&v.to_le_bytes());
    }
    for _ in 0..3 {
        for v in [0.0_f32, 0.0, 1.0] {
            bin.extend_from_slice(&v.to_le_bytes());
        }
    }
    for v in [0_u16, 1, 2] {
        bin.extend_from_slice(&v.to_le_bytes());
    }
    assert_eq!(bin.len(), 78);
    bin.resize(80, 0);
    let mut json = br#"{"asset":{"version":"2.0","generator":"Tria R85 gizmo cancellation literal"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R85CancelParent","mesh":0,"children":[1],"translation":[-0.75,0,0],"scale":[2,1,1]},{"name":"R85CancelChild","mesh":1,"translation":[0.75,0.125,0],"rotation":[0,0,1,0],"scale":[0.75,1,1]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]}],"materials":[{"name":"R85Red","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1]},"doubleSided":true},{"name":"R85Blue","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0,0,1,1]},"doubleSided":true}],"buffers":[{"byteLength":78}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":6,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.25,-0.25,0],"max":[0.25,0.375,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"}]}"#.to_vec();
    json.resize(json.len().next_multiple_of(4), b' ');
    let mut glb = b"glTF".to_vec();
    for v in [
        2_u32,
        u32::try_from(28 + json.len() + bin.len()).unwrap(),
        u32::try_from(json.len()).unwrap(),
        0x4e4f534a,
    ] {
        glb.extend_from_slice(&v.to_le_bytes());
    }
    glb.extend_from_slice(&json);
    glb.extend_from_slice(&u32::try_from(bin.len()).unwrap().to_le_bytes());
    glb.extend_from_slice(&0x004e4942_u32.to_le_bytes());
    glb.extend_from_slice(&bin);
    glb
}

fn save(out: &Option<std::path::PathBuf>, name: &str, bytes: &[u8]) {
    if let Some(dir) = out {
        let p = dir.join(name);
        assert!(!p.exists());
        std::fs::write(p, bytes).unwrap();
    }
}

fn fixture_ids(e: &Exhibit) -> (NodeId, NodeId) {
    let world = e.stage.scene.world_nodes().unwrap();
    assert_eq!(world.len(), 2);
    let (p, c) = (world[0].id, world[1].id);
    assert!(p.get() > 0 && c.get() > p.get());
    let parent = e.stage.scene.node(p).unwrap();
    let child = e.stage.scene.node(c).unwrap();
    assert_eq!((parent.name(), child.name()), (PARENT, CHILD));
    assert!(parent.parent().is_none() && child.parent() == Some(p));
    assert!(parent.is_visible() && child.is_visible());
    (p, c)
}

type Snapshot = (Vec<u8>, String, Vec<u8>, String);
fn capture(
    e: &mut Exhibit,
    out: &Option<std::path::PathBuf>,
    label: &str,
    expected: Transform,
) -> Snapshot {
    let (p, c) = fixture_ids(e);
    let parent = e.stage.scene.node(p).unwrap();
    assert_eq!(parent.transform().translation(), PARENT_POS);
    assert_eq!(parent.transform().scale(), Vec3::new(2.0, 1.0, 1.0));
    let local = *e.stage.scene.node(c).unwrap().transform();
    assert_eq!(local, expected);
    assert_eq!(local.scale(), Vec3::new(0.75, 1.0, 1.0));
    assert_ne!(local.rotation(), Quat::IDENTITY);
    assert_eq!((e.chosen, e.gizmo.target), (Some(c), Some(c)));
    assert_eq!(e.gizmo.mode, GizmoMode::Translate);
    assert_eq!(e.gizmo.space, GizmoSpace::World);
    assert!(e.gizmo_visible);
    let (mut f, _) = e.frame_sized(128, 96, 0.0, 0.45, 0.24, 1.0, -0.28).unwrap();
    assert_eq!(f.draws.len(), 2);
    assert!(f.draws.iter().any(|d| d.node == c));
    assert!(!f.debug_lines.is_empty());
    // Compare complete underlying native CPU frames; transient hovered/active
    // gizmo colors are not authored geometry. The actual browser separately
    // records visible overlay frames and restores the original hidden view.
    f.debug_lines.clear();
    let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
    fb.render(&f).unwrap();
    let pixels = fb.rgba8().to_vec();
    assert_eq!(pixels.len(), 128 * 96 * 4);
    assert!(pixels.as_chunks::<4>().0.iter().any(|v| v != &pixels[..4]));
    let document = e.export_scene_json().unwrap();
    let glb = e.export_static_glb().unwrap();
    let exported = tria_assets::load_glb(&glb).unwrap();
    let exported_child = exported.nodes.iter().find(|n| n.name == CHILD).unwrap();
    assert_eq!(exported_child.transform, local);
    assert_eq!(
        exported
            .nodes
            .iter()
            .find(|n| n.name == PARENT)
            .unwrap()
            .transform
            .translation(),
        PARENT_POS
    );
    assert_eq!(exported.lights.len(), 1);
    let tree = e.scene_tree_json();
    for (ext, bytes) in [
        ("rgba", pixels.as_slice()),
        ("json", document.as_bytes()),
        ("glb", glb.as_slice()),
        ("tree.json", tree.as_bytes()),
    ] {
        save(out, &format!("{label}.{ext}"), bytes);
    }
    println!("R85_CANCEL_NATIVE {label}");
    (pixels, document, glb, tree)
}

fn drag(e: &mut Exhibit, before: Transform) -> Transform {
    let (_, c) = fixture_ids(e);
    let (_, cam) = e.frame_sized(128, 96, 0.0, 0.45, 0.24, 1.0, -0.28).unwrap();
    let basis = e.gizmo.basis(&e.stage, cam.eye()).unwrap();
    let vp = cam.view_projection_matrix().unwrap();
    let start = vp
        .transform_point(basis.origin + basis.axes[1] * (basis.handle_length * 0.65))
        .unwrap();
    let end = vp
        .transform_point(basis.origin + basis.axes[1] * (basis.handle_length * 1.05))
        .unwrap();
    assert!(start.x.abs() < 1.0 && start.y.abs() < 1.0 && end.x.abs() < 1.0 && end.y.abs() < 1.0);
    let ray = cam.ray_from_ndc(start.x, start.y).unwrap();
    assert_eq!(
        e.gizmo.hit_test(&e.stage, ray, cam.eye()),
        Some(tria_extras::GizmoAxis::Y)
    );
    assert!(e.gizmo_pointer_down(cam, start.x, start.y).unwrap());
    assert!(e.gizmo.is_dragging());
    assert!(e.gizmo_pointer_move(cam, end.x, end.y).unwrap());
    let after = *e.stage.scene.node(c).unwrap().transform();
    assert_ne!(after.translation(), before.translation());
    assert_eq!(after.rotation(), before.rotation());
    assert_eq!(after.scale(), before.scale());
    assert!((after.translation().x - before.translation().x).abs() <= 1e-6);
    assert!((after.translation().z - before.translation().z).abs() <= 1e-6);
    assert!(after.translation().y > before.translation().y + 0.01);
    after
}

#[test]
fn r85_native_existing_gizmo_cancel_and_history_reference() {
    let out = std::env::var_os("TRIA_R85_GIZMO_CANCEL_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    let glb = fixture();
    save(&out, "r85-gizmo-cancel.glb", &glb);
    let _preflight = Exhibit::load(&glb).unwrap();
    let mut e = Exhibit::load(&glb).unwrap();
    assert!(e.can_export_static_glb() && e.motion.clips().next().is_none());
    assert!(e.physics.is_none());
    let (p, c) = fixture_ids(&e);
    let before = *e.stage.scene.node(c).unwrap().transform();
    assert_eq!(before.translation(), BEFORE);
    assert_eq!(e.select_hierarchy_node_raw(c.get()), CHILD);
    e.set_gizmo_mode(GizmoMode::Translate);
    e.set_gizmo_space(GizmoSpace::World);
    e.set_gizmo_visible(true);
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 0));
    let initial = capture(&mut e, &out, ROWS[0], before);
    let mut edited = before;
    edited.set_translation(EDITED);
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetTransform {
                node: c,
                before,
                after: edited,
                transaction_id: None,
            },
        )
        .unwrap();
    let applied = capture(&mut e, &out, ROWS[1], edited);
    assert_ne!(initial.0, applied.0);
    assert_ne!(initial.1, applied.1);
    assert_ne!(initial.2, applied.2);
    assert!(e.undo().unwrap());
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 1));
    assert_eq!(capture(&mut e, &out, ROWS[2], before), initial);
    let moved = drag(&mut e, before);
    let moving = capture(&mut e, &out, ROWS[3], moved);
    assert_ne!(moving.0, initial.0);
    assert_ne!(moving.1, initial.1);
    assert_ne!(moving.2, initial.2);
    assert!(e.gizmo.is_dragging());
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 1));
    assert!(e.gizmo.cancel_drag(&mut e.stage));
    assert!(!e.gizmo.is_dragging() && !e.gizmo.cancel_drag(&mut e.stage) && !e.gizmo_pointer_up());
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 1));
    assert_eq!(capture(&mut e, &out, ROWS[4], before), initial);
    let normal = drag(&mut e, before);
    assert_eq!(normal, moved);
    assert_eq!(capture(&mut e, &out, ROWS[5], normal), moving);
    assert!(e.gizmo_pointer_up() && !e.gizmo_pointer_up());
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (1, 0));
    assert_eq!(capture(&mut e, &out, ROWS[6], normal), moving);
    assert!(e.undo().unwrap());
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 1));
    assert_eq!(capture(&mut e, &out, ROWS[7], before), initial);
    assert!(e.redo().unwrap());
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (1, 0));
    assert_eq!(capture(&mut e, &out, ROWS[8], normal), moving);
    let oracle = format!(
        r#"{{"schema":"tria-r85-native-gizmo-cancel-reference-v1","viewport":[128,96],"ids":[{},{}],"nativeReferenceOnly":true,"underlyingCpuFramesExcludeOverlay":true,"exactCancelPreservesRedo":true,"normalCommitOneHistory":true,"rows":["before","history-edited","prior","in-progress","canceled","normal-in-progress","normal-committed","normal-undo","normal-redo"]}}"#,
        p.get(),
        c.get()
    );
    save(&out, "oracle.json", oracle.as_bytes());
    println!("R85_CANCEL_CONTROL {oracle}");
}
