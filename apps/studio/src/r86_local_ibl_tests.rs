//! R86 test-only existing native local HDR adoption and independent restoration reference.
//! Manual reference restoration does not represent a product-side user operation.
use super::*;

const NAMES: [&str; 3] = ["R86IblRoot", "R86IblEdit", "R86IblReference"];
const ROWS: [&str; 11] = [
    "before",
    "edited",
    "prior",
    "hdr-a",
    "a-low",
    "hdr-b-low",
    "b-target",
    "invalid",
    "reference-restored",
    "reference-redo",
    "reference-undo",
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
const BEFORE: Vec3 = Vec3::new(-0.75, 0.0, 0.0);
const EDITED: Vec3 = Vec3::new(-0.75, 0.25, 0.0);

fn fixture() -> Vec<u8> {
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
    let mut json = br#"{"asset":{"version":"2.0","generator":"Tria R86 local IBL restoration literal"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R86IblRoot","children":[1,2]},{"name":"R86IblEdit","mesh":0,"translation":[-0.75,0,0]},{"name":"R86IblReference","mesh":1,"translation":[0.75,0,0]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]}],"materials":[{"name":"R86Copper","pbrMetallicRoughness":{"baseColorFactor":[0.875,0.5,0.25,1],"metallicFactor":0.75,"roughnessFactor":0.125}},{"name":"R86Gray","pbrMetallicRoughness":{"baseColorFactor":[0.5,0.5,0.5,1],"metallicFactor":0.5,"roughnessFactor":0.5}}],"buffers":[{"byteLength":192}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":72,"target":34962},{"buffer":0,"byteOffset":144,"byteLength":48,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":6,"type":"VEC3","min":[-0.5,-0.5,-0.5],"max":[0.5,0.5,0.5]},{"bufferView":1,"componentType":5126,"count":6,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":24,"type":"SCALAR"}]}"#.to_vec();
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
const HDR_HEADER: &[u8] = b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 2 +X 4\n";
fn hdr(blue: bool) -> Vec<u8> {
    let mut b = HDR_HEADER.to_vec();
    for i in 0..8 {
        let v = if blue {
            if i % 2 == 0 {
                [16, 24, 224, 131]
            } else {
                [24, 32, 200, 131]
            }
        } else if i % 2 == 0 {
            [224, 24, 16, 131]
        } else {
            [200, 32, 24, 131]
        };
        b.extend_from_slice(&v);
    }
    b
}
fn check_wire(b: &[u8], blue: bool) -> Vec<f32> {
    let d = tria_assets::decode_hdr(b, Limits::default()).unwrap();
    assert_eq!((d.width, d.height), (4, 2));
    let a = if blue {
        [0.5_f32, 0.75, 7.0]
    } else {
        [7.0, 0.75, 0.5]
    };
    let z = if blue {
        [0.75_f32, 1.0, 6.25]
    } else {
        [6.25, 1.0, 0.75]
    };
    let want = [a, z, a, z, a, z, a, z].concat();
    assert_eq!(d.data, want);
    want
}
fn save(out: &Option<std::path::PathBuf>, name: &str, bytes: &[u8]) {
    if let Some(dir) = out {
        let p = dir.join(name);
        assert!(!p.exists());
        std::fs::write(p, bytes).unwrap();
    }
}
fn ids(e: &Exhibit) -> [NodeId; 3] {
    let w = e.stage.scene.world_nodes().unwrap();
    assert_eq!(w.len(), 3);
    let ids = [w[0].id, w[1].id, w[2].id];
    assert!(ids[0].get() > 0 && ids.windows(2).all(|v| v[0].get() < v[1].get()));
    for (i, &id) in ids.iter().enumerate() {
        let n = e.stage.scene.node(id).unwrap();
        assert_eq!(n.name(), NAMES[i]);
        assert_eq!(n.parent(), (i != 0).then_some(ids[0]));
        assert!(n.is_visible());
    }
    ids
}
// The Studio crate intentionally has no serde_json dependency. Emit the
// exact fixture JSON using its existing string escaper and finite typed native
// values. The independent Python guard still parses every complete raw row.
fn env_value(e: &Exhibit) -> String {
    let map=e.stage.environment.as_ref().map_or_else(||"null".to_owned(), |m| {
        let source=match &m.map {
            EnvironmentMap::ProceduralSky{zenith,horizon,ground}=>format!(r#"{{"kind":"procedural","zenith":{zenith:?},"horizon":{horizon:?},"ground":{ground:?}}}"#),
            EnvironmentMap::EquirectangularHdr{width,height,data}=>format!(r#"{{"kind":"hdr","width":{width},"height":{height},"linearRgb":{:?}}}"#,&data[..]),
        };
        format!(r#"{{"source":{source},"intensity":{:?},"sh":{{"coeff":{:?},"intensity":{:?}}}}}"#,m.intensity,m.sh9.sh_coefficients,m.sh9.intensity)
    });
    let light = e.stage.lights.environment.map_or_else(
        || "null".to_owned(),
        |m| {
            format!(
                r#"{{"coeff":{:?},"intensity":{:?}}}"#,
                m.sh_coefficients, m.intensity
            )
        },
    );
    let (_, omissions) = e.scene_document_for_export().unwrap();
    let omissions = omissions
        .iter()
        .map(|o| {
            format!(
                r#"{{"code":"{}","path":"{}","message":"{}"}}"#,
                escape_json(o.code),
                escape_json(&o.path),
                escape_json(o.message)
            )
        })
        .collect::<Vec<_>>()
        .join(",");
    format!(
        r#"{{"map":{map},"light":{light},"settingIntensity":{:?},"omissions":[{omissions}]}}"#,
        e.settings.ibl_intensity
    )
}
type Snapshot = (Vec<u8>, String, Vec<u8>, String, String);
fn capture(
    e: &mut Exhibit,
    out: &Option<std::path::PathBuf>,
    label: &str,
    nodes: [NodeId; 3],
    pos: Vec3,
) -> Snapshot {
    assert_eq!(ids(e), nodes);
    assert_eq!(e.chosen, Some(nodes[1]));
    assert!(!e.gizmo_visible && !e.gizmo.is_dragging());
    let n = e.stage.scene.node(nodes[1]).unwrap();
    assert_eq!(n.transform().translation(), pos);
    assert_eq!(n.transform().rotation(), Quat::IDENTITY);
    assert_eq!(n.transform().scale(), Vec3::new(1.0, 1.0, 1.0));
    assert_eq!(
        e.stage
            .scene
            .node(nodes[2])
            .unwrap()
            .transform()
            .translation(),
        Vec3::new(0.75, 0.0, 0.0)
    );
    let (f, _) = e.frame_sized(128, 96, 0.0, 0.35, 0.2, 1.0, -0.28).unwrap();
    assert_eq!(f.draws.len(), 2);
    assert_eq!(f.environment, e.stage.environment);
    assert_eq!(f.lights.environment, e.stage.lights.environment);
    for d in &f.draws {
        assert_eq!(d.material.effective_shading_model(), ShadingModel::Standard);
        assert!(!d.material.unlit && !d.material.blend);
    }
    assert!(f.debug_lines.is_empty());
    let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
    fb.render(&f).unwrap();
    let pix = fb.rgba8().to_vec();
    assert_eq!(pix.len(), 128 * 96 * 4);
    assert!(pix.as_chunks::<4>().0.iter().any(|x| x != &pix[..4]));
    let doc = e.export_scene_json().unwrap();
    let glb = e.export_static_glb().unwrap();
    let tree = e.scene_tree_json();
    let env = env_value(e);
    let a = tria_assets::load_glb(&glb).unwrap();
    assert_eq!(
        a.nodes
            .iter()
            .find(|n| n.name == NAMES[1])
            .unwrap()
            .transform
            .translation(),
        pos
    );
    assert_eq!(a.lights.len(), 1);
    for (ext, b) in [
        ("rgba", pix.as_slice()),
        ("json", doc.as_bytes()),
        ("glb", glb.as_slice()),
        ("tree.json", tree.as_bytes()),
    ] {
        save(out, &format!("{label}.{ext}"), b);
    }
    save(out, &format!("{label}.env.json"), env.as_bytes());
    println!("R86_IBL_NATIVE {label}");
    (pix, doc, glb, tree, env)
}
fn nonenv(s: &str) -> SceneDocument {
    let mut doc = SceneDocument::from_json(s).unwrap();
    doc.environment = None;
    doc.sky = None;
    doc
}
fn same_nonenv(a: &Snapshot, b: &Snapshot) {
    assert_eq!(nonenv(&a.1), nonenv(&b.1));
    assert_eq!(a.2, b.2);
    assert_eq!(a.3, b.3);
}
fn assert_hdr(e: &Exhibit, data: &[f32], intensity: f32) {
    let m = e.stage.environment.as_ref().unwrap();
    let EnvironmentMap::EquirectangularHdr {
        width,
        height,
        data: raw,
    } = &m.map
    else {
        panic!("actual HDR map missing")
    };
    assert_eq!((*width, *height), (4, 2));
    assert_eq!(&raw[..], data);
    assert_eq!(m.intensity, intensity);
    assert_eq!(m.sh9.intensity, intensity);
    assert_eq!(e.stage.lights.environment, Some(m.sh9));
}
#[test]
fn r86_native_adoption_and_manual_restoration_reference() {
    let out = std::env::var_os("TRIA_R86_IBL_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    let glb = fixture();
    let a = hdr(false);
    let b = hdr(true);
    let bad = b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 2 +X 4\n\x01".to_vec();
    let da = check_wire(&a, false);
    let db = check_wire(&b, true);
    assert_ne!(da, db);
    assert!(tria_assets::decode_hdr(&bad, Limits::default()).is_err());
    for (n, v) in [
        ("r86-local-ibl.glb", &glb),
        ("r86-local-a.hdr", &a),
        ("r86-local-b.hdr", &b),
        ("r86-local-bad.hdr", &bad),
    ] {
        save(&out, n, v);
    }
    let _preflight = Exhibit::load(&glb).unwrap();
    let mut e = Exhibit::load(&glb).unwrap();
    assert!(e.can_export_static_glb() && e.physics.is_none() && e.motion.clips().next().is_none());
    let nodes = ids(&e);
    let c = nodes[1];
    assert_eq!(e.select_hierarchy_node_raw(c.get()), NAMES[1]);
    e.set_ibl_intensity(0.8);
    let original_map = e.stage.environment.clone();
    let original_light = e.stage.lights.environment;
    assert!(matches!(
        original_map.as_ref().map(|x| &x.map),
        Some(EnvironmentMap::ProceduralSky { .. })
    ));
    let prior = capture(&mut e, &out, ROWS[0], nodes, BEFORE);
    let before = *e.stage.scene.node(c).unwrap().transform();
    let mut after = before;
    after.set_translation(EDITED);
    e.history
        .execute(
            &mut e.stage,
            EditCommand::SetTransform {
                node: c,
                before,
                after,
                transaction_id: None,
            },
        )
        .unwrap();
    let edited = capture(&mut e, &out, ROWS[1], nodes, EDITED);
    assert_ne!(prior.0, edited.0);
    assert_ne!(prior.1, edited.1);
    assert_ne!(prior.2, edited.2);
    assert!(e.undo().unwrap());
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 1));
    assert_eq!(capture(&mut e, &out, ROWS[2], nodes, BEFORE), prior);
    assert_eq!(e.load_hdr(&a).unwrap(), (4, 2));
    assert_hdr(&e, &da, 0.8);
    let first = capture(&mut e, &out, ROWS[3], nodes, BEFORE);
    same_nonenv(&prior, &first);
    assert_ne!(prior.0, first.0);
    e.set_ibl_intensity(0.4);
    assert_hdr(&e, &da, 0.4);
    let low = capture(&mut e, &out, ROWS[4], nodes, BEFORE);
    same_nonenv(&first, &low);
    assert_ne!(first.0, low.0);
    assert_eq!(e.load_hdr(&b).unwrap(), (4, 2));
    assert_hdr(&e, &db, 0.4);
    let second = capture(&mut e, &out, ROWS[5], nodes, BEFORE);
    same_nonenv(&low, &second);
    assert_ne!(low.0, second.0);
    e.set_ibl_intensity(0.8);
    assert_hdr(&e, &db, 0.8);
    let target = capture(&mut e, &out, ROWS[6], nodes, BEFORE);
    same_nonenv(&prior, &target);
    assert_ne!(target.0, prior.0);
    assert_ne!(target.0, first.0);
    assert!(e.load_hdr(&bad).is_err());
    assert_hdr(&e, &db, 0.8);
    assert_eq!(capture(&mut e, &out, ROWS[7], nodes, BEFORE), target);
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 1));
    // Independent reference only. Restore the exact two original native options
    // at the captured final intensity; no production restore API is invoked.
    e.stage.environment = original_map.clone();
    e.stage.lights.environment = original_light;
    e.set_ibl_intensity(0.8);
    assert_eq!(e.stage.environment, original_map);
    assert_eq!(e.stage.lights.environment, original_light);
    assert_eq!(capture(&mut e, &out, ROWS[8], nodes, BEFORE), prior);
    assert_eq!((e.history.undo_len(), e.history.redo_len()), (0, 1));
    assert!(e.redo().unwrap());
    assert_eq!(capture(&mut e, &out, ROWS[9], nodes, EDITED), edited);
    assert!(e.undo().unwrap());
    assert_eq!(capture(&mut e, &out, ROWS[10], nodes, BEFORE), prior);
    let oracle = format!(
        r#"{{"schema":"tria-r86-native-local-ibl-reference-v1","viewport":[128,96],"ids":{:?},"nativeReferenceOnly":true,"manualTwoOptionRestoreExact":true,"validTwoHdrs":true,"invalidAtomic":true,"preservedRedo":true,"rows":{:?}}}"#,
        nodes.map(NodeId::get),
        ROWS
    );
    save(&out, "oracle.json", oracle.as_bytes());
    println!("R86_IBL_CONTROL {oracle}");
}
