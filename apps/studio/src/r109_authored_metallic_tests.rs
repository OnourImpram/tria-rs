//! Test-only independent native reference; intentionally no future API call.
use super::*;

type Snapshot = (Vec<u8>, String, Vec<u8>);
fn snapshot(e: &mut Exhibit, selected: NodeId, expected: f32, rendered: f32) -> Snapshot {
    let b = e.stage.node_bindings(selected);
    assert_eq!(b.len(), 1);
    assert_eq!(
        e.stage.materials.get(b[0].material).unwrap().metallic,
        expected
    );
    let (frame, _) = e.frame_sized(128, 96, 0.0, 0.0, 0.0, 1.0, -0.28).unwrap();
    assert_eq!(frame.draws.len(), 3);
    assert_eq!(
        frame
            .draws
            .iter()
            .find(|d| d.node == selected)
            .unwrap()
            .material
            .metallic,
        rendered
    );
    let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
    fb.render(&frame).unwrap();
    let doc = e.export_scene_json().unwrap();
    let dd = SceneDocument::from_json(&doc).unwrap();
    let i = dd.nodes[1].material.unwrap();
    let j = dd.nodes[2].material.unwrap();
    assert_ne!(i, j);
    assert_eq!(dd.nodes[3].material, Some(j));
    assert_eq!(dd.materials[i].metallic, expected);
    assert_eq!(dd.materials[j].metallic, 0.5);
    let glb = e.export_static_glb().unwrap();
    let a = tria_assets::load_glb(&glb).unwrap();
    for (name, value) in [("Unique", expected), ("Shared A", 0.5), ("Shared B", 0.5)] {
        let n = a.nodes.iter().find(|n| n.name == name).unwrap();
        let prim = &a.meshes[n.mesh.unwrap()].primitives[0];
        assert_eq!(a.materials[prim.material.unwrap()].metallic, value);
    }
    (fb.rgba8().to_vec(), doc, glb)
}
#[test]
fn r109_native_metallic_existing_history_reference() {
    let bytes = include_bytes!("../../../scripts/r109-studio-authored-metallic/static.glb");
    let animated = include_bytes!("../../../scripts/r109-studio-authored-metallic/animated.glb");
    assert!(!Exhibit::load(animated).unwrap().can_export_static_glb());
    let mut e = Exhibit::load(bytes).unwrap();
    let nodes = e.stage.scene.world_nodes().unwrap();
    let id = nodes[1].id;
    assert!(e.can_export_static_glb());
    assert_eq!(e.select_hierarchy_node_raw(id.get()), "Unique");
    let h = e.stage.node_bindings(id)[0].material;
    let shared = e.stage.node_bindings(nodes[2].id)[0].material;
    assert_ne!(h, shared);
    assert_eq!(shared, e.stage.node_bindings(nodes[3].id)[0].material);
    let baseline = snapshot(&mut e, id, 0.125, 0.125);
    let settings = e.settings.material;
    e.set_material_override(MaterialOverride {
        active: true,
        metallic: 0.875,
        roughness: 0.35,
        ..settings
    });
    let temporary = snapshot(&mut e, id, 0.125, 0.875);
    assert_ne!(baseline.0, temporary.0);
    assert_eq!(baseline.1, temporary.1);
    assert_eq!(baseline.2, temporary.2);
    assert!(!e.can_undo() && !e.can_redo());
    e.set_material_override(settings);
    assert_eq!(snapshot(&mut e, id, 0.125, 0.125), baseline);
    let before = (**e.stage.materials.get(h).unwrap()).clone();
    let mut after = before.clone();
    after.metallic = 0.875;
    after.validate().unwrap();
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetMaterial {
                handle: h,
                before: Box::new(before),
                after: Box::new(after),
            },
        )
        .unwrap();
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (1, 0));
    let edited = snapshot(&mut e, id, 0.875, 0.875);
    assert_ne!(baseline.0, edited.0);
    let mut doc = SceneDocument::from_json(&edited.1).unwrap();
    let i = doc.nodes[1].material.unwrap();
    doc.materials[i].metallic = 0.125;
    assert_eq!(doc, SceneDocument::from_json(&baseline.1).unwrap());
    assert!(e.undo().unwrap());
    let undone = snapshot(&mut e, id, 0.125, 0.125);
    assert_eq!(undone, baseline);
    assert!(e.redo().unwrap());
    let redone = snapshot(&mut e, id, 0.875, 0.875);
    assert_eq!(redone, edited);
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (1, 0));
    if let Some(out) =
        std::env::var_os("TRIA_R109_METALLIC_NATIVE_OUT").map(std::path::PathBuf::from)
    {
        std::fs::create_dir(&out).unwrap();
        for (label, (rgba, doc, glb)) in [
            ("before", baseline),
            ("temporary", temporary),
            ("edited", edited),
            ("undone", undone),
            ("redone", redone),
        ] {
            for (ext, data) in [("rgba", rgba), ("json", doc.into_bytes()), ("glb", glb)] {
                use std::io::Write;
                std::fs::OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .open(out.join(format!("{label}.{ext}")))
                    .unwrap()
                    .write_all(&data)
                    .unwrap();
            }
        }
    }
    println!("R109_NATIVE_METALLIC_REFERENCE_PASS");
}
