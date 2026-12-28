//! Wave 1 tests covering v1.0 glTF extensions, non-triangle topologies, duplicate
//! key timestamp option, HDR & TGA decoders, and meshopt failure/budget paths.

use serde_json::{Value, json};
use tria_assets::{
    AssetError, Limits, PunctualLightKind, decode_hdr, decode_tga, load_gltf, load_gltf_with,
};
use tria_geometry::Topology;
use tria_math::Vec3;

fn push_f32(data: &mut Vec<u8>, values: &[f32]) {
    data.extend(values.iter().flat_map(|v| v.to_le_bytes()));
}

#[test]
fn non_triangle_modes_build_line_and_point_topologies() {
    let mut bytes = Vec::new();
    push_f32(&mut bytes, &[0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 1.0, 0.0]);
    bytes.extend_from_slice(&[0u16, 1, 2].map(u16::to_le_bytes).concat());

    for (mode, expected_topo, expected_indices) in [
        (0u32, Topology::PointList, vec![0u32, 1, 2]),
        (2, Topology::LineList, vec![0, 1, 1, 2, 2, 0]),
        (3, Topology::LineList, vec![0, 1, 1, 2]),
    ] {
        let doc = json!({
            "asset": { "version": "2.0" },
            "buffers": [{ "uri": "m.bin", "byteLength": bytes.len() }],
            "bufferViews": [
                { "buffer": 0, "byteOffset": 0, "byteLength": 36 },
                { "buffer": 0, "byteOffset": 36, "byteLength": 6 }
            ],
            "accessors": [
                { "bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3" },
                { "bufferView": 1, "componentType": 5123, "count": 3, "type": "SCALAR" }
            ],
            "meshes": [{ "primitives": [{ "mode": mode, "attributes": { "POSITION": 0 }, "indices": 1 }] }]
        });
        let asset = load_gltf_with(doc.to_string().as_bytes(), Limits::default(), |u| {
            (u == "m.bin").then_some(bytes.as_slice())
        })
        .unwrap();
        let mesh = &asset.meshes[0].primitives[0].mesh;
        assert_eq!(mesh.topology(), expected_topo);
        assert_eq!(mesh.indices(), expected_indices.as_slice());
        assert_eq!(mesh.triangle_count(), 0);
        // Must not fabricate triangle face normals on lines/points.
        assert_eq!(mesh.vertices()[0].normal, Vec3::ZERO);
    }

    // Mode 1 (LINES) requires even index count >= 2.
    let bad = json!({
        "asset": { "version": "2.0" },
        "buffers": [{ "uri": "m.bin", "byteLength": bytes.len() }],
        "bufferViews": [
            { "buffer": 0, "byteOffset": 0, "byteLength": 36 },
            { "buffer": 0, "byteOffset": 36, "byteLength": 6 }
        ],
        "accessors": [
            { "bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3" },
            { "bufferView": 1, "componentType": 5123, "count": 3, "type": "SCALAR" }
        ],
        "meshes": [{ "primitives": [{ "mode": 1, "attributes": { "POSITION": 0 }, "indices": 1 }] }]
    });
    assert!(matches!(
        load_gltf_with(bad.to_string().as_bytes(), Limits::default(), |u| {
            (u == "m.bin").then_some(bytes.as_slice())
        }),
        Err(AssetError::Invalid("index count for topology"))
    ));
}

#[test]
fn geometry_streams_and_morph_targets_populate_mesh_data() {
    let mut bytes = Vec::new();
    // 3 vertices: pos(36) + normal(36) + tangent(48) + uv0(24) + uv1(24) + color(48) + joints(12) + weights(48) + morph_pos(36) + morph_nrm(36) + morph_tan(36)
    let pos_off = bytes.len();
    push_f32(&mut bytes, &[0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0]);
    let nrm_off = bytes.len();
    push_f32(&mut bytes, &[0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0]);
    let tan_off = bytes.len();
    push_f32(
        &mut bytes,
        &[1.0, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 1.0],
    );
    let uv0_off = bytes.len();
    push_f32(&mut bytes, &[0.0, 0.0, 1.0, 0.0, 0.0, 1.0]);
    let uv1_off = bytes.len();
    push_f32(&mut bytes, &[0.2, 0.3, 0.8, 0.3, 0.2, 0.9]);
    let col_off = bytes.len();
    push_f32(
        &mut bytes,
        &[1.0, 0.0, 0.0, 1.0, 0.0, 1.0, 0.0, 1.0, 0.0, 0.0, 1.0, 1.0],
    );
    let jnt_off = bytes.len();
    bytes.extend_from_slice(&[0u8, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
    let wgt_off = bytes.len();
    push_f32(
        &mut bytes,
        &[1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0],
    );
    let mpos_off = bytes.len();
    push_f32(&mut bytes, &[0.0, 0.5, 0.0, 0.0, 0.5, 0.0, 0.0, 0.5, 0.0]);
    let mnrm_off = bytes.len();
    push_f32(&mut bytes, &[0.0, 0.1, 0.0, 0.0, 0.1, 0.0, 0.0, 0.1, 0.0]);
    let mtan_off = bytes.len();
    push_f32(&mut bytes, &[0.1, 2.0, 0.0, 0.1, 2.0, 0.0, 0.1, 2.0, 0.0]);

    let mut doc = json!({
        "asset": { "version": "2.0" },
        "buffers": [{ "uri": "g.bin", "byteLength": bytes.len() }],
        "bufferViews": [
            { "buffer": 0, "byteOffset": pos_off, "byteLength": 36 },
            { "buffer": 0, "byteOffset": nrm_off, "byteLength": 36 },
            { "buffer": 0, "byteOffset": tan_off, "byteLength": 48 },
            { "buffer": 0, "byteOffset": uv0_off, "byteLength": 24 },
            { "buffer": 0, "byteOffset": uv1_off, "byteLength": 24 },
            { "buffer": 0, "byteOffset": col_off, "byteLength": 48 },
            { "buffer": 0, "byteOffset": jnt_off, "byteLength": 12 },
            { "buffer": 0, "byteOffset": wgt_off, "byteLength": 48 },
            { "buffer": 0, "byteOffset": mpos_off, "byteLength": 36 },
            { "buffer": 0, "byteOffset": mnrm_off, "byteLength": 36 },
            { "buffer": 0, "byteOffset": mtan_off, "byteLength": 36 }
        ],
        "accessors": [
            { "bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3" },
            { "bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC3" },
            { "bufferView": 2, "componentType": 5126, "count": 3, "type": "VEC4" },
            { "bufferView": 3, "componentType": 5126, "count": 3, "type": "VEC2" },
            { "bufferView": 4, "componentType": 5126, "count": 3, "type": "VEC2" },
            { "bufferView": 5, "componentType": 5126, "count": 3, "type": "VEC4" },
            { "bufferView": 6, "componentType": 5121, "count": 3, "type": "VEC4" },
            { "bufferView": 7, "componentType": 5126, "count": 3, "type": "VEC4" },
            { "bufferView": 8, "componentType": 5126, "count": 3, "type": "VEC3" },
            { "bufferView": 9, "componentType": 5126, "count": 3, "type": "VEC3" },
            { "bufferView": 10, "componentType": 5126, "count": 3, "type": "VEC3" }
        ],
        "meshes": [{
            "extras": { "targetNames": ["lift"] },
            "primitives": [{
                "attributes": {
                    "POSITION": 0, "NORMAL": 1, "TANGENT": 2,
                    "TEXCOORD_0": 3, "TEXCOORD_1": 4, "COLOR_0": 5,
                    "JOINTS_0": 6, "WEIGHTS_0": 7
                },
                "targets": [{ "POSITION": 8, "NORMAL": 9, "TANGENT": 10 }]
            }]
        }]
    });
    let asset = load_gltf_with(doc.to_string().as_bytes(), Limits::default(), |u| {
        (u == "g.bin").then_some(bytes.as_slice())
    })
    .unwrap();
    let mesh = &asset.meshes[0].primitives[0].mesh;
    assert_eq!(mesh.tangents().unwrap().len(), 3);
    assert_eq!(mesh.uv1().unwrap()[1], [0.8, 0.3]);
    assert_eq!(mesh.colors().unwrap()[0], [1.0, 0.0, 0.0, 1.0]);
    assert_eq!(mesh.joints().unwrap()[0], [0, 0, 0, 0]);
    assert_eq!(mesh.weights().unwrap()[0], [1.0, 0.0, 0.0, 0.0]);
    assert_eq!(mesh.morph_targets().len(), 1);
    assert_eq!(mesh.morph_targets()[0].name.as_deref(), Some("lift"));
    assert_eq!(mesh.morph_targets()[0].tangent_deltas[0], [0.1, 2.0, 0.0]);

    let primitive = &asset.meshes[0].primitives[0];
    let bent = primitive.morphed(&[0.5]).unwrap();
    assert_eq!(bent.tangents().unwrap()[0], [1.05, 1.0, 0.0, 1.0]);
    assert_eq!(bent.colors(), mesh.colors());
    assert_eq!(bent.uv1(), mesh.uv1());
    assert!(
        bent.morph_targets().is_empty(),
        "a baked pose must not be applied twice"
    );
    assert_eq!(
        primitive.morphed(&[-0.5]).unwrap().tangents().unwrap()[0],
        [0.95, -1.0, 0.0, 1.0]
    );
    assert_eq!(mesh.tangents().unwrap()[0], [1.0, 0.0, 0.0, 1.0]);
    assert!(
        primitive.morphed(&[f32::MAX]).is_err(),
        "finite weights may still overflow tangent components"
    );

    doc["meshes"][0]["primitives"][0]["attributes"]
        .as_object_mut()
        .unwrap()
        .remove("TANGENT");
    let invalid = load_gltf_with(doc.to_string().as_bytes(), Limits::default(), |u| {
        (u == "g.bin").then_some(bytes.as_slice())
    });
    assert!(matches!(
        invalid,
        Err(AssetError::Invalid("morph tangent without base tangent"))
    ));
}

#[test]
fn punctual_lights_and_material_extensions_parse_with_validation() {
    let doc = json!({
        "asset": { "version": "2.0" },
        "extensionsUsed": [
            "KHR_lights_punctual",
            "KHR_materials_clearcoat",
            "KHR_materials_sheen",
            "KHR_materials_ior",
            "KHR_materials_iridescence",
            "KHR_materials_transmission",
            "KHR_materials_emissive_strength",
            "KHR_materials_specular",
            "KHR_materials_anisotropy"
        ],
        "extensions": {
            "KHR_lights_punctual": {
                "lights": [
                    { "name": "sun", "type": "directional", "color": [1.0, 0.9, 0.8], "intensity": 3.0 },
                    { "name": "bulb", "type": "point", "color": [0.2, 0.5, 1.0], "intensity": 12.0, "range": 15.0 },
                    { "name": "spot", "type": "spot", "intensity": 20.0, "spot": { "innerConeAngle": 0.1, "outerConeAngle": 0.5 } }
                ]
            }
        },
        "materials": [{
            "emissiveFactor": [1.0, 0.5, 0.25],
            "extensions": {
                "KHR_materials_clearcoat": { "clearcoatFactor": 0.8, "clearcoatRoughnessFactor": 0.05 },
                "KHR_materials_sheen": { "sheenColorFactor": [0.7, 0.2, 0.1], "sheenRoughnessFactor": 0.4 },
                "KHR_materials_ior": { "ior": 1.6 },
                "KHR_materials_iridescence": { "iridescenceFactor": 0.5, "iridescenceIor": 1.4, "iridescenceThicknessMinimum": 120.0, "iridescenceThicknessMaximum": 480.0 },
                "KHR_materials_transmission": { "transmissionFactor": 0.9 },
                "KHR_materials_volume": { "thicknessFactor": 0.5, "attenuationDistance": 2.0, "attenuationColor": [0.5, 0.75, 1.0] },
                "KHR_materials_emissive_strength": { "emissiveStrength": 5.0 },
                "KHR_materials_specular": { "specularFactor": 0.7, "specularColorFactor": [1.0, 0.9, 0.7] },
                "KHR_materials_anisotropy": { "anisotropyStrength": 0.4, "anisotropyRotation": -2.0 }
            }
        }],
        "nodes": [
            { "extensions": { "KHR_lights_punctual": { "light": 0 } } },
            { "translation": [1.0, 2.0, 3.0], "extensions": { "KHR_lights_punctual": { "light": 1 } } },
            { "extensions": { "KHR_lights_punctual": { "light": 2 } } }
        ]
    });
    let asset = load_gltf(doc.to_string().as_bytes()).unwrap();
    assert_eq!(asset.lights.len(), 3);
    assert_eq!(asset.lights[0].kind, PunctualLightKind::Directional);
    assert_eq!(asset.lights[1].range, Some(15.0));
    assert_eq!(asset.lights[2].outer_cone_angle, 0.5);
    assert_eq!(asset.nodes[1].light, Some(1));
    let m = &asset.materials[0];
    assert_eq!(m.effective_emissive(), [5.0, 2.5, 1.25]);
    assert_eq!(m.pbr_extensions.ior, 1.6);
    assert_eq!(m.pbr_extensions.transmission_factor, 0.9);
    assert_eq!(m.pbr_extensions.thickness_factor, 0.5);
    assert_eq!(m.pbr_extensions.attenuation_distance, Some(2.0));
    assert_eq!(m.pbr_extensions.attenuation_color, [0.5, 0.75, 1.0]);
    assert_eq!(m.pbr_extensions.clearcoat_factor, 0.8);
    assert_eq!(m.pbr_extensions.iridescence_thickness_max, 480.0);
    assert_eq!(m.pbr_extensions.specular_factor, 0.7);
    assert_eq!(m.pbr_extensions.anisotropy_strength, 0.4);
    assert_eq!(m.pbr_extensions.anisotropy_rotation, -2.0);
    assert!(asset.warnings.is_empty(), "{:?}", asset.warnings);

    // A volume without numbers is clear and thin, and wrong numbers are refused.
    let volume = |value: serde_json::Value| {
        let mut doc = doc.clone();
        doc["materials"][0]["extensions"]["KHR_materials_volume"] = value;
        load_gltf(doc.to_string().as_bytes()).map(|asset| {
            let ext = asset.materials[0].pbr_extensions;
            (ext.thickness_factor, ext.attenuation_distance)
        })
    };
    assert_eq!(volume(json!({})).unwrap(), (0.0, None));
    for wrong in [
        json!({ "thicknessFactor": -1.0 }),
        json!({ "attenuationDistance": 0.0 }),
        json!({ "attenuationColor": [2.0, 0.0, 0.0] }),
        json!({ "thicknessTexture": { "index": 0 } }),
    ] {
        assert!(volume(wrong.clone()).is_err(), "{wrong}");
    }

    // Invalid light index fails closed.
    let mut bad = doc;
    bad["nodes"][0]["extensions"]["KHR_lights_punctual"]["light"] = json!(99);
    assert!(load_gltf(bad.to_string().as_bytes()).is_err());
}

#[test]
fn ignored_extension_textures_are_reported() {
    let with = |extensions: Value| {
        let doc = json!({
            "asset": { "version": "2.0" },
            "images": [{ "uri": "a.png" }],
            "textures": [{ "source": 0 }],
            "materials": [{}, { "name": "hood", "extensions": extensions }]
        });
        load_gltf(doc.to_string().as_bytes())
    };
    let asset = with(json!({
        "KHR_materials_specular": { "specularColorTexture": { "index": 0 } },
        "KHR_materials_anisotropy": {
            "anisotropyStrength": 0.5, "anisotropyTexture": { "index": 0 }
        }
    }))
    .unwrap();
    assert_eq!(
        asset.warnings,
        [
            "material 1 (\"hood\"): the textures of KHR_materials_specular are ignored, its \
             factors are used",
            "material 1 (\"hood\"): the textures of KHR_materials_anisotropy are ignored, its \
             factors are used",
        ]
    );
    let ext = asset.materials[1].pbr_extensions;
    assert_eq!(
        (ext.anisotropy_strength, ext.anisotropy_texture),
        (0.5, Some(0))
    );

    for bad in [
        json!({ "KHR_materials_specular": { "specularTexture": { "index": 1 } } }),
        json!({ "KHR_materials_anisotropy": { "anisotropyTexture": { "index": 1 } } }),
        json!({ "KHR_materials_anisotropy": { "anisotropyStrength": 1.5 } }),
        json!({ "KHR_materials_anisotropy": { "anisotropyRotation": 1e39 } }),
    ] {
        assert!(with(bad.clone()).is_err(), "{bad}");
    }
}

#[test]
fn duplicate_animation_key_times_gated_by_limits_flag() {
    let mut bytes = Vec::new();
    push_f32(&mut bytes, &[0.0, 0.5, 0.5, 1.0]);
    push_f32(
        &mut bytes,
        &[
            0.0, 0.0, 0.0, // t=0.0
            1.0, 0.0, 0.0, // t=0.5 (first)
            2.0, 0.0, 0.0, // t=0.5 (kept last)
            3.0, 0.0, 0.0, // t=1.0
        ],
    );
    let doc = json!({
        "asset": { "version": "2.0" },
        "buffers": [{ "uri": "a.bin", "byteLength": bytes.len() }],
        "bufferViews": [
            { "buffer": 0, "byteOffset": 0, "byteLength": 16 },
            { "buffer": 0, "byteOffset": 16, "byteLength": 48 }
        ],
        "accessors": [
            { "bufferView": 0, "componentType": 5126, "count": 4, "type": "SCALAR" },
            { "bufferView": 1, "componentType": 5126, "count": 4, "type": "VEC3" }
        ],
        "nodes": [{ "name": "mover" }],
        "animations": [{
            "name": "dup",
            "samplers": [{ "input": 0, "output": 1, "interpolation": "LINEAR" }],
            "channels": [{ "sampler": 0, "target": { "node": 0, "path": "translation" } }]
        }]
    });
    assert!(matches!(
        load_gltf_with(doc.to_string().as_bytes(), Limits::default(), |u| {
            (u == "a.bin").then_some(bytes.as_slice())
        }),
        Err(AssetError::Invalid("animation key times"))
    ));
    let permissive = Limits {
        allow_duplicate_key_times: true,
        ..Default::default()
    };
    let asset = load_gltf_with(doc.to_string().as_bytes(), permissive, |u| {
        (u == "a.bin").then_some(bytes.as_slice())
    })
    .unwrap();
    assert!(
        asset
            .warnings
            .iter()
            .any(|w| w.contains("collapsed 1 duplicate"))
    );
    let mut inst = asset.instantiate().unwrap();
    let clip = asset.animations[0].clip(&inst).unwrap().unwrap();
    clip.apply(&mut inst.scene, 0.5, tria_animation::Playback::Once)
        .unwrap();
    assert_eq!(
        inst.scene
            .node(inst.nodes[0].unwrap())
            .unwrap()
            .transform()
            .translation(),
        Vec3::new(2.0, 0.0, 0.0)
    );

    // Strictly decreasing timestamps still rejected even when duplicates allowed.
    let mut dec = bytes;
    dec[8..12].copy_from_slice(&0.25_f32.to_le_bytes());
    assert!(matches!(
        load_gltf_with(doc.to_string().as_bytes(), permissive, |u| {
            (u == "a.bin").then_some(dec.as_slice())
        }),
        Err(AssetError::Invalid("animation key times"))
    ));
}

#[test]
fn hdr_decoder_handles_flat_and_rle_and_rejects_malformed() {
    // 2x2 flat RGBE image (value 1.0 = (128, 128, 128, 129)).
    let mut flat = b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 2 +X 2\n".to_vec();
    flat.extend_from_slice(&[
        128, 128, 128, 129, 0, 0, 0, 0, 255, 0, 0, 128, 0, 255, 0, 130,
    ]);
    let img = decode_hdr(&flat, Limits::default()).unwrap();
    assert_eq!((img.width, img.height), (2, 2));
    assert!((img.data[0] - 1.0).abs() < 1e-4);
    assert_eq!(&img.data[3..6], &[0.0, 0.0, 0.0]);
    assert!((img.data[9 + 1] - (255.0 * (2.0_f32).powi(-6))).abs() < 1e-4);

    // 8x1 adaptive RLE scanline.
    let mut rle = b"#?RGBE\nFORMAT=32-bit_rle_rgbe\n\n-Y 1 +X 8\n".to_vec();
    rle.extend_from_slice(&[2, 2, 0, 8]);
    rle.extend_from_slice(&[128 + 8, 128]); // R = 128 * 8
    rle.extend_from_slice(&[128 + 8, 64]); // G = 64 * 8
    rle.extend_from_slice(&[128 + 8, 0]); // B = 0 * 8
    rle.extend_from_slice(&[128 + 8, 129]); // E = 129 * 8 (scale = 2^-7 = 1/128)
    let rle_img = decode_hdr(&rle, Limits::default()).unwrap();
    assert_eq!((rle_img.width, rle_img.height), (8, 1));
    assert!((rle_img.data[0] - 1.0).abs() < 1e-4);
    assert!((rle_img.data[1] - 0.5).abs() < 1e-4);
    assert_eq!(rle_img.data[2], 0.0);

    // Truncated payload and invalid magic fail closed.
    assert!(decode_hdr(&rle[..rle.len() - 1], Limits::default()).is_err());
    assert!(decode_hdr(b"not an hdr", Limits::default()).is_err());
}

#[test]
fn tga_decoder_handles_uncompressed_rle_and_reports_short_payload() {
    // 2x1 uncompressed 24bpp BGR, top-to-bottom (descriptor = 0x20).
    let mut tga = vec![0u8; 18];
    tga[2] = 2;
    tga[12..14].copy_from_slice(&2u16.to_le_bytes());
    tga[14..16].copy_from_slice(&1u16.to_le_bytes());
    tga[16] = 24;
    tga[17] = 0x20;
    tga.extend_from_slice(&[10, 20, 30, 40, 50, 60]);
    let img = decode_tga(&tga, Limits::default()).unwrap();
    assert_eq!(&img.pixels, &[30, 20, 10, 255, 60, 50, 40, 255]);

    // Truncated by 2 bytes reports exact shortfall.
    let err = decode_tga(&tga[..tga.len() - 2], Limits::default()).unwrap_err();
    assert!(err.to_string().contains("short by 2 bytes"), "got: {err}");

    // 2x2 RLE 32bpp BGRA, bottom-to-top (descriptor = 0x08).
    let mut rle = vec![0u8; 18];
    rle[2] = 10;
    rle[12..14].copy_from_slice(&2u16.to_le_bytes());
    rle[14..16].copy_from_slice(&2u16.to_le_bytes());
    rle[16] = 32;
    rle[17] = 0x08;
    // Run of 2 pixels (row 0 = bottom): blue
    rle.extend_from_slice(&[0x80 | 1, 255, 0, 0, 128]);
    // Literal 2 pixels (row 1 = top): red, green
    rle.extend_from_slice(&[1, 0, 0, 255, 255, 0, 255, 0, 255]);
    let rle_img = decode_tga(&rle, Limits::default()).unwrap();
    assert_eq!(&rle_img.pixels[..8], &[255, 0, 0, 255, 0, 255, 0, 255]);
    assert_eq!(&rle_img.pixels[8..16], &[0, 0, 255, 128, 0, 0, 255, 128]);
}

#[test]
fn meshopt_fallback_rejects_malformed_and_missing_extension() {
    let doc = json!({
        "asset": { "version": "2.0" },
        "extensionsRequired": ["EXT_meshopt_compression"],
        "buffers": [
            { "uri": "c.bin", "byteLength": 4 },
            { "byteLength": 16, "extensions": { "EXT_meshopt_compression": { "fallback": true } } }
        ],
        "bufferViews": [{
            "buffer": 1,
            "byteLength": 16,
            "extensions": {
                "EXT_meshopt_compression": {
                    "buffer": 0,
                    "byteLength": 4,
                    "byteStride": 4,
                    "mode": "ATTRIBUTES",
                    "count": 4
                }
            }
        }]
    });
    let res = load_gltf_with(doc.to_string().as_bytes(), Limits::default(), |u| {
        (u == "c.bin").then_some(&[0xa0, 0, 0, 0][..])
    });
    assert!(matches!(res, Err(AssetError::Decode(_))));
}

#[test]
fn real_threejs_hdr_and_tga_corpus_if_present() {
    let Ok(dir) = std::env::var("TRIA_ASSET_CORPUS_DIR") else {
        return;
    };
    let base = std::path::PathBuf::from(dir);
    let hdr_dir = base.join("hdr_samples");
    if hdr_dir.exists() {
        let mut ok_count = 0usize;
        for entry in std::fs::read_dir(hdr_dir).unwrap() {
            let p = entry.unwrap().path();
            let bytes = std::fs::read(&p).unwrap();
            let img = decode_hdr(&bytes, Limits::default())
                .unwrap_or_else(|e| panic!("HDR failed for {:?}: {e}", p.file_name()));
            assert!(img.width > 0 && img.height > 0);
            assert_eq!(img.data.len(), img.width as usize * img.height as usize * 3);
            assert!(img.data.iter().all(|v| v.is_finite() && *v >= 0.0));
            ok_count += 1;
        }
        assert!(ok_count >= 19, "expected 19 real HDR files, got {ok_count}");
    }
    let tga_dir = base.join("tga_samples");
    if tga_dir.exists() {
        let diff = std::fs::read(tga_dir.join("windmill_diffuse.tga")).unwrap();
        let err = decode_tga(&diff, Limits::default()).unwrap_err();
        assert!(err.to_string().contains("short by 431 bytes"), "got: {err}");
        let norm = std::fs::read(tga_dir.join("windmill_normal.tga")).unwrap();
        let img = decode_tga(&norm, Limits::default()).unwrap();
        assert_eq!((img.width, img.height), (2048, 2048));
        assert_eq!(img.pixels.len(), 2048 * 2048 * 4);
    }
}

#[cfg(feature = "draco")]
#[test]
fn draco_primitive_rejects_malformed_stream_and_missing_view() {
    let doc = json!({
        "asset": { "version": "2.0" },
        "extensionsRequired": ["KHR_draco_mesh_compression"],
        "buffers": [{ "uri": "d.bin", "byteLength": 16 }],
        "bufferViews": [{ "buffer": 0, "byteLength": 16 }],
        "meshes": [{
            "primitives": [{
                "attributes": {},
                "extensions": {
                    "KHR_draco_mesh_compression": {
                        "bufferView": 0,
                        "attributes": { "POSITION": 0 }
                    }
                }
            }]
        }]
    });
    let res = load_gltf_with(doc.to_string().as_bytes(), Limits::default(), |u| {
        (u == "d.bin").then_some(&[0u8; 16][..])
    });
    assert!(matches!(res, Err(AssetError::Decode(_))));
}

#[cfg(feature = "ktx2")]
#[test]
fn ktx2_decoder_rejects_bad_magic_and_truncated_container() {
    assert!(tria_assets::decode_ktx2(b"not ktx2", Limits::default()).is_err());
    let mut header = b"\xabKTX 20\xbb\r\n\x1a\n".to_vec();
    header.resize(32, 0);
    assert!(tria_assets::decode_ktx2(&header, Limits::default()).is_err());
}

#[test]
fn normalized_animation_rotation_and_weights_outputs_decode_and_reject_unnormalized() {
    let mut buf = Vec::new();
    // 0..8: times [0.0, 1.0]
    for t in [0.0_f32, 1.0_f32] {
        buf.extend_from_slice(&t.to_le_bytes());
    }
    // 8..24: rotations as normalized i16 VEC4 (identity, 180deg Y)
    for q in [[0_i16, 0, 0, i16::MAX], [0, i16::MAX, 0, 0]] {
        for c in q {
            buf.extend_from_slice(&c.to_le_bytes());
        }
    }
    // 24..26: weights as normalized u8 SCALAR [0, 255]
    buf.extend_from_slice(&[0_u8, 255_u8]);
    buf.extend_from_slice(&[0_u8, 0_u8]); // pad to 28
    // 28..64: triangle positions (3 VEC3 f32)
    for p in [[0.0_f32, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]] {
        for c in p {
            buf.extend_from_slice(&c.to_le_bytes());
        }
    }
    // 64..100: morph delta positions (3 VEC3 f32)
    for p in [[0.0_f32, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]] {
        for c in p {
            buf.extend_from_slice(&c.to_le_bytes());
        }
    }
    let make_doc = |rot_norm: bool, weight_norm: bool| {
        json!({
            "asset": { "version": "2.0" },
            "buffers": [{ "uri": "a.bin", "byteLength": buf.len() }],
            "bufferViews": [
                { "buffer": 0, "byteOffset": 0, "byteLength": 8 },
                { "buffer": 0, "byteOffset": 8, "byteLength": 16 },
                { "buffer": 0, "byteOffset": 24, "byteLength": 2 },
                { "buffer": 0, "byteOffset": 28, "byteLength": 36 },
                { "buffer": 0, "byteOffset": 64, "byteLength": 36 }
            ],
            "accessors": [
                { "bufferView": 0, "componentType": 5126, "count": 2, "type": "SCALAR" },
                { "bufferView": 1, "componentType": 5122, "count": 2, "type": "VEC4", "normalized": rot_norm },
                { "bufferView": 2, "componentType": 5121, "count": 2, "type": "SCALAR", "normalized": weight_norm },
                { "bufferView": 3, "componentType": 5126, "count": 3, "type": "VEC3" },
                { "bufferView": 4, "componentType": 5126, "count": 3, "type": "VEC3" }
            ],
            "meshes": [{
                "primitives": [{
                    "attributes": { "POSITION": 3 },
                    "targets": [{ "POSITION": 4 }]
                }]
            }],
            "nodes": [{ "mesh": 0 }],
            "scenes": [{ "nodes": [0] }],
            "animations": [{
                "samplers": [
                    { "input": 0, "output": 1, "interpolation": "LINEAR" },
                    { "input": 0, "output": 2, "interpolation": "LINEAR" }
                ],
                "channels": [
                    { "sampler": 0, "target": { "node": 0, "path": "rotation" } },
                    { "sampler": 1, "target": { "node": 0, "path": "weights" } }
                ]
            }]
        })
    };

    // Positive: valid normalized SHORT rotation + normalized U8 morph weight.
    let asset = load_gltf_with(
        make_doc(true, true).to_string().as_bytes(),
        Limits::default(),
        |u| (u == "a.bin").then_some(buf.as_slice()),
    )
    .expect("normalized animation outputs should decode");
    let w = asset.animations[0].weights(0, 0.5).unwrap().unwrap();
    assert!(
        (w[0] - 0.5).abs() < 0.01,
        "expected mid morph weight ~0.5, got {w:?}"
    );

    // Negative: unnormalized integer rotation or morph weight must be rejected.
    let bad_rot = load_gltf_with(
        make_doc(false, true).to_string().as_bytes(),
        Limits::default(),
        |u| (u == "a.bin").then_some(buf.as_slice()),
    );
    assert!(matches!(
        bad_rot,
        Err(AssetError::Invalid(
            "invalid attribute component or normalization"
        ))
    ));

    let bad_w = load_gltf_with(
        make_doc(true, false).to_string().as_bytes(),
        Limits::default(),
        |u| (u == "a.bin").then_some(buf.as_slice()),
    );
    assert!(matches!(
        bad_w,
        Err(AssetError::Invalid(
            "invalid attribute component or normalization"
        ))
    ));
}
