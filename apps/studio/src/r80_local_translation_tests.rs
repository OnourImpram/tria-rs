//! R80 test-only native healthy authority: authored local position and atomic existing history.
use super::*;

const PARENT: &str = "R80TranslationParent";
const CHILD: &str = "R80TranslationChild";
const BEFORE: Vec3 = Vec3::new(0.75, 0.125, 0.0);
const AFTER: Vec3 = Vec3::new(0.375, -0.25, 0.0);
const PARENT_POS: Vec3 = Vec3::new(-0.75, 0.0, 0.0);

fn fixture() -> Vec<u8> {
    let mut bin = Vec::new();
    for v in [-0.25_f32, -0.25, 0.0, 0.25, -0.25, 0.0, 0.0, 0.375, 0.0] {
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
    let mut json = br#"{"asset":{"version":"2.0","generator":"Tria R80 authored local translation"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R80TranslationParent","mesh":0,"children":[1],"translation":[-0.75,0,0],"scale":[2,1,1]},{"name":"R80TranslationChild","mesh":1,"translation":[0.75,0.125,0],"rotation":[0,0,1,0],"scale":[0.75,1,1]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]}],"materials":[{"name":"R80Red","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1]},"doubleSided":true},{"name":"R80Blue","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0,0,1,1]},"doubleSided":true}],"buffers":[{"byteLength":78}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":6,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.25,-0.25,0],"max":[0.25,0.375,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"}]}"#.to_vec();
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

fn ids(e: &Exhibit) -> (NodeId, NodeId) {
    let world = e.stage.scene.world_nodes().unwrap();
    assert_eq!(world.len(), 2);
    let parent = world[0].id;
    let child = world[1].id;
    let p = e.stage.scene.node(parent).unwrap();
    let c = e.stage.scene.node(child).unwrap();
    assert_eq!(p.name(), PARENT);
    assert_eq!(c.name(), CHILD);
    assert!(p.parent().is_none() && c.parent() == Some(parent));
    assert!(parent.get() > 0 && child.get() > parent.get());
    (parent, child)
}

fn snapshot(
    e: &mut Exhibit,
    out: &Option<std::path::PathBuf>,
    label: &str,
    translation: Vec3,
    selected: bool,
) -> (Vec<u8>, String, Vec<u8>) {
    let (p, c) = ids(e);
    assert_eq!(
        e.stage.scene.node(p).unwrap().transform().translation(),
        PARENT_POS
    );
    assert_eq!(
        e.stage.scene.node(p).unwrap().transform().scale(),
        Vec3::new(2.0, 1.0, 1.0)
    );
    let local = *e.stage.scene.node(c).unwrap().transform();
    assert_eq!(local.translation(), translation);
    assert_eq!(local.scale(), Vec3::new(0.75, 1.0, 1.0));
    assert_ne!(local.rotation(), Quat::IDENTITY);
    let expected_world = Vec3::new(
        PARENT_POS.x + 2.0 * translation.x,
        translation.y,
        translation.z,
    );
    assert_eq!(
        e.stage
            .scene
            .world_matrix(c)
            .unwrap()
            .transform_point(Vec3::ZERO)
            .unwrap(),
        expected_world
    );
    assert_eq!(e.chosen, selected.then_some(c));
    assert_eq!(e.gizmo.target, selected.then_some(c));
    assert!(!e.gizmo_visible && !e.gizmo.is_dragging());
    let (f, _) = e.frame_sized(128, 96, 0.0, 0.0, 0.0, 1.0, -0.28).unwrap();
    assert_eq!(f.draws.len(), 2);
    let draw = f.draws.iter().find(|d| d.node == c).unwrap();
    assert_eq!(
        draw.model.transform_point(Vec3::ZERO).unwrap(),
        expected_world
    );
    let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
    fb.render(&f).unwrap();
    let pixels = fb.rgba8().to_vec();
    assert_eq!(pixels.len(), 128 * 96 * 4);
    assert!(pixels.as_chunks::<4>().0.iter().any(|v| v != &pixels[..4]));
    let doc = e.export_scene_json().unwrap();
    let glb = e.export_static_glb().unwrap();
    let asset = tria_assets::load_glb(&glb).unwrap();
    let pp = asset.nodes.iter().find(|n| n.name == PARENT).unwrap();
    let cc = asset.nodes.iter().find(|n| n.name == CHILD).unwrap();
    assert_eq!(pp.transform.translation(), PARENT_POS);
    assert_eq!(cc.transform.translation(), translation);
    assert_eq!(cc.transform.scale(), local.scale());
    assert_eq!(cc.transform.rotation(), local.rotation());
    save(out, &format!("{label}.rgba"), &pixels);
    save(out, &format!("{label}.json"), doc.as_bytes());
    save(out, &format!("{label}.glb"), &glb);
    println!("R80_TRANSLATION_NATIVE {label}");
    (pixels, doc, glb)
}

#[test]
fn r80_native_local_translation_existing_edit_history() {
    let out = std::env::var_os("TRIA_R80_TRANSLATION_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    let glb = fixture();
    save(&out, "r80-local-translation.glb", &glb);
    let mut e = Exhibit::load(&glb).unwrap();
    assert!(e.can_export_static_glb() && e.motion.clips().next().is_none());
    let (parent, child) = ids(&e);
    let parent_transform = *e.stage.scene.node(parent).unwrap().transform();
    let before = *e.stage.scene.node(child).unwrap().transform();
    assert_eq!(before.translation(), BEFORE);
    assert_eq!(e.select_hierarchy_node_raw(child.get()), CHILD);
    assert!(!e.can_undo() && !e.can_redo());
    let initial = snapshot(&mut e, &out, "before", BEFORE, true);
    let mut after = before;
    after.set_translation(AFTER);
    assert_eq!(after.rotation(), before.rotation());
    assert_eq!(after.scale(), before.scale());
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetTransform {
                node: child,
                before,
                after,
                transaction_id: None,
            },
        )
        .unwrap();
    assert!(e.can_undo() && !e.can_redo());
    let applied = snapshot(&mut e, &out, "applied", AFTER, true);
    assert_ne!(initial.0, applied.0);
    assert_ne!(initial.1, applied.1);
    assert_ne!(initial.2, applied.2);
    assert_eq!(
        *e.stage.scene.node(parent).unwrap().transform(),
        parent_transform
    );
    assert_eq!(*e.stage.scene.node(child).unwrap().transform(), after);
    assert!(e.undo().unwrap() && !e.can_undo() && e.can_redo());
    assert_eq!(snapshot(&mut e, &out, "undo", BEFORE, true), initial);
    assert!(e.redo().unwrap() && e.can_undo() && !e.can_redo());
    assert_eq!(snapshot(&mut e, &out, "redo", AFTER, true), applied);
    assert!(e.undo().unwrap() && !e.can_undo() && e.can_redo());
    assert_eq!(snapshot(&mut e, &out, "restore", BEFORE, true), initial);
    e.clear_hierarchy_selection();
    let clear = snapshot(&mut e, &out, "clear", BEFORE, false);
    assert_eq!(clear.1, initial.1);
    assert_eq!(clear.2, initial.2);
    let mut fresh = Exhibit::load(&glb).unwrap();
    let (fresh_parent, fresh_child) = ids(&fresh);
    assert!(fresh_parent.get() > child.get() && fresh_child.get() > fresh_parent.get());
    assert_eq!(fresh.select_hierarchy_node_raw(fresh_child.get()), CHILD);
    assert!(!fresh.can_undo() && !fresh.can_redo());
    assert_eq!(snapshot(&mut fresh, &out, "fresh", BEFORE, true), initial);
    let oracle = format!(
        r#"{{"schema":"tria-r80-native-local-translation-v1","viewport":[128,96],"parent":{},"child":{},"freshParent":{},"freshChild":{},"parentLocal":[-0.75,0,0],"parentScale":[2,1,1],"childBefore":[0.75,0.125,0],"childAfter":[0.375,-0.25,0],"worldBefore":[0.75,0.125,0],"worldAfter":[0,-0.25,0],"rows":["before","applied","undo","redo","restore","clear","fresh"],"oneExistingHistoryCommand":true,"rotationScaleRetained":true,"fullRestoreExact":true}}"#,
        parent.get(),
        child.get(),
        fresh_parent.get(),
        fresh_child.get()
    );
    save(&out, "oracle.json", oracle.as_bytes());
    println!("R80_TRANSLATION_CONTROL {oracle}");
}
