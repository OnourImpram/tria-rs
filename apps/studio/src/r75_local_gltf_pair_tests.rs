//! R75 test-only oracle: caller-owned literal glTF dependencies already work
//! in the native reader. No new Studio pair-import API is used here.
use super::*;
use std::borrow::Cow;

const LEFT: &str = "R75PairRed";
const RIGHT: &str = "R75PairBlue";
const BIN_NAME: &str = "R75Geometry.bin";
const POSITIONS: [Vec3; 3] = [
    Vec3::new(-0.375, -0.375, 0.0),
    Vec3::new(0.375, -0.375, 0.0),
    Vec3::new(0.0, 0.5, 0.0),
];

fn fixtures() -> (Vec<u8>, Vec<u8>, Vec<u8>, Vec<u8>) {
    let mut bin = Vec::new();
    for v in POSITIONS {
        for x in [v.x, v.y, v.z] {
            bin.extend_from_slice(&x.to_le_bytes());
        }
    }
    for _ in 0..3 {
        for x in [0.0_f32, 0.0, 1.0] {
            bin.extend_from_slice(&x.to_le_bytes());
        }
    }
    for i in [0_u16, 1, 2] {
        bin.extend_from_slice(&i.to_le_bytes());
    }
    assert_eq!(bin.len(), 78);
    let template = r#"{"asset":{"version":"2.0","generator":"Tria R75 independent paired glTF"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0,1]}],"nodes":[{"name":"R75PairRed","mesh":0,"translation":[-0.625,0,0]},{"name":"R75PairBlue","mesh":1,"translation":[0.625,0,0]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]}],"materials":[{"name":"red","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1]}},{"name":"blue","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0,0,1,1]}}],"buffers":[{"byteLength":78__URI__}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":6,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.375,-0.375,0],"max":[0.375,0.5,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"}]}"#;
    let external = template
        .replace("__URI__", r#","uri":"R75Geometry.bin""#)
        .into_bytes();
    // This constant encodes only the above 78 authored bytes; independent
    // guard compares its decoded bytes, not just the data-URI prefix.
    let embedded = template.replace("__URI__", r#","uri":"data:application/octet-stream;base64,AADAvgAAwL4AAAAAAADAPgAAwL4AAAAAAAAAAAAAAD8AAAAAAAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAAAAAAAAAAAAIA/AAABAAIA""#).into_bytes();
    let mut json = template.replace("__URI__", "").into_bytes();
    json.resize(json.len().next_multiple_of(4), b' ');
    let mut padded = bin.clone();
    padded.resize(padded.len().next_multiple_of(4), 0);
    let mut glb = b"glTF".to_vec();
    glb.extend_from_slice(&2_u32.to_le_bytes());
    glb.extend_from_slice(
        &u32::try_from(28 + json.len() + padded.len())
            .unwrap()
            .to_le_bytes(),
    );
    glb.extend_from_slice(&u32::try_from(json.len()).unwrap().to_le_bytes());
    glb.extend_from_slice(&0x4e4f534a_u32.to_le_bytes());
    glb.extend_from_slice(&json);
    glb.extend_from_slice(&u32::try_from(padded.len()).unwrap().to_le_bytes());
    glb.extend_from_slice(&0x004e4942_u32.to_le_bytes());
    glb.extend_from_slice(&padded);
    (external, bin, embedded, glb)
}

fn assert_asset(asset: &tria_assets::Asset) {
    assert!(asset.animations.is_empty() && asset.skins.is_empty() && asset.images.is_empty());
    let nodes: Vec<_> = asset.nodes.iter().filter(|n| n.mesh.is_some()).collect();
    assert_eq!(
        nodes.iter().map(|n| n.name.as_str()).collect::<Vec<_>>(),
        [LEFT, RIGHT]
    );
    for n in nodes {
        let (x, color) = if n.name == LEFT {
            (-0.625, [1.0, 0.0, 0.0, 1.0])
        } else {
            assert_eq!(n.name, RIGHT);
            (0.625, [0.0, 0.0, 1.0, 1.0])
        };
        assert_eq!(n.transform.translation(), Vec3::new(x, 0.0, 0.0));
        let mesh = &asset.meshes[n.mesh.unwrap()];
        assert_eq!(mesh.primitives.len(), 1);
        let p = &mesh.primitives[0];
        assert_eq!(p.mesh.topology(), Topology::TriangleList);
        assert_eq!(p.mesh.indices(), &[0, 1, 2]);
        assert_eq!(
            p.mesh
                .vertices()
                .iter()
                .map(|v| v.position)
                .collect::<Vec<_>>(),
            POSITIONS
        );
        assert!(p.mesh.vertices().iter().all(|v| v.normal == Vec3::Z));
        assert!(p.influences.is_none() && p.morph_targets.is_empty());
        let mat = &asset.materials[p.material.unwrap()];
        assert!(mat.unlit && mat.base_color_texture.is_none());
        assert_eq!(mat.base_color, color);
    }
}

fn frame_pixels(stage: &Stage, frame: Frame) -> Vec<u8> {
    let hit = |x| {
        frame
            .pick(Ray::new(Vec3::new(x, -0.1, 2.0), -Vec3::Z).unwrap())
            .map(|h| stage.scene.node(h.node).unwrap().name().to_owned())
            .unwrap_or_default()
    };
    assert_eq!([hit(-0.625), hit(0.625), hit(0.0)], [LEFT, RIGHT, ""]);
    let mut fb = SoftwareFramebuffer::new(96, 72).unwrap();
    fb.render(&frame).unwrap();
    let p = fb.rgba8();
    assert_eq!(p.len(), 96 * 72 * 4);
    assert!(p.as_chunks::<4>().0.iter().any(|v| v != &p[..4]));
    p.to_vec()
}

fn direct(parsed: tria_assets::ParsedGltf) -> Vec<u8> {
    assert_asset(parsed.asset());
    let imported = Imported::from_parsed_gltf(&parsed).unwrap();
    let frame = imported
        .stage
        .extract(Mat4::IDENTITY, Vec3::Z * 2.0, false)
        .unwrap();
    frame_pixels(&imported.stage, frame)
}

fn studio_pixels(source: &[u8], glb_eligible: bool) -> Vec<u8> {
    let mut e = Exhibit::load(source).unwrap();
    assert_eq!(e.can_export_static_glb(), glb_eligible);
    assert!(!e.can_undo() && !e.can_redo() && e.selected_name().is_empty());
    let (frame, _) = e.frame_sized(96, 72, 0.0, 0.0, 0.0, 1.0, -0.28).unwrap();
    frame_pixels(&e.stage, frame)
}

fn save(out: &Option<std::path::PathBuf>, name: &str, bytes: &[u8]) {
    if let Some(dir) = out {
        let path = dir.join(name);
        assert!(!path.exists());
        std::fs::write(path, bytes).unwrap();
    }
}

#[test]
fn r75_native_literal_gltf_dependency_and_standalone_twins() {
    let out = std::env::var_os("TRIA_R75_LOCAL_PAIR_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    let (external, bin, embedded, glb) = fixtures();
    for (n, b) in [
        ("r75-paired.gltf", &external),
        (BIN_NAME, &bin),
        ("r75-embedded.gltf", &embedded),
        ("r75-embedded.glb", &glb),
    ] {
        save(&out, n, b);
    }
    let limits = Limits::default();
    assert_eq!(
        tria_assets::inspect_gltf_dependencies(&external, limits).unwrap(),
        [BIN_NAME]
    );
    for source in [&embedded, &glb] {
        assert!(
            tria_assets::inspect_gltf_dependencies(source, limits)
                .unwrap()
                .is_empty()
        );
    }
    let error = match Exhibit::load(&external) {
        Ok(_) => panic!("unresolved external geometry was accepted"),
        Err(error) => error.to_string(),
    };
    assert_eq!(error, r#"missing resource "R75Geometry.bin""#);
    assert!(
        matches!(tria_assets::load_gltf_with_sampler_filters(&external, limits, |_| None),
        Err(tria_assets::AssetError::MissingResource(name)) if name == BIN_NAME)
    );
    assert!(
        tria_assets::load_gltf_with_sampler_filters(&external, limits, |uri| (uri == BIN_NAME)
            .then_some(Cow::Borrowed(&bin[..bin.len() - 1])))
        .is_err()
    );
    let mut calls = Vec::new();
    let resolved = tria_assets::load_gltf_with_sampler_filters(&external, limits, |uri| {
        calls.push(uri.to_owned());
        (uri == BIN_NAME).then_some(Cow::Borrowed(bin.as_slice()))
    })
    .unwrap();
    assert_eq!(calls, [BIN_NAME]);
    let external_pixels = direct(resolved);
    let json_pixels = direct(
        tria_assets::load_gltf_with_sampler_filters(&embedded, limits, |_| {
            panic!("embedded JSON unexpectedly requested a companion")
        })
        .unwrap(),
    );
    let glb_pixels = direct(
        tria_assets::load_gltf_with_sampler_filters(&glb, limits, |_| {
            panic!("embedded GLB unexpectedly requested a companion")
        })
        .unwrap(),
    );
    assert_eq!(external_pixels, json_pixels);
    assert_eq!(external_pixels, glb_pixels);
    let studio_json = studio_pixels(&embedded, false);
    let studio_glb = studio_pixels(&glb, true);
    assert_eq!(studio_json, studio_glb);
    let mut rows = Vec::new();
    for (name, pixels) in [
        ("resolved-external", external_pixels),
        ("embedded-json", json_pixels),
        ("embedded-glb", glb_pixels),
        ("studio-embedded-json", studio_json),
        ("studio-embedded-glb", studio_glb),
    ] {
        save(&out, &format!("native-{name}.rgba"), &pixels);
        let row = format!(
            r#"{{"name":"{name}","rgbaBytes":{},"leftHit":"{LEFT}","rightHit":"{RIGHT}","centerMiss":true}}"#,
            pixels.len()
        );
        println!("R75_PAIR_NATIVE {row}");
        rows.push(row);
    }
    let oracle = format!(
        r#"{{"schema":"tria-r75-native-local-pair-oracle-v1","viewport":[96,72],"dependency":"{BIN_NAME}","externalBytes":{},"companionBytes":{},"embeddedJsonBytes":{},"embeddedGlbBytes":{},"missingResource":true,"shortCompanionDenied":true,"directResolverCalls":["{BIN_NAME}"],"embeddedResolverCalls":0,"studioBinaryOnlyExportRetained":true,"rows":[{}]}}"#,
        external.len(),
        bin.len(),
        embedded.len(),
        glb.len(),
        rows.join(",")
    );
    println!("R75_PAIR_CONTROL dependency={BIN_NAME} missing=true short=true embedded=true");
    save(&out, "oracle.json", &(oracle + "\n").into_bytes());
}
