//! R93 independent test-only native existing direct-mesh frame and group bounds reference.
//! No prospective group-frame API is called: the hosted old browser observes its actual absence.
use super::*;

const NAMES: [&str; 9] = [
    "R93Group",
    "R93Left",
    "R93Nested",
    "R93Deep",
    "R93OutlierGroup",
    "R93Outlier",
    "R93Outside",
    "R93EmptyGroup",
    "R93EmptyLeaf",
];
const PARENTS: [Option<usize>; 9] = [
    None,
    Some(0),
    Some(0),
    Some(2),
    Some(0),
    Some(4),
    None,
    None,
    Some(7),
];
const WHOLE: Vec3 = Vec3::new(0.25, 1.25, 0.0);
const CHILD: Vec3 = Vec3::new(-3.0, 0.5, 0.0);
const GROUP: Vec3 = Vec3::new(1.25, 1.5, 0.0);
const ROWS: [&str; 12] = [
    "whole",
    "hidden",
    "child-prepared",
    "child-framed",
    "child-returned",
    "group-prepared",
    "reference-framed",
    "reference-restored",
    "empty",
    "group-hidden",
    "group-visible-restored",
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
    let mut json = br#"{"asset":{"version":"2.0","generator":"Tria R93 authored group camera bounds"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0,6,7]}],"nodes":[{"name":"R93Group","children":[1,2,4],"translation":[1,0.5,0],"scale":[2,1,1]},{"name":"R93Left","mesh":0,"translation":[-2,0,0]},{"name":"R93Nested","children":[3],"translation":[2,1,0],"scale":[0.5,2,1]},{"name":"R93Deep","mesh":1,"translation":[1,0.25,0]},{"name":"R93OutlierGroup","children":[5],"translation":[12,0,0]},{"name":"R93Outlier","mesh":2},{"name":"R93Outside","mesh":3,"translation":[-25,0,0]},{"name":"R93EmptyGroup","children":[8]},{"name":"R93EmptyLeaf"}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":2}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":3}]}],"materials":[{"name":"R93Red","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1]},"doubleSided":true},{"name":"R93Blue","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0,0,1,1]},"doubleSided":true},{"name":"R93Green","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0,1,0,1]},"doubleSided":true},{"name":"R93Amber","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0.5,0,1]},"doubleSided":true}],"buffers":[{"byteLength":78}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":6,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.5,-0.5,0],"max":[0.5,0.5,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"}]}"#.to_vec();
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

fn visibility(e: &mut Exhibit, node: NodeId, before: bool, after: bool) {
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
}

type Snapshot = (Vec<u8>, String, Vec<u8>, String);

fn snapshot(
    e: &mut Exhibit,
    out: &Option<std::path::PathBuf>,
    label: &str,
    view: (f32, f32, Vec3),
    selected: Option<NodeId>,
    draws: usize,
) -> Snapshot {
    let (time, zoom, focus) = view;
    assert_eq!(e.chosen, selected);
    assert_eq!(e.gizmo.target, selected);
    assert!(!e.gizmo_visible && !e.gizmo.is_dragging());
    let (frame, camera) = e
        .frame_sized(128, 96, time, 0.45, 0.24, zoom, -0.28)
        .unwrap();
    assert_eq!(camera.target(), focus);
    assert_eq!(frame.draws.len(), draws);
    let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
    fb.render(&frame).unwrap();
    let pixels = fb.rgba8().to_vec();
    assert_eq!(pixels.len(), 128 * 96 * 4);
    assert!(pixels.as_chunks::<4>().0.iter().any(|p| p != &pixels[..4]));
    let document = e.export_scene_json().unwrap();
    let glb = e.export_static_glb().unwrap();
    let tree = e.scene_tree_json();
    for (suffix, bytes) in [
        ("rgba", pixels.as_slice()),
        ("json", document.as_bytes()),
        ("glb", glb.as_slice()),
        ("tree.json", tree.as_bytes()),
    ] {
        save(out, &format!("{label}.{suffix}"), bytes);
    }
    println!("R93_FRAME_GROUP_NATIVE {label}");
    (pixels, document, glb, tree)
}

fn camera_only(before: &Snapshot, after: &Snapshot) {
    let a = SceneDocument::from_json(&before.1).unwrap();
    let mut b = SceneDocument::from_json(&after.1).unwrap();
    assert_ne!(a.camera, b.camera);
    b.camera = a.camera;
    assert_eq!(a, b);
    assert_eq!(before.2, after.2);
    assert_eq!(before.3, after.3);
    assert_ne!(before.0, after.0);
}

#[test]
fn r93_native_visible_group_bounds_existing_camera_reference() {
    let out = std::env::var_os("TRIA_R93_FRAME_GROUP_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists(), "do not clobber native evidence");
        std::fs::create_dir(dir).unwrap();
    }
    let asset = fixture();
    save(&out, "r93-frame-group.glb", &asset);
    let mut e = Exhibit::load(&asset).unwrap();
    assert!(e.can_export_static_glb() && e.motion.clips().next().is_none());
    let original = ids(&e);
    let (group, left, deep, hide, outlier, peer, empty) = (
        original[0],
        original[1],
        original[3],
        original[4],
        original[5],
        original[6],
        original[7],
    );
    assert_eq!(e.focus, WHOLE);
    let distance = e.distance;
    assert_eq!(distance, Vec3::new(25.75, 1.75, 0.0).length() * 3.8);
    assert!(e.stage.node_bindings(group).is_empty() && e.stage.node_bindings(empty).is_empty());

    let whole = snapshot(&mut e, &out, ROWS[0], (0.0, 1.0, WHOLE), None, 4);
    select(&mut e, hide, NAMES[4]);
    visibility(&mut e, hide, true, false);
    let hidden = snapshot(&mut e, &out, ROWS[1], (0.0, 1.0, WHOLE), Some(hide), 3);
    assert_ne!(whole.2, hidden.2);
    assert!(e.can_undo() && !e.can_redo());
    assert!(
        !e.stage
            .scene
            .world_nodes()
            .unwrap()
            .iter()
            .find(|w| w.id == outlier)
            .unwrap()
            .visible
    );

    select(&mut e, left, NAMES[1]);
    let prepared = snapshot(&mut e, &out, ROWS[2], (0.4, 0.85, WHOLE), Some(left), 3);
    assert!(e.frame_selected_local_mesh(left.get()));
    let child = snapshot(&mut e, &out, ROWS[3], (0.4, 1.0, CHILD), Some(left), 3);
    camera_only(&prepared, &child);
    assert!(e.restore_previous_view());
    assert_eq!(
        snapshot(&mut e, &out, ROWS[4], (0.4, 0.85, WHOLE), Some(left), 3),
        prepared
    );
    assert!(e.can_undo() && !e.can_redo());

    select(&mut e, group, NAMES[0]);
    let group_before = snapshot(&mut e, &out, ROWS[5], (0.4, 0.85, WHOLE), Some(group), 3);
    assert!(!e.frame_selected_local_mesh(group.get()));
    assert!(e.previous_frame_view.is_none());
    let (frame, _) = e
        .frame_sized(128, 96, 0.4, 0.45, 0.24, 0.85, -0.28)
        .unwrap();
    assert!(frame.draws.iter().any(|d| d.node == peer));
    assert!(!frame.draws.iter().any(|d| d.node == outlier));
    let bounds = |id| {
        let draw = frame.draws.iter().find(|d| d.node == id).unwrap();
        draw.mesh.bounds().unwrap().transformed(draw.model).unwrap()
    };
    let left_bounds = bounds(left);
    let deep_bounds = bounds(deep);
    assert_eq!(
        (left_bounds.min(), left_bounds.max()),
        (Vec3::new(-4.0, 0.0, 0.0), Vec3::new(-2.0, 1.0, 0.0))
    );
    assert_eq!(
        (deep_bounds.min(), deep_bounds.max()),
        (Vec3::new(5.5, 1.0, 0.0), Vec3::new(6.5, 3.0, 0.0))
    );
    let branch = left_bounds.union(deep_bounds);
    assert_eq!(branch.center(), GROUP);
    assert_eq!(branch.half_extents(), Vec3::new(5.25, 1.5, 0.0));
    // Independent literal reference, not execution of prospective group framing.
    e.focus = GROUP;
    e.distance = Vec3::new(5.25, 1.5, 0.0).length() * 3.8;
    let framed = snapshot(&mut e, &out, ROWS[6], (0.4, 1.0, GROUP), Some(group), 3);
    camera_only(&group_before, &framed);
    let vp = e.last_camera.unwrap().view_projection_matrix().unwrap();
    for vertex in [
        Vec3::new(-4.0, 0.0, 0.0),
        Vec3::new(-2.0, 0.0, 0.0),
        Vec3::new(-3.0, 1.0, 0.0),
        Vec3::new(5.5, 1.0, 0.0),
        Vec3::new(6.5, 1.0, 0.0),
        Vec3::new(6.0, 3.0, 0.0),
    ] {
        let ndc = vp.transform_point(vertex).unwrap();
        assert!(ndc.x.abs() < 1.0 && ndc.y.abs() < 1.0 && (0.0..1.0).contains(&ndc.z));
    }
    e.focus = WHOLE;
    e.distance = distance;
    assert_eq!(
        snapshot(&mut e, &out, ROWS[7], (0.4, 0.85, WHOLE), Some(group), 3),
        group_before
    );
    assert!(e.can_undo() && !e.can_redo() && e.previous_frame_view.is_none());

    select(&mut e, empty, NAMES[7]);
    let empty_row = snapshot(&mut e, &out, ROWS[8], (0.4, 0.85, WHOLE), Some(empty), 3);
    assert_eq!(empty_row.1, group_before.1);
    assert_eq!(empty_row.2, group_before.2);
    assert!(!e.frame_selected_local_mesh(empty.get()));
    select(&mut e, group, NAMES[0]);
    visibility(&mut e, group, true, false);
    let group_hidden = snapshot(&mut e, &out, ROWS[9], (0.4, 0.85, WHOLE), Some(group), 1);
    assert_ne!(group_hidden.2, group_before.2);
    assert!(!e.frame_selected_local_mesh(group.get()));
    assert!(e.undo().unwrap());
    assert_eq!(
        snapshot(&mut e, &out, ROWS[10], (0.4, 0.85, WHOLE), Some(group), 3),
        group_before
    );
    assert!(e.can_undo() && e.can_redo());

    let mut fresh = Exhibit::load(&asset).unwrap();
    let fresh_ids = ids(&fresh);
    assert!(original.last().unwrap().get() < fresh_ids[0].get());
    let fresh_row = snapshot(&mut fresh, &out, ROWS[11], (0.0, 1.0, WHOLE), None, 4);
    assert_eq!(
        (&fresh_row.0, &fresh_row.1, &fresh_row.2),
        (&whole.0, &whole.1, &whole.2)
    );
    assert!(!fresh.can_undo() && !fresh.can_redo() && fresh.previous_frame_view.is_none());
    let old: Vec<_> = original.iter().map(|id| id.get()).collect();
    let new: Vec<_> = fresh_ids.iter().map(|id| id.get()).collect();
    let row_names = ROWS.map(|s| format!("\"{s}\"")).join(",");
    let oracle = format!(
        r#"{{"schema":"tria-r93-native-frame-group-reference-v1","viewport":[128,96],"ids":{old:?},"freshIds":{new:?},"wholeBounds":[[-25.5,-0.5,0],[26,3,0]],"groupBounds":[[-4,0,0],[6.5,3,0]],"groupTarget":[1.25,1.5,0],"nativeReferenceOnly":true,"actualDirectMeshFrameReturn":true,"meshlessGroupDirectDenied":true,"hiddenAndOutsideExcluded":true,"allGroupVerticesInside":true,"cameraOnlyDocumentGlbTreeExact":true,"fullReferenceRestoreExact":true,"visibilityUndoAndFreshExact":true,"rows":[{row_names}]}}"#
    );
    save(&out, "oracle.json", oracle.as_bytes());
    println!("R93_FRAME_GROUP_CONTROL {oracle}");
}
