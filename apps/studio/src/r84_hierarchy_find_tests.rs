//! R84 test-only: independent native hierarchy/selection/history baseline.
//! The proposed browser find moves focus, not native scene state.
use super::*;

const NAMES: [&str; 7] = [
    "R84Left",
    "R84Valve",
    "R84ValveExtra",
    "R84Right",
    "R84Valve",
    "R84 <mesh> \"Ω\"",
    "R84Other",
];
const ROWS: [&str; 7] = [
    "local", "left", "right", "clear", "hidden", "restored", "fresh",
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
    let mut json = r#"{"asset":{"version":"2.0","generator":"Tria R84 hierarchy find literal"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0,3]}],"nodes":[{"name":"R84Left","children":[1,2]},{"name":"R84Valve","mesh":0,"translation":[-1.5,0,0]},{"name":"R84ValveExtra","mesh":1,"translation":[-0.5,0,0]},{"name":"R84Right","children":[4,5,6]},{"name":"R84Valve","mesh":1,"translation":[0.5,0,0]},{"name":"R84 <mesh> \"Ω\"","mesh":0,"translation":[1.5,0,0]},{"name":"R84Other","translation":[0,1,0]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]}],"materials":[{"name":"R84Red","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1]},"doubleSided":true},{"name":"R84Blue","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0,0,1,1]},"doubleSided":true}],"buffers":[{"byteLength":78}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":6,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.5,-0.5,0],"max":[0.5,0.5,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"}]}"#.as_bytes().to_vec();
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
    let world = e.stage.scene.world_nodes().unwrap();
    assert_eq!(world.len(), NAMES.len());
    let ids: Vec<_> = world.iter().map(|n| n.id).collect();
    assert!(ids[0].get() > 0 && ids.windows(2).all(|x| x[0].get() < x[1].get()));
    for (i, id) in ids.iter().copied().enumerate() {
        let node = e.stage.scene.node(id).unwrap();
        assert_eq!(node.name(), NAMES[i]);
        assert_eq!(
            node.parent(),
            match i {
                1 | 2 => Some(ids[0]),
                4..=6 => Some(ids[3]),
                _ => None,
            }
        );
        assert!(node.is_visible());
    }
    ids
}
type Snapshot = (Vec<u8>, String, Vec<u8>, String);
fn snapshot(
    e: &mut Exhibit,
    out: &Option<std::path::PathBuf>,
    name: &str,
    selected: Option<NodeId>,
    expected_draws: usize,
) -> Snapshot {
    assert_eq!(e.chosen, selected);
    assert_eq!(e.gizmo.target, selected);
    assert!(!e.gizmo_visible && !e.gizmo.is_dragging());
    let (f, _) = e.frame_sized(128, 96, 0.0, 0.0, 0.0, 1.0, -0.28).unwrap();
    assert_eq!(f.draws.len(), expected_draws);
    let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
    fb.render(&f).unwrap();
    let pixels = fb.rgba8().to_vec();
    assert_eq!(pixels.len(), 128 * 96 * 4);
    assert!(pixels.as_chunks::<4>().0.iter().any(|v| v != &pixels[..4]));
    let doc = e.export_scene_json().unwrap();
    let asset = e.export_static_glb().unwrap();
    let exported = tria_assets::load_glb(&asset).unwrap();
    assert_eq!(exported.lights.len(), 1);
    assert_eq!(exported.nodes.last().unwrap().name, "sun");
    assert_eq!(exported.nodes.last().unwrap().light, Some(0));
    assert_eq!(
        exported.nodes.len(),
        if expected_draws == 4 { 8 } else { 7 }
    );
    let tree = e.scene_tree_json();
    for (ext, bytes) in [
        ("rgba", pixels.as_slice()),
        ("json", doc.as_bytes()),
        ("glb", asset.as_slice()),
        ("tree.json", tree.as_bytes()),
    ] {
        save(out, &format!("{name}.{ext}"), bytes);
    }
    println!("R84_HIERARCHY_NATIVE {name}");
    (pixels, doc, asset, tree)
}

#[test]
fn r84_native_original_hierarchy_selection_history_reference() {
    let out = std::env::var_os("TRIA_R84_HIERARCHY_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    let glb = fixture();
    save(&out, "r84-hierarchy.glb", &glb);
    let _preflight = Exhibit::load(&glb).unwrap();
    let mut e = Exhibit::load(&glb).unwrap();
    assert!(e.can_export_static_glb() && e.motion.clips().next().is_none());
    let old = ids(&e);
    let local = snapshot(&mut e, &out, ROWS[0], None, 4);
    assert_eq!(e.select_hierarchy_node_raw(old[1].get()), NAMES[1]);
    let left = snapshot(&mut e, &out, ROWS[1], Some(old[1]), 4);
    assert_eq!(e.select_hierarchy_node_raw(old[4].get()), NAMES[4]);
    let right = snapshot(&mut e, &out, ROWS[2], Some(old[4]), 4);
    assert_eq!((&left.1, &left.2), (&right.1, &right.2));
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 0));
    assert_eq!((&local.1, &local.2), (&right.1, &right.2));
    e.clear_hierarchy_selection();
    assert_eq!(snapshot(&mut e, &out, ROWS[3], None, 4), local);
    assert_eq!(e.select_hierarchy_node_raw(old[4].get()), NAMES[4]);
    assert!(e.delete_selected().unwrap());
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (1, 0));
    let hidden = snapshot(&mut e, &out, ROWS[4], None, 3);
    assert_ne!(hidden.0, local.0);
    assert_ne!(hidden.1, local.1);
    assert_ne!(hidden.2, local.2);
    assert!(e.undo().unwrap());
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 1));
    assert_eq!(snapshot(&mut e, &out, ROWS[5], None, 4), local);
    let mut fresh = Exhibit::load(&glb).unwrap();
    let new = ids(&fresh);
    assert!(new[0].get() > old[6].get());
    let again = snapshot(&mut fresh, &out, ROWS[6], None, 4);
    assert_eq!(
        (&again.0, &again.1, &again.2),
        (&local.0, &local.1, &local.2)
    );
    assert!(!fresh.can_undo() && !fresh.can_redo());
    let list = |nodes: &[NodeId]| {
        nodes
            .iter()
            .map(|x| x.get().to_string())
            .collect::<Vec<_>>()
            .join(",")
    };
    let oracle = format!(
        r#"{{"schema":"tria-r84-native-hierarchy-reference-v1","viewport":[128,96],"ids":[{}],"freshIds":[{}],"duplicateNamesDistinctIds":true,"nativeReferenceOnly":true,"completeSelectionExportExact":true,"completeHideUndoExact":true,"rows":["local","left","right","clear","hidden","restored","fresh"]}}"#,
        list(&old),
        list(&new)
    );
    save(&out, "oracle.json", oracle.as_bytes());
    println!("R84_HIERARCHY_CONTROL {oracle}");
}
