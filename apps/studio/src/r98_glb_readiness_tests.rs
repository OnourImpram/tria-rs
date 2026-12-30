//! Frozen R98 old-compatible native GLB readiness reference.
//! The current bool and writer are observed, not a fabricated prospective API.
use super::*;

const STATIC_JSON: &str = r#"{"asset":{"version":"2.0","generator":"Tria R98 independently authored readiness fixture"},"scene":0,"scenes":[{"nodes":[0,1]}],"nodes":[{"name":"R98Left","mesh":0,"translation":[-0.625,0,0]},{"name":"R98Right","mesh":1,"translation":[0.625,0,0]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]}],"materials":[{"name":"R98LeftStandard","pbrMetallicRoughness":{"baseColorFactor":[0.75,0.25,0.125,1],"metallicFactor":0,"roughnessFactor":0.5},"doubleSided":false},{"name":"R98RightStandard","pbrMetallicRoughness":{"baseColorFactor":[0.125,0.25,0.75,1],"metallicFactor":0,"roughnessFactor":0.5},"doubleSided":false}],"buffers":[{"byteLength":78}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":6,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.375,-0.375,0],"max":[0.375,0.5,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"}]}"#;
const ANIMATED_JSON: &str = r#"{"asset":{"version":"2.0","generator":"Tria R98 independently authored animated denial fixture"},"scene":0,"scenes":[{"nodes":[0,1]}],"nodes":[{"name":"R98Left","mesh":0,"translation":[-0.625,0,0]},{"name":"R98Right","mesh":1,"translation":[0.625,0,0]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]}],"materials":[{"name":"R98LeftStandard","pbrMetallicRoughness":{"baseColorFactor":[0.75,0.25,0.125,1],"metallicFactor":0,"roughnessFactor":0.5},"doubleSided":false},{"name":"R98RightStandard","pbrMetallicRoughness":{"baseColorFactor":[0.125,0.25,0.75,1],"metallicFactor":0,"roughnessFactor":0.5},"doubleSided":false}],"buffers":[{"byteLength":112}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":6,"target":34963},{"buffer":0,"byteOffset":80,"byteLength":8},{"buffer":0,"byteOffset":88,"byteLength":24}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.375,-0.375,0],"max":[0.375,0.5,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"},{"bufferView":3,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]},{"bufferView":4,"componentType":5126,"count":2,"type":"VEC3"}],"animations":[{"name":"R98ActualClip","samplers":[{"input":3,"output":4,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":0,"path":"translation"}}]}]}"#;
const PAIRED_JSON: &str = r#"{"asset":{"version":"2.0","generator":"Tria R98 independently authored paired denial fixture"},"scene":0,"scenes":[{"nodes":[0,1]}],"nodes":[{"name":"R98Left","mesh":0,"translation":[-0.625,0,0]},{"name":"R98Right","mesh":1,"translation":[0.625,0,0]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]}],"materials":[{"name":"R98LeftStandard","pbrMetallicRoughness":{"baseColorFactor":[0.75,0.25,0.125,1],"metallicFactor":0,"roughnessFactor":0.5},"doubleSided":false},{"name":"R98RightStandard","pbrMetallicRoughness":{"baseColorFactor":[0.125,0.25,0.75,1],"metallicFactor":0,"roughnessFactor":0.5},"doubleSided":false}],"buffers":[{"byteLength":78,"uri":"R98Geometry.bin"}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":6,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.375,-0.375,0],"max":[0.375,0.5,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"}]}"#;
const LEGACY_DENIAL: &str = "Open a supported local static triangle-mesh GLB with visible meshes.";
const NAMES: [&str; 2] = ["R98Left", "R98Right"];

fn bin() -> Vec<u8> {
    let mut b = Vec::new();
    for v in [-0.375_f32, -0.375, 0.0, 0.375, -0.375, 0.0, 0.0, 0.5, 0.0] {
        b.extend_from_slice(&v.to_le_bytes());
    }
    for _ in 0..3 {
        for v in [0.0_f32, 0.0, 1.0] {
            b.extend_from_slice(&v.to_le_bytes());
        }
    }
    for v in [0_u16, 1, 2] {
        b.extend_from_slice(&v.to_le_bytes());
    }
    assert_eq!(b.len(), 78);
    b
}

fn wire(animated: bool) -> Vec<u8> {
    let mut b = bin();
    b.resize(80, 0);
    if animated {
        for v in [0.0_f32, 1.0, -0.625, 0.0, 0.0, -0.25, 0.0, 0.0] {
            b.extend_from_slice(&v.to_le_bytes());
        }
        assert_eq!(b.len(), 112);
    }
    let mut j = (if animated { ANIMATED_JSON } else { STATIC_JSON })
        .as_bytes()
        .to_vec();
    j.resize(j.len().next_multiple_of(4), b' ');
    let mut out = b"glTF".to_vec();
    for v in [
        2_u32,
        u32::try_from(28 + j.len() + b.len()).unwrap(),
        u32::try_from(j.len()).unwrap(),
        0x4e4f534a,
    ] {
        out.extend_from_slice(&v.to_le_bytes());
    }
    out.extend_from_slice(&j);
    for v in [u32::try_from(b.len()).unwrap(), 0x004e4942] {
        out.extend_from_slice(&v.to_le_bytes());
    }
    out.extend_from_slice(&b);
    assert_eq!(out.len(), if animated { 1764 } else { 1320 });
    out
}

fn output() -> Option<std::path::PathBuf> {
    let out = std::env::var_os("TRIA_R98_STUDIO_NATIVE_EVIDENCE").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(dir.is_dir());
    }
    out
}

fn save(out: &Option<std::path::PathBuf>, name: &str, bytes: &[u8]) {
    if let Some(dir) = out {
        let p = dir.join(name);
        assert!(!p.exists());
        std::fs::write(p, bytes).unwrap();
    }
}

fn static_scene() -> Exhibit {
    let e = Exhibit::load_local(&wire(false), None).unwrap();
    assert!(e.static_local_glb);
    e
}

fn paired_scene() -> Exhibit {
    let e = Exhibit::load_local(PAIRED_JSON.as_bytes(), Some(("R98Geometry.bin", &bin()))).unwrap();
    assert!(!e.static_local_glb && e.clips_json() == "[]");
    e
}

fn ids(e: &Exhibit) -> [NodeId; 2] {
    let nodes = e.stage.scene.world_nodes().unwrap();
    assert_eq!(nodes.len(), 2);
    assert!(nodes.iter().all(|n| n.parent.is_none() && n.visible));
    let out = [nodes[0].id, nodes[1].id];
    assert!(out[0].get() > 0 && out[1].get() > out[0].get());
    for (id, name) in out.into_iter().zip(NAMES) {
        assert_eq!(e.stage.scene.node(id).unwrap().name(), name);
        assert_eq!(e.stage.node_bindings(id).len(), 1);
    }
    let one = e.stage.node_bindings(out[0])[0];
    let two = e.stage.node_bindings(out[1])[0];
    assert_ne!(one.mesh, two.mesh);
    assert_ne!(one.material, two.material);
    out
}

fn empty_mesh(e: &mut Exhibit, node: NodeId) {
    let h = e.stage.node_bindings(node)[0].mesh;
    assert!(
        e.stage
            .meshes
            .replace(h, MeshData::from_vertices(Vec::new(), Vec::new()).unwrap())
            .is_some()
    );
    assert!(e.stage.meshes.get(h).unwrap().indices().is_empty());
}
fn stale_mesh(e: &mut Exhibit, node: NodeId) {
    let h = e.stage.node_bindings(node)[0].mesh;
    assert!(e.stage.meshes.remove(h).is_some());
    assert!(e.stage.meshes.get(h).is_none());
}
fn stale_material(e: &mut Exhibit, node: NodeId) {
    let h = e.stage.node_bindings(node)[0].material;
    assert!(e.stage.materials.remove(h).is_some());
    assert!(e.stage.materials.get(h).is_none());
}
fn unsupported_material(e: &mut Exhibit, node: NodeId) {
    let h = e.stage.node_bindings(node)[0].material;
    let mut material = e.stage.materials.get(h).unwrap().as_ref().clone();
    material.shading_model = ShadingModel::Normal;
    assert!(e.stage.materials.replace(h, material).is_some());
}
fn append_hidden_overflow(e: &mut Exhibit) {
    // Both authored local transforms are finite. The hidden child's complete
    // world transform overflows; visibility must NOT short-circuit traversal.
    let scale = Vec3::new(2.0_f32.powi(100), 1.0, 1.0);
    let mut root = Node::new("R98HiddenOverflowRoot");
    root.transform_mut().set_scale(scale);
    root.set_visible(false);
    assert!(root.transform().matrix().unwrap().is_finite());
    let root = e.stage.scene.add_root(root).unwrap();
    let mut child = Node::new("R98HiddenOverflowChild");
    child.transform_mut().set_scale(scale);
    assert!(child.transform().matrix().unwrap().is_finite());
    let child = e.stage.scene.add_child(root, child).unwrap();
    assert!(!e.stage.scene.node(root).unwrap().is_visible());
    assert!(e.stage.scene.node(child).unwrap().is_visible());
    assert!(e.stage.scene.world_nodes().is_err());
}

// Both old and later desired assertions consume this exact frozen ordered
// constructor, with safely induced native-only invalid states. No fake user route.
pub(super) fn for_readiness_cases(mut visit: impl FnMut(&str, &mut Exhibit, &str)) {
    let mut e = Exhibit::new(0).unwrap();
    assert!(!e.static_local_glb);
    visit("builtin", &mut e, "unsupported_source");
    let mut e = Exhibit::load_local(&wire(true), None).unwrap();
    assert!(!e.static_local_glb && e.clips_json().contains("R98ActualClip"));
    visit("animated", &mut e, "unsupported_source");
    let mut e = paired_scene();
    let _ = ids(&e);
    visit("paired", &mut e, "unsupported_source");

    let mut e = static_scene();
    let [left, right] = ids(&e);
    visit("static", &mut e, "ready");
    hide(&mut e, right, true, false);
    visit("one-hidden", &mut e, "ready");
    hide(&mut e, left, true, false);
    visit("last-hidden", &mut e, "no_visible_meshes");
    assert!(e.undo().unwrap());
    visit("undo-last-hidden", &mut e, "ready");
    assert!(e.undo().unwrap());
    e.stage.layer_mask = 0;
    visit("all-layer-filtered", &mut e, "no_visible_meshes");

    let mut e = static_scene();
    let [left, right] = ids(&e);
    let mut rb = e.stage.node_bindings(right).to_vec();
    rb[0].layer_mask = 2;
    e.stage.restore_node_bindings(right, rb).unwrap();
    e.stage.layer_mask = 1;
    assert_ne!(
        e.stage.node_bindings(left)[0].layer_mask & e.stage.layer_mask,
        0
    );
    assert_eq!(
        e.stage.node_bindings(right)[0].layer_mask & e.stage.layer_mask,
        0
    );
    visit("active-layer-ready", &mut e, "ready");
    stale_mesh(&mut e, right);
    visit("layer-filtered-stale", &mut e, "ready");

    let mut e = static_scene();
    let [_, right] = ids(&e);
    let mut parent = Node::new("R98HiddenParent");
    parent.set_visible(false);
    let parent = e.stage.scene.add_root(parent).unwrap();
    e.stage.scene.reparent(right, Some(parent)).unwrap();
    assert!(e.stage.scene.node(right).unwrap().is_visible());
    assert!(
        !e.stage
            .scene
            .world_nodes()
            .unwrap()
            .iter()
            .find(|n| n.id == right)
            .unwrap()
            .visible
    );
    stale_mesh(&mut e, right);
    visit("inherited-hidden-stale", &mut e, "ready");

    let mut e = static_scene();
    let [left, right] = ids(&e);
    empty_mesh(&mut e, left);
    visit("empty-first-ready", &mut e, "ready");
    empty_mesh(&mut e, right);
    visit("all-empty", &mut e, "no_visible_meshes");

    let mut e = static_scene();
    let [_, right] = ids(&e);
    stale_mesh(&mut e, right);
    visit("stale-mesh-after-ready", &mut e, "missing_binding");

    let mut e = static_scene();
    let [left, _] = ids(&e);
    stale_material(&mut e, left);
    visit("stale-material", &mut e, "missing_binding");

    let mut e = static_scene();
    let [left, _] = ids(&e);
    empty_mesh(&mut e, left);
    stale_material(&mut e, left);
    visit("empty-missing-material", &mut e, "missing_binding");

    let mut e = static_scene();
    let [_, right] = ids(&e);
    unsupported_material(&mut e, right);
    visit(
        "unsupported-material-after-ready",
        &mut e,
        "unsupported_draw",
    );

    let mut e = static_scene();
    let [left, _] = ids(&e);
    let mesh = MeshData::from_points(
        vec![Vertex {
            position: Vec3::ZERO,
            normal: Vec3::Z,
            uv: [0.0, 0.0],
        }],
        vec![0],
    )
    .unwrap();
    let h = e.stage.node_bindings(left)[0].mesh;
    assert!(e.stage.meshes.replace(h, mesh).is_some());
    visit("unsupported-topology", &mut e, "unsupported_draw");

    let mut e = static_scene();
    let [left, right] = ids(&e);
    stale_mesh(&mut e, left);
    unsupported_material(&mut e, right);
    visit(
        "missing-first-unsupported-second",
        &mut e,
        "missing_binding",
    );

    let mut e = static_scene();
    let [left, right] = ids(&e);
    unsupported_material(&mut e, left);
    stale_mesh(&mut e, right);
    visit(
        "unsupported-first-missing-second",
        &mut e,
        "unsupported_draw",
    );

    let mut e = static_scene();
    let _ = ids(&e);
    append_hidden_overflow(&mut e);
    visit("invalid-hidden-after-ready", &mut e, "invalid_hierarchy");

    let mut e = static_scene();
    let [left, right] = ids(&e);
    stale_mesh(&mut e, left);
    unsupported_material(&mut e, right);
    append_hidden_overflow(&mut e);
    visit("hierarchy-before-binding", &mut e, "invalid_hierarchy");

    let mut e = paired_scene();
    append_hidden_overflow(&mut e);
    visit("source-before-hierarchy", &mut e, "unsupported_source");
}

pub(super) fn assert_readonly_case(e: &mut Exhibit, expected: &str, read: impl FnOnce(&Exhibit)) {
    let before = (
        e.stage.scene.revision(),
        e.stage.meshes.len(),
        e.stage.materials.len(),
        e.stage.layer_mask,
        e.static_local_glb,
        e.chosen,
        e.history.undo_len(),
        e.history.redo_len(),
        e.settings,
        e.last_time,
    );
    read(e);
    assert_eq!(e.can_export_static_glb(), expected == "ready");
    let after = (
        e.stage.scene.revision(),
        e.stage.meshes.len(),
        e.stage.materials.len(),
        e.stage.layer_mask,
        e.static_local_glb,
        e.chosen,
        e.history.undo_len(),
        e.history.redo_len(),
        e.settings,
        e.last_time,
    );
    assert_eq!(before, after);
}

#[test]
fn r98_native_existing_ordered_readiness_reference() {
    let out = output();
    for (name, data) in [
        ("authored-static.glb", wire(false)),
        ("authored-animated.glb", wire(true)),
        ("authored-paired.gltf", PAIRED_JSON.as_bytes().to_vec()),
        ("authored-companion.bin", bin()),
    ] {
        save(&out, name, &data);
    }

    for_readiness_cases(|name, e, expected| {
        let world = e.stage.scene.world_nodes().is_ok();
        let source = e.static_local_glb;
        let before = (
            e.stage.scene.revision(),
            e.stage.meshes.len(),
            e.stage.materials.len(),
            e.history.undo_len(),
            e.history.redo_len(),
            e.chosen,
        );
        assert_readonly_case(e, expected, |e| {
            for _ in 0..4 {
                assert_eq!(e.can_export_static_glb(), expected == "ready");
            }
        });
        let result = e.export_static_glb();
        if expected == "ready" {
            let bytes = result.unwrap();
            assert_eq!(
                bytes,
                tria::export::GlbExport::new(&e.stage).to_bytes().unwrap()
            );
            assert_eq!(&bytes[..4], b"glTF");
            assert_eq!(bytes, e.export_static_glb().unwrap());
            save(&out, &format!("case-{name}.glb"), &bytes);
        } else {
            assert_eq!(result.unwrap_err().to_string(), LEGACY_DENIAL);
        }
        assert_eq!(
            before,
            (
                e.stage.scene.revision(),
                e.stage.meshes.len(),
                e.stage.materials.len(),
                e.history.undo_len(),
                e.history.redo_len(),
                e.chosen
            )
        );
        println!(
            "R98_GLB_NATIVE_CASE {name} {expected} source={source} world={world} ready={}",
            e.can_export_static_glb()
        );
    });
}

#[derive(Debug, PartialEq)]
struct Shot {
    pixels: Vec<u8>,
    document: String,
    tree: String,
    glb: Option<Vec<u8>>,
}

fn shot(
    e: &mut Exhibit,
    out: &Option<std::path::PathBuf>,
    name: &str,
    counts: (usize, usize),
    draws: usize,
) -> Shot {
    assert_eq!((e.history.undo_len(), e.history.redo_len()), counts);
    assert_eq!((e.can_undo(), e.can_redo()), (counts.0 != 0, counts.1 != 0));
    assert!(!e.gizmo_visible && !e.gizmo.is_dragging());
    let selected = e.chosen;
    let (frame, _) = e.frame_sized(128, 96, 0.0, 0.45, 0.24, 1.0, -0.28).unwrap();
    assert_eq!(frame.draws.len(), draws);
    let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
    fb.render(&frame).unwrap();
    let pixels = fb.rgba8().to_vec();
    assert_eq!(pixels.len(), 128 * 96 * 4);
    if draws != 0 {
        assert!(pixels.as_chunks::<4>().0.iter().any(|p| p != &pixels[..4]));
    }
    let document = e.export_scene_json().unwrap();
    let tree = format!(
        r#"{{"tree":{},"parents":{}}}"#,
        e.scene_tree_json(),
        e.scene_tree_parents_json()
    );
    let ready = draws != 0;
    assert_eq!(e.can_export_static_glb(), ready);
    let glb = if ready {
        let bytes = e.export_static_glb().unwrap();
        assert_eq!(bytes, e.export_static_glb().unwrap());
        Some(bytes)
    } else {
        assert_eq!(
            e.export_static_glb().unwrap_err().to_string(),
            LEGACY_DENIAL
        );
        None
    };
    assert_eq!(e.chosen, selected);
    assert_eq!((e.history.undo_len(), e.history.redo_len()), counts);
    for (ext, bytes) in [
        ("rgba", pixels.as_slice()),
        ("json", document.as_bytes()),
        ("tree.json", tree.as_bytes()),
    ] {
        save(out, &format!("{name}.{ext}"), bytes);
    }
    if let Some(bytes) = &glb {
        save(out, &format!("{name}.glb"), bytes);
    }
    println!(
        "R98_GLB_NATIVE_SHOT {name} {} {} {draws} {ready}",
        counts.0, counts.1
    );
    Shot {
        pixels,
        document,
        tree,
        glb,
    }
}

fn hide(e: &mut Exhibit, node: NodeId, before: bool, after: bool) {
    assert_eq!(e.stage.scene.node(node).unwrap().is_visible(), before);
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
    assert_eq!(e.stage.scene.node(node).unwrap().is_visible(), after);
}

#[test]
fn r98_native_existing_visibility_writer_reference() {
    let out = output();
    let mut e = static_scene();
    let [left, right] = ids(&e);
    e.gizmo_visible = false;
    assert_eq!(e.select_hierarchy_node_raw(left.get()), NAMES[0]);
    let initial = shot(&mut e, &out, "initial", (0, 0), 2);
    hide(&mut e, right, true, false);
    let one = shot(&mut e, &out, "right-hidden", (1, 0), 1);
    assert_ne!(one.pixels, initial.pixels);
    assert_ne!(one.glb, initial.glb);
    hide(&mut e, left, true, false);
    let none = shot(&mut e, &out, "all-hidden", (2, 0), 0);
    assert_ne!(none.pixels, one.pixels);
    assert!(none.glb.is_none());
    assert!(e.undo().unwrap());
    assert_eq!(shot(&mut e, &out, "undo-last", (1, 1), 1), one);
    assert!(e.undo().unwrap());
    assert_eq!(shot(&mut e, &out, "undo-first", (0, 2), 2), initial);
    assert!(e.redo().unwrap());
    assert_eq!(shot(&mut e, &out, "redo-first", (1, 1), 1), one);
    assert!(e.redo().unwrap());
    assert_eq!(shot(&mut e, &out, "redo-last", (2, 0), 0), none);
    hide(&mut e, left, false, true);
    assert_eq!(shot(&mut e, &out, "shown", (3, 0), 1), one);
    let mut fresh = static_scene();
    let [fl, fr] = ids(&fresh);
    assert!(fl.get() > right.get() && fr.get() > fl.get());
    assert_eq!(fresh.select_hierarchy_node_raw(fl.get()), NAMES[0]);
    let final_shot = shot(&mut fresh, &out, "fresh", (0, 0), 2);
    assert_eq!(final_shot.pixels, initial.pixels);
    assert_eq!(final_shot.document, initial.document);
    assert_eq!(final_shot.glb, initial.glb);
    assert_ne!(final_shot.tree, initial.tree);
    println!(
        "R98_GLB_NATIVE_IDS {} {} {} {}",
        left.get(),
        right.get(),
        fl.get(),
        fr.get()
    );
}
