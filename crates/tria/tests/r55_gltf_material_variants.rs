//! Independently authored uncompressed glTF colorways. The baked references
//! directly bind ordinary materials and contain no variant table/mappings.
#![cfg(feature = "assets")]

use tria::{
    assets::{self, Limits},
    export::GlbExport,
    prelude::*,
};
const EXT: &str = "KHR_materials_variants";
const SIZE: [u32; 2] = [101, 81];
const XY: [[f32; 3]; 8] = [
    [-0.8, -0.2, 0.25],
    [-0.12, -0.2, 0.25],
    [-0.12, 0.2, 0.25],
    [-0.8, 0.2, 0.25],
    [0.12, -0.2, 0.25],
    [0.8, -0.2, 0.25],
    [0.8, 0.2, 0.25],
    [0.12, 0.2, 0.25],
];
const UV0: [f32; 2] = [0.125, 0.25];
const UV1: [f32; 2] = [0.625, 0.25];
const RED: [u8; 4] = [255, 0, 0, 255];
const BLUE: [u8; 4] = [0, 0, 255, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];
const YELLOW: [u8; 4] = [255, 255, 0, 255];

fn primitive(i: usize, material: usize, mapped: bool, uv1: bool) -> String {
    let uv1 = if uv1 { r#","TEXCOORD_1":4"# } else { "" };
    let ext = if mapped {
        if i == 0 {
            r#","extensions":{"KHR_materials_variants":{"mappings":[{"material":1,"variants":[0]},{"material":2,"variants":[1]}]}}"#
        } else {
            r#","extensions":{"KHR_materials_variants":{"mappings":[{"material":2,"variants":[0,2]}]}}"#
        }
    } else {
        ""
    };
    format!(
        r#"{{"attributes":{{"POSITION":{i},"NORMAL":2,"TEXCOORD_0":3{uv1},"TANGENT":6}},"indices":5,"material":{material}{ext}}}"#
    )
}

fn glb(materials: [usize; 2], variants: bool, mapped: bool, required: bool, uv1: bool) -> Vec<u8> {
    let mut bin: Vec<u8> = XY
        .into_iter()
        .flatten()
        .flat_map(f32::to_le_bytes)
        .collect();
    bin.extend(
        [[0_f32, 0., 1.]; 4]
            .into_iter()
            .flatten()
            .flat_map(f32::to_le_bytes),
    );
    for coords in [UV0, UV1] {
        bin.extend([coords; 4].into_iter().flatten().flat_map(f32::to_le_bytes));
    }
    bin.extend(
        [0_u16, 1, 2, 0, 2, 3]
            .into_iter()
            .flat_map(u16::to_le_bytes),
    );
    bin.extend(
        [[1_f32, 0., 0., 1.]; 4]
            .into_iter()
            .flatten()
            .flat_map(f32::to_le_bytes),
    );
    assert_eq!(bin.len(), 284);
    let png = tria::render::encode_png(2, 1, &[255, 0, 0, 255, 0, 0, 255, 255]).unwrap();
    let png_len = png.len();
    bin.extend(png);
    bin.resize(bin.len().next_multiple_of(4), 0);
    let total_bin = bin.len();
    let root = if variants {
        r#","extensions":{"KHR_materials_variants":{"variants":[{"name":"repeat"},{"name":"repeat"},{"name":""},{"name":"çınar"}]}}"#
    } else {
        ""
    };
    let used = if variants {
        r#","KHR_materials_variants""#
    } else {
        ""
    };
    let required = if required {
        r#","extensionsRequired":["KHR_materials_variants"]"#
    } else {
        ""
    };
    let [left, right] = std::array::from_fn::<_, 2, _>(|i| primitive(i, materials[i], mapped, uv1));
    let doc = format!(
        r#"{{"asset":{{"version":"2.0"}},"extensionsUsed":["KHR_materials_unlit","KHR_texture_transform"{used}]{root}{required},
        "buffers":[{{"byteLength":{total_bin}}}],
        "bufferViews":[{{"buffer":0,"byteLength":48}},{{"buffer":0,"byteOffset":48,"byteLength":48}},{{"buffer":0,"byteOffset":96,"byteLength":48}},
        {{"buffer":0,"byteOffset":144,"byteLength":32}},{{"buffer":0,"byteOffset":176,"byteLength":32}},{{"buffer":0,"byteOffset":208,"byteLength":12}},
        {{"buffer":0,"byteOffset":220,"byteLength":64}},{{"buffer":0,"byteOffset":284,"byteLength":{png_len}}}],
        "accessors":[{{"bufferView":0,"type":"VEC3","componentType":5126,"count":4,"min":[-0.8,-0.2,0.25],"max":[-0.12,0.2,0.25]}},
        {{"bufferView":1,"type":"VEC3","componentType":5126,"count":4,"min":[0.12,-0.2,0.25],"max":[0.8,0.2,0.25]}},
        {{"bufferView":2,"type":"VEC3","componentType":5126,"count":4}},
        {{"bufferView":3,"type":"VEC2","componentType":5126,"count":4}},{{"bufferView":4,"type":"VEC2","componentType":5126,"count":4}},
        {{"bufferView":5,"type":"SCALAR","componentType":5123,"count":6}},{{"bufferView":6,"type":"VEC4","componentType":5126,"count":4}}],
        "images":[{{"bufferView":7,"mimeType":"image/png"}}],"samplers":[{{"magFilter":9728,"minFilter":9728,"wrapS":33071,"wrapT":33071}}],
        "textures":[{{"source":0,"sampler":0}}],
        "materials":[{{"name":"Red","pbrMetallicRoughness":{{"baseColorTexture":{{"index":0,"texCoord":0}}}},"extensions":{{"KHR_materials_unlit":{{}}}}}},
        {{"name":"Blue","pbrMetallicRoughness":{{"baseColorTexture":{{"index":0,"texCoord":0,"extensions":{{"KHR_texture_transform":{{"texCoord":1,"offset":[0.125,0]}}}}}}}},"extensions":{{"KHR_materials_unlit":{{}}}}}},
        {{"name":"Green","pbrMetallicRoughness":{{"baseColorFactor":[0,1,0,1]}},"extensions":{{"KHR_materials_unlit":{{}}}}}},
        {{"name":"Yellow","pbrMetallicRoughness":{{"baseColorFactor":[1,1,0,1]}},"extensions":{{"KHR_materials_unlit":{{}}}}}}],
        "meshes":[{{"primitives":[{left},{right}]}}],
        "nodes":[{{"mesh":0,"name":"Upper","translation":[0,0.45,0]}},{{"mesh":0,"name":"Lower","translation":[0,-0.45,0]}}],
        "scenes":[{{"nodes":[0,1]}}],"scene":0}}"#
    );
    let mut json = doc.into_bytes();
    json.resize(json.len().next_multiple_of(4), b' ');
    let mut out = b"glTF".to_vec();
    out.extend(2_u32.to_le_bytes());
    out.extend(
        u32::try_from(28 + json.len() + bin.len())
            .unwrap()
            .to_le_bytes(),
    );
    out.extend(u32::try_from(json.len()).unwrap().to_le_bytes());
    out.extend(b"JSON");
    out.extend(json);
    out.extend(u32::try_from(bin.len()).unwrap().to_le_bytes());
    out.extend(b"BIN\0");
    out.extend(bin);
    out
}

fn json_text(glb: &[u8]) -> &str {
    let len = u32::from_le_bytes(glb[12..16].try_into().unwrap()) as usize;
    std::str::from_utf8(&glb[20..20 + len]).unwrap()
}

fn render(stage: &Stage) -> SoftwareFramebuffer {
    let mut frame = stage.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
    frame.clear = [0.; 4];
    frame.post_process.tone_map = ToneMapMode::Linear;
    let mut image = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    image.render_with_workers(&frame, 1).unwrap();
    image
}

fn centers(im: &SoftwareFramebuffer) -> [[u8; 4]; 4] {
    [(-0.46, 0.45), (0.46, 0.45), (-0.46, -0.45), (0.46, -0.45)].map(|(x, y)| {
        let px = ((x + 1.) * 0.5 * SIZE[0] as f32) as usize;
        let py = ((1. - y) * 0.5 * SIZE[1] as f32) as usize;
        let idx = py * SIZE[0] as usize + px;
        assert!(im.depth()[idx] < 1.);
        im.pixels()[idx]
    })
}

fn compare(stage: &Stage, expected: [usize; 2], colors: [u8; 8], label: &str) {
    let ordinary = Imported::glb(&glb(expected, false, false, false, true)).unwrap();
    let baked = render(&ordinary.stage);
    let im = render(stage);
    let pairs = [
        <[u8; 4]>::try_from(&colors[..4]).unwrap(),
        <[u8; 4]>::try_from(&colors[4..]).unwrap(),
    ];
    let expected_centers = [pairs[0], pairs[1], pairs[0], pairs[1]];
    let coverage = im.depth().iter().filter(|&&v| v < 1.).count();
    let difference = im
        .pixels()
        .iter()
        .zip(baked.pixels())
        .filter(|(a, b)| a != b)
        .count();
    println!(
        "R55 {label} coverage={coverage} centers={:?} independent_baked_diff={difference}",
        centers(&im)
    );
    assert!(coverage > 500);
    assert_eq!(centers(&baked), expected_centers);
    assert_eq!(centers(&im), expected_centers);
    assert_eq!(im.pixels(), baked.pixels());
    assert_eq!(im.depth(), baked.depth());
    let roundtrip = GlbExport::new(stage).to_bytes().unwrap();
    assert!(!json_text(&roundtrip).contains(EXT));
    let reloaded = Imported::glb(&roundtrip).unwrap();
    let reim = render(&reloaded.stage);
    assert_eq!(reim.pixels(), im.pixels());
    assert_eq!(reim.depth(), im.depth());
    println!(
        "R55 {label} flattened {} bytes exact RGBA/depth",
        roundtrip.len()
    );
}

fn pair(a: [u8; 4], b: [u8; 4]) -> [u8; 8] {
    std::array::from_fn(|i| if i < 4 { a[i] } else { b[i - 4] })
}

#[test]
fn optional_default_uses_baked_core_not_ordinal_zero() {
    let wire = glb([0, 3], true, true, false, true);
    let parsed =
        assets::load_gltf_with_sampler_filters(&wire, Limits::default(), |_| None).unwrap();
    println!("R55 optional warnings={:?}", parsed.asset().warnings);
    assert_eq!(parsed.asset().meshes[0].primitives[0].material, Some(0));
    assert_eq!(parsed.asset().meshes[0].primitives[1].material, Some(3));
    let stage = Imported::from_parsed_gltf(&parsed).unwrap().stage;
    compare(&stage, [0, 3], pair(RED, YELLOW), "optional default");
    // Discriminating controls: these baked references must really differ.
    compare(
        &Imported::glb(&glb([1, 2], false, false, false, true))
            .unwrap()
            .stage,
        [1, 2],
        pair(BLUE, GREEN),
        "direct alternate",
    );
}

#[test]
fn required_default_uses_baked_core_and_plain_export() {
    let wire = glb([0, 3], true, true, true, true);
    let result = Imported::glb(&wire);
    println!(
        "R55 required native result={:?}",
        result.as_ref().map(|_| ())
    );
    compare(
        &result.unwrap().stage,
        [0, 3],
        pair(RED, YELLOW),
        "required default",
    );
}

#[test]
fn selected_ordinals_match_baked_render_pick_and_primary_uv_with_shared_geometry() {
    for required in [false, true] {
        for (ordinal, assignments, colors) in [
            (0, [1, 2], pair(BLUE, GREEN)),
            (1, [2, 3], pair(GREEN, YELLOW)),
            (2, [0, 2], pair(RED, GREEN)),
            (3, [0, 3], pair(RED, YELLOW)),
        ] {
            let wire = glb([0, 3], true, true, required, true);
            let parsed =
                assets::load_gltf_with_material_variant(&wire, Limits::default(), ordinal, |_| {
                    panic!("embedded fixture resolved external")
                })
                .unwrap();
            assert_eq!(
                parsed.material_variant_names(),
                ["repeat", "repeat", "", "çınar"]
            );
            assert_eq!(parsed.active_material_variant(), Some(ordinal));
            assert_eq!(
                parsed.texture_filters(),
                &[assets::GltfTextureFilter::Nearest]
            );
            let source = &parsed.asset().meshes[0].primitives;
            for (i, p) in source.iter().enumerate() {
                assert_eq!(p.material, Some(assignments[i]));
                let alternate = assignments[i] == 1;
                let uv = if alternate { UV1 } else { UV0 };
                assert_eq!(p.uv_sets.get(&0).unwrap().as_slice(), &[UV0; 4]);
                assert_eq!(p.uv_sets.get(&1).unwrap().as_slice(), &[UV1; 4]);
                assert_eq!(
                    p.mesh.source_uv0(),
                    alternate.then_some([UV0; 4].as_slice())
                );
                assert_eq!(p.mesh.tangents(), Some([[1_f32, 0., 0., 1.]; 4].as_slice()));
                assert!(
                    p.mesh
                        .vertices()
                        .iter()
                        .zip(XY[i * 4..i * 4 + 4].iter())
                        .all(|(v, p)| v.uv == uv && v.position.to_array() == *p)
                );
            }
            let imported = Imported::from_parsed_gltf(&parsed).unwrap();
            let a = imported.stage.node_bindings(imported.nodes[0].unwrap());
            let b = imported.stage.node_bindings(imported.nodes[1].unwrap());
            assert_eq!(a.len(), 2);
            assert_eq!(b.len(), 2);
            for i in 0..2 {
                assert_eq!(a[i].mesh, b[i].mesh);
                assert_eq!(a[i].material, b[i].material);
            }
            if ordinal == 0 {
                let mat = imported.stage.materials.get(a[0].material).unwrap();
                assert_eq!(mat.base_color_uv.offset, [0.125, 0.]);
                assert_eq!(
                    mat.texture.as_ref().unwrap().filter(),
                    TextureFilter::Nearest
                );
            }
            let frame = imported
                .stage
                .extract(Mat4::IDENTITY, Vec3::Z * 2., false)
                .unwrap();
            for (n, y) in [(0, 0.45), (1, -0.45)] {
                for (i, x) in [(0, -0.46), (1, 0.46)] {
                    let ray = Ray::new(Vec3::new(x, y, 2.), -Vec3::Z).unwrap();
                    let hit = frame.pick(ray).unwrap();
                    assert_eq!(hit.node, imported.nodes[n].unwrap());
                    assert!((hit.position - Vec3::new(x, y, 0.25)).length() < 1e-6);
                    let uv = if assignments[i] == 1 { UV1 } else { UV0 };
                    assert!((hit.uv[0] - uv[0]).abs() < 1e-6 && (hit.uv[1] - uv[1]).abs() < 1e-6);
                }
            }
            drop(parsed);
            drop(wire);
            compare(
                &imported.stage,
                assignments,
                colors,
                &format!("required={required} selected ordinal={ordinal}"),
            );
            if ordinal == 0 {
                let flat = GlbExport::new(&imported.stage).to_bytes().unwrap();
                assert!(json_text(&flat).contains("\"texCoord\":1"));
                assert!(json_text(&flat).contains("KHR_texture_transform"));
                let round =
                    assets::load_gltf_with_sampler_filters(&flat, Limits::default(), |_| None)
                        .unwrap();
                assert!(round.material_variant_names().is_empty());
                let p = &round.asset().meshes[0].primitives[0];
                let m = &round.asset().materials[p.material.unwrap()];
                assert_eq!(m.uv.base_color.set, 1);
                assert_eq!(m.uv.base_color.offset, [0.125, 0.]);
                assert_eq!(p.uv_sets.get(&0).unwrap().as_slice(), &[UV0; 4]);
                assert_eq!(p.uv_sets.get(&1).unwrap().as_slice(), &[UV1; 4]);
                assert_eq!(
                    round.texture_filters(),
                    &[assets::GltfTextureFilter::Nearest]
                );
            }
        }
    }
}

#[test]
fn missing_chosen_uv_and_root_only_variant_follow_ordinary_baked_behavior() {
    let missing = glb([0, 3], true, true, false, false);
    let default = Imported::glb(&missing).unwrap();
    compare(
        &default.stage,
        [0, 3],
        pair(RED, YELLOW),
        "inactive alternate missing UV1",
    );
    let selected =
        assets::load_gltf_with_material_variant(&missing, Limits::default(), 0, |_| None);
    let baked = glb([1, 2], false, false, false, false);
    let ordinary = assets::load_gltf_with_sampler_filters(&baked, Limits::default(), |_| None);
    assert_eq!(
        selected.unwrap_err(),
        assets::AssetError::Invalid("UV transform references missing attribute")
    );
    assert_eq!(
        ordinary.unwrap_err(),
        assets::AssetError::Invalid("UV transform references missing attribute")
    );
    let no_mappings = glb([0, 3], true, false, false, true);
    let selected =
        assets::load_gltf_with_material_variant(&no_mappings, Limits::default(), 0, |_| None)
            .unwrap();
    assert_eq!(selected.active_material_variant(), Some(0));
    compare(
        &Imported::from_parsed_gltf(&selected).unwrap().stage,
        [0, 3],
        pair(RED, YELLOW),
        "root only",
    );
}

#[test]
fn separately_loaded_colorways_can_be_edited_independently() {
    let wire = glb([0, 3], true, true, false, true);
    let selected = |ordinal| {
        let p =
            assets::load_gltf_with_material_variant(&wire, Limits::default(), ordinal, |_| None)
                .unwrap();
        Imported::from_parsed_gltf(&p).unwrap()
    };
    let mut a = selected(0);
    let b = selected(1);
    let before = render(&b.stage);
    let binding = a.stage.node_bindings(a.nodes[0].unwrap())[0];
    let mut m: Material = (**a.stage.materials.get(binding.material).unwrap()).clone();
    m.base_color = [1., 0., 1., 1.];
    m.texture = None;
    a.stage.materials.replace(binding.material, m).unwrap();
    assert_eq!(centers(&render(&a.stage))[0], [255, 0, 255, 255]);
    assert_eq!(before.pixels(), render(&b.stage).pixels());
    assert_eq!(centers(&before), [GREEN, YELLOW, GREEN, YELLOW]);
}
