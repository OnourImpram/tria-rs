//! R73 test-only native omission oracle. The current exporter is deliberately
//! unchanged: compare its complete JSON to the native structured loss report.
use super::*;

fn static_glb() -> Vec<u8> {
    // Original unlit CCW triangle, no sidecars, textures or runtime state.
    let mut data = Vec::new();
    for f in [
        -0.8_f32, -0.6, 0.0, 0.8, -0.6, 0.0, 0.0, 0.8, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0,
        1.0,
    ] {
        data.extend_from_slice(&f.to_le_bytes());
    }
    for i in [0_u16, 1, 2] {
        data.extend_from_slice(&i.to_le_bytes());
    }
    assert_eq!(data.len(), 78);
    data.resize(80, 0);
    let mut json = br#"{"asset":{"version":"2.0","generator":"Tria R73 independently authored static triangle"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"name":"R73StaticTriangle","mesh":0}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]}],"materials":[{"name":"R73StaticRed","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1]}}],"buffers":[{"byteLength":78}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":6,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.8,-0.6,0],"max":[0.8,0.8,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"}]}"#.to_vec();
    json.resize(json.len().next_multiple_of(4), b' ');
    let mut glb = b"glTF".to_vec();
    glb.extend_from_slice(&2_u32.to_le_bytes());
    glb.extend_from_slice(
        &u32::try_from(28 + json.len() + data.len())
            .unwrap()
            .to_le_bytes(),
    );
    glb.extend_from_slice(&u32::try_from(json.len()).unwrap().to_le_bytes());
    glb.extend_from_slice(&0x4e4f534a_u32.to_le_bytes());
    glb.extend_from_slice(&json);
    glb.extend_from_slice(&u32::try_from(data.len()).unwrap().to_le_bytes());
    glb.extend_from_slice(&0x004e4942_u32.to_le_bytes());
    glb.extend_from_slice(&data);
    glb
}

fn save(out: &Option<std::path::PathBuf>, name: &str, bytes: &[u8]) {
    if let Some(dir) = out {
        let path = dir.join(name);
        assert!(!path.exists());
        std::fs::write(path, bytes).unwrap();
    }
}

#[test]
fn r73_native_export_document_and_omission_oracle() {
    // Root actual helper explicitly supplies a new output directory. Ordinary
    // native suite still executes all four assertions without writing files.
    let out = std::env::var_os("TRIA_R73_JSON_EXPORT_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists(), "do not clobber native evidence");
        std::fs::create_dir(dir).unwrap();
    }
    let glb = static_glb();
    save(&out, "r73-static.glb", &glb);
    let mut rows = Vec::new();
    for (name, mode, required) in [
        ("gallery", 0_u32, &["textures"][..]),
        ("ribbon", 4, &["skinning", "morph_targets"][..]),
        ("shader", 7, &["shading_model"][..]),
        ("static", SCENE_COUNT, &[][..]),
    ] {
        let (mut exhibit, yaw, pitch, zoom) = if mode == SCENE_COUNT {
            (Exhibit::load(&glb).unwrap(), 0.45, 0.24, 1.0)
        } else {
            let spec = &scenes::SCENE_SPECS[mode as usize];
            (
                Exhibit::new(mode).unwrap(),
                spec.default_yaw,
                spec.default_pitch,
                spec.default_zoom,
            )
        };
        let (frame, camera) = exhibit
            .frame_sized(96, 72, 0.0, yaw, pitch, zoom, -0.28)
            .unwrap();
        let legacy = exhibit.export_scene_json().unwrap();
        let (document, omitted) =
            SceneDocument::from_stage_with_left_out(&exhibit.stage, camera).unwrap();
        assert_eq!(legacy, document.to_json().unwrap(), "{name}");
        assert_eq!(legacy, exhibit.export_scene_json().unwrap(), "{name}");
        assert_eq!(
            SceneDocument::from_json(&legacy)
                .unwrap()
                .to_json()
                .unwrap(),
            legacy,
            "{name}"
        );
        assert!(!document.nodes.is_empty());
        if required.is_empty() {
            assert!(
                omitted.is_empty(),
                "static fixture has unexpected omissions: {omitted:?}"
            );
            let (stage, _) = document.into_stage().unwrap();
            assert!(
                stage.scene.world_nodes().unwrap().iter().any(|n| stage
                    .scene
                    .node(n.id)
                    .unwrap()
                    .name()
                    == "R73StaticTriangle")
            );
        }
        for code in required {
            assert!(
                omitted.iter().any(|x| x.code == *code),
                "{name}: {omitted:?}"
            );
        }
        let mut unique = std::collections::HashSet::new();
        let records = omitted
            .iter()
            .map(|x| {
                assert!(!x.code.is_empty() && !x.path.is_empty() && !x.message.is_empty());
                assert!(
                    unique.insert((x.code, &x.path)),
                    "duplicate omission: {x:?}"
                );
                format!(
                    r#"{{"code":"{}","path":"{}","message":"{}"}}"#,
                    escape_json(x.code),
                    escape_json(&x.path),
                    escape_json(x.message)
                )
            })
            .collect::<Vec<_>>()
            .join(",");
        let mut fb = SoftwareFramebuffer::new(96, 72).unwrap();
        fb.render(&frame).unwrap();
        let pixels = fb.rgba8();
        assert_eq!(pixels.len(), 96 * 72 * 4);
        assert!(pixels.as_chunks::<4>().0.iter().any(|p| p != &pixels[..4]));
        save(&out, &format!("native-{name}.json"), legacy.as_bytes());
        save(&out, &format!("native-{name}.rgba"), pixels);
        let row = format!(
            r#"{{"name":"{name}","mode":{mode},"documentBytes":{},"rgbaBytes":{},"omissions":[{records}]}}"#,
            legacy.len(),
            pixels.len()
        );
        println!("R73_EXPORT_NATIVE {row}");
        rows.push(row);
    }
    let oracle = format!(
        "{{\"schema\":\"tria-r73-native-export-omission-oracle-v1\",\"viewport\":[96,72],\"fixtureBytes\":{},\"rows\":[{}]}}\n",
        glb.len(),
        rows.join(",")
    );
    save(&out, "oracle.json", oracle.as_bytes());
}
