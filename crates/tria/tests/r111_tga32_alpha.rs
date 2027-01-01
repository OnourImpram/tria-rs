//! R111: declared TGA truecolor opacity, against independent literal pixel bytes.
#![cfg(feature = "assets")]

use std::fmt::Write as _;
use tria::{
    assets::{self, Asset, AssetError, Limits, RgbaImage},
    export::GlbExport,
    prelude::*,
};

const CORPUS: &str = include_str!("r111-tga32-alpha.tsv");
const OBJ: &str = "mtllib alpha.mtl\no R111\nv -.8 -.8 .25\nv .8 -.8 .25\nv .8 .8 .25\nv -.8 .8 .25\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n";
const MTL: &str = "newmtl Ink\nKd 1 1 1\nPm 0\nPr 1\nd .75\nmap_Kd ./alpha.tga\n";

#[derive(Clone, Copy)]
struct Row<'a> {
    name: &'a str,
    group: &'a str,
    wire: &'a str,
    old: &'a str,
    desired: &'a str,
    direct: &'a str,
    detected: &'a str,
    byte_cap: usize,
    dimension_cap: u32,
    pixel_cap: usize,
}

fn rows() -> impl Iterator<Item = Row<'static>> {
    CORPUS.lines().skip(1).map(|line| {
        let fields: Vec<_> = line.split('\t').collect();
        let &[
            name,
            group,
            wire,
            old,
            desired,
            direct,
            detected,
            bytes,
            dim,
            pixels,
            _web,
        ] = fields.as_slice()
        else {
            panic!("R111 frozen corpus structure");
        };
        Row {
            name,
            group,
            wire,
            old,
            desired,
            direct,
            detected,
            byte_cap: bytes.parse().unwrap(),
            dimension_cap: dim.parse().unwrap(),
            pixel_cap: pixels.parse().unwrap(),
        }
    })
}

fn decode_hex(s: &str) -> Vec<u8> {
    let (chunks, rest) = s.as_bytes().as_chunks::<2>();
    assert!(rest.is_empty());
    chunks
        .iter()
        .map(|v| u8::from_str_radix(std::str::from_utf8(v).unwrap(), 16).unwrap())
        .collect()
}

fn hex(bytes: &[u8]) -> String {
    let mut text = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        write!(&mut text, "{byte:02x}").unwrap();
    }
    text
}

fn error_kind(error: &AssetError) -> String {
    match error {
        AssetError::Decode(message) => format!("D:{message}"),
        AssetError::Limit(message) => format!("L:{message}"),
        _ => panic!("R111 unexpected typed error: {error:?}"),
    }
}

fn exact(image: &RgbaImage, rgba: &str) {
    assert_eq!((image.width, image.height), (4, 2));
    assert_eq!(image.pixels.len(), 32);
    assert_eq!(hex(&image.pixels), rgba);
}

fn classify(row: Row<'_>, observed: &str) -> bool {
    let old = observed != row.desired;
    if old {
        assert_eq!(row.group, "target");
        assert_eq!(observed, row.old);
    } else {
        assert_eq!(observed, row.desired);
    }
    old
}

fn direct(row: Row<'_>) -> bool {
    let wire = decode_hex(row.wire);
    let limits = Limits {
        max_buffer_bytes: row.byte_cap,
        max_image_dimension: row.dimension_cap,
        max_image_pixels: row.pixel_cap,
        ..Limits::default()
    };
    let a = assets::decode_tga(&wire, limits);
    let b = assets::decode_image(&wire, limits);
    assert_eq!(hex(&wire), row.wire);
    match (a, b) {
        (Ok(a), Ok(b)) => {
            assert_ne!(row.group, "deny");
            let observed = hex(&a.pixels);
            exact(&a, &observed);
            exact(&b, &observed);
            let old = classify(row, &observed);
            println!(
                "R111_TGA_NATIVE route=decode case={} group={} old={} wire={} rgba={} direct=- detected=-",
                row.name, row.group, old, row.wire, observed
            );
            old
        }
        (Err(a), Err(b)) => {
            assert_eq!(row.group, "deny");
            let (d, g) = (error_kind(&a), error_kind(&b));
            assert_eq!(d, row.direct, "{} direct", row.name);
            assert_eq!(g, row.detected, "{} detected", row.name);
            println!(
                "R111_TGA_NATIVE route=decode case={} group={} old=false wire={} rgba=- direct={} detected={}",
                row.name,
                row.group,
                row.wire,
                hex(d.as_bytes()),
                hex(g.as_bytes())
            );
            false
        }
        other => panic!("R111 direct/auto-detected TGA disagreement: {other:?}"),
    }
}

fn asset(wire: &[u8]) -> (Asset, usize) {
    let mut requests = Vec::new();
    let asset = assets::load_obj_with(OBJ, Limits::default(), |uri| {
        requests.push(uri.to_owned());
        match uri {
            "alpha.mtl" => Some(MTL.as_bytes()),
            "./alpha.tga" => Some(wire),
            _ => panic!("R111 unexpected resolver path {uri:?}"),
        }
    })
    .unwrap();
    assert_eq!(requests, ["alpha.mtl", "./alpha.tga"]);
    assert_eq!(asset.meshes.len(), 1);
    assert_eq!(
        asset.meshes[0].primitives[0].mesh.indices(),
        [0, 1, 2, 0, 2, 3]
    );
    let m = &asset.materials[0];
    assert_eq!(m.name, "Ink");
    assert_eq!(m.base_color, [1., 1., 1., 0.75]);
    assert_eq!(m.alpha_mode, assets::AlphaMode::Blend);
    assert_eq!((asset.images.len(), asset.textures.len()), (1, 1));
    let slot = m.base_color_texture.unwrap();
    let tx = &asset.textures[slot];
    assert!(matches!(&asset.images[tx.image], assets::Image::Encoded(b) if b == wire));
    (asset, slot)
}

fn exact_stage(model: &Imported, rgba: &str) {
    let mut found = None;
    for &node in model.nodes.iter().flatten() {
        for binding in model.stage.node_bindings(node) {
            assert!(found.is_none());
            found = Some(model.stage.materials.get(binding.material).unwrap());
        }
    }
    let material = found.unwrap();
    assert_eq!(material.base_color, [1., 1., 1., 0.75]);
    let texture = material.texture.as_ref().unwrap();
    assert_eq!((texture.width(), texture.height()), (4, 2));
    assert_eq!(hex(texture.rgba()), rgba);
    assert_eq!(texture.color_space(), ColorSpace::Srgb);
    assert_eq!(texture.address_modes(), [AddressMode::Repeat; 2]);
}

fn control(rgba: &str) -> Vec<u8> {
    // Independent already-declared-alpha control with top-left raw BGRA.
    let mut wire = vec![0; 18];
    wire[2] = 2;
    wire[12] = 4;
    wire[14] = 2;
    wire[16] = 32;
    wire[17] = 0x28;
    for &[r, g, b, a] in decode_hex(rgba).as_chunks::<4>().0 {
        wire.extend([b, g, r, a]);
    }
    wire
}

fn model(row: Row<'_>) -> bool {
    let mut wire = decode_hex(row.wire);
    let (a, slot) = asset(&wire);
    wire.fill(0xa5);
    let image = a.decode_texture(slot).unwrap();
    let observed = hex(&image.pixels);
    exact(&image, &observed);
    let old = classify(row, &observed);
    let imported = Imported::from_asset(&a).unwrap();
    exact_stage(&imported, &observed);
    let expected_rgba = if old { row.old } else { row.desired };
    let (reference, reference_slot) = asset(&control(expected_rgba));
    exact(
        &reference.decode_texture(reference_slot).unwrap(),
        &observed,
    );
    let expected = Imported::from_asset(&reference).unwrap();
    exact_stage(&expected, &observed);
    let glb = GlbExport::new(&imported.stage).to_bytes().unwrap();
    let reference_glb = GlbExport::new(&expected.stage).to_bytes().unwrap();
    assert_eq!(glb, reference_glb);
    let reopened = assets::load_glb(&glb).unwrap();
    let slot = reopened.materials[0].base_color_texture.unwrap();
    exact(&reopened.decode_texture(slot).unwrap(), &observed);
    exact_stage(&Imported::glb(&glb).unwrap(), &observed);
    println!(
        "R111_TGA_NATIVE route=model case={} group={} old={} wire={} rgba={} owned=true glb_exact=true roundtrip_exact=true glb={}",
        row.name,
        row.group,
        old,
        row.wire,
        observed,
        hex(&glb)
    );
    old
}

#[test]
fn r111_tga32_declared_alpha_and_legacy_decode() {
    let controls: Vec<_> = rows().filter(|r| r.group == "healthy").collect();
    assert_eq!(controls.len(), 12);
    for row in controls {
        assert!(!direct(row));
    }
}

#[test]
fn r111_tga32_malformed_and_budget_controls() {
    let controls: Vec<_> = rows().filter(|r| r.group == "deny").collect();
    assert_eq!(controls.len(), 8);
    for row in controls {
        assert!(!direct(row));
    }
}

#[test]
fn r111_tga32_no_attribute_decode_is_opaque() {
    let targets: Vec<_> = rows().filter(|r| r.group == "target").collect();
    assert_eq!(targets.len(), 8);
    let missing: usize = targets
        .into_iter()
        .map(|row| usize::from(direct(row)))
        .sum();
    println!("R111_TGA_TERMINAL route=decode missing={missing} total=8");
    assert_eq!(missing, 0, "R111_TGA32_OPAQUE_REQUIRED decode");
}

#[test]
fn r111_tga32_declared_alpha_and_legacy_owned_model() {
    let controls: Vec<_> = rows().filter(|r| r.group == "healthy").collect();
    assert_eq!(controls.len(), 12);
    for row in controls {
        assert!(!model(row));
    }
}

#[test]
fn r111_tga32_no_attribute_owned_model_is_opaque() {
    let targets: Vec<_> = rows().filter(|r| r.group == "target").collect();
    assert_eq!(targets.len(), 8);
    let missing: usize = targets.into_iter().map(|row| usize::from(model(row))).sum();
    println!("R111_TGA_TERMINAL route=model missing={missing} total=8");
    assert_eq!(missing, 0, "R111_TGA32_OPAQUE_REQUIRED model");
}
