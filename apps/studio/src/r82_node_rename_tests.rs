//! R82 test-only independent native name-edit reference using existing EditHistory.
//! This manually applied native reference is not an existing Studio browser action.
use super::*;

const ROOT: &str = "R82Root";
const SAME: &str = "R82Duplicate";
const RENAMED: &str = "  Gövde \"R82\" <mesh> \\ 🧿  ";
const NATIVE_ROWS: [&str; 7] = [
    "left",
    "right",
    "before",
    "reference-renamed",
    "reference-undo",
    "reference-redo",
    "fresh",
];

fn fixture(animated: bool) -> Vec<u8> {
    let mut bin = Vec::new();
    for v in [-0.5_f32, -0.5, 0.0, 0.5, -0.5, 0.0, 0.0, 0.5, 0.0] {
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
    if animated {
        for v in [0.0_f32, 1.0, -0.75, 0.0, 0.0, -0.5, 0.0, 0.0] {
            bin.extend_from_slice(&v.to_le_bytes());
        }
        assert_eq!(bin.len(), 112);
    }
    let template = r#"{"asset":{"version":"2.0","generator":"Tria R82 authored duplicate names"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R82Root","children":[1,2]},{"name":"R82Duplicate","mesh":0,"translation":[-0.75,0,0]},{"name":"R82Duplicate","mesh":1,"translation":[0.75,0,0]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]}],"materials":[{"name":"R82Red","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1]},"doubleSided":true},{"name":"R82Blue","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0,0,1,1]},"doubleSided":true}],"buffers":[{"byteLength":__BYTES__}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":6,"target":34963}__VIEWS__],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.5,-0.5,0],"max":[0.5,0.5,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"}__ACCESSORS__]__ANIMATION__}"#;
    let (size, views, accessors, animation) = if animated {
        (
            "112",
            r#",{"buffer":0,"byteOffset":80,"byteLength":8},{"buffer":0,"byteOffset":88,"byteLength":24}"#,
            r#",{"bufferView":3,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]},{"bufferView":4,"componentType":5126,"count":2,"type":"VEC3"}"#,
            r#","animations":[{"name":"R82Move","samplers":[{"input":3,"output":4,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":1,"path":"translation"}}]}]"#,
        )
    } else {
        ("78", "", "", "")
    };
    let mut json = template
        .replace("__BYTES__", size)
        .replace("__VIEWS__", views)
        .replace("__ACCESSORS__", accessors)
        .replace("__ANIMATION__", animation)
        .into_bytes();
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

fn save(out: &Option<std::path::PathBuf>, name: &str, data: &[u8]) {
    if let Some(dir) = out {
        let path = dir.join(name);
        assert!(!path.exists());
        std::fs::write(path, data).unwrap();
    }
}

fn ids(e: &Exhibit) -> [NodeId; 3] {
    let world = e.stage.scene.world_nodes().unwrap();
    assert_eq!(world.len(), 3);
    let [root, left, right] = [world[0].id, world[1].id, world[2].id];
    assert!(root.get() > 0 && root.get() < left.get() && left.get() < right.get());
    for (id, parent, translation) in [
        (root, None, Vec3::ZERO),
        (left, Some(root), Vec3::new(-0.75, 0.0, 0.0)),
        (right, Some(root), Vec3::new(0.75, 0.0, 0.0)),
    ] {
        let n = e.stage.scene.node(id).unwrap();
        assert_eq!(n.parent(), parent);
        assert_eq!(n.transform().translation(), translation);
        assert_eq!(n.transform().rotation(), Quat::IDENTITY);
        assert_eq!(n.transform().scale(), Vec3::new(1.0, 1.0, 1.0));
        assert!(n.is_visible());
    }
    assert_eq!(e.stage.scene.node(root).unwrap().name(), ROOT);
    assert_eq!(e.stage.scene.node(right).unwrap().name(), SAME);
    [root, left, right]
}

type Snapshot = (Vec<u8>, String, Vec<u8>);

fn snapshot(
    e: &mut Exhibit,
    out: &Option<std::path::PathBuf>,
    label: &str,
    left_name: &str,
    selected: NodeId,
) -> Snapshot {
    let [root, left, right] = ids(e);
    assert_eq!(e.stage.scene.node(left).unwrap().name(), left_name);
    assert_eq!(e.chosen, Some(selected));
    assert_eq!(e.gizmo.target, Some(selected));
    assert!(!e.gizmo_visible && !e.gizmo.is_dragging());
    let (f, _) = e.frame_sized(128, 96, 0.0, 0.0, 0.0, 1.0, -0.28).unwrap();
    assert_eq!(f.draws.len(), 2);
    assert!(!f.draws.iter().any(|d| d.node == root));
    for (node, x) in [(left, -0.75), (right, 0.75)] {
        let draw = f.draws.iter().find(|d| d.node == node).unwrap();
        assert_eq!(
            draw.model.transform_point(Vec3::ZERO).unwrap(),
            Vec3::new(x, 0.0, 0.0)
        );
    }
    let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
    fb.render(&f).unwrap();
    let pixels = fb.rgba8().to_vec();
    assert_eq!(pixels.len(), 128 * 96 * 4);
    assert!(pixels.as_chunks::<4>().0.iter().any(|v| v != &pixels[..4]));
    let doc = e.export_scene_json().unwrap();
    let glb = e.export_static_glb().unwrap();
    let asset = tria_assets::load_glb(&glb).unwrap();
    // Existing Studio frames author a directional sun; the native GLB writer
    // includes that standalone punctual light after the authored hierarchy.
    assert_eq!(asset.nodes.len(), 4);
    assert_eq!(asset.lights.len(), 1);
    assert_eq!(asset.nodes[3].name, "sun");
    assert_eq!(asset.nodes[3].light, Some(0));
    assert!(asset.nodes[3].mesh.is_none() && asset.nodes[3].children.is_empty());
    assert_eq!(asset.scenes[0].roots, vec![0, 3]);
    assert_eq!(asset.nodes[0].name, ROOT);
    assert_eq!(asset.nodes[1].name, left_name);
    assert_eq!(asset.nodes[2].name, SAME);
    save(out, &format!("{label}.rgba"), &pixels);
    save(out, &format!("{label}.json"), doc.as_bytes());
    save(out, &format!("{label}.glb"), &glb);
    println!("R82_RENAME_NATIVE {label}");
    (pixels, doc, glb)
}

#[test]
fn r82_native_duplicate_names_existing_history_reference() {
    let out = std::env::var_os("TRIA_R82_RENAME_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    let glb = fixture(false);
    let animated = fixture(true);
    save(&out, "r82-node-rename.glb", &glb);
    save(&out, "r82-animated.glb", &animated);
    let animation = Exhibit::load(&animated).unwrap();
    assert_eq!(animation.motion.clips().count(), 1);
    assert!(!animation.can_export_static_glb());

    let mut e = Exhibit::load(&glb).unwrap();
    assert!(e.can_export_static_glb() && e.motion.clips().next().is_none());
    let [root, left, right] = ids(&e);
    assert_eq!(e.select_hierarchy_node_raw(left.get()), SAME);
    let l = snapshot(&mut e, &out, NATIVE_ROWS[0], SAME, left);
    assert_eq!(e.select_hierarchy_node_raw(right.get()), SAME);
    let r = snapshot(&mut e, &out, NATIVE_ROWS[1], SAME, right);
    assert_eq!(l.1, r.1);
    assert_eq!(l.2, r.2);
    assert_eq!(e.select_hierarchy_node_raw(left.get()), SAME);
    let prior = snapshot(&mut e, &out, NATIVE_ROWS[2], SAME, left);
    assert_eq!(prior, l);
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 0));

    // Existing EditHistory is the independent oracle, not the proposed browser UI.
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetName {
                node: left,
                before: SAME.to_string(),
                after: RENAMED.to_string(),
            },
        )
        .unwrap();
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (1, 0));
    assert_eq!(e.selected_name(), RENAMED);
    let renamed = snapshot(&mut e, &out, NATIVE_ROWS[3], RENAMED, left);
    assert_eq!(renamed.0, prior.0);
    assert_ne!(renamed.1, prior.1);
    assert_ne!(renamed.2, prior.2);
    assert!(e.undo().unwrap());
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 1));
    assert_eq!(snapshot(&mut e, &out, NATIVE_ROWS[4], SAME, left), prior);
    assert!(e.redo().unwrap());
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (1, 0));
    assert_eq!(
        snapshot(&mut e, &out, NATIVE_ROWS[5], RENAMED, left),
        renamed
    );
    let mut fresh = Exhibit::load(&glb).unwrap();
    let fresh_ids = ids(&fresh);
    assert!(right.get() < fresh_ids[0].get());
    assert_eq!(fresh.select_hierarchy_node_raw(fresh_ids[1].get()), SAME);
    assert!(!fresh.can_undo() && !fresh.can_redo());
    assert_eq!(
        snapshot(&mut fresh, &out, NATIVE_ROWS[6], SAME, fresh_ids[1]),
        prior
    );
    let oracle = format!(
        r#"{{"schema":"tria-r82-native-rename-reference-v1","viewport":[128,96],"ids":[{},{},{}],"freshIds":[{},{},{}],"nativeReferenceOnly":true,"duplicateNamesDistinctIds":true,"oneExistingHistoryCommand":true,"completeUndoRedoExact":true,"nameOnly":true,"animatedStaticExportDenied":true,"rows":["left","right","before","reference-renamed","reference-undo","reference-redo","fresh"]}}"#,
        root.get(),
        left.get(),
        right.get(),
        fresh_ids[0].get(),
        fresh_ids[1].get(),
        fresh_ids[2].get()
    );
    save(&out, "oracle.json", oracle.as_bytes());
    println!("R82_RENAME_CONTROL {oracle}");
}
