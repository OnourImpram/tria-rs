//! R87 test-only non-destructive local visibility manual native reference.
//! The existing SetVisibility command is an oracle, not the missing Studio action.
use super::*;

const NAMES: [&str; 4] = [
    "R87VisibilityRoot",
    "R87VisibilityBranch",
    "R87VisibilityMesh",
    "R87VisibilityPeer",
];
const RENAMED: &str = "R87VisibilityPeerEdited";
const ROWS: [&str; 18] = [
    "before",
    "hidden",
    "hidden-peer",
    "renamed",
    "shown",
    "undo-show",
    "undo-name",
    "undo-hide",
    "redo-hide",
    "redo-name",
    "redo-show",
    "root-before",
    "all-hidden",
    "root-restored",
    "nested-parent-hidden",
    "nested-child-hidden",
    "nested-parent-shown",
    "nested-restored",
];
const POS: [[f32; 3]; 6] = [
    [0.5, 0.0, 0.0],
    [-0.5, 0.0, 0.0],
    [0.0, 0.5, 0.0],
    [0.0, -0.5, 0.0],
    [0.0, 0.0, 0.5],
    [0.0, 0.0, -0.5],
];
const IND: [u16; 24] = [
    4, 0, 2, 4, 2, 1, 4, 1, 3, 4, 3, 0, 5, 2, 0, 5, 1, 2, 5, 3, 1, 5, 0, 3,
];
const STATIC_JSON: &str = r#"{"asset":{"version":"2.0","generator":"Tria R87 literal local visibility"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R87VisibilityRoot","children":[1,3]},{"name":"R87VisibilityBranch","children":[2]},{"name":"R87VisibilityMesh","mesh":0,"translation":[-0.75,0,0]},{"name":"R87VisibilityPeer","mesh":1,"translation":[0.75,0,0]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]}],"materials":[{"name":"R87Orange","pbrMetallicRoughness":{"baseColorFactor":[0.875,0.25,0.125,1],"metallicFactor":0,"roughnessFactor":1},"extensions":{"KHR_materials_unlit":{}}},{"name":"R87Blue","pbrMetallicRoughness":{"baseColorFactor":[0.125,0.5,0.875,1],"metallicFactor":0,"roughnessFactor":1},"extensions":{"KHR_materials_unlit":{}}}],"buffers":[{"byteLength":192}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":144,"byteLength":48,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":6,"type":"VEC3","min":[-0.5,-0.5,-0.5],"max":[0.5,0.5,0.5]},{"bufferView":1,"componentType":5126,"count":6,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":24,"type":"SCALAR"}]}"#;
const ANIMATED_JSON: &str = r#"{"asset":{"version":"2.0","generator":"Tria R87 literal local visibility"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R87VisibilityRoot","children":[1,3]},{"name":"R87VisibilityBranch","children":[2]},{"name":"R87VisibilityMesh","mesh":0,"translation":[-0.75,0,0]},{"name":"R87VisibilityPeer","mesh":1,"translation":[0.75,0,0]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]}],"materials":[{"name":"R87Orange","pbrMetallicRoughness":{"baseColorFactor":[0.875,0.25,0.125,1],"metallicFactor":0,"roughnessFactor":1},"extensions":{"KHR_materials_unlit":{}}},{"name":"R87Blue","pbrMetallicRoughness":{"baseColorFactor":[0.125,0.5,0.875,1],"metallicFactor":0,"roughnessFactor":1},"extensions":{"KHR_materials_unlit":{}}}],"buffers":[{"byteLength":224}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":144,"byteLength":48,"target":34963},{"buffer":0,"byteOffset":192,"byteLength":8},{"buffer":0,"byteOffset":200,"byteLength":24}],"accessors":[{"bufferView":0,"componentType":5126,"count":6,"type":"VEC3","min":[-0.5,-0.5,-0.5],"max":[0.5,0.5,0.5]},{"bufferView":1,"componentType":5126,"count":6,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":24,"type":"SCALAR"},{"bufferView":3,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]},{"bufferView":4,"componentType":5126,"count":2,"type":"VEC3"}],"animations":[{"name":"R87VisibilityAnimated","samplers":[{"input":3,"output":4,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":2,"path":"translation"}}]}]}"#;
fn fixture(animated: bool) -> Vec<u8> {
    let mut bin = Vec::new();
    for v in POS.into_iter().flatten() {
        bin.extend_from_slice(&v.to_le_bytes());
    }
    for v in POS.into_iter().flatten() {
        bin.extend_from_slice(&(v * 2.0).to_le_bytes());
    }
    for v in IND {
        bin.extend_from_slice(&v.to_le_bytes());
    }
    assert_eq!(bin.len(), 192);
    if animated {
        for v in [0.0_f32, 1.0, -0.75, 0.0, 0.0, -0.75, 0.25, 0.0] {
            bin.extend_from_slice(&v.to_le_bytes());
        }
    }
    let mut j = if animated {
        ANIMATED_JSON.as_bytes().to_vec()
    } else {
        STATIC_JSON.as_bytes().to_vec()
    };
    j.resize(j.len().next_multiple_of(4), b' ');
    let mut b = b"glTF".to_vec();
    for v in [
        2_u32,
        u32::try_from(28 + j.len() + bin.len()).unwrap(),
        u32::try_from(j.len()).unwrap(),
        0x4e4f534a,
    ] {
        b.extend_from_slice(&v.to_le_bytes());
    }
    b.extend_from_slice(&j);
    b.extend_from_slice(&u32::try_from(bin.len()).unwrap().to_le_bytes());
    b.extend_from_slice(&0x004e4942_u32.to_le_bytes());
    b.extend_from_slice(&bin);
    b
}
fn save(out: &Option<std::path::PathBuf>, n: &str, b: &[u8]) {
    if let Some(dir) = out {
        let p = dir.join(n);
        assert!(!p.exists());
        std::fs::write(p, b).unwrap();
    }
}
#[derive(Clone, Debug)]
struct Row {
    pixels: Vec<u8>,
    document: String,
    glb: Option<Vec<u8>>,
    tree: String,
}
impl Row {
    fn same_raw(&self, other: &Self) {
        assert_eq!(self.pixels, other.pixels);
        assert_eq!(self.document, other.document);
        assert_eq!(self.glb, other.glb);
        assert_eq!(self.tree, other.tree);
    }
}
fn ids(e: &Exhibit) -> [NodeId; 4] {
    let w = e.stage.scene.world_nodes().unwrap();
    assert_eq!(w.len(), 4);
    let ids = [w[0].id, w[1].id, w[2].id, w[3].id];
    assert!(ids[0].get() > 0 && ids.windows(2).all(|x| x[0].get() < x[1].get()));
    assert_eq!(
        [w[0].parent, w[1].parent, w[2].parent, w[3].parent],
        [None, Some(ids[0]), Some(ids[1]), Some(ids[0])]
    );
    ids
}
struct Oracle {
    nodes: [NodeId; 4],
    bindings: [Vec<tria::render::NodeBinding>; 4],
    counts: [usize; 3],
    base: Option<SceneDocument>,
    rows: Vec<&'static str>,
}
impl Oracle {
    fn new(e: &Exhibit) -> Self {
        let nodes = ids(e);
        Self {
            nodes,
            bindings: nodes.map(|n| e.stage.node_bindings(n).to_vec()),
            counts: [
                e.stage.meshes.len(),
                e.stage.materials.len(),
                e.stage.textures.len(),
            ],
            base: None,
            rows: Vec::new(),
        }
    }
    fn capture(
        &mut self,
        e: &mut Exhibit,
        out: &Option<std::path::PathBuf>,
        label: &'static str,
    ) -> Row {
        let nodes = self.nodes;
        assert_eq!(ids(e), nodes);
        assert!(!e.gizmo_visible && !e.gizmo.is_dragging());
        let local = nodes.map(|n| e.stage.scene.node(n).unwrap().is_visible());
        let effective = [
            local[0],
            local[0] && local[1],
            local[0] && local[1] && local[2],
            local[0] && local[3],
        ];
        let world = e.stage.scene.world_nodes().unwrap();
        assert_eq!(
            world.iter().map(|x| x.visible).collect::<Vec<_>>(),
            effective
        );
        for (i, n) in nodes.into_iter().enumerate() {
            assert_eq!(e.stage.node_bindings(n), self.bindings[i]);
            assert!(!e.history.is_tombstoned(n));
        }
        assert_eq!(
            [
                e.stage.meshes.len(),
                e.stage.materials.len(),
                e.stage.textures.len()
            ],
            self.counts
        );
        let binding_counts = self.bindings.each_ref().map(Vec::len);
        assert_eq!(binding_counts, [0, 0, 1, 1]);
        let (f, _) = e.frame_sized(128, 96, 0.0, 0.35, 0.2, 1.0, -0.28).unwrap();
        let mut draw_ids = f.draws.iter().map(|d| d.node.get()).collect::<Vec<_>>();
        draw_ids.sort_unstable();
        let expected = nodes
            .into_iter()
            .enumerate()
            .filter(|(i, _)| *i >= 2 && effective[*i])
            .map(|(_, n)| n.get())
            .collect::<Vec<_>>();
        assert_eq!(draw_ids, expected);
        assert!(f.debug_lines.is_empty());
        let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
        fb.render(&f).unwrap();
        let pixels = fb.rgba8().to_vec();
        assert_eq!(pixels.len(), 128 * 96 * 4);
        if !draw_ids.is_empty() {
            assert!(pixels.as_chunks::<4>().0.iter().any(|x| x != &pixels[..4]));
        }
        let document = e.export_scene_json().unwrap();
        let typed = SceneDocument::from_json(&document).unwrap();
        assert_eq!(typed.nodes.len(), 4);
        assert_eq!(
            typed.nodes.iter().map(|n| n.visible).collect::<Vec<_>>(),
            local
        );
        assert_eq!(
            typed.nodes.iter().map(|n| n.parent).collect::<Vec<_>>(),
            [None, Some(0), Some(1), Some(0)]
        );
        for (i, n) in typed.nodes.iter().enumerate() {
            assert_eq!(n.name, e.stage.scene.node(nodes[i]).unwrap().name());
            if i >= 2 {
                assert!(n.material.is_some() && (n.mesh.is_some() || n.primitive.is_some()));
            }
        }
        if let Some(before) = &self.base {
            let mut expected = before.clone();
            for (i, n) in expected.nodes.iter_mut().enumerate() {
                n.visible = local[i];
                n.name = e.stage.scene.node(nodes[i]).unwrap().name().to_owned();
            }
            assert_eq!(typed, expected);
        } else {
            self.base = Some(typed);
        }
        let glb = if draw_ids.is_empty() {
            assert!(!e.can_export_static_glb());
            assert!(e.export_static_glb().is_err());
            None
        } else {
            assert!(e.can_export_static_glb());
            let b = e.export_static_glb().unwrap();
            let a = tria_assets::load_glb(&b).unwrap();
            let mut names = nodes
                .into_iter()
                .enumerate()
                .filter(|(i, _)| effective[*i])
                .map(|(_, n)| e.stage.scene.node(n).unwrap().name())
                .collect::<Vec<_>>();
            names.push("sun");
            assert_eq!(
                a.nodes.iter().map(|n| n.name.as_str()).collect::<Vec<_>>(),
                names
            );
            assert_eq!(a.lights.len(), 1);
            Some(b)
        };
        let tree = e.scene_tree_json();
        let selected = e.chosen.map_or("null".to_owned(), |n| n.get().to_string());
        let meta = format!(
            r#"{{"ids":{:?},"local":{local:?},"effective":{effective:?},"bindingCounts":{binding_counts:?},"drawIds":{draw_ids:?},"selected":{selected},"undo":{},"redo":{},"noTombstones":true,"exactBindings":true,"exactResourceCounts":true}}"#,
            nodes.map(NodeId::get),
            e.history.undo_len(),
            e.history.redo_len()
        );
        save(out, &format!("{label}.rgba"), &pixels);
        save(out, &format!("{label}.json"), document.as_bytes());
        save(out, &format!("{label}.tree.json"), tree.as_bytes());
        save(out, &format!("{label}.meta.json"), meta.as_bytes());
        if let Some(b) = &glb {
            save(out, &format!("{label}.glb"), b);
        }
        self.rows.push(label);
        println!("R87_VISIBILITY_NATIVE {label}");
        Row {
            pixels,
            document,
            glb,
            tree,
        }
    }
}
fn select(e: &mut Exhibit, node: NodeId) {
    let expected = e.stage.scene.node(node).unwrap().name().to_owned();
    assert_eq!(e.select_hierarchy_node_raw(node.get()), expected);
    assert_eq!(e.chosen, Some(node));
}
fn visibility(e: &mut Exhibit, node: NodeId, after: bool) {
    assert_eq!(e.chosen, Some(node));
    let before = e.stage.scene.node(node).unwrap().is_visible();
    assert_ne!(before, after);
    let n = e.history.undo_len();
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetVisibility {
                node,
                before,
                after,
            },
        )
        .unwrap();
    assert_eq!(e.history.undo_len(), n + 1);
    assert_eq!(e.history.redo_len(), 0);
    assert_eq!(e.chosen, Some(node));
}
fn rename(e: &mut Exhibit, node: NodeId) {
    assert_eq!(e.chosen, Some(node));
    let before = e.stage.scene.node(node).unwrap().name().to_owned();
    assert_eq!(before, NAMES[3]);
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetName {
                node,
                before,
                after: RENAMED.to_owned(),
            },
        )
        .unwrap();
}
#[test]
fn r87_native_existing_visibility_and_history_reference() {
    let out = std::env::var_os("TRIA_R87_VISIBILITY_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    let glb = fixture(false);
    let animated = fixture(true);
    save(&out, "r87-local-visibility.glb", &glb);
    save(&out, "r87-local-visibility-animated.glb", &animated);
    let a = Exhibit::load(&animated).unwrap();
    assert!(!a.static_local_glb && a.motion.clips().count() == 1);
    let mut e = Exhibit::load(&glb).unwrap();
    assert!(e.static_local_glb && e.can_export_static_glb() && e.physics.is_none());
    let mut o = Oracle::new(&e);
    let [root, branch, child, peer] = o.nodes;
    select(&mut e, branch);
    let before = o.capture(&mut e, &out, "before");
    visibility(&mut e, branch, false);
    let hidden = o.capture(&mut e, &out, "hidden");
    assert_ne!(before.pixels, hidden.pixels);
    assert_ne!(before.glb, hidden.glb);
    select(&mut e, peer);
    let hidden_peer = o.capture(&mut e, &out, "hidden-peer");
    rename(&mut e, peer);
    let renamed = o.capture(&mut e, &out, "renamed");
    assert_eq!(hidden_peer.pixels, renamed.pixels);
    assert_ne!(hidden_peer.glb, renamed.glb);
    select(&mut e, branch);
    visibility(&mut e, branch, true);
    let shown = o.capture(&mut e, &out, "shown");
    assert_eq!(shown.pixels, before.pixels);
    assert_ne!(shown.glb, before.glb);
    assert!(e.undo().unwrap());
    let undo_show = o.capture(&mut e, &out, "undo-show");
    assert_eq!(undo_show.document, renamed.document);
    assert_eq!(undo_show.glb, renamed.glb);
    assert!(e.undo().unwrap());
    let undo_name = o.capture(&mut e, &out, "undo-name");
    undo_name.same_raw(&hidden);
    assert!(e.undo().unwrap());
    let undo_hide = o.capture(&mut e, &out, "undo-hide");
    undo_hide.same_raw(&before);
    assert!(!e.can_undo() && e.history.redo_len() == 3);
    assert!(e.redo().unwrap());
    let redo_hide = o.capture(&mut e, &out, "redo-hide");
    redo_hide.same_raw(&hidden);
    assert!(e.redo().unwrap());
    let redo_name = o.capture(&mut e, &out, "redo-name");
    redo_name.same_raw(&undo_show);
    assert!(e.redo().unwrap());
    let redo_show = o.capture(&mut e, &out, "redo-show");
    redo_show.same_raw(&shown);
    assert!(!e.can_redo() && e.history.undo_len() == 3);
    select(&mut e, root);
    let root_before = o.capture(&mut e, &out, "root-before");
    visibility(&mut e, root, false);
    let all_hidden = o.capture(&mut e, &out, "all-hidden");
    assert!(all_hidden.glb.is_none());
    assert_ne!(all_hidden.pixels, root_before.pixels);
    visibility(&mut e, root, true);
    let root_restored = o.capture(&mut e, &out, "root-restored");
    root_restored.same_raw(&root_before);
    select(&mut e, branch);
    visibility(&mut e, branch, false);
    select(&mut e, child);
    let nested_parent = o.capture(&mut e, &out, "nested-parent-hidden");
    visibility(&mut e, child, false);
    let nested_child = o.capture(&mut e, &out, "nested-child-hidden");
    assert_eq!(nested_parent.pixels, nested_child.pixels);
    assert_eq!(nested_parent.glb, nested_child.glb);
    assert_ne!(nested_parent.document, nested_child.document);
    select(&mut e, branch);
    visibility(&mut e, branch, true);
    let nested_shown = o.capture(&mut e, &out, "nested-parent-shown");
    assert_eq!(nested_shown.pixels, nested_child.pixels);
    assert_ne!(nested_shown.document, nested_child.document);
    select(&mut e, child);
    visibility(&mut e, child, true);
    let nested_restored = o.capture(&mut e, &out, "nested-restored");
    assert_eq!(nested_restored.document, shown.document);
    assert_eq!(nested_restored.glb, shown.glb);
    assert_eq!(o.rows, ROWS);
    // Separate existing soft-delete healthy control: detach/tombstone rather than a visibility flag,
    // and exact old undo restores all bindings. Not the selected visibility product action.
    let mut legacy = Exhibit::load(&glb).unwrap();
    let legacy_ids = ids(&legacy);
    assert!(legacy_ids[0].get() > peer.get());
    let original = legacy.stage.node_bindings(legacy_ids[2]).to_vec();
    assert_eq!(original.len(), 1);
    select(&mut legacy, legacy_ids[1]);
    assert!(legacy.delete_selected().unwrap());
    assert!(
        legacy.chosen.is_none()
            && legacy.history.is_tombstoned(legacy_ids[1])
            && legacy.history.is_tombstoned(legacy_ids[2])
    );
    assert!(legacy.stage.node_bindings(legacy_ids[2]).is_empty());
    assert!(legacy.undo().unwrap());
    assert_eq!(legacy.stage.node_bindings(legacy_ids[2]), original);
    assert!(!legacy.history.is_tombstoned(legacy_ids[2]));
    let oracle = format!(
        r#"{{"schema":"tria-r87-native-visibility-reference-v1","viewport":[128,96],"ids":{:?},"legacyIds":{:?},"rows":{:?},"nativeReferenceOnly":true,"exactBindingRetention":true,"oneCommandPerToggle":true,"laterRenameRetained":true,"allHiddenCanRestoreReference":true,"inheritedOwnVisibilityIndependent":true,"legacyDeleteDetachesAndUndoRestores":true}}"#,
        o.nodes.map(NodeId::get),
        legacy_ids.map(NodeId::get),
        ROWS
    );
    save(&out, "oracle.json", oracle.as_bytes());
    println!("R87_VISIBILITY_CONTROL {oracle}");
}
