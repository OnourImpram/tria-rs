//! Ratified KHR_materials_ior legacy zero sentinel: authored zero is
//! preserved while renderer paths use a large finite effective IOR.
#![cfg(feature = "assets")]

use tria::{
    assets,
    export::GlbExport,
    prelude::*,
    render::{PhysicalMaterialV5, evaluate_physical_brdf},
};

#[derive(Clone, Copy, Debug)]
enum Optics {
    Plain,
    Specular,
    Transmission,
}

fn source(ior: Option<&str>, optics: Optics) -> Vec<u8> {
    let mut names = Vec::new();
    let mut exts = Vec::new();
    if let Some(ior) = ior {
        names.push(r#""KHR_materials_ior""#);
        exts.push(format!(r#""KHR_materials_ior":{{"ior":{ior}}}"#));
    }
    if !matches!(optics, Optics::Plain) {
        names.push(r#""KHR_materials_specular""#);
        exts.push(r#""KHR_materials_specular":{"specularFactor":0.65,"specularColorFactor":[0.4,0.75,0.9]}"#.into());
    }
    if matches!(optics, Optics::Transmission) {
        names.push(r#""KHR_materials_transmission""#);
        exts.push(r#""KHR_materials_transmission":{"transmissionFactor":0.5}"#.into());
    }
    let used = if names.is_empty() {
        String::new()
    } else {
        format!(r#","extensionsUsed":[{}]"#, names.join(","))
    };
    let material = if exts.is_empty() {
        String::new()
    } else {
        format!(r#","extensions":{{{}}}"#, exts.join(","))
    };
    let json = format!(
        r#"{{
      "asset":{{"version":"2.0"}}{used},
      "buffers":[{{"byteLength":120}}],
      "bufferViews":[
        {{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962}},
        {{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962}},
        {{"buffer":0,"byteOffset":72,"byteLength":48,"target":34962}}],
      "accessors":[
        {{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.8,-0.8,0.25],"max":[0.8,0.8,0.25]}},
        {{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"}},
        {{"bufferView":2,"componentType":5126,"count":3,"type":"VEC4"}}],
      "materials":[{{"doubleSided":true,
        "pbrMetallicRoughness":{{"baseColorFactor":[0.8,0.8,0.8,1],"metallicFactor":0,"roughnessFactor":0.6}}{material}}}],
      "meshes":[{{"primitives":[{{"attributes":{{"POSITION":0,"NORMAL":1,"COLOR_0":2}},"material":0}}]}}],
      "nodes":[{{"mesh":0,"name":"legacy specular triangle"}}],
      "scenes":[{{"nodes":[0]}}],"scene":0
    }}"#
    );
    let mut json = json.into_bytes();
    json.resize(json.len().next_multiple_of(4), b' ');
    let bin: Vec<_> = [
        -0.8_f32, -0.8, 0.25, 0.8, -0.8, 0.25, 0., 0.8, 0.25, 0., 0., 1., 0., 0., 1., 0., 0., 1.,
        0.85, 0.4, 0.2, 1., 0.85, 0.4, 0.2, 1., 0.85, 0.4, 0.2, 1.,
    ]
    .into_iter()
    .flat_map(f32::to_le_bytes)
    .collect();
    assert_eq!(bin.len(), 120);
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

fn frame(model: &Imported, ibl: bool) -> Frame {
    let mut frame = model
        .stage
        .frame(Mat4::IDENTITY, Vec3::new(0.5, 0.3, 2.))
        .unwrap();
    frame.clear = [0.01, 0.02, 0.05, 0.];
    frame.sun.direction = Vec3::new(0.7, 0.2, 0.7).try_normalize().unwrap();
    frame.sun.color = [4.; 3];
    frame.environment = ibl.then(|| IblData::procedural_studio(1.2));
    frame
}

fn render(model: &Imported, ibl: bool) -> SoftwareFramebuffer {
    let mut image = SoftwareFramebuffer::new(81, 63).unwrap();
    image.render(&frame(model, ibl)).unwrap();
    image
}

#[test]
fn legacy_zero_ior_is_preserved_as_zero_but_matches_large_positive_rendering() {
    for optics in [Optics::Plain, Optics::Specular, Optics::Transmission] {
        let high = Imported::glb(&source(Some("1e10"), optics)).unwrap();
        let one = Imported::glb(&source(Some("1"), optics)).unwrap();
        for (literal, expected) in [("0", 0.0_f32), ("-0.0", -0.0_f32)] {
            let asset = assets::load_glb(&source(Some(literal), optics)).unwrap();
            assert_eq!(asset.materials[0].pbr_extensions.ior, expected);
            let model = Imported::from_asset(&asset).unwrap();
            assert_eq!(frame(&model, false).draws[0].material.ior, expected);

            let returned = GlbExport::new(&model.stage).to_bytes().unwrap();
            let back = assets::load_glb(&returned).unwrap();
            let m = &back.materials[0].pbr_extensions;
            assert_eq!(m.ior, expected);
            assert_eq!(
                m.specular_factor,
                asset.materials[0].pbr_extensions.specular_factor
            );
            assert_eq!(
                m.specular_color_factor,
                asset.materials[0].pbr_extensions.specular_color_factor
            );
            assert_eq!(
                m.transmission_factor,
                asset.materials[0].pbr_extensions.transmission_factor
            );
            let back = Imported::from_asset(&back).unwrap();
            assert_eq!(frame(&back, false).draws[0].material.ior, expected);
            for ibl in [false, true] {
                let image = render(&model, ibl);
                let reference = render(&high, ibl);
                assert!(image.pixels().iter().any(|p| p[3] != 0));
                assert!(image == reference, "zero vs 1e10, {optics:?}, IBL {ibl}");
                assert!(image != render(&one, ibl), "zero is not IOR1");
                assert!(image == render(&back, ibl), "authored zero return");
            }
        }
    }
}

#[test]
fn ior_zero_is_the_only_exception_to_the_finite_at_least_one_domain() {
    for optics in [Optics::Plain, Optics::Specular, Optics::Transmission] {
        for invalid in [
            "-1",
            "0.5",
            "0.999999999",
            "1e-100",
            "-1e-100",
            "1e100",
            "NaN",
        ] {
            assert!(
                assets::load_glb(&source(Some(invalid), optics)).is_err(),
                "{invalid}"
            );
        }
        for (literal, want) in [
            (None, 1.5),
            (Some("1"), 1.),
            (Some("1.52"), 1.52),
            (Some("2.42"), 2.42),
            (Some("1e10"), 1e10),
            (Some("3.4028235e38"), f32::MAX),
        ] {
            let asset = assets::load_glb(&source(literal, optics)).unwrap();
            assert_eq!(asset.materials[0].pbr_extensions.ior, want);
            Imported::from_asset(&asset).unwrap();
        }
    }
    for ior in [0., -0., 1., 1.52, 2.42, 1e10, f32::MAX] {
        Material {
            ior,
            ..Default::default()
        }
        .validate()
        .unwrap();
        let doc = SceneDocument::from_json(&format!(
            r#"{{"materials":[{{"ior":{ior:?}}}],"nodes":[{{"primitive":"plane","material":0}}]}}"#
        ))
        .unwrap();
        let doc = SceneDocument::from_json(&doc.to_json().unwrap()).unwrap();
        let (stage, _) = doc.into_stage().unwrap();
        assert_eq!(
            stage.frame(Mat4::IDENTITY, Vec3::Z).unwrap().draws[0]
                .material
                .ior,
            ior
        );
        let back = assets::load_glb(&GlbExport::new(&stage).to_bytes().unwrap()).unwrap();
        assert_eq!(back.materials[0].pbr_extensions.ior, ior);
    }
    for ior in [
        -1.,
        0.5,
        f32::MIN_POSITIVE,
        f32::from_bits(1.0_f32.to_bits() - 1),
        f32::NAN,
        f32::INFINITY,
        f32::NEG_INFINITY,
    ] {
        assert!(
            Material {
                ior,
                ..Default::default()
            }
            .validate()
            .is_err()
        );
    }
    for invalid in [
        "-1",
        "0.5",
        "0.999999999",
        "1e-100",
        "-1e-100",
        "1e100",
        "NaN",
    ] {
        let json = format!(
            r#"{{"materials":[{{"ior":{invalid}}}],"nodes":[{{"primitive":"plane","material":0}}]}}"#
        );
        assert!(SceneDocument::from_json(&json).is_err(), "{invalid}");
    }
    // The thin-film IOR is an ordinary separate at-least-one field.
    assert!(
        Material {
            iridescence_ior: 0.,
            ..Default::default()
        }
        .validate()
        .is_err()
    );
    // SceneDocument can parse an invalid value in an unused material;
    // instantiation validates referenced material fields.
    assert!(
        SceneDocument::from_json(
            r#"{"materials":[{"iridescence_ior":0}],"nodes":[{"primitive":"plane","material":0}]}"#
        )
        .and_then(|doc| doc.into_stage())
        .is_err()
    );
}

#[test]
fn clustered_physical_helper_uses_the_same_effective_ior() {
    let legacy = PhysicalMaterialV5 {
        ior: 0.,
        transmission: 0.5,
        ..Default::default()
    };
    let large = PhysicalMaterialV5 {
        ior: 1e10,
        ..legacy
    };
    let one = PhysicalMaterialV5 { ior: 1., ..legacy };
    for (l, v) in [
        (Vec3::Z, Vec3::Z),
        (Vec3::new(0.8, 0.1, 0.5), Vec3::new(-0.6, 0.2, 0.5)),
    ] {
        let c = evaluate_physical_brdf(&legacy, Vec3::Z, l, v, [1.; 3]);
        assert!(c.iter().all(|x| x.is_finite()));
        assert_eq!(c, evaluate_physical_brdf(&large, Vec3::Z, l, v, [1.; 3]));
        assert_ne!(c, evaluate_physical_brdf(&one, Vec3::Z, l, v, [1.; 3]));
    }
}
