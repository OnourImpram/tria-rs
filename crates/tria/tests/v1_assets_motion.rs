//! Wave 1 integration tests for full 5-map PBR glTF import, punctual lights, and GPU skin/morph emission.
#![cfg(feature = "assets")]

use tria::prelude::*;

const RIBBON: &[u8] = include_bytes!("../../tria-assets/fixtures/ribbon.glb");

fn b64_encode(input: &[u8]) -> String {
    const TABLE: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut out = String::with_capacity(input.len().div_ceil(3) * 4);
    for chunk in input.chunks(3) {
        let b0 = u32::from(chunk[0]);
        let b1 = if chunk.len() > 1 {
            u32::from(chunk[1])
        } else {
            0
        };
        let b2 = if chunk.len() > 2 {
            u32::from(chunk[2])
        } else {
            0
        };
        let n = (b0 << 16) | (b1 << 8) | b2;
        out.push(TABLE[((n >> 18) & 63) as usize] as char);
        out.push(TABLE[((n >> 12) & 63) as usize] as char);
        out.push(if chunk.len() > 1 {
            TABLE[((n >> 6) & 63) as usize] as char
        } else {
            '='
        });
        out.push(if chunk.len() > 2 {
            TABLE[(n & 63) as usize] as char
        } else {
            '='
        });
    }
    out
}

fn png_1x1(rgba: [u8; 4]) -> String {
    let raw = [0u8, rgba[0], rgba[1], rgba[2], rgba[3]];
    let adler = {
        let mut s1 = 1u32;
        let mut s2 = 0u32;
        for &b in &raw {
            s1 = (s1 + u32::from(b)) % 65521;
            s2 = (s2 + s1) % 65521;
        }
        (s2 << 16) | s1
    };
    let mut zlib = vec![0x78, 0x01, 0x01, 0x05, 0x00, 0xfa, 0xff];
    zlib.extend_from_slice(&raw);
    zlib.extend_from_slice(&adler.to_be_bytes());

    let mut out = b"\x89PNG\r\n\x1a\n".to_vec();
    let chunk = |out: &mut Vec<u8>, tag: &[u8; 4], body: &[u8]| {
        out.extend_from_slice(&(body.len() as u32).to_be_bytes());
        out.extend_from_slice(tag);
        out.extend_from_slice(body);
        let mut crc = 0xffff_ffffu32;
        for &b in tag.iter().chain(body) {
            crc ^= u32::from(b);
            for _ in 0..8 {
                crc = if (crc & 1) != 0 {
                    (crc >> 1) ^ 0xedb8_8320
                } else {
                    crc >> 1
                };
            }
        }
        out.extend_from_slice(&(!crc).to_be_bytes());
    };
    chunk(&mut out, b"IHDR", &[0, 0, 0, 1, 0, 0, 0, 1, 8, 6, 0, 0, 0]);
    chunk(&mut out, b"IDAT", &zlib);
    chunk(&mut out, b"IEND", &[]);
    format!("data:image/png;base64,{}", b64_encode(&out))
}

#[test]
fn imported_propagates_all_five_pbr_maps_color_spaces_extensions_and_lights() {
    let mut bin = Vec::new();
    for v in [0.0f32, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0] {
        bin.extend_from_slice(&v.to_le_bytes());
    }
    for v in [0.0f32, 0.0, 1.0, 0.0, 0.0, 1.0] {
        bin.extend_from_slice(&v.to_le_bytes());
    }
    let bin_uri = format!("data:application/octet-stream;base64,{}", b64_encode(&bin));
    let png = png_1x1([200, 150, 100, 255]);
    let json = format!(
        r#"{{
        "asset": {{ "version": "2.0" }},
        "buffers": [{{ "uri": "{bin_uri}", "byteLength": {} }}],
        "bufferViews": [
            {{ "buffer": 0, "byteOffset": 0, "byteLength": 36 }},
            {{ "buffer": 0, "byteOffset": 36, "byteLength": 24 }}
        ],
        "accessors": [
            {{ "bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3" }},
            {{ "bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC2" }}
        ],
        "images": [{{ "uri": "{png}" }}],
        "textures": [{{ "source": 0 }}],
        "extensionsUsed": [
            "KHR_lights_punctual",
            "KHR_materials_clearcoat",
            "KHR_materials_sheen",
            "KHR_materials_ior",
            "KHR_materials_iridescence",
            "KHR_materials_transmission",
            "KHR_materials_emissive_strength",
            "KHR_texture_transform"
        ],
        "extensions": {{
            "KHR_lights_punctual": {{
                "lights": [
                    {{ "type": "directional", "color": [1.0, 1.0, 0.9], "intensity": 2.5 }},
                    {{ "type": "point", "color": [0.3, 0.6, 1.0], "intensity": 8.0, "range": 10.0 }},
                    {{ "type": "spot", "color": [1.0, 0.4, 0.2], "intensity": 12.0, "range": 20.0 }}
                ]
            }}
        }},
        "materials": [{{
            "doubleSided": true,
            "emissiveFactor": [0.5, 0.25, 0.1],
            "pbrMetallicRoughness": {{
                "baseColorTexture": {{ "index": 0, "extensions": {{ "KHR_texture_transform": {{ "scale": [2.0, 2.0] }} }} }},
                "metallicRoughnessTexture": {{ "index": 0, "extensions": {{ "KHR_texture_transform": {{ "offset": [0.1, 0.2] }} }} }}
            }},
            "normalTexture": {{ "index": 0, "scale": 1.4 }},
            "occlusionTexture": {{ "index": 0, "strength": 0.7 }},
            "emissiveTexture": {{ "index": 0 }},
            "extensions": {{
                "KHR_materials_clearcoat": {{ "clearcoatFactor": 0.6, "clearcoatRoughnessFactor": 0.1 }},
                "KHR_materials_sheen": {{ "sheenColorFactor": [0.5, 0.4, 0.3], "sheenRoughnessFactor": 0.5 }},
                "KHR_materials_ior": {{ "ior": 1.52 }},
                "KHR_materials_iridescence": {{ "iridescenceFactor": 0.4, "iridescenceIor": 1.35, "iridescenceThicknessMaximum": 420.0 }},
                "KHR_materials_transmission": {{ "transmissionFactor": 0.3 }},
                "KHR_materials_emissive_strength": {{ "emissiveStrength": 6.5 }}
            }}
        }}],
        "meshes": [{{ "primitives": [{{ "attributes": {{ "POSITION": 0, "TEXCOORD_0": 1 }}, "material": 0 }}] }}],
        "nodes": [
            {{ "mesh": 0 }},
            {{ "extensions": {{ "KHR_lights_punctual": {{ "light": 0 }} }} }},
            {{ "translation": [2.0, 3.0, 4.0], "extensions": {{ "KHR_lights_punctual": {{ "light": 1 }} }} }},
            {{ "translation": [0.0, 5.0, 0.0], "extensions": {{ "KHR_lights_punctual": {{ "light": 2 }} }} }}
        ]
    }}"#,
        bin.len()
    );
    let asset = tria::assets::load_gltf(json.as_bytes()).unwrap();
    let imported = Imported::from_asset(&asset).unwrap();
    let frame = imported
        .stage
        .extract(Mat4::IDENTITY, Vec3::Z, false)
        .unwrap();
    assert_eq!(frame.draws.len(), 1);
    let m = &frame.draws[0].material;
    assert_eq!(m.texture.as_ref().unwrap().color_space(), ColorSpace::Srgb);
    assert_eq!(
        m.emissive_texture.as_ref().unwrap().color_space(),
        ColorSpace::Srgb
    );
    assert_eq!(
        m.normal_texture.as_ref().unwrap().color_space(),
        ColorSpace::Linear
    );
    assert_eq!(
        m.metallic_roughness_texture.as_ref().unwrap().color_space(),
        ColorSpace::Linear
    );
    assert_eq!(
        m.occlusion_texture.as_ref().unwrap().color_space(),
        ColorSpace::Linear
    );
    assert_eq!(m.base_color_uv.scale, [2.0, 2.0]);
    assert_eq!(m.metallic_roughness_uv.offset, [0.1, 0.2]);
    assert_eq!(m.normal_scale, 1.4);
    assert_eq!(m.occlusion_strength, 0.7);
    assert_eq!(m.emissive_strength, 6.5);
    assert_eq!(m.clearcoat, 0.6);
    assert_eq!(m.sheen_color, [0.5, 0.4, 0.3]);
    assert_eq!(m.ior, 1.52);
    assert_eq!(m.iridescence, 0.4);
    assert_eq!(m.iridescence_thickness, 420.0);
    assert_eq!(m.transmission, 0.3);
    assert!(m.double_sided);
    assert_eq!(m.shading_model, ShadingModel::Physical);
    assert!(frame.lights.sun.is_some());
    assert_eq!(frame.lights.points.len(), 1);
    assert_eq!(frame.lights.points[0].position, Vec3::new(2.0, 3.0, 4.0));
    assert_eq!(frame.lights.spots.len(), 1);
    assert_eq!(frame.lights.spots[0].position, Vec3::new(0.0, 5.0, 0.0));
}

#[test]
fn motion_sample_gpu_emits_skin_palette_and_morph_weights_without_destroying_rest_mesh() {
    let mut imported = Imported::glb(RIBBON).unwrap();
    imported
        .motion
        .sample_gpu(&mut imported.stage, 0, 1.0, Playback::Once)
        .unwrap();
    let gpu_frame = imported
        .stage
        .extract(Mat4::IDENTITY, Vec3::Z, false)
        .unwrap();
    assert_eq!(gpu_frame.skin_palettes.len(), 1);
    assert_eq!(gpu_frame.draws[0].skin_index, Some(0));
    assert_eq!(gpu_frame.draws[0].morph_weights, vec![1.0]);
    assert_eq!(gpu_frame.draws[0].mesh.vertices()[4].position.z, 0.0);
    assert!(gpu_frame.draws[0].mesh.joints().is_some());
    assert!(gpu_frame.draws[0].mesh.weights().is_some());
    assert_eq!(gpu_frame.draws[0].mesh.morph_targets().len(), 1);

    imported
        .motion
        .sample(&mut imported.stage, 0, 1.0, Playback::Once)
        .unwrap();
    let cpu_frame = imported
        .stage
        .extract(Mat4::IDENTITY, Vec3::Z, false)
        .unwrap();
    assert!(cpu_frame.skin_palettes.is_empty());
    assert_eq!(cpu_frame.draws[0].skin_index, None);
    assert_eq!(cpu_frame.draws[0].mesh.vertices()[4].position.z, 1.0);
}

#[test]
fn stage_texture_budget_rejects_oversized_allocations() {
    let mut bin = Vec::new();
    for v in [0.0f32, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0] {
        bin.extend_from_slice(&v.to_le_bytes());
    }
    for v in [0.0f32, 0.0, 1.0, 0.0, 0.0, 1.0] {
        bin.extend_from_slice(&v.to_le_bytes());
    }
    let bin_uri = format!("data:application/octet-stream;base64,{}", b64_encode(&bin));
    let png = png_1x1([255, 0, 0, 255]);
    let json = format!(
        r#"{{
        "asset": {{ "version": "2.0" }},
        "buffers": [{{ "uri": "{bin_uri}", "byteLength": {} }}],
        "bufferViews": [
            {{ "buffer": 0, "byteOffset": 0, "byteLength": 36 }},
            {{ "buffer": 0, "byteOffset": 36, "byteLength": 24 }}
        ],
        "accessors": [
            {{ "bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3" }},
            {{ "bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC2" }}
        ],
        "images": [{{ "uri": "{png}" }}],
        "textures": [{{ "source": 0 }}],
        "materials": [{{ "pbrMetallicRoughness": {{ "baseColorTexture": {{ "index": 0 }} }} }}],
        "meshes": [{{ "primitives": [{{ "attributes": {{ "POSITION": 0, "TEXCOORD_0": 1 }}, "material": 0 }}] }}],
        "nodes": [{{ "mesh": 0 }}]
    }}"#,
        bin.len()
    );
    let asset = tria::assets::load_gltf(json.as_bytes()).unwrap();
    // 1x1 RGBA8 = 4 bytes; a 3-byte budget must fail closed with AssetError::Limit.
    let err = Imported::from_asset_with_texture_budget(&asset, 3)
        .err()
        .expect("expected budget rejection");
    assert!(
        matches!(
            err,
            tria::ImportError::Asset(tria::assets::AssetError::Limit("decoded stage textures"))
        ),
        "unexpected error: {err}"
    );
    // 4-byte budget succeeds.
    assert!(Imported::from_asset_with_texture_budget(&asset, 4).is_ok());
}

/// One normal-mapped triangle with a tangent-only morph. The normal map has a
/// strong component along +U, so turning the tangent changes actual lighting.
fn tangent_morph() -> Imported {
    let mut bin = Vec::new();
    for values in [
        vec![-0.8f32, -0.8, 0.0, 0.8, -0.8, 0.0, 0.0, 0.8, 0.0],
        [0.0, 0.0, 1.0].repeat(3),
        [1.0, 0.0, 0.0, -1.0].repeat(3),
        vec![0.0, 0.0, 1.0, 0.0, 0.5, 1.0],
        [-1.0, 1.0, 0.0].repeat(3),
        vec![0.0, 1.0],
        vec![0.0, 1.0],
    ] {
        bin.extend(values.into_iter().flat_map(f32::to_le_bytes));
    }
    let uri = format!("data:application/octet-stream;base64,{}", b64_encode(&bin));
    let png = png_1x1([218, 128, 218, 255]);
    let json = format!(
        r#"{{
        "asset": {{"version":"2.0"}},
        "buffers":[{{"uri":"{uri}","byteLength":{}}}],
        "bufferViews":[
            {{"buffer":0,"byteOffset":0,"byteLength":36}},
            {{"buffer":0,"byteOffset":36,"byteLength":36}},
            {{"buffer":0,"byteOffset":72,"byteLength":48}},
            {{"buffer":0,"byteOffset":120,"byteLength":24}},
            {{"buffer":0,"byteOffset":144,"byteLength":36}},
            {{"buffer":0,"byteOffset":180,"byteLength":8}},
            {{"buffer":0,"byteOffset":188,"byteLength":8}}
        ],
        "accessors":[
            {{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.8,-0.8,0],"max":[0.8,0.8,0]}},
            {{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"}},
            {{"bufferView":2,"componentType":5126,"count":3,"type":"VEC4"}},
            {{"bufferView":3,"componentType":5126,"count":3,"type":"VEC2"}},
            {{"bufferView":4,"componentType":5126,"count":3,"type":"VEC3"}},
            {{"bufferView":5,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]}},
            {{"bufferView":6,"componentType":5126,"count":2,"type":"SCALAR"}}
        ],
        "images":[{{"uri":"{png}"}}],"textures":[{{"source":0}}],
        "materials":[{{"normalTexture":{{"index":0}},"pbrMetallicRoughness":{{"metallicFactor":0}}}}],
        "meshes":[{{"weights":[0],"primitives":[{{"attributes":{{"POSITION":0,"NORMAL":1,"TANGENT":2,"TEXCOORD_0":3}},"material":0,"targets":[{{"TANGENT":4}}]}}]}}],
        "nodes":[{{"mesh":0}}],"scenes":[{{"nodes":[0]}}],"scene":0,
        "animations":[{{"samplers":[{{"input":5,"output":6}}],"channels":[{{"sampler":0,"target":{{"node":0,"path":"weights"}}}}]}}]
    }}"#,
        bin.len()
    );
    Imported::gltf(&json, |_| None).unwrap()
}

#[test]
fn tangent_morph_render_matches_cpu_and_gpu_rest_geometry_and_round_trip() {
    let mut imported = tangent_morph();
    imported.stage.lights.sun = Some(Sun {
        direction: Vec3::new(
            std::f32::consts::FRAC_1_SQRT_2,
            0.0,
            std::f32::consts::FRAC_1_SQRT_2,
        ),
        color: [2.0; 3],
    });
    let camera = PerspectiveCamera::new(
        Vec3::new(0.0, 0.0, 3.0),
        Vec3::ZERO,
        Vec3::Y,
        0.8,
        1.0,
        0.1,
        20.0,
    )
    .unwrap();
    let image = |stage: &Stage| {
        let frame = stage
            .extract_with_camera(
                camera.view_matrix().unwrap(),
                camera.projection_matrix().unwrap(),
                camera.eye(),
                true,
            )
            .unwrap();
        let mut fb = SoftwareFramebuffer::new(64, 64).unwrap();
        fb.render(&frame).unwrap();
        fb
    };
    let rest = image(&imported.stage);
    let handle = imported.stage.node_bindings(imported.nodes[0].unwrap())[0].mesh;
    imported
        .motion
        .sample(&mut imported.stage, 0, 1.0, Playback::Once)
        .unwrap();
    let cpu = image(&imported.stage);
    assert_eq!(
        imported
            .stage
            .meshes
            .get(handle)
            .unwrap()
            .tangents()
            .unwrap()[0],
        [0.0, 1.0, 0.0, -1.0]
    );
    assert_ne!(
        cpu.checksum(),
        rest.checksum(),
        "turning a normal-map axis must change pixels"
    );

    // This path keeps the original streams and active weights for GPU work.
    // Rendering them with SoftwareFramebuffer exercises its GPU-rest deformation code.
    imported
        .motion
        .sample_gpu(&mut imported.stage, 0, 1.0, Playback::Once)
        .unwrap();
    assert_eq!(
        imported
            .stage
            .meshes
            .get(handle)
            .unwrap()
            .tangents()
            .unwrap()[0],
        [1.0, 0.0, 0.0, -1.0]
    );
    let gpu_rest = image(&imported.stage);
    assert_eq!(cpu.compare(&gpu_rest, 1).unwrap().changed_pixels, 0);
    let bytes = tria::export::GlbExport::new(&imported.stage)
        .to_bytes()
        .unwrap();
    let asset = tria::assets::load_glb(&bytes).unwrap();
    assert_eq!(
        asset.meshes[0].primitives[0].mesh.morph_targets()[0].tangent_deltas[0],
        [-1.0, 1.0, 0.0]
    );
    let roundtrip = Imported::from_asset(&asset).unwrap();
    let binding = roundtrip.stage.node_bindings(roundtrip.nodes[0].unwrap())[0];
    assert_eq!(
        roundtrip
            .stage
            .meshes
            .get(binding.mesh)
            .unwrap()
            .tangents()
            .unwrap()[0],
        [0.0, 1.0, 0.0, -1.0]
    );
    assert_eq!(
        cpu.compare(&image(&roundtrip.stage), 1)
            .unwrap()
            .changed_pixels,
        0
    );

    imported
        .motion
        .sample(&mut imported.stage, 0, 0.0, Playback::Once)
        .unwrap();
    assert_eq!(
        rest.compare(&image(&imported.stage), 1)
            .unwrap()
            .changed_pixels,
        0
    );
}

#[test]
fn tangent_morph_export_preserves_direction_and_refuses_overflow() {
    let mut imported = tangent_morph();
    let node = imported.nodes[0].unwrap();
    imported
        .motion
        .sample_gpu(&mut imported.stage, 0, 1.0, Playback::Once)
        .unwrap();
    let handle = imported.stage.node_bindings(node)[0].mesh;
    let mut mesh = (**imported.stage.meshes.get(handle).unwrap()).clone();
    mesh.set_tangents(Some(vec![[2.0, 0.0, 0.0, -1.0]; 3]))
        .unwrap();
    let mut targets = mesh.morph_targets().to_vec();
    targets[0].tangent_deltas = vec![[-2.0, 2.0, 0.0]; 3];
    mesh.set_morph_targets(targets).unwrap();
    imported.stage.meshes.replace(handle, mesh.clone()).unwrap();

    // GLB normalizes non-unit rest tangents, which requires the same scaling on
    // the attached tangent deltas. Otherwise the final normal-map axis turns.
    let bytes = tria::export::GlbExport::new(&imported.stage)
        .to_bytes()
        .unwrap();
    let asset = tria::assets::load_glb(&bytes).unwrap();
    let p = &asset.meshes[0].primitives[0];
    assert_eq!(
        p.mesh.morph_targets()[0].tangent_deltas[0],
        [-1.0, 1.0, 0.0]
    );
    assert_eq!(
        p.morphed(&[1.0]).unwrap().tangents().unwrap()[0],
        [0.0, 1.0, 0.0, -1.0]
    );

    // A finite authored weight can overflow a tangent with no position/normal
    // changes. Export must reject that pose, not produce a file it cannot read.
    mesh.set_tangents(Some(vec![[1.0, 0.0, 0.0, -1.0]; 3]))
        .unwrap();
    imported.stage.meshes.replace(handle, mesh).unwrap();
    imported.stage.set_node_morph_weights(node, vec![f32::MAX]);
    let error = tria::export::GlbExport::new(&imported.stage)
        .to_bytes()
        .unwrap_err();
    assert!(error.to_string().contains("tangent"), "{error}");
}
