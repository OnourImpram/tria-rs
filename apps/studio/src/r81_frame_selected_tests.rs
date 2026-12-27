//! R81 test-only native reference: actual existing scene framing and selected bounds.
//! The manually supplied reference camera is not an existing Studio user action.
use super::*;

const PARENT: &str = "R81FrameParent";
const CHILD: &str = "R81FrameChild";
const EMPTY: &str = "R81FrameEmpty";
const CENTER: Vec3 = Vec3::new(6.0, 0.0, 0.0);
const ROWS: [&str; 7] = [
    "whole",
    "selected-whole",
    "zoom-orbit",
    "reference-framed",
    "reference-restored",
    "empty-selected",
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
    let mut json = br#"{"asset":{"version":"2.0","generator":"Tria R81 authored camera framing"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R81FrameParent","mesh":0,"children":[1,2],"translation":[-4,0,0],"scale":[2,1,1]},{"name":"R81FrameChild","mesh":1,"translation":[5,0,0]},{"name":"R81FrameEmpty","translation":[0,2,0]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]}],"materials":[{"name":"R81Red","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1]},"doubleSided":true},{"name":"R81Blue","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0,0,1,1]},"doubleSided":true}],"buffers":[{"byteLength":78}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":6,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.5,-0.5,0],"max":[0.5,0.5,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"}]}"#.to_vec();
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

fn ids(e: &Exhibit) -> (NodeId, NodeId, NodeId) {
    let world = e.stage.scene.world_nodes().unwrap();
    assert_eq!(world.len(), 3);
    let (p, c, g) = (world[0].id, world[1].id, world[2].id);
    assert!(p.get() > 0 && p.get() < c.get() && c.get() < g.get());
    for (id, name, parent) in [(p, PARENT, None), (c, CHILD, Some(p)), (g, EMPTY, Some(p))] {
        let node = e.stage.scene.node(id).unwrap();
        assert_eq!(node.name(), name);
        assert_eq!(node.parent(), parent);
    }
    (p, c, g)
}

type Snapshot = (Vec<u8>, String, Vec<u8>);

#[derive(Clone, Copy)]
struct View {
    time: f32,
    yaw: f32,
    zoom: f32,
}

fn snapshot(
    e: &mut Exhibit,
    out: &Option<std::path::PathBuf>,
    label: &str,
    view: View,
    focus: Vec3,
    selected: Option<NodeId>,
) -> Snapshot {
    assert_eq!(e.chosen, selected);
    assert_eq!(e.gizmo.target, selected);
    assert!(!e.gizmo_visible && !e.gizmo.is_dragging());
    assert!(!e.can_undo() && !e.can_redo());
    let (p, c, g) = ids(e);
    assert_eq!(
        e.stage.scene.node(p).unwrap().transform().translation(),
        Vec3::new(-4.0, 0.0, 0.0)
    );
    assert_eq!(
        e.stage.scene.node(p).unwrap().transform().scale(),
        Vec3::new(2.0, 1.0, 1.0)
    );
    assert_eq!(
        e.stage.scene.node(c).unwrap().transform().translation(),
        Vec3::new(5.0, 0.0, 0.0)
    );
    assert_eq!(
        e.stage.scene.node(g).unwrap().transform().translation(),
        Vec3::new(0.0, 2.0, 0.0)
    );
    let (f, camera) = e
        .frame_sized(128, 96, view.time, view.yaw, 0.24, view.zoom, -0.28)
        .unwrap();
    assert_eq!(camera.target(), focus);
    assert_eq!(f.draws.len(), 2);
    assert!(f.draws.iter().any(|d| d.node == p));
    let bounds = f
        .draws
        .iter()
        .filter(|d| d.node == c)
        .map(|d| d.mesh.bounds().unwrap().transformed(d.model).unwrap())
        .reduce(Aabb::union)
        .unwrap();
    assert_eq!(bounds.min(), Vec3::new(5.0, -0.5, 0.0));
    assert_eq!(bounds.max(), Vec3::new(7.0, 0.5, 0.0));
    assert_eq!(bounds.center(), CENTER);
    assert_eq!(bounds.half_extents(), Vec3::new(1.0, 0.5, 0.0));
    let all = f
        .draws
        .iter()
        .map(|d| d.mesh.bounds().unwrap().transformed(d.model).unwrap())
        .reduce(Aabb::union)
        .unwrap();
    assert_eq!(all.min(), Vec3::new(-5.0, -0.5, 0.0));
    assert_eq!(all.max(), Vec3::new(7.0, 0.5, 0.0));
    assert_eq!(all.center(), Vec3::X);
    assert!(!f.draws.iter().any(|d| d.node == g));
    if label == "reference-framed" {
        let hit = f.pick(camera.ray_from_ndc(0.0, 0.0).unwrap()).unwrap();
        assert_eq!(hit.node, c);
        let vp = camera.view_projection_matrix().unwrap();
        for v in [
            Vec3::new(5.0, -0.5, 0.0),
            Vec3::new(7.0, -0.5, 0.0),
            Vec3::new(6.0, 0.5, 0.0),
        ] {
            let ndc = vp.transform_point(v).unwrap();
            assert!(ndc.x.abs() < 1.0 && ndc.y.abs() < 1.0 && (0.0..1.0).contains(&ndc.z));
        }
    }
    let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
    fb.render(&f).unwrap();
    let pixels = fb.rgba8().to_vec();
    assert_eq!(pixels.len(), 128 * 96 * 4);
    assert!(pixels.as_chunks::<4>().0.iter().any(|v| v != &pixels[..4]));
    let doc = e.export_scene_json().unwrap();
    let glb = e.export_static_glb().unwrap();
    save(out, &format!("{label}.rgba"), &pixels);
    save(out, &format!("{label}.json"), doc.as_bytes());
    save(out, &format!("{label}.glb"), &glb);
    println!("R81_FRAME_NATIVE {label}");
    (pixels, doc, glb)
}

#[test]
fn r81_native_selected_bounds_and_camera_reference() {
    let out = std::env::var_os("TRIA_R81_FRAME_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    let glb = fixture();
    save(&out, "r81-frame-selected.glb", &glb);
    let mut e = Exhibit::load(&glb).unwrap();
    assert!(e.can_export_static_glb() && e.motion.clips().next().is_none());
    let (p, c, g) = ids(&e);
    let whole_focus = e.focus;
    let whole_distance = e.distance;
    assert_eq!(whole_focus, Vec3::X);
    assert_eq!(whole_distance, Vec3::new(6.0, 0.5, 0.0).length() * 3.8);
    let default = View {
        time: 0.0,
        yaw: 0.45,
        zoom: 1.0,
    };
    let prior = View {
        time: 0.4,
        yaw: 0.54,
        zoom: 0.8,
    };
    let focused = View { zoom: 1.0, ..prior };
    let whole = snapshot(&mut e, &out, ROWS[0], default, whole_focus, None);
    assert_eq!(e.select_hierarchy_node_raw(c.get()), CHILD);
    let selected = snapshot(&mut e, &out, ROWS[1], default, whole_focus, Some(c));
    assert_eq!(whole.1, selected.1);
    assert_eq!(whole.2, selected.2);
    let zoomed = snapshot(&mut e, &out, ROWS[2], prior, whole_focus, Some(c));
    assert_ne!(selected.0, zoomed.0);
    assert_eq!(selected.2, zoomed.2);
    // Test-only independent camera reference from literal selected world bounds.
    // This does not exercise any proposed R81 native user action.
    e.focus = CENTER;
    e.distance = Vec3::new(1.0, 0.5, 0.0).length() * 3.8;
    let framed = snapshot(&mut e, &out, ROWS[3], focused, CENTER, Some(c));
    assert_ne!(framed.0, zoomed.0);
    assert_ne!(framed.1, zoomed.1);
    assert_eq!(framed.2, zoomed.2);
    e.focus = whole_focus;
    e.distance = whole_distance;
    assert_eq!(
        snapshot(&mut e, &out, ROWS[4], prior, whole_focus, Some(c)),
        zoomed
    );
    assert_eq!(e.select_hierarchy_node_raw(g.get()), EMPTY);
    let empty = snapshot(&mut e, &out, ROWS[5], prior, whole_focus, Some(g));
    assert_eq!(empty.1, zoomed.1);
    assert_eq!(empty.2, zoomed.2);
    let mut fresh = Exhibit::load(&glb).unwrap();
    let (p2, c2, g2) = ids(&fresh);
    assert!(g.get() < p2.get());
    assert_eq!(
        snapshot(&mut fresh, &out, ROWS[6], default, whole_focus, None),
        whole
    );
    let oracle = format!(
        r#"{{"schema":"tria-r81-native-frame-reference-v1","viewport":[128,96],"ids":[{},{},{}],"freshIds":[{},{},{}],"wholeBounds":[[-5,-0.5,0],[7,0.5,0]],"selectedBounds":[[5,-0.5,0],[7,0.5,0]],"wholeTarget":[1,0,0],"selectedTarget":[6,0,0],"nativeReferenceOnly":true,"centerRayOwnsChild":true,"selectedVerticesInside":true,"fullReferenceRestoreExact":true,"emptyHasNoDraw":true,"rows":["whole","selected-whole","zoom-orbit","reference-framed","reference-restored","empty-selected","fresh"]}}"#,
        p.get(),
        c.get(),
        g.get(),
        p2.get(),
        c2.get(),
        g2.get()
    );
    save(&out, "oracle.json", oracle.as_bytes());
    println!("R81_FRAME_CONTROL {oracle}");
}
