//! Test-only native authority for Studio transform controls: actual CPU frames and gizmo lines.
use super::*;

const NAME: &str = "R78RotatedTriangle";

fn fixture() -> Vec<u8> {
    let mut bin = Vec::new();
    for v in [-0.75_f32, -0.5, 0.0, 0.75, -0.5, 0.0, 0.0, 0.75, 0.0] {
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
    bin.resize(80, 0);
    let mut json = br#"{"asset":{"version":"2.0","generator":"Tria R78 authored rotated triangle"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R78RotatedTriangle","mesh":0,"rotation":[0,0,0.6,0.8]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]}],"materials":[{"pbrMetallicRoughness":{"baseColorFactor":[0.3,0.6,0.9,1],"metallicFactor":0,"roughnessFactor":0.8},"doubleSided":true}],"buffers":[{"byteLength":78}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":6,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.75,-0.5,0],"max":[0.75,0.75,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"}]}"#.to_vec();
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

// Local import first instantiates a counting scene, then a fresh authored scene.
// NodeId is process-local, never an ordinal in the source GLB.
fn authored_root(e: &Exhibit) -> NodeId {
    let world = e.stage.scene.world_nodes().unwrap();
    assert_eq!(world.len(), 1);
    let id = world[0].id;
    let node = e.stage.scene.node(id).unwrap();
    assert_eq!(node.name(), NAME);
    assert!(node.parent().is_none() && id.get() > 0);
    id
}

fn capture(
    e: &mut Exhibit,
    id: NodeId,
    out: &Option<std::path::PathBuf>,
    label: &str,
    count: usize,
    selected: bool,
) -> (Vec<u8>, Vec<u8>, String, PerspectiveCamera) {
    let (frame, cam) = e.frame_sized(128, 96, 0.0, 0.45, 0.24, 1.0, -0.28).unwrap();
    assert_eq!(frame.draws.len(), 1);
    assert_eq!(authored_root(e), id);
    assert_eq!(frame.draws[0].node, id);
    assert_eq!(e.selected_name(), if selected { NAME } else { "" });
    assert_eq!(e.gizmo.target, selected.then_some(id));
    assert!(!e.gizmo.is_dragging() && !e.can_undo() && !e.can_redo());
    assert_eq!(frame.debug_lines.len(), usize::from(count > 0));
    let mut lines = Vec::new();
    if let Some(batch) = frame.debug_lines.first() {
        assert!(!batch.depth_test);
        assert_eq!(batch.vertices.len(), count);
        assert_eq!(
            Some(batch),
            e.gizmo.debug_batch(&e.stage, cam.eye()).as_ref()
        );
        for v in &batch.vertices {
            for x in v.position.into_iter().chain(v.color) {
                assert!(x.is_finite());
                lines.extend_from_slice(&x.to_le_bytes());
            }
        }
    }
    let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
    fb.render(&frame).unwrap();
    let pixels = fb.rgba8().to_vec();
    assert_eq!(pixels.len(), 128 * 96 * 4);
    assert!(pixels.as_chunks::<4>().0.iter().any(|v| v != &pixels[..4]));
    let doc = e.export_scene_json().unwrap();
    save(out, &format!("{label}.rgba"), &pixels);
    save(out, &format!("{label}.lines"), &lines);
    println!("R78_GIZMO_NATIVE {label} {count}");
    (pixels, lines, doc, cam)
}

#[test]
fn r78_native_transform_gizmo_requested_and_effective_axes() {
    let out = std::env::var_os("TRIA_R78_GIZMO_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    let glb = fixture();
    save(&out, "r78-rotated.glb", &glb);
    let mut e = Exhibit::load(&glb).unwrap();
    assert!(e.can_export_static_glb());
    assert_eq!(e.gizmo.mode, GizmoMode::Translate);
    assert_eq!(e.gizmo.space, GizmoSpace::World);
    assert!(!e.gizmo_visible);
    let id = authored_root(&e);
    let initial = capture(&mut e, id, &out, "initial", 0, false);
    save(&out, "document.json", initial.2.as_bytes());
    assert_eq!(e.select_hierarchy_node_raw(id.get()), NAME);
    let hidden = capture(&mut e, id, &out, "selected-hidden", 0, true);
    assert!(!e.gizmo_pointer_down(hidden.3, 0.0, 0.0).unwrap());
    assert!(!e.gizmo_pointer_move(hidden.3, 0.0, 0.0).unwrap());
    assert!(!e.gizmo_pointer_up());
    println!("R78_GIZMO_DENIAL hidden");
    e.set_gizmo_visible(true);
    let tw = capture(&mut e, id, &out, "translate-world", 30, true);
    assert_eq!(e.gizmo.effective_space(), GizmoSpace::World);
    let world_basis = e.gizmo.basis(&e.stage, tw.3.eye()).unwrap();
    assert_eq!(world_basis.axes, [Vec3::X, Vec3::Y, Vec3::Z]);
    e.set_gizmo_space(GizmoSpace::Local);
    let tl = capture(&mut e, id, &out, "translate-local", 30, true);
    let local_basis = e.gizmo.basis(&e.stage, tl.3.eye()).unwrap();
    assert_eq!(e.gizmo.effective_space(), GizmoSpace::Local);
    assert_ne!(local_basis.axes, world_basis.axes);
    assert!((local_basis.axes[0].x - 0.28).abs() < 1e-5);
    assert!((local_basis.axes[0].y - 0.96).abs() < 1e-5);
    assert_ne!(tw.0, tl.0);
    assert_ne!(tw.1, tl.1);
    e.set_gizmo_mode(GizmoMode::Rotate);
    let rl = capture(&mut e, id, &out, "rotate-local", 192, true);
    assert_ne!(rl.0, tl.0);
    e.set_gizmo_mode(GizmoMode::Scale);
    e.set_gizmo_space(GizmoSpace::World);
    let sw = capture(&mut e, id, &out, "scale-world", 30, true);
    assert_eq!(e.gizmo.space, GizmoSpace::World);
    assert_eq!(e.gizmo.effective_space(), GizmoSpace::Local);
    assert_eq!(
        e.gizmo.basis(&e.stage, sw.3.eye()).unwrap().axes,
        local_basis.axes
    );
    e.set_gizmo_space(GizmoSpace::Local);
    let sl = capture(&mut e, id, &out, "scale-local", 30, true);
    assert_eq!(e.gizmo.effective_space(), GizmoSpace::Local);
    assert_eq!(sw.0, sl.0);
    assert_eq!(sw.1, sl.1);
    assert_ne!(sw.0, hidden.0);
    assert_ne!(sw.1, tl.1);
    e.set_gizmo_visible(false);
    let restored = capture(&mut e, id, &out, "hidden-restored", 0, true);
    assert_eq!(hidden.0, restored.0);
    e.set_gizmo_visible(true);
    e.clear_hierarchy_selection();
    let clear = capture(&mut e, id, &out, "no-target", 0, false);
    assert_eq!(clear.0, initial.0);
    assert!(!e.gizmo_pointer_down(clear.3, 0.0, 0.0).unwrap());
    assert!(!e.gizmo_pointer_move(clear.3, 0.0, 0.0).unwrap());
    assert!(!e.gizmo_pointer_up());
    println!("R78_GIZMO_DENIAL no-target");
    assert!(e.select_hierarchy_node_raw(u64::MAX).is_empty());
    let invalid = capture(&mut e, id, &out, "invalid-target", 0, false);
    assert_eq!(invalid.0, initial.0);
    assert!(!e.gizmo_pointer_down(invalid.3, 0.0, 0.0).unwrap());
    assert!(!e.gizmo_pointer_up());
    println!("R78_GIZMO_DENIAL invalid-target");
    for row in [
        &hidden, &tw, &tl, &rl, &sw, &sl, &restored, &clear, &invalid,
    ] {
        assert_eq!(row.2, initial.2);
    }
    let reloaded = Exhibit::load(&glb).unwrap();
    let fresh_id = authored_root(&reloaded);
    assert!(fresh_id.get() > id.get());
    let oracle = r#"{"schema":"tria-r78-native-gizmo-v1","name":"R78RotatedTriangle","node":__NODE_ID__,"freshNode":__FRESH_NODE_ID__,"viewport":[128,96],"cpuFallbackOnly":true,"rows":[["initial",0],["selected-hidden",0],["translate-world",30],["translate-local",30],["rotate-local",192],["scale-world",30],["scale-local",30],["hidden-restored",0],["no-target",0],["invalid-target",0]],"denied":["hidden","no-target","invalid-target"]}"#.replace("__NODE_ID__", &id.get().to_string())
        .replace("__FRESH_NODE_ID__", &fresh_id.get().to_string());
    save(&out, "oracle.json", oracle.as_bytes());
    println!("R78_GIZMO_CONTROL {oracle}");
}
