//! R97 test-only native reference: the existing authoritative history, not a
//! fabricated observation of the prospective read-only history preview API.
use super::*;

const POS: [[f32; 3]; 3] = [[-0.375, -0.375, 0.0], [0.375, -0.375, 0.0], [0.0, 0.5, 0.0]];
const NAMES: [&str; 2] = ["R97Left", "R97Right"];
const RENAMED: &str = "R97LeftEdited";
const JSON: &str = r#"{"asset":{"version":"2.0","generator":"Tria R97 authored history preview fixture"},"scene":0,"scenes":[{"nodes":[0,1]}],"nodes":[{"name":"R97Left","mesh":0,"translation":[-0.625,0,0]},{"name":"R97Right","mesh":1,"translation":[0.625,0,0]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]}],"materials":[{"name":"R97LeftStandard","pbrMetallicRoughness":{"baseColorFactor":[0.75,0.25,0.125,1],"metallicFactor":0,"roughnessFactor":0.5},"doubleSided":false},{"name":"R97RightStandard","pbrMetallicRoughness":{"baseColorFactor":[0.125,0.25,0.75,1],"metallicFactor":0,"roughnessFactor":0.5},"doubleSided":false}],"buffers":[{"byteLength":78}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":6,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.375,-0.375,0],"max":[0.375,0.5,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"}]}"#;

fn wire() -> Vec<u8> {
    let mut bin = Vec::new();
    for p in POS.into_iter().flatten() {
        bin.extend_from_slice(&p.to_le_bytes());
    }
    for _ in 0..3 {
        for n in [0.0_f32, 0.0, 1.0] {
            bin.extend_from_slice(&n.to_le_bytes());
        }
    }
    for i in [0_u16, 1, 2] {
        bin.extend_from_slice(&i.to_le_bytes());
    }
    assert_eq!(bin.len(), 78);
    bin.resize(80, 0);
    let mut j = JSON.as_bytes().to_vec();
    j.resize(j.len().next_multiple_of(4), b' ');
    let mut glb = b"glTF".to_vec();
    for n in [
        2_u32,
        u32::try_from(28 + j.len() + bin.len()).unwrap(),
        u32::try_from(j.len()).unwrap(),
        0x4e4f534a,
    ] {
        glb.extend_from_slice(&n.to_le_bytes());
    }
    glb.extend_from_slice(&j);
    for n in [u32::try_from(bin.len()).unwrap(), 0x004e4942_u32] {
        glb.extend_from_slice(&n.to_le_bytes());
    }
    glb.extend_from_slice(&bin);
    assert_eq!(glb.len(), 1312);
    glb
}

fn save(out: &Option<std::path::PathBuf>, name: &str, b: &[u8]) {
    if let Some(dir) = out {
        let p = dir.join(name);
        assert!(!p.exists());
        std::fs::write(p, b).unwrap();
    }
}

#[derive(Debug, PartialEq)]
struct Snapshot {
    pixels: Vec<u8>,
    doc: String,
    tree: String,
    glb: Vec<u8>,
}

fn shot(
    e: &mut Exhibit,
    out: &Option<std::path::PathBuf>,
    label: &str,
    counts: (usize, usize),
    draws: usize,
) -> Snapshot {
    let before = (e.history.undo_len(), e.history.redo_len());
    assert_eq!(before, counts);
    assert_eq!((e.can_undo(), e.can_redo()), (counts.0 != 0, counts.1 != 0));
    assert!(!e.gizmo_visible && !e.gizmo.is_dragging());
    let chosen = e.chosen;
    let (f, _) = e.frame_sized(128, 96, 0.0, 0.45, 0.24, 1.0, -0.28).unwrap();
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
    assert_eq!(before, (e.history.undo_len(), e.history.redo_len()));
    assert_eq!(chosen, e.chosen);
    for (ext, bytes) in [
        ("rgba", pixels.as_slice()),
        ("json", doc.as_bytes()),
        ("tree.json", tree.as_bytes()),
        ("glb", glb.as_slice()),
    ] {
        save(out, &format!("{label}.{ext}"), bytes);
    }
    println!("R97_HISTORY_NATIVE {label} {} {}", counts.0, counts.1);
    Snapshot {
        pixels,
        doc,
        tree,
        glb,
    }
}
fn choose(e: &mut Exhibit, id: NodeId, name: &str) {
    assert_eq!(e.select_hierarchy_node_raw(id.get()), name);
    assert_eq!(e.chosen, Some(id));
}
fn translate(e: &mut Exhibit, node: NodeId, x: f32) {
    let before = *e.stage.scene.node(node).unwrap().transform();
    let mut after = before;
    after.set_translation(Vec3::new(x, 0.0, 0.0));
    assert_ne!(before, after);
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetTransform {
                node,
                before,
                after,
                transaction_id: None,
            },
        )
        .unwrap();
}
fn rename(e: &mut Exhibit, node: NodeId, after: &str) {
    let before = e.stage.scene.node(node).unwrap().name().to_owned();
    assert_ne!(before, after);
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetName {
                node,
                before,
                after: after.to_owned(),
            },
        )
        .unwrap();
}
fn ids(e: &Exhibit) -> [NodeId; 2] {
    let nodes = e.stage.scene.world_nodes().unwrap();
    assert_eq!(nodes.len(), 2);
    assert!(nodes.iter().all(|n| n.parent.is_none() && n.visible));
    assert_eq!(
        nodes
            .iter()
            .map(|n| e.stage.scene.node(n.id).unwrap().name().to_owned())
            .collect::<Vec<_>>(),
        NAMES.map(str::to_owned).to_vec()
    );
    let ids = [nodes[0].id, nodes[1].id];
    assert!(ids[0].get() > 0 && ids[1].get() > ids[0].get());
    ids
}

#[test]
fn r97_native_existing_history_reference_exact_scene_and_undo_redo() {
    let output = std::env::var_os("TRIA_R97_STUDIO_NATIVE_EVIDENCE").map(std::path::PathBuf::from);
    if let Some(d) = &output {
        assert!(d.is_dir());
    }
    let data = wire();
    save(&output, "authored.glb", &data);
    let mut e = Exhibit::load_local(&data, None).unwrap();
    e.gizmo_visible = false;
    let [left, right] = ids(&e);
    choose(&mut e, left, NAMES[0]);
    let initial = shot(&mut e, &output, "initial", (0, 0), 2);
    translate(&mut e, left, -0.375);
    let translated = shot(&mut e, &output, "translated", (1, 0), 2);
    assert_ne!(initial.pixels, translated.pixels);
    assert_ne!(initial.glb, translated.glb);
    rename(&mut e, left, RENAMED);
    let named = shot(&mut e, &output, "named", (2, 0), 2);
    assert_eq!(translated.pixels, named.pixels);
    assert_ne!(translated.doc, named.doc);
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetVisibility {
                node: right,
                before: true,
                after: false,
            },
        )
        .unwrap();
    let hidden = shot(&mut e, &output, "hidden", (3, 0), 1);
    assert_ne!(named.pixels, hidden.pixels);
    let handle = e.stage.node_bindings(left)[0].material;
    let before = e.stage.materials.get(handle).unwrap().as_ref().clone();
    let mut after = before.clone();
    assert_eq!(before.roughness, 0.5);
    assert!(!before.double_sided);
    after.roughness = 0.75;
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
    let material = shot(&mut e, &output, "material", (4, 0), 1);
    assert_ne!(hidden.doc, material.doc);
    assert_ne!(hidden.glb, material.glb);
    assert!(e.undo().unwrap());
    assert_eq!(shot(&mut e, &output, "undo-material", (3, 1), 1), hidden);
    assert!(e.undo().unwrap());
    assert_eq!(shot(&mut e, &output, "undo-visibility", (2, 2), 2), named);
    assert!(e.redo().unwrap());
    assert_eq!(shot(&mut e, &output, "redo-visibility", (3, 1), 1), hidden);
    assert!(e.undo().unwrap());
    assert_eq!(
        shot(&mut e, &output, "undo-before-branch", (2, 2), 2),
        named
    );
    // Passive history reads, view, and exports cannot consume the redo branch.
    assert_eq!(shot(&mut e, &output, "read-only", (2, 2), 2), named);
    translate(&mut e, left, -0.25);
    let branch = shot(&mut e, &output, "branch", (3, 0), 2);
    assert!(!e.redo().unwrap());
    assert_eq!(shot(&mut e, &output, "empty-redo", (3, 0), 2), branch);
    assert!(e.delete_selected().unwrap());
    assert!(e.history.is_tombstoned(left));
    let deleted = shot(&mut e, &output, "tombstone", (4, 0), 1);
    assert!(e.undo().unwrap());
    choose(&mut e, left, RENAMED);
    assert_eq!(shot(&mut e, &output, "undo-tombstone", (3, 1), 2), branch);
    assert!(e.undo().unwrap());
    assert_eq!(shot(&mut e, &output, "undo-branch", (2, 2), 2), named);
    assert!(e.undo().unwrap());
    assert_eq!(shot(&mut e, &output, "undo-name", (1, 3), 2), translated);
    assert!(e.undo().unwrap());
    assert_eq!(shot(&mut e, &output, "undo-all", (0, 4), 2), initial);
    assert!(!e.undo().unwrap());
    assert_eq!(shot(&mut e, &output, "empty-undo", (0, 4), 2), initial);
    assert!(e.redo().unwrap());
    assert_eq!(
        shot(&mut e, &output, "redo-translate", (1, 3), 2),
        translated
    );
    assert!(e.redo().unwrap());
    assert_eq!(shot(&mut e, &output, "redo-name", (2, 2), 2), named);
    assert!(e.redo().unwrap());
    assert_eq!(shot(&mut e, &output, "redo-branch", (3, 1), 2), branch);
    assert!(e.redo().unwrap());
    assert!(e.history.is_tombstoned(left));
    e.clear_hierarchy_selection();
    assert_eq!(shot(&mut e, &output, "redo-tombstone", (4, 0), 1), deleted);
    let mut fresh = Exhibit::load_local(&data, None).unwrap();
    fresh.gizmo_visible = false;
    let next = ids(&fresh);
    assert!(next[0].get() > right.get());
    choose(&mut fresh, next[0], NAMES[0]);
    let f = shot(&mut fresh, &output, "fresh", (0, 0), 2);
    assert_eq!(f.pixels, initial.pixels);
    assert_eq!(f.doc, initial.doc);
    assert_eq!(f.glb, initial.glb);
    println!(
        "R97_HISTORY_NATIVE_IDS {} {} {} {}",
        left.get(),
        right.get(),
        next[0].get(),
        next[1].get()
    );
}

#[test]
fn r97_native_existing_history_cap_batch_coalescing_and_failures() {
    let mut e = Exhibit::load_local(&wire(), None).unwrap();
    let [left, right] = ids(&e);
    let mut h = EditHistory::with_max_depth(2);
    let t0 = *e.stage.scene.node(left).unwrap().transform();
    let mut t1 = t0;
    t1.set_translation(Vec3::new(-0.375, 0.0, 0.0));
    let mut t2 = t0;
    t2.set_translation(Vec3::new(-0.25, 0.0, 0.0));
    let tx = h.begin_transaction();
    for (before, after) in [(t0, t1), (t1, t2)] {
        h.execute(
            &mut e.stage,
            EditCommand::SetTransform {
                node: left,
                before,
                after,
                transaction_id: Some(tx),
            },
        )
        .unwrap();
    }
    assert_eq!((h.undo_len(), h.redo_len()), (1, 0));
    let foreign = Exhibit::load_local(&wire(), None).unwrap();
    let foreign_id = ids(&foreign)[0];
    assert!(
        h.execute(
            &mut e.stage,
            EditCommand::SetName {
                node: foreign_id,
                before: "ignored".into(),
                after: "impossible".into()
            }
        )
        .is_err()
    );
    assert_eq!((h.undo_len(), h.redo_len()), (1, 0));
    h.execute(
        &mut e.stage,
        EditCommand::Batch {
            label: "Private batch label must not be a preview string".into(),
            commands: vec![
                EditCommand::SetName {
                    node: left,
                    before: NAMES[0].into(),
                    after: RENAMED.into(),
                },
                EditCommand::SetVisibility {
                    node: right,
                    before: true,
                    after: false,
                },
            ],
        },
    )
    .unwrap();
    assert_eq!((h.undo_len(), h.redo_len()), (2, 0));
    h.execute(
        &mut e.stage,
        EditCommand::SetName {
            node: left,
            before: RENAMED.into(),
            after: "R97Newest".into(),
        },
    )
    .unwrap();
    assert_eq!(h.undo_len(), 2);
    assert!(h.undo(&mut e.stage).unwrap());
    assert_eq!((h.undo_len(), h.redo_len()), (1, 1));
    assert!(h.undo(&mut e.stage).unwrap());
    assert_eq!((h.undo_len(), h.redo_len()), (0, 2));
    assert!(!h.undo(&mut e.stage).unwrap());
    assert_eq!(*e.stage.scene.node(left).unwrap().transform(), t2);
    assert!(h.redo(&mut e.stage).unwrap());
    assert!(h.redo(&mut e.stage).unwrap());
    assert!(!h.redo(&mut e.stage).unwrap());
    assert_eq!((h.undo_len(), h.redo_len()), (2, 0));
    h.clear();
    assert_eq!((h.undo_len(), h.redo_len()), (0, 0));
    println!("R97_HISTORY_NATIVE_CAP coalesced=1 batch=1 cap=2 rejected=1 reset=0");
}
