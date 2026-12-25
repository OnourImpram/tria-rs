//! Published glTF uses a finite signed scalar for normal map XY, not the
//! [0,1] strength rule used by occlusion.
#![cfg(feature = "assets")]

use tria::{assets, export::GlbExport, prelude::*, render::encode_png};

// Both mapped X/Y components are exactly negated by the complementary
// integer texels in f32, not merely equal up to 8-bit quantization.
const NORMAL: [u8; 4] = [218, 220, 218, 255];
const COMPLEMENT: [u8; 4] = [37, 35, 218, 255];

fn source(scale: Option<&str>, rgba: [u8; 4], map: bool, occlusion: Option<&str>) -> Vec<u8> {
    let image = encode_png(1, 1, &rgba).unwrap();
    let bin_size = 144 + image.len();
    let map = if map {
        let factor = scale.map_or_else(String::new, |s| format!(r#","scale":{s}"#));
        format!(r#","normalTexture":{{"index":0{factor}}}"#)
    } else {
        String::new()
    };
    let occlusion = occlusion.map_or_else(String::new, |s| {
        format!(r#","occlusionTexture":{{"index":0,"strength":{s}}}"#)
    });
    let json = r#"{
       "asset":{"version":"2.0"},"extensionsUsed":["KHR_lights_punctual"],
       "extensions":{"KHR_lights_punctual":{"lights":[{"type":"directional","color":[1,1,1],"intensity":4}]}},
       "buffers":[{"byteLength":BIN_SIZE}],
       "bufferViews":[
         {"buffer":0,"byteLength":36,"target":34962},
         {"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},
         {"buffer":0,"byteOffset":72,"byteLength":48,"target":34962},
         {"buffer":0,"byteOffset":120,"byteLength":24,"target":34962},
         {"buffer":0,"byteOffset":144,"byteLength":PNG_SIZE}],
       "accessors":[
         {"bufferView":0,"type":"VEC3","count":3,"componentType":5126,"min":[-0.75,-0.75,0.25],"max":[0.75,0.75,0.25]},
         {"bufferView":1,"type":"VEC3","count":3,"componentType":5126},
         {"bufferView":2,"type":"VEC4","count":3,"componentType":5126},
         {"bufferView":3,"type":"VEC2","count":3,"componentType":5126}],
       "images":[{"bufferView":4,"mimeType":"image/png"}],"textures":[{"source":0}],
       "materials":[{"pbrMetallicRoughness":{"baseColorFactor":[0.8,0.8,0.8,1],"metallicFactor":0,"roughnessFactor":0.8},
                     "doubleSided":true NORMAL_MAP OCCLUSION_MAP}],
       "meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1,"TANGENT":2,"TEXCOORD_0":3},"material":0}]}],
       "nodes":[{"mesh":0},{"rotation":[0,0.38941834,0,0.921061],"extensions":{"KHR_lights_punctual":{"light":0}}}],
       "scenes":[{"nodes":[0,1]}],"scene":0
    }"#
        .replace("BIN_SIZE", &bin_size.to_string())
        .replace("PNG_SIZE", &image.len().to_string())
        .replace("NORMAL_MAP", &map)
        .replace("OCCLUSION_MAP", &occlusion);
    let mut json = json.into_bytes();
    json.resize(json.len().next_multiple_of(4), b' ');
    let floats = [
        -0.75_f32, -0.75, 0.25, 0.75, -0.75, 0.25, 0., 0.75, 0.25, 0., 0., 1., 0., 0., 1., 0., 0.,
        1., 1., 0., 0., 1., 1., 0., 0., 1., 1., 0., 0., 1.,
        // Constant UV takes one exact texel. Authored tangents supply the basis.
        0.5, 0.5, 0.5, 0.5, 0.5, 0.5,
    ];
    let mut bin: Vec<_> = floats.into_iter().flat_map(f32::to_le_bytes).collect();
    assert_eq!(bin.len(), 144);
    bin.extend(image);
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

fn render(model: &Imported) -> SoftwareFramebuffer {
    let mut frame = model.stage.frame(Mat4::IDENTITY, Vec3::Z * 2.).unwrap();
    frame.clear = [0.; 4];
    let mut image = SoftwareFramebuffer::new(81, 63).unwrap();
    image.render(&frame).unwrap();
    image
}

#[test]
fn signed_gltf_normal_scale_is_exactly_the_complemented_xy_map_and_roundtrips() {
    for scale in [0.5_f32, 1., 2.] {
        let negative = format!("{:?}", -scale);
        let positive = format!("{scale:?}");
        let bytes = source(Some(&negative), NORMAL, true, None);
        let asset = assets::load_glb(&bytes).unwrap();
        assert_eq!(asset.materials[0].normal_scale, -scale);
        let imported = Imported::from_asset(&asset).unwrap();
        let frame = imported.stage.frame(Mat4::IDENTITY, Vec3::Z).unwrap();
        assert_eq!(frame.draws[0].material.normal_scale, -scale);
        let complement = Imported::glb(&source(Some(&positive), COMPLEMENT, true, None)).unwrap();
        let normal = Imported::glb(&source(Some(&positive), NORMAL, true, None)).unwrap();
        let image = render(&imported);
        assert!(image.depth().iter().filter(|&&d| d < 1.).count() > 100);
        assert!(image == render(&complement), "scale {}", -scale);
        assert!(image != render(&normal), "signed scale must not be ignored");

        let returned = GlbExport::new(&imported.stage).to_bytes().unwrap();
        let back = assets::load_glb(&returned).unwrap();
        let m = &back.materials[0];
        assert_eq!(m.normal_scale, -scale);
        let pixels = back.decode_texture(m.normal_texture.unwrap()).unwrap();
        assert_eq!(pixels.pixels.as_slice(), &NORMAL);
        assert!(image == render(&Imported::from_asset(&back).unwrap()));
    }
}

#[test]
fn zero_and_default_keep_existing_behavior() {
    let missing = Imported::glb(&source(None, NORMAL, false, None)).unwrap();
    for zero in ["0", "-0.0"] {
        let model = Imported::glb(&source(Some(zero), NORMAL, true, None)).unwrap();
        assert!(render(&model) == render(&missing), "scale {zero}");
    }
    let default = Imported::glb(&source(None, NORMAL, true, None)).unwrap();
    let one = Imported::glb(&source(Some("1"), NORMAL, true, None)).unwrap();
    assert!(render(&default) == render(&one));
    assert!(render(&default) != render(&missing));
}

#[test]
fn finite_signed_scene_values_are_preserved_and_occlusion_remains_unit_bounded() {
    for normal_scale in [-f32::MAX, -2., -0.5, -0.0, 0., 1., f32::MAX] {
        Material {
            normal_scale,
            ..Default::default()
        }
        .validate()
        .unwrap();
        let doc = SceneDocument::from_json(&format!(
            r#"{{"materials":[{{"normal_scale":{normal_scale:?}}}],"nodes":[{{"primitive":"box","material":0}}]}}"#,
        )).unwrap();
        let back = SceneDocument::from_json(&doc.to_json().unwrap()).unwrap();
        let (stage, _) = back.into_stage().unwrap();
        assert_eq!(
            stage.frame(Mat4::IDENTITY, Vec3::Z).unwrap().draws[0]
                .material
                .normal_scale,
            normal_scale
        );
    }
    for normal_scale in [f32::NAN, f32::INFINITY, f32::NEG_INFINITY] {
        assert!(
            Material {
                normal_scale,
                ..Default::default()
            }
            .validate()
            .is_err()
        );
    }
    for scale in ["NaN", "1e100", "-1e100"] {
        assert!(assets::load_glb(&source(Some(scale), NORMAL, true, None)).is_err());
    }
    for strength in ["-0.5", "1.5"] {
        assert!(assets::load_glb(&source(Some("-1"), NORMAL, true, Some(strength))).is_err());
    }
    for strength in [-0.5, 1.5, f32::NAN] {
        assert!(
            Material {
                normal_scale: -1.,
                occlusion_strength: strength,
                ..Default::default()
            }
            .validate()
            .is_err()
        );
    }
    for strength in ["0", "0.5", "1"] {
        let bytes = source(Some("-1"), NORMAL, true, Some(strength));
        let asset = assets::load_glb(&bytes).unwrap();
        assert_eq!(asset.materials[0].normal_scale, -1.);
        assert_eq!(
            asset.materials[0].occlusion_strength,
            strength.parse::<f32>().unwrap()
        );
        Imported::from_asset(&asset).unwrap();
    }
}
