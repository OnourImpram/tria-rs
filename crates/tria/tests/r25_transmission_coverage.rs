//! KHR_materials_transmission is optical transmission, not alpha coverage.
#![cfg(feature = "assets")]

use tria::assets::AlphaMode;
use tria::{assets, export::GlbExport, prelude::*, render::encode_png};

fn source(
    mode: &str,
    transmission: f32,
    vertex_alpha: f32,
    factor_alpha: f32,
    texture_alpha: Option<u8>,
) -> Vec<u8> {
    let png = texture_alpha.map(|a| encode_png(1, 1, &[200, 180, 160, a]).unwrap());
    let image_len = png.as_ref().map_or(0, Vec::len);
    // Position, normal, RGBA and UV0 for a single triangle.
    let mut bin: Vec<_> = [
        -0.8_f32,
        -0.8,
        0.25,
        0.8,
        -0.8,
        0.25,
        0.,
        0.8,
        0.25,
        0.,
        0.,
        1.,
        0.,
        0.,
        1.,
        0.,
        0.,
        1.,
        0.85,
        0.4,
        0.2,
        vertex_alpha,
        0.85,
        0.4,
        0.2,
        vertex_alpha,
        0.85,
        0.4,
        0.2,
        vertex_alpha,
        0.,
        0.,
        1.,
        0.,
        0.5,
        1.,
    ]
    .into_iter()
    .flat_map(f32::to_le_bytes)
    .collect();
    assert_eq!(bin.len(), 144);
    if let Some(png) = png {
        bin.extend(png);
    }
    let view = if texture_alpha.is_some() {
        format!(r#",{{"buffer":0,"byteOffset":144,"byteLength":{image_len}}}"#)
    } else {
        String::new()
    };
    let images = if texture_alpha.is_some() {
        r#","images":[{"bufferView":4,"mimeType":"image/png"}],"textures":[{"source":0}]"#
    } else {
        ""
    };
    let texture = if texture_alpha.is_some() {
        r#","baseColorTexture":{"index":0}"#
    } else {
        ""
    };
    let json = format!(
        r#"{{
      "asset":{{"version":"2.0"}},
      "extensionsUsed":["KHR_materials_transmission"],
      "buffers":[{{"byteLength":{}}}],
      "bufferViews":[
        {{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962}},
        {{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962}},
        {{"buffer":0,"byteOffset":72,"byteLength":48,"target":34962}},
        {{"buffer":0,"byteOffset":120,"byteLength":24,"target":34962}}
        {view}],
      "accessors":[
        {{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.8,-0.8,0.25],"max":[0.8,0.8,0.25]}},
        {{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"}},
        {{"bufferView":2,"componentType":5126,"count":3,"type":"VEC4"}},
        {{"bufferView":3,"componentType":5126,"count":3,"type":"VEC2"}}]
      {images},
      "materials":[{{"alphaMode":"{mode}","alphaCutoff":0.5,"doubleSided":true,
        "pbrMetallicRoughness":{{"baseColorFactor":[0.8,0.8,0.8,{factor_alpha}],"metallicFactor":0,"roughnessFactor":0.6{texture}}},
        "extensions":{{"KHR_materials_transmission":{{"transmissionFactor":{transmission}}}}}}}],
      "meshes":[{{"primitives":[{{"attributes":{{"POSITION":0,"NORMAL":1,"COLOR_0":2,"TEXCOORD_0":3}},"material":0}}]}}],
      "nodes":[{{"mesh":0,"name":"coverage triangle"}}],
      "scenes":[{{"nodes":[0]}}],"scene":0
    }}"#,
        bin.len()
    );
    let mut json = json.into_bytes();
    json.resize(json.len().next_multiple_of(4), b' ');
    bin.resize(bin.len().next_multiple_of(4), 0);
    let mut glb = b"glTF".to_vec();
    glb.extend(2_u32.to_le_bytes());
    glb.extend(((28 + json.len() + bin.len()) as u32).to_le_bytes());
    glb.extend((json.len() as u32).to_le_bytes());
    glb.extend(b"JSON");
    glb.extend(json);
    glb.extend((bin.len() as u32).to_le_bytes());
    glb.extend(b"BIN\0");
    glb.extend(bin);
    glb
}

fn frame(model: &Imported) -> Frame {
    let mut frame = model.stage.frame(Mat4::IDENTITY, Vec3::Z * 2.).unwrap();
    frame.clear = [0.01, 0.02, 0.05, 0.];
    frame.sun.direction = Vec3::Z;
    frame.sun.color = [4.; 3];
    frame
}

fn render(model: &Imported) -> SoftwareFramebuffer {
    let mut image = SoftwareFramebuffer::new(81, 63).unwrap();
    image.render(&frame(model)).unwrap();
    image
}

fn roundtrip(
    model: &Imported,
    mode: AlphaMode,
    transmission: f32,
    vertex_alpha: f32,
) -> assets::Asset {
    let bytes = GlbExport::new(&model.stage).to_bytes().unwrap();
    let back = assets::load_glb(&bytes).unwrap();
    assert_eq!(back.materials[0].alpha_mode, mode);
    assert_eq!(
        back.materials[0].pbr_extensions.transmission_factor,
        transmission
    );
    let colors = back.meshes[0].primitives[0].mesh.colors().unwrap();
    assert!(colors.iter().all(|c| c[3] == vertex_alpha));
    assert!(render(model) == render(&Imported::from_asset(&back).unwrap()));
    back
}

#[test]
fn opaque_optical_transmission_ignores_vertex_factor_and_texture_alpha() {
    for t in [0., 0.8] {
        for opacity in [None, Some(255)] {
            let reference = Imported::glb(&source("OPAQUE", t, 1., 1., opacity)).unwrap();
            let expected = render(&reference);
            assert!(expected.pixels().iter().any(|p| p[3] != 0));
            for (vertex_alpha, factor_alpha, texture_alpha) in [
                (0., 1., opacity),
                (0.25, 0.25, opacity.map(|_| 128)),
                (1., 0., opacity.map(|_| 0)),
            ] {
                let input = source("OPAQUE", t, vertex_alpha, factor_alpha, texture_alpha);
                let asset = assets::load_glb(&input).unwrap();
                assert_eq!(asset.materials[0].alpha_mode, AlphaMode::Opaque);
                assert_eq!(asset.materials[0].base_color[3], factor_alpha);
                if let Some(alpha) = texture_alpha {
                    let image = asset
                        .decode_texture(asset.materials[0].base_color_texture.unwrap())
                        .unwrap();
                    assert_eq!(image.pixels[3], alpha);
                }
                let model = Imported::from_asset(&asset).unwrap();
                let frame = frame(&model);
                assert_eq!(frame.draws[0].material.transparent(), t > 0.);
                assert!(!frame.draws[0].material.blend);
                assert!(
                    expected == render(&model),
                    "optical transmission {t}, vertex {vertex_alpha}, factor {factor_alpha}, texture {texture_alpha:?}"
                );
                let back = roundtrip(&model, AlphaMode::Opaque, t, vertex_alpha);
                // Existing opaque stage policy can discard hidden factor/texture
                // alpha; the original parsed Asset and COLOR_0 remain intact.
                assert_eq!(back.materials[0].base_color[3], 1.);
                if texture_alpha.is_some() {
                    let image = back
                        .decode_texture(back.materials[0].base_color_texture.unwrap())
                        .unwrap();
                    assert_eq!(image.pixels[3], 255);
                }
            }
        }
    }
    let solid = Imported::glb(&source("OPAQUE", 0., 1., 1., None)).unwrap();
    let glass = Imported::glb(&source("OPAQUE", 0.8, 1., 1., None)).unwrap();
    assert_ne!(
        render(&solid).rgba8(),
        render(&glass).rgba8(),
        "optical attenuation still active"
    );
}

#[test]
fn authored_blend_and_mask_keep_their_coverage_with_or_without_transmission() {
    for t in [0., 0.8] {
        for (name, mode) in [("BLEND", AlphaMode::Blend), ("MASK", AlphaMode::Mask)] {
            let high = Imported::glb(&source(name, t, 1., 1., Some(255))).unwrap();
            let expected = render(&high);
            let frame = frame(&high);
            assert_eq!(frame.draws[0].material.blend, mode == AlphaMode::Blend);
            assert_eq!(
                frame.draws[0].material.alpha_cutoff,
                (mode == AlphaMode::Mask).then_some(0.5)
            );
            for (vertex, factor, texel) in [(0., 1., 255), (1., 0.25, 255), (1., 1., 64)] {
                let low = Imported::glb(&source(name, t, vertex, factor, Some(texel))).unwrap();
                let actual = render(&low);
                assert_ne!(expected.rgba8(), actual.rgba8(), "{name}, transmission {t}");
                if mode == AlphaMode::Mask {
                    assert!(actual.depth().iter().all(|&d| d == 1.));
                }
                let back = roundtrip(&low, mode, t, vertex);
                assert_eq!(back.materials[0].base_color[3], factor);
                let image = back
                    .decode_texture(back.materials[0].base_color_texture.unwrap())
                    .unwrap();
                assert_eq!(image.pixels[3], texel);
                if mode == AlphaMode::Mask {
                    assert_eq!(back.materials[0].alpha_cutoff, 0.5);
                }
            }
        }
    }
}

#[test]
fn optical_attenuation_preserves_zero_and_tiny_blend_coverage() {
    let clear = Imported::glb(&source("BLEND", 0., 0., 1., Some(255))).unwrap();
    let clear = render(&clear);
    assert!(clear.pixels().iter().all(|p| p[3] == 0));
    for t in [0., 0.8] {
        for (vertex, factor, texel) in [(0., 1., 255), (1., 0., 255), (1., 1., 0)] {
            let model = Imported::glb(&source("BLEND", t, vertex, factor, Some(texel))).unwrap();
            assert!(
                clear == render(&model),
                "zero coverage must not paint with transmission {t}"
            );
        }
        // At t=.8 the optical factor is .32, so these two exact coverages
        // give alpha .02 and .04 (5 and 10 in RGBA8). The old .05 floor
        // collapsed them to the same nonzero opacity as zero coverage.
        let mut actual = Vec::new();
        for vertex in [0.0625, 0.125] {
            let model = Imported::glb(&source("BLEND", t, vertex, 1., Some(255))).unwrap();
            let image = render(&model);
            let center = image.pixels()[31 * 81 + 40][3];
            actual.push(center);
            roundtrip(&model, AlphaMode::Blend, t, vertex);
        }
        assert_eq!(actual, if t == 0. { [16, 32] } else { [5, 10] });
    }
}

#[test]
fn exporter_uses_coverage_not_optical_transmission_for_native_material_modes() {
    for t in [0., 0.8] {
        for (blend, alpha, cutoff, expected) in [
            (false, 1., "null", AlphaMode::Opaque),
            (true, 1., "null", AlphaMode::Blend),
            (false, 0.25, "null", AlphaMode::Blend),
            (true, 0.25, "0.5", AlphaMode::Mask),
        ] {
            let document = SceneDocument::from_json(&format!(r#"{{
              "materials":[{{"transmission":{t},"blend":{blend},"base_color":[1,1,1,{alpha}],"alpha_cutoff":{cutoff}}}],
              "nodes":[{{"primitive":"plane","material":0}}]
            }}"#)).unwrap();
            let document = SceneDocument::from_json(&document.to_json().unwrap()).unwrap();
            let (stage, _) = document.into_stage().unwrap();
            let frame = stage.frame(Mat4::IDENTITY, Vec3::Z).unwrap();
            let material = &frame.draws[0].material;
            assert_eq!(material.transmission, t);
            assert_eq!(material.blend, blend);
            assert_eq!(material.base_color[3], alpha);
            assert_eq!(
                material.alpha_cutoff,
                if cutoff == "null" { None } else { Some(0.5) }
            );
            let bytes = GlbExport::new(&stage).to_bytes().unwrap();
            let back = assets::load_glb(&bytes).unwrap();
            assert_eq!(back.materials[0].alpha_mode, expected);
            assert_eq!(back.materials[0].pbr_extensions.transmission_factor, t);
        }
    }
}

#[test]
fn flat_native_primitives_do_not_gain_coverage_from_optical_only_transmission() {
    use std::sync::Arc;

    let vertex = |x| Vertex {
        position: Vec3::new(x, 0., 0.),
        normal: Vec3::Z,
        uv: [0.5, 0.5],
    };
    let line = MeshData::from_lines(vec![vertex(-0.75), vertex(0.75)], vec![0, 1]).unwrap();
    let point = MeshData::from_points(vec![vertex(0.)], vec![0]).unwrap();
    let node = Scene::new().add_root(Node::new("flat coverage")).unwrap();
    for (base, line_style, point_style) in [
        (&line, None, None),
        (
            &line,
            Some(LineStyle {
                width: 8.,
                ..Default::default()
            }),
            None,
        ),
        (&point, None, None),
        (
            &point,
            None,
            Some(PointStyle {
                size: [24.; 2],
                units: SizeUnit::Pixels,
                ..Default::default()
            }),
        ),
    ] {
        let image = |transmission, blend, alpha: u8| {
            let mut mesh = base.clone();
            mesh.set_colors(Some(vec![
                [0.85, 0.4, 0.2, f32::from(alpha) / 255.];
                mesh.vertices().len()
            ]))
            .unwrap();
            let material = Material {
                texture: Some(Arc::new(
                    Texture::new(1, 1, vec![200, 180, 160, alpha]).unwrap(),
                )),
                transmission,
                blend,
                line: line_style,
                point: point_style,
                ..Default::default()
            };
            let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.);
            frame.clear = [0.01, 0.02, 0.05, 0.];
            frame.draws.push(
                Draw::new(
                    node,
                    Arc::new(mesh),
                    Arc::new(material),
                    Mat4::from_translation(Vec3::Z * 0.25),
                )
                .unwrap(),
            );
            let mut image = SoftwareFramebuffer::new(81, 63).unwrap();
            image.render(&frame).unwrap();
            image
        };
        for t in [0., 0.8] {
            let reference = image(t, false, 255);
            assert!(reference.pixels().iter().any(|p| p[3] != 0));
            assert!(reference == image(t, false, 0), "flat optical-only {t}");
            assert!(reference != image(t, true, 0), "flat BLEND coverage {t}");
        }
    }
}
