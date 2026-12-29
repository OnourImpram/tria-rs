//! R92 test-only structural hierarchy reference; disclosure is not native visibility.
use super::*;

const NAMES: [&str; 26] = [
    "R92Root",
    "R92BranchA",
    "R92Valve",
    "R92Deep00",
    "R92Deep01",
    "R92Deep02",
    "R92Deep03",
    "R92Deep04",
    "R92Deep05",
    "R92Deep06",
    "R92Deep07",
    "R92Deep08",
    "R92Deep09",
    "R92Deep10",
    "R92Deep11",
    "R92Deep12",
    "R92Deep13",
    "R92Deep14",
    "R92Deep15",
    "R92Deep16",
    "R92Deep17",
    "R92Needle",
    "R92Side",
    "R92BranchB",
    "R92Needle",
    "R92Peer",
];
const PARENTS: [Option<usize>; 26] = [
    None,
    Some(0),
    Some(1),
    Some(1),
    Some(3),
    Some(4),
    Some(5),
    Some(6),
    Some(7),
    Some(8),
    Some(9),
    Some(10),
    Some(11),
    Some(12),
    Some(13),
    Some(14),
    Some(15),
    Some(16),
    Some(17),
    Some(18),
    Some(19),
    Some(20),
    Some(1),
    Some(0),
    Some(23),
    None,
];
const DEPTH: [usize; 26] = [
    0, 1, 2, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 2, 1, 2, 0,
];
const ROWS: [&str; 9] = [
    "local",
    "branch",
    "deep",
    "clear",
    "hidden-in-place",
    "visibility-restored",
    "deleted",
    "restored",
    "fresh",
];

fn fixture() -> Vec<u8> {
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
    let mut json = r#"{"asset":{"version":"2.0","generator":"Tria R92 hierarchy disclosure literal"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0,25]}],"nodes":[{"name":"R92Root","children":[1,23]},{"name":"R92BranchA","children":[2,3,22]},{"name":"R92Valve","mesh":0,"translation":[-2,0,0]},{"name":"R92Deep00","children":[4]},{"name":"R92Deep01","children":[5]},{"name":"R92Deep02","children":[6]},{"name":"R92Deep03","children":[7]},{"name":"R92Deep04","children":[8]},{"name":"R92Deep05","children":[9]},{"name":"R92Deep06","children":[10]},{"name":"R92Deep07","children":[11]},{"name":"R92Deep08","children":[12]},{"name":"R92Deep09","children":[13]},{"name":"R92Deep10","children":[14]},{"name":"R92Deep11","children":[15]},{"name":"R92Deep12","children":[16]},{"name":"R92Deep13","children":[17]},{"name":"R92Deep14","children":[18]},{"name":"R92Deep15","children":[19]},{"name":"R92Deep16","children":[20]},{"name":"R92Deep17","children":[21]},{"name":"R92Needle","mesh":1,"translation":[-1,0,0]},{"name":"R92Side","mesh":0,"translation":[0,0,0]},{"name":"R92BranchB","children":[24]},{"name":"R92Needle","mesh":1,"translation":[1,0,0]},{"name":"R92Peer","mesh":0,"translation":[2,0,0]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]}],"materials":[{"name":"R92Red","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1]},"doubleSided":true},{"name":"R92Blue","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0,0,1,1]},"doubleSided":true}],"buffers":[{"byteLength":78}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":6,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.5,-0.5,0],"max":[0.5,0.5,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"}]}"#.as_bytes().to_vec();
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

fn ids(e: &Exhibit) -> Vec<NodeId> {
    let w = e.stage.scene.world_nodes().unwrap();
    assert_eq!(w.len(), NAMES.len());
    let ids: Vec<_> = w.iter().map(|n| n.id).collect();
    assert!(ids[0].get() > 0 && ids.windows(2).all(|v| v[0].get() < v[1].get()));
    for (i, id) in ids.iter().copied().enumerate() {
        let n = e.stage.scene.node(id).unwrap();
        assert_eq!(n.name(), NAMES[i]);
        assert_eq!(n.parent(), PARENTS[i].map(|p| ids[p]));
        let mut parent = n.parent();
        let mut depth = 0;
        while let Some(p) = parent {
            depth += 1;
            parent = e.stage.scene.node(p).unwrap().parent();
        }
        assert_eq!(depth, DEPTH[i]);
        assert!(w[i].visible && n.is_visible());
    }
    // The old public display depth is capped; the actual deep parent relation
    // remains distinct and cannot be inferred from the repeated capped depth.
    let tree = e.scene_tree_json();
    assert!(tree.contains(&format!(
        r#"{{"id":{},"name":"R92Deep17","depth":17,"visible":true"#,
        ids[20].get()
    )));
    assert!(tree.contains(&format!(
        r#"{{"id":{},"name":"R92Needle","depth":17,"visible":true"#,
        ids[21].get()
    )));
    assert_eq!(e.stage.scene.node(ids[21]).unwrap().parent(), Some(ids[20]));
    ids
}

type Snapshot = (Vec<u8>, String, Vec<u8>, String);
fn snap(
    e: &mut Exhibit,
    out: &Option<std::path::PathBuf>,
    label: &str,
    selected: Option<NodeId>,
    hidden_branch: bool,
    tombstoned: bool,
) -> Snapshot {
    assert_eq!(e.chosen, selected);
    assert_eq!(e.gizmo.target, selected);
    assert!(!e.gizmo_visible && !e.gizmo.is_dragging());
    let (f, _) = e.frame_sized(128, 96, 0.0, 0.0, 0.0, 1.0, -0.28).unwrap();
    assert_eq!(f.draws.len(), if hidden_branch { 4 } else { 5 });
    let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
    fb.render(&f).unwrap();
    let pixels = fb.rgba8().to_vec();
    assert_eq!(pixels.len(), 128 * 96 * 4);
    assert!(pixels.as_chunks::<4>().0.iter().any(|v| v != &pixels[..4]));
    let doc = e.export_scene_json().unwrap();
    let parsed = SceneDocument::from_json(&doc).unwrap();
    assert_eq!(parsed.nodes.len(), 26);
    for (i, node) in parsed.nodes.iter().enumerate() {
        assert_eq!(node.name, NAMES[i]);
        assert_eq!(node.parent, PARENTS[i]);
        assert_eq!(
            node.visible,
            !(hidden_branch && i == 23 || tombstoned && i == 24)
        );
    }
    let glb = e.export_static_glb().unwrap();
    let parsed = tria_assets::load_glb(&glb).unwrap();
    assert_eq!(parsed.nodes.len(), if hidden_branch { 25 } else { 27 });
    assert_eq!(parsed.nodes.last().unwrap().name, "sun");
    assert_eq!(parsed.lights.len(), 1);
    let tree = e.scene_tree_json();
    for (ext, bytes) in [
        ("rgba", pixels.as_slice()),
        ("json", doc.as_bytes()),
        ("glb", glb.as_slice()),
        ("tree.json", tree.as_bytes()),
    ] {
        save(out, &format!("{label}.{ext}"), bytes);
    }
    println!("R92_HIERARCHY_DISCLOSURE_NATIVE {label}");
    (pixels, doc, glb, tree)
}

#[test]
fn r92_native_hierarchy_disclosure_existing_parent_and_history_reference() {
    let out =
        std::env::var_os("TRIA_R92_HIERARCHY_DISCLOSURE_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    let glb = fixture();
    save(&out, "r92-hierarchy-disclosure.glb", &glb);
    let _preflight = Exhibit::load(&glb).unwrap();
    let mut e = Exhibit::load(&glb).unwrap();
    assert!(e.can_export_static_glb() && e.motion.clips().next().is_none());
    let old = ids(&e);
    let local = snap(&mut e, &out, ROWS[0], None, false, false);
    assert_eq!(e.select_hierarchy_node_raw(old[23].get()), NAMES[23]);
    let branch = snap(&mut e, &out, ROWS[1], Some(old[23]), false, false);
    assert_eq!(e.select_hierarchy_node_raw(old[21].get()), NAMES[21]);
    let deep = snap(&mut e, &out, ROWS[2], Some(old[21]), false, false);
    assert_eq!((&local.1, &local.2), (&branch.1, &branch.2));
    assert_eq!((&local.1, &local.2), (&deep.1, &deep.2));
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 0));
    e.clear_hierarchy_selection();
    assert_eq!(snap(&mut e, &out, ROWS[3], None, false, false), local);
    assert_eq!(e.select_hierarchy_node_raw(old[23].get()), NAMES[23]);
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetVisibility {
                node: old[23],
                before: true,
                after: false,
            },
        )
        .unwrap();
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (1, 0));
    assert!(e.stage.scene.node(old[24]).unwrap().is_visible());
    let hidden = snap(&mut e, &out, ROWS[4], Some(old[23]), true, false);
    assert_ne!(hidden.0, branch.0);
    assert_ne!(hidden.1, branch.1);
    assert_ne!(hidden.2, branch.2);
    assert!(e.undo().unwrap());
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 1));
    assert_eq!(
        snap(&mut e, &out, ROWS[5], Some(old[23]), false, false),
        branch
    );
    assert!(e.delete_selected().unwrap());
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (1, 0));
    assert!(e.history.is_tombstoned(old[23]) && e.history.is_tombstoned(old[24]));
    let deleted = snap(&mut e, &out, ROWS[6], None, true, true);
    assert_ne!(deleted.0, local.0);
    assert_ne!(deleted.1, local.1);
    assert_ne!(deleted.2, local.2);
    assert!(e.undo().unwrap());
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 1));
    assert_eq!(snap(&mut e, &out, ROWS[7], None, false, false), local);
    let mut fresh = Exhibit::load(&glb).unwrap();
    let new = ids(&fresh);
    assert!(new[0].get() > old[25].get());
    let again = snap(&mut fresh, &out, ROWS[8], None, false, false);
    assert_eq!(
        (&again.0, &again.1, &again.2),
        (&local.0, &local.1, &local.2)
    );
    assert!(!fresh.can_undo() && !fresh.can_redo());
    let list = |x: &[NodeId]| {
        x.iter()
            .map(|id| id.get().to_string())
            .collect::<Vec<_>>()
            .join(",")
    };
    let oracle = format!(
        r#"{{"schema":"tria-r92-native-hierarchy-disclosure-reference-v1","viewport":[128,96],"ids":[{}],"freshIds":[{}],"nativeReferenceOnly":true,"actualParentDepth20":true,"legacyCappedDepth17":true,"selectionExportExact":true,"visibilityAndTombstoneUndoExact":true,"freshSceneExact":true,"rows":["local","branch","deep","clear","hidden-in-place","visibility-restored","deleted","restored","fresh"]}}"#,
        list(&old),
        list(&new)
    );
    save(&out, "oracle.json", oracle.as_bytes());
    println!("R92_HIERARCHY_DISCLOSURE_CONTROL {oracle}");
}
