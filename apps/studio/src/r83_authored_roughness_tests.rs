//! R83 test-only existing-history native reference, not a Studio UI claim.
use super::*;

const NAMES: [&str; 4] = ["R83Root", "R83Unique", "R83SharedA", "R83SharedB"];
const ROWS: [&str; 7] = [
    "before",
    "temporary",
    "temporary-reset",
    "reference-edited",
    "reference-undo",
    "reference-redo",
    "fresh",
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

fn fixture(kind: &str) -> Vec<u8> {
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
    let template = r#"{"asset":{"version":"2.0","generator":"Tria R83 authored roughness"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R83Root","children":[1,2,3]},{"name":"R83Unique","mesh":0,"translation":[-1.25,0,0]},{"name":"R83SharedA","mesh":1},{"name":"R83SharedB","mesh":__B_MESH__,"translation":[1.25,0,0]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}__EXTRA__]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":__SECOND__}]}__THIRD__],"materials":[{"name":"R83Copper","pbrMetallicRoughness":{"baseColorFactor":[0.875,0.5,0.25,1],"metallicFactor":0.75,"roughnessFactor":0.125}},{"name":"R83Blue","pbrMetallicRoughness":{"baseColorFactor":[0.25,0.5,0.875,1],"metallicFactor":0.5,"roughnessFactor":0.5}}__MATERIALS__],"buffers":[{"byteLength":__BYTES__}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":144,"byteLength":48,"target":34963}__VIEWS__],"accessors":[{"bufferView":0,"componentType":5126,"count":6,"type":"VEC3","min":[-0.5,-0.5,-0.5],"max":[0.5,0.5,0.5]},{"bufferView":1,"componentType":5126,"count":6,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":24,"type":"SCALAR"}__ACCESSORS__]__ANIMATION__ __EXTENSIONS__ __IMAGES__}"#;
    let (
        size,
        views,
        accessors,
        animation,
        extra,
        second,
        materials,
        extensions,
        b_mesh,
        third,
        images,
    ) = match kind {
        "static" => ("192", "", "", "", "", "1", "", "", "1", "", ""),
        "animated" => {
            for v in [0.0_f32, 1.0, -1.25, 0.0, 0.0, -1.0, 0.0, 0.0] {
                bin.extend_from_slice(&v.to_le_bytes());
            }
            (
                "224",
                r#",{"buffer":0,"byteOffset":192,"byteLength":8},{"buffer":0,"byteOffset":200,"byteLength":24}"#,
                r#",{"bufferView":3,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]},{"bufferView":4,"componentType":5126,"count":2,"type":"VEC3"}"#,
                r#","animations":[{"name":"R83Move","samplers":[{"input":3,"output":4,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":1,"path":"translation"}}]}]"#,
                "",
                "1",
                "",
                "",
                "1",
                "",
                "",
            )
        }
        "unsupported" => {
            // Independent unique unlit and textured instances: neither
            // denial can pass merely because a material handle is shared.
            for v in [
                1.0_f32, 0.5, 0.0, 0.5, 0.5, 1.0, 0.5, 0.0, 0.75, 0.75, 0.25, 0.25,
            ] {
                bin.extend_from_slice(&v.to_le_bytes());
            }
            (
                "240",
                r#",{"buffer":0,"byteOffset":192,"byteLength":48,"target":34962}"#,
                r#",{"bufferView":3,"componentType":5126,"count":6,"type":"VEC2"}"#,
                "",
                r#",{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}"#,
                "2",
                r#",{"name":"R83Unlit","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0.25,0.5,0.875,1],"metallicFactor":0,"roughnessFactor":0.5}},{"name":"R83Texture","pbrMetallicRoughness":{"baseColorFactor":[1,1,1,1],"metallicFactor":0.5,"roughnessFactor":0.5,"baseColorTexture":{"index":0}}}"#,
                r#","extensionsUsed":["KHR_materials_unlit"]"#,
                "2",
                r#",{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1,"TEXCOORD_0":3},"indices":2,"material":3}]}"#,
                r#","textures":[{"source":0}],"images":[{"uri":"data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGM40ODwHwAGBAKAhQLkFgAAAABJRU5ErkJggg=="}]"#,
            )
        }
        _ => panic!("invalid fixture kind"),
    };
    assert_eq!(bin.len(), size.parse::<usize>().unwrap());
    let mut json = template
        .replace("__BYTES__", size)
        .replace("__VIEWS__", views)
        .replace("__ACCESSORS__", accessors)
        .replace("__ANIMATION__", animation)
        .replace("__EXTRA__", extra)
        .replace("__SECOND__", second)
        .replace("__MATERIALS__", materials)
        .replace("__EXTENSIONS__", extensions)
        .replace("__B_MESH__", b_mesh)
        .replace("__THIRD__", third)
        .replace("__IMAGES__", images)
        .into_bytes();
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

fn ids(e: &Exhibit) -> [NodeId; 4] {
    let w = e.stage.scene.world_nodes().unwrap();
    assert_eq!(w.len(), 4);
    let ids = [w[0].id, w[1].id, w[2].id, w[3].id];
    assert!(ids[0].get() > 0 && ids.windows(2).all(|v| v[0].get() < v[1].get()));
    for (i, &id) in ids.iter().enumerate() {
        let n = e.stage.scene.node(id).unwrap();
        assert_eq!(n.name(), NAMES[i]);
        assert_eq!(n.parent(), (i != 0).then_some(ids[0]));
        assert_eq!(
            n.transform().translation(),
            Vec3::new([0.0, -1.25, 0.0, 1.25][i], 0.0, 0.0)
        );
        assert_eq!(n.transform().rotation(), Quat::IDENTITY);
        assert_eq!(n.transform().scale(), Vec3::new(1.0, 1.0, 1.0));
        assert!(w[i].visible);
    }
    ids
}
fn material_handle(e: &Exhibit, nodes: [NodeId; 4], rough: f32) -> tria::render::Handle<Material> {
    let b = e.stage.node_bindings(nodes[1]);
    let a = e.stage.node_bindings(nodes[2]);
    let c = e.stage.node_bindings(nodes[3]);
    assert!(e.stage.node_bindings(nodes[0]).is_empty());
    assert_eq!((b.len(), a.len(), c.len()), (1, 1, 1));
    let handle = b[0].material;
    assert_ne!(handle, a[0].material);
    assert_eq!(a[0].material, c[0].material);
    for (binding, r, m) in [(b[0], rough, 0.75), (a[0], 0.5, 0.5), (c[0], 0.5, 0.5)] {
        let material = e.stage.materials.get(binding.material).unwrap();
        material.validate().unwrap();
        assert_eq!(material.effective_shading_model(), ShadingModel::Standard);
        assert_eq!(material.roughness, r);
        assert_eq!(material.metallic, m);
        assert!(
            !material.blend
                && !material.unlit
                && !material.double_sided
                && material.alpha_cutoff.is_none()
        );
        assert!(
            material.texture.is_none()
                && material.metallic_roughness_texture.is_none()
                && material.normal_texture.is_none()
                && material.occlusion_texture.is_none()
                && material.emissive_texture.is_none()
                && material.matcap_texture.is_none()
        );
        let mesh = e.stage.meshes.get(binding.mesh).unwrap();
        assert_eq!(mesh.topology(), Topology::TriangleList);
        assert_eq!(mesh.indices().len(), 24);
    }
    handle
}

type Snapshot = (Vec<u8>, String, Vec<u8>);
fn capture(
    e: &mut Exhibit,
    out: &Option<std::path::PathBuf>,
    label: &str,
    nodes: [NodeId; 4],
    authored: f32,
    rendered: f32,
) -> Snapshot {
    assert_eq!(ids(e), nodes);
    assert_eq!(e.chosen, Some(nodes[1]));
    assert_eq!(e.gizmo.target, Some(nodes[1]));
    assert!(!e.gizmo_visible && !e.gizmo.is_dragging());
    let h = material_handle(e, nodes, authored);
    assert_eq!(e.stage.materials.get(h).unwrap().roughness, authored);
    let (f, _) = e.frame_sized(128, 96, 0.0, 0.0, 0.0, 1.0, -0.28).unwrap();
    assert_eq!(f.draws.len(), 3);
    for (id, x, r) in [
        (nodes[1], -1.25, rendered),
        (nodes[2], 0.0, 0.5),
        (nodes[3], 1.25, 0.5),
    ] {
        let d = f.draws.iter().find(|d| d.node == id).unwrap();
        assert_eq!(
            d.model.transform_point(Vec3::ZERO).unwrap(),
            Vec3::new(x, 0.0, 0.0)
        );
        assert_eq!(d.material.roughness, r);
    }
    let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
    fb.render(&f).unwrap();
    let p = fb.rgba8().to_vec();
    assert_eq!(p.len(), 128 * 96 * 4);
    assert!(p.as_chunks::<4>().0.iter().any(|v| v != &p[..4]));
    let doc = e.export_scene_json().unwrap();
    let d = SceneDocument::from_json(&doc).unwrap();
    let i = d.nodes[1].material.unwrap();
    let j = d.nodes[2].material.unwrap();
    assert_ne!(i, j);
    assert_eq!(d.nodes[3].material, Some(j));
    assert_eq!(d.materials[i].roughness, authored);
    assert_eq!(d.materials[j].roughness, 0.5);
    let glb = e.export_static_glb().unwrap();
    let a = tria_assets::load_glb(&glb).unwrap();
    assert_eq!(a.nodes.len(), 5);
    assert_eq!(a.lights.len(), 1);
    assert_eq!(a.nodes[4].name, "sun");
    assert_eq!(a.nodes[4].light, Some(0));
    assert_eq!(a.scenes[0].roots, vec![0, 4]);
    save(out, &format!("{label}.rgba"), &p);
    save(out, &format!("{label}.json"), doc.as_bytes());
    save(out, &format!("{label}.glb"), &glb);
    println!("R83_ROUGHNESS_NATIVE {label}");
    (p, doc, glb)
}

#[test]
fn r83_native_roughness_existing_history_reference() {
    let out = std::env::var_os("TRIA_R83_ROUGHNESS_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    let glb = fixture("static");
    let animated = fixture("animated");
    let unsupported = fixture("unsupported");
    save(&out, "r83-roughness.glb", &glb);
    save(&out, "r83-animated.glb", &animated);
    save(&out, "r83-unsupported.glb", &unsupported);
    let animation = Exhibit::load(&animated).unwrap();
    assert_eq!(animation.motion.clips().count(), 1);
    assert!(!animation.can_export_static_glb());
    let u = Exhibit::load(&unsupported).unwrap();
    let uids = ids(&u);
    assert!(u.can_export_static_glb());
    assert_eq!(u.stage.node_bindings(uids[1]).len(), 2);
    let um = u.stage.node_bindings(uids[2])[0].material;
    let tm = u.stage.node_bindings(uids[3])[0].material;
    assert_ne!(um, tm);
    assert!(u.stage.materials.get(um).unwrap().unlit);
    assert!(u.stage.materials.get(tm).unwrap().texture.is_some());
    assert!(!u.stage.materials.get(tm).unwrap().unlit);
    let mut e = Exhibit::load(&glb).unwrap();
    let nodes = ids(&e);
    assert!(e.can_export_static_glb() && e.motion.clips().next().is_none());
    assert_eq!(e.select_hierarchy_node_raw(nodes[1].get()), NAMES[1]);
    let handle = material_handle(&e, nodes, 0.125);
    let original = Arc::clone(e.stage.materials.get(handle).unwrap());
    let baseline = capture(&mut e, &out, ROWS[0], nodes, 0.125, 0.125);
    let (earlier, _) = e.frame_sized(128, 96, 0.0, 0.0, 0.0, 1.0, -0.28).unwrap();
    let settings = e.settings.material;
    e.set_material_override(MaterialOverride {
        active: true,
        roughness: 0.875,
        metallic: 0.75,
        ..settings
    });
    let temp = capture(&mut e, &out, ROWS[1], nodes, 0.125, 0.875);
    assert_ne!(temp.0, baseline.0);
    assert_eq!(temp.1, baseline.1);
    assert_eq!(temp.2, baseline.2);
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 0));
    assert!(Arc::ptr_eq(
        &original,
        e.stage.materials.get(handle).unwrap()
    ));
    e.set_material_override(settings);
    assert_eq!(
        capture(&mut e, &out, ROWS[2], nodes, 0.125, 0.125),
        baseline
    );
    let mut changed = (*original).clone();
    changed.roughness = 0.875;
    changed.validate().unwrap();
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetMaterial {
                handle,
                before: Box::new((*original).clone()),
                after: Box::new(changed),
            },
        )
        .unwrap();
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (1, 0));
    assert_eq!(material_handle(&e, nodes, 0.875), handle);
    assert_eq!(original.roughness, 0.125);
    assert_eq!(
        earlier
            .draws
            .iter()
            .find(|d| d.node == nodes[1])
            .unwrap()
            .material
            .roughness,
        0.125
    );
    assert!(!Arc::ptr_eq(
        &original,
        e.stage.materials.get(handle).unwrap()
    ));
    let edited = capture(&mut e, &out, ROWS[3], nodes, 0.875, 0.875);
    assert_ne!(edited.0, baseline.0);
    assert_ne!(edited.1, baseline.1);
    assert_ne!(edited.2, baseline.2);
    let d = SceneDocument::from_json(&baseline.1).unwrap();
    let mut a = SceneDocument::from_json(&edited.1).unwrap();
    let i = a.nodes[1].material.unwrap();
    assert_eq!(i, d.nodes[1].material.unwrap());
    a.materials[i].roughness = 0.125;
    assert_eq!(a, d);
    assert!(e.undo().unwrap());
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 1));
    assert_eq!(
        capture(&mut e, &out, ROWS[4], nodes, 0.125, 0.125),
        baseline
    );
    assert!(e.redo().unwrap());
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (1, 0));
    assert_eq!(capture(&mut e, &out, ROWS[5], nodes, 0.875, 0.875), edited);
    let mut fresh = Exhibit::load(&glb).unwrap();
    let fids = ids(&fresh);
    assert!(nodes[3].get() < fids[0].get());
    assert_eq!(fresh.select_hierarchy_node_raw(fids[1].get()), NAMES[1]);
    assert!(!fresh.can_undo() && !fresh.can_redo());
    assert_eq!(
        capture(&mut fresh, &out, ROWS[6], fids, 0.125, 0.125),
        baseline
    );
    let oracle = format!(
        r#"{{"schema":"tria-r83-native-roughness-reference-v1","viewport":[128,96],"ids":[{},{},{},{}],"freshIds":[{},{},{},{}],"nativeReferenceOnly":true,"uniqueAndSharedHandlesExact":true,"temporaryOverrideNotAuthored":true,"oneExistingHistoryCommand":true,"earlierFrameImmutable":true,"completeUndoRedoExact":true,"animatedStaticExportDenied":true,"unsupportedBindingsAdmitted":true,"rows":["before","temporary","temporary-reset","reference-edited","reference-undo","reference-redo","fresh"]}}"#,
        nodes[0].get(),
        nodes[1].get(),
        nodes[2].get(),
        nodes[3].get(),
        fids[0].get(),
        fids[1].get(),
        fids[2].get(),
        fids[3].get(),
    );
    save(&out, "oracle.json", oracle.as_bytes());
    println!("R83_ROUGHNESS_CONTROL {oracle}");
}
