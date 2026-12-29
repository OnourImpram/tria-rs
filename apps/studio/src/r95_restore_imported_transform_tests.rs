//! R95 fixture-only: independent native old-capability and restore reference.
//! No prospective Studio native/browser method is called by this test.
use super::*;

const NAMES: [&str; 5] = ["R95Parent", "R95Target", "R95Leaf", "R95Hidden", "R95Peer"];
const PARENTS: [Option<usize>; 5] = [None, Some(0), Some(1), Some(1), Some(0)];
const RENAMED: &str = "R95TargetEdited";
const T0: Vec3 = Vec3::new(0.1, 0.125, 0.0);
const Q0: Quat = Quat::new(0.8, 0.0, 0.0, 0.6);
const S0: Vec3 = Vec3::new(0.75, 1.1, 1.0);
const T1: Vec3 = Vec3::new(1.0, 0.2, 0.0);
const Q1: Quat = Quat::new(0.6, 0.0, 0.0, 0.8);
const S1: Vec3 = Vec3::new(1.0, 0.9, 1.25);
const PEER_AFTER: Vec3 = Vec3::new(-0.5, 1.0, 0.0);
const RGB_AFTER: [f32; 4] = [0.125, 0.625, 0.875, 1.0];
const POS: [[f32; 3]; 6] = [
    [0.25, 0.0, 0.0],
    [-0.25, 0.0, 0.0],
    [0.0, 0.25, 0.0],
    [0.0, -0.25, 0.0],
    [0.0, 0.0, 0.25],
    [0.0, 0.0, -0.25],
];
const IND: [u16; 24] = [
    4, 0, 2, 4, 2, 1, 4, 1, 3, 4, 3, 0, 5, 2, 0, 5, 1, 2, 5, 3, 1, 5, 0, 3,
];
const ROWS: [&str; 13] = [
    "selected",
    "translated",
    "translation-undone",
    "translation-redone",
    "scaled",
    "rotated",
    "ready",
    "reference-restored",
    "reference-undo",
    "reference-redo",
    "returned",
    "fresh",
    "singular-edited",
];
const STATIC_JSON: &str = r#"{"asset":{"version":"2.0","generator":"Tria R95 literal import transform"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R95Parent","children":[1,4],"translation":[1,0.5,0],"rotation":[0,0,1,0],"scale":[2,1,1]},{"name":"R95Target","mesh":0,"children":[2,3],"translation":[0.1,0.125,0],"rotation":[0,0,0.6,0.8],"scale":[0.75,1.1,1]},{"name":"R95Leaf","mesh":1,"translation":[0.25,0.125,0],"scale":[1.5,1,1]},{"name":"R95Hidden","mesh":2,"translation":[0.125,0.75,0]},{"name":"R95Peer","mesh":3,"translation":[-0.25,0.875,0.125]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":2}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":3}]}],"materials":[{"name":"R95Material0","pbrMetallicRoughness":{"baseColorFactor":[0.75,0.25,0.125,1],"metallicFactor":0.25,"roughnessFactor":0.5},"doubleSided":false},{"name":"R95Material1","pbrMetallicRoughness":{"baseColorFactor":[0.125,0.75,0.25,1],"metallicFactor":0.25,"roughnessFactor":0.5},"doubleSided":true},{"name":"R95Material2","pbrMetallicRoughness":{"baseColorFactor":[0.125,0.25,0.75,1],"metallicFactor":0.25,"roughnessFactor":0.5},"doubleSided":true},{"name":"R95Material3","pbrMetallicRoughness":{"baseColorFactor":[0.75,0.75,0.125,1],"metallicFactor":0.25,"roughnessFactor":0.5},"doubleSided":true}],"buffers":[{"byteLength":192}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":144,"byteLength":48,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":6,"type":"VEC3","min":[-0.25,-0.25,-0.25],"max":[0.25,0.25,0.25]},{"bufferView":1,"componentType":5126,"count":6,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":24,"type":"SCALAR"}]}"#;
const SINGULAR_JSON: &str = r#"{"asset":{"version":"2.0","generator":"Tria R95 literal import transform"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R95Parent","children":[1,4],"translation":[1,0.5,0],"rotation":[0,0,1,0],"scale":[2,1,1]},{"name":"R95Target","mesh":0,"children":[2,3],"translation":[0.1,0.125,0],"rotation":[0,0,0.6,0.8],"scale":[0.75,1.1,1]},{"name":"R95Leaf","mesh":1,"translation":[0.25,0.125,0],"scale":[1.5,1,1]},{"name":"R95Hidden","mesh":2,"translation":[0.125,0.75,0],"scale":[0,1,1]},{"name":"R95Peer","mesh":3,"translation":[-0.25,0.875,0.125]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":2}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":3}]}],"materials":[{"name":"R95Material0","pbrMetallicRoughness":{"baseColorFactor":[0.75,0.25,0.125,1],"metallicFactor":0.25,"roughnessFactor":0.5},"doubleSided":true},{"name":"R95Material1","pbrMetallicRoughness":{"baseColorFactor":[0.125,0.75,0.25,1],"metallicFactor":0.25,"roughnessFactor":0.5},"doubleSided":true},{"name":"R95Material2","pbrMetallicRoughness":{"baseColorFactor":[0.125,0.25,0.75,1],"metallicFactor":0.25,"roughnessFactor":0.5},"doubleSided":true},{"name":"R95Material3","pbrMetallicRoughness":{"baseColorFactor":[0.75,0.75,0.125,1],"metallicFactor":0.25,"roughnessFactor":0.5},"doubleSided":true}],"buffers":[{"byteLength":192}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":144,"byteLength":48,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":6,"type":"VEC3","min":[-0.25,-0.25,-0.25],"max":[0.25,0.25,0.25]},{"bufferView":1,"componentType":5126,"count":6,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":24,"type":"SCALAR"}]}"#;
const NEGATIVE_JSON: &str = r#"{"asset":{"version":"2.0","generator":"Tria R95 literal import transform"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R95Parent","children":[1,4],"translation":[1,0.5,0],"rotation":[0,0,1,0],"scale":[2,1,1]},{"name":"R95Target","mesh":0,"children":[2,3],"translation":[0.1,0.125,0],"rotation":[0,0,0.6,0.8],"scale":[-0.75,1.1,1]},{"name":"R95Leaf","mesh":1,"translation":[0.25,0.125,0],"scale":[1.5,1,1]},{"name":"R95Hidden","mesh":2,"translation":[0.125,0.75,0]},{"name":"R95Peer","mesh":3,"translation":[-0.25,0.875,0.125]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":2}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":3}]}],"materials":[{"name":"R95Material0","pbrMetallicRoughness":{"baseColorFactor":[0.75,0.25,0.125,1],"metallicFactor":0.25,"roughnessFactor":0.5},"doubleSided":true},{"name":"R95Material1","pbrMetallicRoughness":{"baseColorFactor":[0.125,0.75,0.25,1],"metallicFactor":0.25,"roughnessFactor":0.5},"doubleSided":true},{"name":"R95Material2","pbrMetallicRoughness":{"baseColorFactor":[0.125,0.25,0.75,1],"metallicFactor":0.25,"roughnessFactor":0.5},"doubleSided":true},{"name":"R95Material3","pbrMetallicRoughness":{"baseColorFactor":[0.75,0.75,0.125,1],"metallicFactor":0.25,"roughnessFactor":0.5},"doubleSided":true}],"buffers":[{"byteLength":192}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":144,"byteLength":48,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":6,"type":"VEC3","min":[-0.25,-0.25,-0.25],"max":[0.25,0.25,0.25]},{"bufferView":1,"componentType":5126,"count":6,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":24,"type":"SCALAR"}]}"#;
const ZERO_JSON: &str = r#"{"asset":{"version":"2.0","generator":"Tria R95 literal import transform"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R95Parent","children":[1,4],"translation":[1,0.5,0],"rotation":[0,0,1,0],"scale":[2,1,1]},{"name":"R95Target","mesh":0,"children":[2,3],"translation":[0.1,0.125,0],"rotation":[0,0,0.6,0.8],"scale":[0,1.1,1]},{"name":"R95Leaf","mesh":1,"translation":[0.25,0.125,0],"scale":[1.5,1,1]},{"name":"R95Hidden","mesh":2,"translation":[0.125,0.75,0]},{"name":"R95Peer","mesh":3,"translation":[-0.25,0.875,0.125]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":2}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":3}]}],"materials":[{"name":"R95Material0","pbrMetallicRoughness":{"baseColorFactor":[0.75,0.25,0.125,1],"metallicFactor":0.25,"roughnessFactor":0.5},"doubleSided":true},{"name":"R95Material1","pbrMetallicRoughness":{"baseColorFactor":[0.125,0.75,0.25,1],"metallicFactor":0.25,"roughnessFactor":0.5},"doubleSided":true},{"name":"R95Material2","pbrMetallicRoughness":{"baseColorFactor":[0.125,0.25,0.75,1],"metallicFactor":0.25,"roughnessFactor":0.5},"doubleSided":true},{"name":"R95Material3","pbrMetallicRoughness":{"baseColorFactor":[0.75,0.75,0.125,1],"metallicFactor":0.25,"roughnessFactor":0.5},"doubleSided":true}],"buffers":[{"byteLength":192}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":144,"byteLength":48,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":6,"type":"VEC3","min":[-0.25,-0.25,-0.25],"max":[0.25,0.25,0.25]},{"bufferView":1,"componentType":5126,"count":6,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":24,"type":"SCALAR"}]}"#;

fn fixture(kind: &str) -> Vec<u8> {
    let mut bin = Vec::new();
    for v in POS.into_iter().flatten() {
        bin.extend_from_slice(&v.to_le_bytes());
    }
    for v in POS.into_iter().flatten() {
        bin.extend_from_slice(&(v * 4.0).to_le_bytes());
    }
    for v in IND {
        bin.extend_from_slice(&v.to_le_bytes());
    }
    assert_eq!(bin.len(), 192);
    let mut json = match kind {
        "static" => STATIC_JSON,
        "singular" => SINGULAR_JSON,
        "negative" => NEGATIVE_JSON,
        "zero" => ZERO_JSON,
        _ => unreachable!(),
    }
    .as_bytes()
    .to_vec();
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
        let path = dir.join(name);
        assert!(!path.exists());
        std::fs::write(path, bytes).unwrap();
    }
}

fn ids(e: &Exhibit) -> [NodeId; 5] {
    let world = e.stage.scene.world_nodes().unwrap();
    assert_eq!(world.len(), NAMES.len());
    let ids: [NodeId; 5] = std::array::from_fn(|i| world[i].id);
    assert!(ids[0].get() > 0 && ids.windows(2).all(|p| p[0].get() < p[1].get()));
    for (i, w) in world.iter().enumerate() {
        assert_eq!(w.parent, PARENTS[i].map(|j| ids[j]));
    }
    ids
}

fn select(e: &mut Exhibit, id: NodeId, name: &str) {
    assert_eq!(e.select_hierarchy_node_raw(id.get()), name);
    assert_eq!(e.chosen, Some(id));
    assert_eq!(e.gizmo.target, Some(id));
}

fn local(e: &Exhibit, id: NodeId) -> Transform {
    *e.stage.scene.node(id).unwrap().transform()
}

fn set(e: &mut Exhibit, id: NodeId, after: Transform) {
    let before = local(e, id);
    assert_ne!(before, after);
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetTransform {
                node: id,
                before,
                after,
                transaction_id: None,
            },
        )
        .unwrap();
    assert_eq!(local(e, id), after);
}

fn promoted(t: Transform) -> [f64; 10] {
    let [x, y, z] = t.translation().to_array();
    let q = t.rotation();
    let [sx, sy, sz] = t.scale().to_array();
    [x, y, z, q.x, q.y, q.z, q.w, sx, sy, sz].map(|v| if v == 0.0 { 0.0 } else { f64::from(v) })
}

#[derive(Debug, PartialEq)]
struct Raw {
    pixels: Vec<u8>,
    doc: String,
    glb: Vec<u8>,
    tree: String,
}

fn snapshot(e: &mut Exhibit, out: &Option<std::path::PathBuf>, label: &str, draws: usize) -> Raw {
    assert!(!e.gizmo_visible && !e.gizmo.is_dragging());
    let (f, _) = e.frame_sized(128, 96, 0.4, 0.45, 0.24, 1.0, -0.28).unwrap();
    assert_eq!(f.draws.len(), draws);
    let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
    fb.render(&f).unwrap();
    let pixels = fb.rgba8().to_vec();
    assert_eq!(pixels.len(), 128 * 96 * 4);
    assert!(pixels.as_chunks::<4>().0.iter().any(|p| p != &pixels[..4]));
    let doc = e.export_scene_json().unwrap();
    let glb = e.export_static_glb().unwrap();
    let tree = format!(
        r#"{{"tree":{},"parents":{}}}"#,
        e.scene_tree_json(),
        e.scene_tree_parents_json()
    );
    for (suffix, b) in [
        ("rgba", pixels.as_slice()),
        ("json", doc.as_bytes()),
        ("glb", glb.as_slice()),
        ("tree.json", tree.as_bytes()),
    ] {
        save(out, &format!("{label}.{suffix}"), b);
    }
    println!("R95_IMPORTED_TRANSFORM_NATIVE {label}");
    Raw {
        pixels,
        doc,
        glb,
        tree,
    }
}

fn branch(e: &Exhibit, id: NodeId) -> Vec<u8> {
    let b = e.export_selected_static_branch_glb(id.get()).unwrap();
    assert_eq!(b, e.export_selected_static_branch_glb(id.get()).unwrap());
    b
}

#[test]
fn r95_native_imported_transform_existing_history_reference() {
    let out =
        std::env::var_os("TRIA_R95_IMPORTED_TRANSFORM_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    for k in ["static", "singular", "negative", "zero"] {
        save(&out, &format!("r95-restore-{k}.glb"), &fixture(k));
    }
    let wire = fixture("static");
    let mut e = Exhibit::load(&wire).unwrap();
    assert!(e.can_export_static_glb() && e.motion.clips().next().is_none());
    let nodes = ids(&e);
    for (i, id) in nodes.into_iter().enumerate() {
        assert_eq!(e.stage.scene.node(id).unwrap().name(), NAMES[i]);
    }
    let original = nodes.map(|id| local(&e, id));
    assert_eq!(original[1], Transform::new(T0, Q0, S0));
    assert_eq!(
        original[0],
        Transform::new(
            Vec3::new(1.0, 0.5, 0.0),
            Quat::new(0.0, 0.0, 0.0, 1.0),
            Vec3::new(2.0, 1.0, 1.0)
        )
    );
    let id = nodes[1];
    let world_origin = |e: &Exhibit, t: Vec3| {
        let v = e
            .stage
            .scene
            .world_matrix(id)
            .unwrap()
            .transform_point(Vec3::ZERO)
            .unwrap();
        assert_eq!(v, Vec3::new(1.0 - 2.0 * t.x, 0.5 - t.y, t.z));
    };
    world_origin(&e, T0);
    select(&mut e, id, NAMES[1]);
    let base = snapshot(&mut e, &out, ROWS[0], 4);
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 0));
    let mut changed = original[1];
    changed.set_translation(T1);
    set(&mut e, id, changed);
    let translated = snapshot(&mut e, &out, ROWS[1], 4);
    world_origin(&e, T1);
    assert_ne!(translated.glb, base.glb);
    assert!(e.undo().unwrap());
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 1));
    assert_eq!(snapshot(&mut e, &out, ROWS[2], 4), base);
    assert!(e.redo().unwrap());
    assert_eq!(snapshot(&mut e, &out, ROWS[3], 4), translated);
    changed.set_scale(S1);
    set(&mut e, id, changed);
    let scaled = snapshot(&mut e, &out, ROWS[4], 4);
    assert_ne!(scaled.glb, translated.glb);
    changed.set_rotation(Q1);
    set(&mut e, id, changed);
    let rotated = snapshot(&mut e, &out, ROWS[5], 4);
    assert_ne!(rotated.glb, scaled.glb);

    // Later independent authored operations must survive the reference restoration.
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetVisibility {
                node: nodes[3],
                before: true,
                after: false,
            },
        )
        .unwrap();
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetName {
                node: id,
                before: NAMES[1].into(),
                after: RENAMED.into(),
            },
        )
        .unwrap();
    let handle = e.stage.node_bindings(id)[0].material;
    let before = (**e.stage.materials.get(handle).unwrap()).clone();
    let mut after = before.clone();
    after.base_color = RGB_AFTER;
    after.validate().unwrap();
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetMaterial {
                handle,
                before: Box::new(before),
                after: Box::new(after),
            },
        )
        .unwrap();
    let mut peer = original[4];
    peer.set_translation(PEER_AFTER);
    set(&mut e, nodes[4], peer);
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (7, 0));

    select(&mut e, nodes[0], NAMES[0]);
    assert!(e.frame_selected_local_group(nodes[0].get()));
    select(&mut e, id, RENAMED);
    let ready = snapshot(&mut e, &out, ROWS[6], 3);
    let native_ready_branch = branch(&e, id);
    save(&out, "ready-branch.glb", &native_ready_branch);
    let old_view = e.previous_frame_view;
    let old_camera = e.last_camera;
    let old_pose = (e.focus, e.distance);
    let before_bindings: Vec<_> = nodes
        .iter()
        .map(|&id| e.stage.node_bindings(id).to_vec())
        .collect();
    assert!(old_view.is_some());

    // Existing SetTransform is the independent desired reference, not the new action.
    // Copy the immutable actual represented imported Transform wholesale, never setters.
    set(&mut e, id, original[1]);
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (8, 0));
    let restored = snapshot(&mut e, &out, ROWS[7], 3);
    world_origin(&e, T0);
    assert_ne!(restored.glb, ready.glb);
    assert_ne!(restored.pixels, ready.pixels);
    assert_eq!(ready.tree, restored.tree);
    let restored_branch = branch(&e, id);
    save(&out, "restored-branch.glb", &restored_branch);
    assert_ne!(native_ready_branch, restored_branch);
    assert_eq!(
        (e.previous_frame_view, e.last_camera, (e.focus, e.distance)),
        (old_view, old_camera, old_pose)
    );
    for (i, node) in nodes.into_iter().enumerate() {
        assert_eq!(local(&e, node), if i == 4 { peer } else { original[i] });
        assert_eq!(e.stage.node_bindings(node), before_bindings[i]);
    }
    assert_eq!(e.selected_name(), RENAMED);
    assert_eq!(e.stage.materials.get(handle).unwrap().base_color, RGB_AFTER);
    assert!(!e.stage.scene.world_nodes().unwrap()[3].visible);
    assert!(e.undo().unwrap());
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (7, 1));
    assert_eq!(local(&e, id), changed);
    assert_eq!(snapshot(&mut e, &out, ROWS[8], 3), ready);
    assert!(e.redo().unwrap());
    assert_eq!(snapshot(&mut e, &out, ROWS[9], 3), restored);
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (8, 0));
    assert!(e.restore_previous_view());
    let returned = snapshot(&mut e, &out, ROWS[10], 3);
    assert_eq!(returned.glb, restored.glb);
    assert_eq!(returned.tree, restored.tree);
    let mut doc = SceneDocument::from_json(&returned.doc).unwrap();
    let framed = SceneDocument::from_json(&restored.doc).unwrap();
    doc.camera = framed.camera;
    assert_eq!(doc, framed);

    let mut fresh = Exhibit::load(&wire).unwrap();
    let fresh_ids = ids(&fresh);
    assert!(fresh_ids[0].get() > nodes[4].get());
    select(&mut fresh, fresh_ids[1], NAMES[1]);
    let fr = snapshot(&mut fresh, &out, ROWS[11], 4);
    assert_eq!(
        (fr.pixels, fr.doc, fr.glb),
        (base.pixels, base.doc, base.glb)
    );
    assert!(!fresh.can_undo() && !fresh.can_redo());

    // Independent invalid-world witness with a hidden singular descendant. Existing
    // history permits constructing the changed state; prospective restore must not.
    let mut singular = Exhibit::load(&fixture("singular")).unwrap();
    let si = ids(&singular);
    singular
        .history
        .execute(
            &mut singular.stage,
            EditCommand::SetVisibility {
                node: si[3],
                before: true,
                after: false,
            },
        )
        .unwrap();
    select(&mut singular, si[1], NAMES[1]);
    let mut edited = local(&singular, si[1]);
    edited.set_translation(T1);
    set(&mut singular, si[1], edited);
    assert!(
        singular
            .stage
            .scene
            .world_matrix(si[1])
            .unwrap()
            .inverse()
            .is_some()
    );
    let invalid = singular.stage.scene.world_matrix(si[3]).unwrap();
    assert!(invalid.is_finite() && invalid.inverse().is_none());
    assert!(!singular.stage.scene.world_nodes().unwrap()[3].visible);
    snapshot(&mut singular, &out, ROWS[12], 3);
    for (kind, sx) in [("negative", -0.75), ("zero", 0.0)] {
        let v = Exhibit::load(&fixture(kind)).unwrap();
        assert!(v.can_export_static_glb());
        assert_eq!(local(&v, ids(&v)[1]).scale().x, sx);
    }
    let anim = Exhibit::load(include_bytes!(
        "../../../crates/tria-assets/fixtures/ribbon.glb"
    ))
    .unwrap();
    assert!(!anim.can_export_static_glb() && anim.motion.clips().next().is_some());
    let ids0 = nodes.map(|n| n.get());
    let ids1 = fresh_ids.map(|n| n.get());
    let ids2 = si.map(|n| n.get());
    let oracle = format!(
        r#"{{"schema":"tria-r95-native-imported-transform-reference-v1","rows":{:?},"ids":{:?},"freshIds":{:?},"singularIds":{:?},"viewport":[128,96],"original":{:?},"edited":{:?},"nativeReferenceOnly":true,"oneExistingHistoryCommand":true,"unrelatedEditsRetained":true,"cameraSlotRetained":true,"hiddenSingularWitness":true,"freshIdsExact":true}}"#,
        ROWS,
        ids0,
        ids1,
        ids2,
        promoted(original[1]),
        promoted(changed),
    );
    save(&out, "oracle.json", oracle.as_bytes());
    println!("R95_IMPORTED_TRANSFORM_CONTROL {oracle}");
}
