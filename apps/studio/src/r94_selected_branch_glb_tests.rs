//! R94 old-compatible native whole GLB and independent filtered-stage byte reference.
//! No prospective selected-export API is called here. Browser observes actual absence/desired.
use super::*;

const NAMES: [&str; 10] = [
    "R94Carrier",
    "R94Module",
    "R94Left",
    "R94Nested",
    "R94Deep",
    "R94Hidden",
    "R94HiddenLeaf",
    "R94Peer",
    "R94Outside",
    "R94Empty",
];
const PARENTS: [Option<usize>; 10] = [
    None,
    Some(0),
    Some(1),
    Some(1),
    Some(3),
    Some(1),
    Some(5),
    Some(0),
    None,
    None,
];
const ROWS: [&str; 9] = [
    "whole",
    "hidden",
    "module",
    "module-framed",
    "module-returned",
    "deep",
    "empty",
    "module-restored",
    "fresh",
];

fn fixture(scope: usize) -> Vec<u8> {
    let nodes = match scope {
        0 => {
            r#"[{"name":"R94Carrier","mesh":0,"children":[1,7],"translation":[4,1,0],"rotation":[0,0,1,0],"scale":[2,1,1]},{"name":"R94Module","children":[2,3,5],"translation":[1,0.5,0],"scale":[0.5,2,1]},{"name":"R94Left","mesh":1,"translation":[-1,0,0]},{"name":"R94Nested","children":[4],"translation":[1,0.25,0],"scale":[0.5,1,1]},{"name":"R94Deep","mesh":2,"translation":[0.5,-0.25,0]},{"name":"R94Hidden","children":[6],"translation":[0,2,0]},{"name":"R94HiddenLeaf","mesh":3},{"name":"R94Peer","mesh":4,"translation":[-1,0,0]},{"name":"R94Outside","mesh":5,"translation":[-4,0,0]},{"name":"R94Empty"}]"#
        }
        1 => {
            r#"[{"name":"R94Carrier","children":[1],"translation":[4,1,0],"rotation":[0,0,1,0],"scale":[2,1,1]},{"name":"R94Module","children":[2,3],"translation":[1,0.5,0],"scale":[0.5,2,1]},{"name":"R94Left","mesh":1,"translation":[-1,0,0]},{"name":"R94Nested","children":[4],"translation":[1,0.25,0],"scale":[0.5,1,1]},{"name":"R94Deep","mesh":2,"translation":[0.5,-0.25,0]}]"#
        }
        2 => {
            r#"[{"name":"R94Carrier","children":[1],"translation":[4,1,0],"rotation":[0,0,1,0],"scale":[2,1,1]},{"name":"R94Module","children":[2],"translation":[1,0.5,0],"scale":[0.5,2,1]},{"name":"R94Nested","children":[3],"translation":[1,0.25,0],"scale":[0.5,1,1]},{"name":"R94Deep","mesh":2,"translation":[0.5,-0.25,0]}]"#
        }
        3 => {
            r#"[{"name":"R94Carrier","children":[1],"translation":[4,1,0],"rotation":[0,0,1,0],"scale":[2,1,1]},{"name":"R94Module","children":[2,3,5],"translation":[1,0.5,0],"scale":[0.5,2,1]},{"name":"R94Left","mesh":1,"translation":[-1,0,0]},{"name":"R94Nested","children":[4],"translation":[1,0.25,0],"scale":[0.5,1,1]},{"name":"R94Deep","mesh":2,"translation":[0.5,-0.25,0]},{"name":"R94Hidden","children":[6],"translation":[0,2,0]},{"name":"R94HiddenLeaf","mesh":3}]"#
        }
        _ => panic!("unknown independent fixture scope"),
    };
    let roots = if scope == 0 { "[0,8,9]" } else { "[0]" };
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
    let mut json = format!(r#"{{"asset":{{"version":"2.0","generator":"Tria R94 independent authored branch"}},"scene":0,"scenes":[{{"nodes":{roots}}}],"nodes":{nodes},"meshes":[{{"primitives":[{{"attributes":{{"POSITION":0,"NORMAL":1}},"indices":2,"material":0}}]}},{{"primitives":[{{"attributes":{{"POSITION":0,"NORMAL":1}},"indices":2,"material":1}}]}},{{"primitives":[{{"attributes":{{"POSITION":0,"NORMAL":1}},"indices":2,"material":2}}]}},{{"primitives":[{{"attributes":{{"POSITION":0,"NORMAL":1}},"indices":2,"material":3}}]}},{{"primitives":[{{"attributes":{{"POSITION":0,"NORMAL":1}},"indices":2,"material":4}}]}},{{"primitives":[{{"attributes":{{"POSITION":0,"NORMAL":1}},"indices":2,"material":5}}]}}],"materials":[{{"name":"R94CarrierMat","pbrMetallicRoughness":{{"baseColorFactor":[1,0,0,1],"roughnessFactor":0.25,"metallicFactor":0}},"doubleSided":true}},{{"name":"R94LeftMat","pbrMetallicRoughness":{{"baseColorFactor":[0,1,0,1],"roughnessFactor":0.5,"metallicFactor":0.25}},"doubleSided":true}},{{"name":"R94DeepMat","pbrMetallicRoughness":{{"baseColorFactor":[0,0,1,1],"roughnessFactor":0.75,"metallicFactor":0.5}},"doubleSided":true}},{{"name":"R94HiddenMat","pbrMetallicRoughness":{{"baseColorFactor":[1,1,0,1],"roughnessFactor":0.5,"metallicFactor":0}},"doubleSided":true}},{{"name":"R94PeerMat","pbrMetallicRoughness":{{"baseColorFactor":[1,0,1,1],"roughnessFactor":0.5,"metallicFactor":0}},"doubleSided":true}},{{"name":"R94OutsideMat","pbrMetallicRoughness":{{"baseColorFactor":[0,1,1,1],"roughnessFactor":0.5,"metallicFactor":0}},"doubleSided":true}}],"buffers":[{{"byteLength":78}}],"bufferViews":[{{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962}},{{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962}},{{"buffer":0,"byteOffset":72,"byteLength":6,"target":34963}}],"accessors":[{{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.5,-0.5,0],"max":[0.5,0.5,0]}},{{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"}},{{"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"}}]}}"#).into_bytes();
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
fn ids(e: &Exhibit) -> Vec<NodeId> {
    let world = e.stage.scene.world_nodes().unwrap();
    assert_eq!(world.len(), NAMES.len());
    let ids: Vec<_> = world.iter().map(|w| w.id).collect();
    assert!(ids[0].get() > 0 && ids.windows(2).all(|p| p[0].get() < p[1].get()));
    for ((w, name), parent) in world.iter().zip(NAMES).zip(PARENTS) {
        let node = e.stage.scene.node(w.id).unwrap();
        assert_eq!(node.name(), name);
        assert_eq!(node.parent(), parent.map(|i| ids[i]));
    }
    ids
}
fn select(e: &mut Exhibit, id: NodeId, name: &str) {
    assert_eq!(e.select_hierarchy_node_raw(id.get()), name);
    assert_eq!(e.chosen, Some(id));
    assert_eq!(e.gizmo.target, Some(id));
}
type Snapshot = (Vec<u8>, String, Vec<u8>, String);
fn snapshot(
    e: &mut Exhibit,
    out: &Option<std::path::PathBuf>,
    label: &str,
    zoom: f32,
    draws: usize,
) -> Snapshot {
    assert!(!e.gizmo.is_dragging() && !e.gizmo_visible);
    let (frame, _) = e
        .frame_sized(128, 96, 0.4, 0.45, 0.24, zoom, -0.28)
        .unwrap();
    assert_eq!(frame.draws.len(), draws);
    let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
    fb.render(&frame).unwrap();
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
    println!("R94_BRANCH_GLB_NATIVE {label}");
    (pixels, doc, glb, tree)
}
fn reference(scope: usize, draws: usize) -> Vec<u8> {
    // Independent authored reduced hierarchy, never selected source visibility mutations.
    let mut e = Exhibit::load(&fixture(scope)).unwrap();
    e.stage.lights.sun = None;
    assert!(
        e.stage.lights.directionals.is_empty()
            && e.stage.lights.points.is_empty()
            && e.stage.lights.spots.is_empty()
    );
    let f = e.stage.extract(Mat4::IDENTITY, Vec3::Z, false).unwrap();
    assert_eq!(f.draws.len(), draws);
    let bytes = tria::export::GlbExport::new(&e.stage).to_bytes().unwrap();
    assert_eq!(
        bytes,
        tria::export::GlbExport::new(&e.stage).to_bytes().unwrap()
    );
    bytes
}
#[test]
fn r94_native_whole_and_independent_selected_branch_glb_reference() {
    let out = std::env::var_os("TRIA_R94_BRANCH_GLB_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    let asset = fixture(0);
    save(&out, "r94-selected-branch.glb", &asset);
    let mut e = Exhibit::load(&asset).unwrap();
    assert!(e.can_export_static_glb() && e.motion.clips().next().is_none());
    let original = ids(&e);
    let whole = snapshot(&mut e, &out, ROWS[0], 0.85, 6);
    select(&mut e, original[5], NAMES[5]);
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetVisibility {
                node: original[5],
                before: true,
                after: false,
            },
        )
        .unwrap();
    let hidden = snapshot(&mut e, &out, ROWS[1], 0.85, 5);
    assert_ne!(hidden.2, whole.2);
    assert!(e.can_undo() && !e.can_redo());
    select(&mut e, original[1], NAMES[1]);
    let before = snapshot(&mut e, &out, ROWS[2], 0.85, 5);
    assert_eq!(hidden.2, before.2);
    assert_eq!(hidden.1, before.1);
    let (f, _) = e
        .frame_sized(128, 96, 0.4, 0.45, 0.24, 0.85, -0.28)
        .unwrap();
    assert!(
        f.draws.iter().any(|d| d.node == original[0])
            && f.draws.iter().any(|d| d.node == original[7])
            && f.draws.iter().any(|d| d.node == original[8])
    );
    assert!(!f.draws.iter().any(|d| d.node == original[6]));
    let bounds = |id| {
        let d = f.draws.iter().find(|d| d.node == id).unwrap();
        d.mesh.bounds().unwrap().transformed(d.model).unwrap()
    };
    assert_eq!(
        (bounds(original[2]).min(), bounds(original[2]).max()),
        (Vec3::new(2.5, -0.5, 0.0), Vec3::new(3.5, 1.5, 0.0))
    );
    assert_eq!(
        (bounds(original[4]).min(), bounds(original[4]).max()),
        (Vec3::new(0.5, -0.5, 0.0), Vec3::new(1.0, 1.5, 0.0))
    );
    assert!(e.frame_selected_local_group(original[1].get()));
    let framed = snapshot(&mut e, &out, ROWS[3], 1.0, 5);
    assert_eq!(e.last_camera.unwrap().target(), Vec3::new(2.0, 0.5, 0.0));
    let d = SceneDocument::from_json(&before.1).unwrap();
    let mut a = SceneDocument::from_json(&framed.1).unwrap();
    assert_ne!(a.camera, d.camera);
    a.camera = d.camera;
    assert_eq!(a, d);
    assert_eq!(before.2, framed.2);
    assert_eq!(before.3, framed.3);
    assert_ne!(before.0, framed.0);
    assert!(e.restore_previous_view());
    assert_eq!(before, snapshot(&mut e, &out, ROWS[4], 0.85, 5));
    let module = reference(1, 2);
    let deep = reference(2, 1);
    let all = reference(3, 3);
    assert_ne!(module, before.2);
    assert_ne!(deep, module);
    assert_ne!(all, module);
    save(&out, "module-reference.glb", &module);
    save(&out, "deep-reference.glb", &deep);
    save(&out, "module-all-reference.glb", &all);
    select(&mut e, original[4], NAMES[4]);
    let leaf = snapshot(&mut e, &out, ROWS[5], 0.85, 5);
    assert_eq!(leaf.2, before.2);
    assert_eq!(leaf.1, before.1);
    select(&mut e, original[9], NAMES[9]);
    let empty = snapshot(&mut e, &out, ROWS[6], 0.85, 5);
    assert_eq!(empty.2, before.2);
    assert_eq!(empty.1, before.1);
    assert!(e.undo().unwrap());
    select(&mut e, original[1], NAMES[1]);
    let restored = snapshot(&mut e, &out, ROWS[7], 0.85, 6);
    assert!(!e.can_undo() && e.can_redo());
    assert_eq!(restored.2, whole.2);
    assert_eq!(restored.1, whole.1);
    let mut fresh = Exhibit::load(&asset).unwrap();
    let new = ids(&fresh);
    assert!(new[0].get() > original.last().unwrap().get());
    let last = snapshot(&mut fresh, &out, ROWS[8], 0.85, 6);
    assert_eq!((last.0, last.1, last.2), (whole.0, whole.1, whole.2));
    assert!(!fresh.can_undo() && !fresh.can_redo());
    let animated = Exhibit::load(include_bytes!(
        "../../../crates/tria-assets/fixtures/ribbon.glb"
    ))
    .unwrap();
    assert!(animated.motion.clips().next().is_some() && !animated.can_export_static_glb());
    let ids = original
        .iter()
        .map(|id| id.get().to_string())
        .collect::<Vec<_>>()
        .join(",");
    let fresh_ids = new
        .iter()
        .map(|id| id.get().to_string())
        .collect::<Vec<_>>()
        .join(",");
    let oracle = format!(
        r#"{{"schema":"tria-r94-native-branch-glb-reference-v1","rows":["whole","hidden","module","module-framed","module-returned","deep","empty","module-restored","fresh"],"ids":[{ids}],"freshIds":[{fresh_ids}],"viewport":[128,96],"nativeReferenceOnly":true,"actualWholeIncludesOutside":true,"independentReducedModuleAndLeaf":true,"ancestorShellsWorldPlacement":true,"existingGroupFrameReturn":true,"actualUndoFreshWholeExact":true,"animatedWholeDenied":true}}"#
    );
    save(&out, "oracle.json", oracle.as_bytes());
    println!("R94_BRANCH_GLB_CONTROL {oracle}");
}
