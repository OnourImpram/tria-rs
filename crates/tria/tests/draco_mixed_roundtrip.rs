//! Real Draco+core streams survive the facade and decompressed GLB authoring.
#![cfg(feature = "assets")]

use tria::{Imported, assets::load_glb, export::GlbExport};

#[test]
fn mixed_draco_texture_transform_and_color_survive_glb_roundtrip() {
    let bytes = include_bytes!("../../tria-assets/fixtures/draco_mixed_uv_color.glb");
    let source = load_glb(bytes).unwrap();
    let stage = Imported::glb(bytes).unwrap().stage;
    let result = GlbExport::new(&stage).to_bytes().unwrap();
    let back = load_glb(&result).unwrap();
    let a = &source.meshes[0].primitives[0];
    let b = &back.meshes[0].primitives[0];
    assert_eq!(a.mesh.indices(), b.mesh.indices());
    assert_eq!(a.mesh.vertices(), b.mesh.vertices());
    assert_eq!(a.mesh.colors(), b.mesh.colors());
    assert_eq!(b.mesh.colors().unwrap(), &[[1., 0.125, 0.25, 1.]; 3]);
    let m0 = &source.materials[a.material.unwrap()];
    let m1 = &back.materials[b.material.unwrap()];
    assert_eq!(m0.uv.base_color, m1.uv.base_color);
    assert_eq!(m1.uv.base_color.offset, [0.125, 0.0]);
    let image0 = source
        .decode_texture(m0.base_color_texture.unwrap())
        .unwrap();
    let image1 = back.decode_texture(m1.base_color_texture.unwrap()).unwrap();
    assert_eq!(
        (image0.width, image0.height, image0.pixels),
        (image1.width, image1.height, image1.pixels)
    );
}

/// Retain the genuine compressed base, ordinary UV/color and PNG from the
/// independently authored R11 Blender fixture; append three shape offsets and
/// a two-key ordinary weight channel in the already verified decoded order.
fn draco_morph_glb() -> Vec<u8> {
    let original = include_bytes!("../../tria-assets/fixtures/draco_mixed_uv_color.glb");
    let len = u32::from_le_bytes(original[12..16].try_into().unwrap()) as usize;
    let mut bin = original[28 + len..].to_vec();
    assert_eq!(bin.len(), 276);
    let offsets: [f32; 9] = [0.125, 0.25, 0., 0., 0.5, -0.125, -0.25, 0.125, 0.25];
    for value in offsets.into_iter().chain([0., 1., 0., 1.]) {
        bin.extend(value.to_le_bytes());
    }
    assert_eq!(bin.len(), 328);
    // This bounded source JSON is independently authored. Base declarations
    // and existing compressed/core spans refer verbatim to the R11 original.
    let mut json = br#"{
      "asset":{"version":"2.0"},
      "extensionsUsed":["KHR_draco_mesh_compression","KHR_texture_transform"],
      "extensionsRequired":["KHR_draco_mesh_compression"],
      "scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"mesh":0,"name":"Triangle","weights":[0.25]}],
      "meshes":[{"name":"Triangle","weights":[0.25],"extras":{"targetNames":["Lift"]},
        "primitives":[{"attributes":{"POSITION":0,"NORMAL":1,"COLOR_0":3,"TEXCOORD_0":4},
          "extensions":{"KHR_draco_mesh_compression":{"bufferView":0,"attributes":{"POSITION":0,"NORMAL":1}}},
          "indices":2,"mode":4,"material":0,"targets":[{"POSITION":5}]}]}],
      "accessors":[
        {"componentType":5126,"count":3,"max":[1,0,1],"min":[-1,0,-1],"type":"VEC3"},
        {"componentType":5126,"count":3,"type":"VEC3"},
        {"componentType":5123,"count":3,"type":"SCALAR"},
        {"bufferView":1,"componentType":5126,"count":3,"type":"VEC4"},
        {"bufferView":2,"componentType":5126,"count":3,"type":"VEC2"},
        {"bufferView":4,"componentType":5126,"count":3,"type":"VEC3","min":[-0.25,0.125,-0.125],"max":[0.125,0.5,0.25]},
        {"bufferView":5,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]},
        {"bufferView":6,"componentType":5126,"count":2,"type":"SCALAR"}],
      "bufferViews":[
        {"buffer":0,"byteLength":125,"byteOffset":0},
        {"buffer":0,"byteOffset":128,"byteLength":48,"target":34962},
        {"buffer":0,"byteOffset":176,"byteLength":24,"target":34962},
        {"buffer":0,"byteOffset":200,"byteLength":75},
        {"buffer":0,"byteOffset":276,"byteLength":36,"target":34962},
        {"buffer":0,"byteOffset":312,"byteLength":8},
        {"buffer":0,"byteOffset":320,"byteLength":8}],
      "buffers":[{"byteLength":328}],"images":[{"bufferView":3,"mimeType":"image/png"}],
      "textures":[{"source":0}],
      "materials":[{"pbrMetallicRoughness":{"baseColorTexture":{"index":0,
        "extensions":{"KHR_texture_transform":{"offset":[0.125,0]}}}}}],
      "animations":[{"name":"Lift","samplers":[{"input":6,"output":7,"interpolation":"LINEAR"}],
        "channels":[{"sampler":0,"target":{"node":0,"path":"weights"}}]}]
    }"#.to_vec();
    json.resize(json.len().next_multiple_of(4), b' ');
    let mut glb = b"glTF".to_vec();
    glb.extend(2_u32.to_le_bytes());
    glb.extend(
        u32::try_from(28 + json.len() + bin.len())
            .unwrap()
            .to_le_bytes(),
    );
    glb.extend(u32::try_from(json.len()).unwrap().to_le_bytes());
    glb.extend(b"JSON");
    glb.extend(json);
    glb.extend(u32::try_from(bin.len()).unwrap().to_le_bytes());
    glb.extend(b"BIN\0");
    glb.extend(bin);
    glb
}

#[test]
fn draco_core_morph_and_weight_animation_survive_decompressed_glb_authoring() {
    use tria::prelude::Playback;

    let asset = load_glb(&draco_morph_glb()).unwrap();
    let source = &asset.meshes[0].primitives[0];
    let offsets = [[0.125, 0.25, 0.], [0., 0.5, -0.125], [-0.25, 0.125, 0.25]];
    assert_eq!(source.mesh.morph_targets()[0].position_deltas, offsets);
    let mut imported = Imported::from_asset(&asset).unwrap();
    // Sample into the unbaked GPU-rest representation; no GPU is needed.
    imported
        .motion
        .sample_gpu(&mut imported.stage, 0, 0.25, Playback::Once)
        .unwrap();
    let exported = GlbExport::new(&imported.stage)
        .asset_animation(&asset.animations[0], &imported.nodes)
        .unwrap()
        .to_bytes()
        .unwrap();
    // Export writes ordinary glTF, not a re-encoded Draco bitstream.
    let len = u32::from_le_bytes(exported[12..16].try_into().unwrap()) as usize;
    let json = std::str::from_utf8(&exported[20..20 + len]).unwrap();
    assert!(!json.contains("KHR_draco_mesh_compression"));
    let back = load_glb(&exported).unwrap();
    let target = &back.meshes[0].primitives[0];
    assert_eq!(source.mesh.vertices(), target.mesh.vertices());
    assert_eq!(source.mesh.indices(), target.mesh.indices());
    assert_eq!(source.mesh.colors(), target.mesh.colors());
    assert_eq!(source.mesh.morph_targets(), target.mesh.morph_targets());
    assert_eq!(target.mesh.morph_targets()[0].name.as_deref(), Some("Lift"));
    let original = asset.animations[0].morph_channels().next().unwrap();
    let returned = back.animations[0].morph_channels().next().unwrap();
    assert_eq!(
        (
            original.times,
            original.values,
            original.interpolation,
            original.target_count
        ),
        (
            returned.times,
            returned.values,
            returned.interpolation,
            returned.target_count
        )
    );
    let back_node = back
        .nodes
        .iter()
        .position(|node| node.mesh.is_some())
        .unwrap();
    assert_eq!(back.nodes[back_node].weights.as_deref(), Some(&[0.25][..]));
    let mut reloaded = Imported::from_asset(&back).unwrap();
    for t in [0., 0.25, 0.5, 1.] {
        imported
            .motion
            .sample(&mut imported.stage, 0, t, Playback::Once)
            .unwrap();
        reloaded
            .motion
            .sample(&mut reloaded.stage, 0, t, Playback::Once)
            .unwrap();
        let expected = source.morphed(&[t]).unwrap();
        for (model, node) in [(&imported, 0), (&reloaded, back_node)] {
            let live = model.nodes[node].unwrap();
            let mesh = model.stage.node_bindings(live)[0].mesh;
            assert_eq!(
                model.stage.meshes.get(mesh).unwrap().vertices(),
                expected.vertices()
            );
        }
    }
}
