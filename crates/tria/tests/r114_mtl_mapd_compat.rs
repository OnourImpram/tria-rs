//! Supplemental R114 compatibility checks, separate from the frozen 23-case corpus.
#![cfg(feature = "assets")]

use std::sync::Arc;
use tria::{
    ImportError,
    assets::{self, AlphaMode, Asset, AssetError, Image, Limits},
    prelude::*,
};

const PNG: &[u8] = b"\x89\x50\x4e\x47\x0d\x0a\x1a\x0a\x00\x00\x00\x0d\x49\x48\x44\x52\x00\x00\x00\x02\x00\x00\x00\x02\x08\x06\x00\x00\x00\x72\xb6\x0d\x24\x00\x00\x00\x1a\x49\x44\x41\x54\x78\xda\x63\xe0\x61\x78\xfe\x9f\xd7\x61\xe2\x7e\x86\xaf\x0d\x0c\xf5\x0c\xff\x39\x18\x00\x3e\x63\x06\x8b\x46\x7d\xaa\xa2\x00\x00\x00\x00\x49\x45\x4e\x44\xae\x42\x60\x82";
const SOURCE: [u8; 16] = [
    12, 0, 231, 255, 13, 64, 145, 191, 245, 128, 0, 127, 0, 255, 8, 0,
];
const OPAQUE: [u8; 16] = [
    12, 0, 231, 255, 13, 64, 145, 255, 245, 128, 0, 255, 0, 255, 8, 255,
];
const MASK: [u8; 16] = [
    255, 255, 255, 0, 255, 255, 255, 64, 255, 255, 255, 128, 255, 255, 255, 255,
];
const GEOM: &str = "o Shared\nv 0 0 0\nv 1 0 0\nv 0 1 0\nvt 0 0\nvt 1 0\nvt 0 1\nvn 0 0 1\n";
const FACE: &str = "f 1/1/1 2/2/1 3/3/1\n";
const DIFFUSE: &str = "diffuse.png";

fn materials(model: &Imported) -> Vec<&Material> {
    let mut result = Vec::new();
    for &node in model.nodes.iter().flatten() {
        for binding in model.stage.node_bindings(node) {
            result.push(
                model
                    .stage
                    .materials
                    .get(binding.material)
                    .unwrap()
                    .as_ref(),
            );
        }
    }
    result
}

fn paired(libraries: &[(&str, &str)], calls_expected: &[&str], has_diffuse: bool) {
    let names: Vec<_> = libraries.iter().map(|(name, _)| *name).collect();
    let src = format!("mtllib {}\n{GEOM}usemtl Ink\n{FACE}", names.join(" "));
    let mut calls = Vec::new();
    let asset = assets::load_obj_with(&src, Limits::default(), |name| {
        calls.push(name.to_owned());
        if name == DIFFUSE {
            Some(PNG)
        } else {
            // In particular, no ignored dissolve-map image is ever requested.
            Some(
                libraries
                    .iter()
                    .find(|(candidate, _)| *candidate == name)
                    .unwrap()
                    .1
                    .as_bytes(),
            )
        }
    })
    .unwrap();
    assert!(
        calls
            .iter()
            .map(String::as_str)
            .eq(calls_expected.iter().copied())
    );
    assert_eq!(asset.materials.len(), 1);
    let raw = &asset.materials[0];
    assert_eq!(raw.alpha_mode, AlphaMode::Blend);
    assert_eq!(raw.base_color, [1., 1., 1., 0.5]);
    assert_eq!(raw.base_color_texture, has_diffuse.then_some(0));
    assert_eq!(raw.opacity_texture, None);
    assert_eq!(asset.images.len(), usize::from(has_diffuse));
    assert_eq!(asset.textures.len(), usize::from(has_diffuse));
    if has_diffuse {
        assert!(matches!(&asset.images[0], Image::Encoded(bytes) if bytes.as_slice() == PNG));
        assert_eq!(asset.decode_texture(0).unwrap().pixels, SOURCE);
    }
    let imported = Imported::from_asset(&asset).unwrap();
    let bound = materials(&imported);
    assert_eq!(bound.len(), 1);
    assert!(bound[0].blend);
    assert_eq!(bound[0].base_color, [1., 1., 1., 0.5]);
    assert_eq!(bound[0].texture.is_some(), has_diffuse);
    if let Some(texture) = &bound[0].texture {
        assert_eq!(texture.rgba(), SOURCE);
    }
}

#[test]
fn r114_mapd_paired_legacy_resolution() {
    paired(
        &[(
            "a.mtl",
            "newmtl Ink\nd .5\nmap_d -s NaN 1 1 unused.png\nmap_Kd diffuse.png\n",
        )],
        &["a.mtl", DIFFUSE],
        true,
    );
    paired(
        &[(
            "a.mtl",
            "newmtl Ink\nd .5\nmap_Kd diffuse.png\nmap_d -s NaN 1 1 unused.png\n",
        )],
        &["a.mtl", DIFFUSE],
        true,
    );
    paired(
        &[
            ("a.mtl", "newmtl Ink\nd .5\nmap_d unused.png\n"),
            ("b.mtl", "newmtl Ink\nmap_Kd diffuse.png\n"),
        ],
        &["a.mtl", "b.mtl", DIFFUSE],
        true,
    );
    paired(
        &[
            ("a.mtl", "newmtl Ink\nd .5\nmap_Kd diffuse.png\n"),
            ("b.mtl", "newmtl Ink\nmap_d unused.png\n"),
        ],
        &["a.mtl", DIFFUSE, "b.mtl"],
        true,
    );
    paired(
        &[(
            "a.mtl",
            "newmtl Ink\nd .5\nmap_d unused.png\nmap_Kd -clamp on ignored.png\n",
        )],
        &["a.mtl"],
        false,
    );
    println!("R114_MAPD_COMPAT paired=5 exact_calls=true raw_slots=true prior_diffuse=true");
}

fn shared_asset(order: [&str; 4]) -> Asset {
    let mut src = format!("mtllib maps.mtl\n{GEOM}");
    for name in order {
        src.push_str(&format!("usemtl {name}\n{FACE}"));
    }
    let mtl = "newmtl Preserve\nd .5\nmap_Kd shared.png\nnewmtl Opaque\nd 1\nmap_Kd shared.png\nnewmtl Dissolve\nd 1\nmap_d shared.png\n";
    let mut calls = Vec::new();
    let mut asset = assets::load_obj_with(&src, Limits::default(), |name| {
        calls.push(name.to_owned());
        match name {
            "maps.mtl" => Some(mtl.as_bytes()),
            "shared.png" => Some(PNG),
            _ => panic!("unexpected image"),
        }
    })
    .unwrap();
    assert_eq!(
        calls,
        ["maps.mtl", "shared.png", "shared.png", "shared.png"]
    );
    assert_eq!(asset.images.len(), 3);
    assert_eq!(asset.textures.len(), 3);
    assert!(
        asset
            .images
            .iter()
            .all(|image| matches!(image, Image::Encoded(bytes) if bytes.as_slice() == PNG))
    );
    // Real public raw Asset, deliberately share the same source image and
    // sampler/UV metadata across preserve, opaque and green-coverage views.
    asset.images.truncate(1);
    asset.textures.truncate(1);
    for mat in &mut asset.materials {
        if mat.name == "Dissolve" {
            assert_eq!(mat.alpha_mode, AlphaMode::Blend);
            assert!(mat.base_color_texture.is_none() && mat.opacity_texture.is_some());
            mat.opacity_texture = Some(0);
        } else {
            assert!(mat.base_color_texture.is_some() && mat.opacity_texture.is_none());
            mat.base_color_texture = Some(0);
        }
    }
    assert_eq!(asset.decode_texture(0).unwrap().pixels, SOURCE);
    asset
}

#[test]
fn r114_mapd_shared_image_cache_roles() {
    for order in [
        ["Preserve", "Opaque", "Dissolve", "Preserve"],
        ["Dissolve", "Opaque", "Preserve", "Dissolve"],
    ] {
        let asset = shared_asset(order);
        assert!(matches!(
            Imported::from_asset_with_texture_budget(&asset, 47),
            Err(ImportError::Asset(AssetError::Limit(
                "decoded stage textures"
            )))
        ));
        let imported = Imported::from_asset_with_texture_budget(&asset, 48).unwrap();
        let bound = materials(&imported);
        assert_eq!(bound.len(), 4);
        for (m, name) in bound.iter().zip(order) {
            let (pixels, alpha, blend) = match name {
                "Preserve" => (&SOURCE, 0.5, true),
                "Opaque" => (&OPAQUE, 1., false),
                "Dissolve" => (&MASK, 1., true),
                _ => unreachable!(),
            };
            assert_eq!(m.base_color, [1., 1., 1., alpha]);
            assert_eq!(m.blend, blend);
            let tex = m.texture.as_ref().unwrap();
            assert_eq!(tex.rgba(), pixels);
            assert_eq!(tex.color_space(), ColorSpace::Srgb);
            assert_eq!(tex.address_modes(), [AddressMode::Repeat; 2]);
            assert_eq!(tex.filter(), TextureFilter::Linear);
        }
        let textures: Vec<_> = bound.iter().map(|m| m.texture.as_ref().unwrap()).collect();
        assert!(!Arc::ptr_eq(textures[0], textures[1]));
        assert!(!Arc::ptr_eq(textures[0], textures[2]));
        assert!(!Arc::ptr_eq(textures[1], textures[2]));
        assert!(Arc::ptr_eq(textures[0], textures[3]));
        assert_eq!(asset.decode_texture(0).unwrap().pixels, SOURCE);
    }
    println!(
        "R114_MAPD_COMPAT cache_orders=2 policy_views=3 repeated_reuse=true exact_cap=48 short_cap=47 raw_preserved=true"
    );
}
