//! Bounded ordinary legacy DDS DXT3/BC2 import and exact straight RGBA8 interoperability.
//! Positive wire bytes and decoded bytes are independent, literal authored fixtures.
//! No DXT2 premultiplied alpha, DX10, arrays, cubemaps, mips above one, or DDS export.
#![cfg(feature = "assets")]

use std::fmt::Write as _;
use tria::{
    ImportError,
    assets::{self, Asset, AssetError, Limits, RgbaImage},
    export::GlbExport,
    prelude::*,
};

const OLD: &str = "DDS supports only the legacy DXT5/BC3 FourCC";
type Case = (&'static str, u32, u32, &'static str, &'static str);
const VALID: [Case; 7] = [
    (
        "ascending-alpha-low-first",
        4,
        4,
        "444453207c0000000710080004000000040000001000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000000400000044585433000000000000000000000000000000000000000000100000000000000000000000000000000000001032547698badcfe1f0000f8e4e4e4e4",
        "0000ff00ff0000115500aa22aa0055330000ff44ff0000555500aa66aa0055770000ff88ff0000995500aaaaaa0055bb0000ffccff0000dd5500aaeeaa0055ff",
    ),
    (
        "descending-alpha-high-first",
        4,
        4,
        "444453207c000000071008000400000004000000100000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000020000000040000004458543300000000000000000000000000000000000000000010000000000000000000000000000000000000efcdab896745230100f81f00e41b6c93",
        "ff0000ff0000ffeeaa0055dd5500aacc5500aabbaa0055aa0000ff99ff000088ff0000775500aa66aa0055550000ff445500aa33ff0000220000ff11aa005500",
    ),
    (
        "equal-rgb-endpoints",
        4,
        4,
        "444453207c0000000710080004000000040000001000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000000400000044585433000000000000000000000000000000000000000000100000000000000000000000000000000000000ff01ee12dd23cc3e007e007e41b6c93",
        "00ff00ff00ff000000ff000000ff00ff00ff00ee00ff001100ff001100ff00ee00ff00dd00ff002200ff002200ff00dd00ff00cc00ff003300ff003300ff00cc",
    ),
    (
        "crop5x7",
        5,
        7,
        "444453207c0000000710080007000000050000004000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000000400000044585433000000000000000000000000000000000000000000100000000000000000000000000000000000001032547698badcfe1f0000f8e4e4e4e4efcdab896745230100f81f00e41b6c930ff01ee12dd23cc3e007e007e41b6c9300123456789abcde3ba5302203e41b93",
        "0000ff00ff0000115500aa22aa005533ff0000ff0000ff44ff0000555500aa66aa0055775500aabb0000ff88ff0000995500aaaaaa0055bbff0000770000ffccff0000dd5500aaeeaa0055ff5500aa3300ff00ff00ff000000ff000000ff00ff4d65a20000ff00ee00ff001100ff001100ff00eea5a6de4400ff00dd00ff002200ff002200ff00dd4d65a288",
    ),
    (
        "tiny-alpha-zero-selector3",
        1,
        1,
        "444453207c00000007100800010000000100000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000002000000004000000445854330000000000000000000000000000000000000000001000000000000000000000000000000000000000123456789abcde3ba5302203e41b93",
        "4d65a200",
    ),
    (
        "mip-one",
        4,
        4,
        "444453207c00000007100a0004000000040000001000000000000000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000000400000044585433000000000000000000000000000000000000000000100000000000000000000000000000000000001032547698badcfe1f0000f8e4e4e4e4",
        "0000ff00ff0000115500aa22aa0055330000ff44ff0000555500aa66aa0055770000ff88ff0000995500aaaaaa0055bb0000ffccff0000dd5500aaeeaa0055ff",
    ),
    (
        "r79-r90-former-dxt3-denial",
        5,
        3,
        "444453207c000000071008000300000005000000200000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000020000000040000004458543300000000000000000000000000000000000000000010000000000000000000000000000000000000d20088c6fa88c6fa00f8e007e4e4e4e400fa37a2b137a2b11f0000f81b1b1b1b",
        "ff00002200ff00ddaa55000055aa0000aa005500ff00008800ff0088aa55006655aa00ccaa005577ff0000aa00ff00ffaa55008855aa0088aa005511",
    ),
];

fn unhex(s: &str) -> Vec<u8> {
    let (rows, rest) = s.as_bytes().as_chunks::<2>();
    assert!(rest.is_empty());
    rows.iter()
        .map(|x| u8::from_str_radix(std::str::from_utf8(x).unwrap(), 16).unwrap())
        .collect()
}

fn hex(bytes: &[u8]) -> String {
    let mut out = String::with_capacity(bytes.len() * 2);
    for &x in bytes {
        write!(&mut out, "{x:02x}").unwrap();
    }
    out
}

fn unsupported(s: &str) -> AssetError {
    AssetError::Unsupported(s.to_owned())
}

fn decode(s: &str) -> AssetError {
    AssetError::Decode(s.to_owned())
}

fn bounds(w: u32, h: u32, len: usize) -> Limits {
    Limits {
        max_image_dimension: w.max(h),
        max_image_pixels: (w * h) as usize,
        max_buffer_bytes: len,
        ..Limits::default()
    }
}

fn patch(bytes: &[u8], at: usize, value: u32) -> Vec<u8> {
    let mut out = bytes.to_vec();
    out[at..at + 4].copy_from_slice(&value.to_le_bytes());
    out
}

fn exact(image: &RgbaImage, w: u32, h: u32, want: &[u8]) {
    assert_eq!([image.width, image.height], [w, h]);
    assert_eq!(image.pixels, want);
    assert_eq!(want.len(), (w * h * 4) as usize);
}

fn retained(name: &str, w: u32, h: u32, wire: &[u8], want: &[u8]) {
    let image = assets::decode_image(wire, bounds(w, h, wire.len())).unwrap();
    exact(&image, w, h, want);
    println!(
        "R104_BC2_LEGACY case={name} width={w} height={h} wire={} rgba={}",
        hex(wire),
        hex(want)
    );
}

#[test]
fn r104_dds_bc2_retained_healthy() {
    for (name, w, h, wire, rgba) in [
        (
            "bc3-one",
            4,
            4,
            include_bytes!("../fixtures/r79-dds-bc3/one.dds").as_slice(),
            include_bytes!("../fixtures/r79-dds-bc3/one.rgba").as_slice(),
        ),
        (
            "bc3-crop",
            5,
            3,
            include_bytes!("../fixtures/r79-dds-bc3/crop.dds").as_slice(),
            include_bytes!("../fixtures/r79-dds-bc3/crop.rgba").as_slice(),
        ),
        (
            "bc3-tiny",
            1,
            1,
            include_bytes!("../fixtures/r79-dds-bc3/tiny.dds").as_slice(),
            include_bytes!("../fixtures/r79-dds-bc3/tiny.rgba").as_slice(),
        ),
        (
            "bc3-rows",
            8,
            8,
            include_bytes!("../fixtures/r79-dds-bc3/rows.dds").as_slice(),
            include_bytes!("../fixtures/r79-dds-bc3/rows.rgba").as_slice(),
        ),
        (
            "bc3-endpoints",
            4,
            1,
            include_bytes!("../fixtures/r79-dds-bc3/endpoints.dds").as_slice(),
            include_bytes!("../fixtures/r79-dds-bc3/endpoints.rgba").as_slice(),
        ),
    ] {
        retained(name, w, h, wire, rgba);
    }
    // Exact R88 four-color and punch-through inputs. Do not make DXT3 share
    // BC1's endpoint ordering alpha convention.
    for (name, source, want) in [
        (
            "bc1-four-color",
            "444453207c00000007100800040000000400000008000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000002000000004000000445854310000000000000000000000000000000000000000001000000000000000000000000000000000000000f81f00e4e4e4e4",
            "ff0000ff0000ffffaa0055ff5500aaffff0000ff0000ffffaa0055ff5500aaffff0000ff0000ffffaa0055ff5500aaffff0000ff0000ffffaa0055ff5500aaff",
        ),
        (
            "bc1-punchthrough",
            "444453207c0000000710080004000000040000000800000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000000400000044585431000000000000000000000000000000000000000000100000000000000000000000000000000000001f0000f8e41b6c93",
            "0000ffffff0000ff7f007fff00000000000000007f007fffff0000ff0000ffff0000ffff000000007f007fffff0000ff000000000000ffffff0000ff7f007fff",
        ),
    ] {
        retained(name, 4, 4, &unhex(source), &unhex(want));
    }
    for (name, source, want) in [
        (
            "bgr24",
            "444453207c0000000f10000002000000030000000900000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000004000000000000000180000000000ff0000ff0000ff0000000000000000100000000000000000000000000000000000000000ff00ff00ff00004121110380ff090502",
            "ff0000ff00ff00ff0000ffff112141ffff8003ff020509ff",
        ),
        (
            "bgra32",
            "444453207c0000000f10000002000000030000000c00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000004100000000000000200000000000ff0000ff0000ff000000000000ff00100000000000000000000000000000000000000000ff0000ff0001ff00007f412111800380fffe090502ff",
            "ff00000000ff00010000ff7f11214180ff8003fe020509ff",
        ),
    ] {
        retained(name, 3, 2, &unhex(source), &unhex(want));
    }
    for (name, wire) in [
        ("tga32", tga(4, 4, &unhex(VALID[0].4))),
        ("tga32-crop", tga(5, 7, &unhex(VALID[3].4))),
    ] {
        let case = if name == "tga32" { VALID[0] } else { VALID[3] };
        retained(name, case.1, case.2, &wire, &unhex(case.4));
    }
}

#[test]
fn r104_dds_bc2_valid_owned_pixels() {
    let historical = patch(
        include_bytes!("../fixtures/r79-dds-bc3/crop.dds"),
        84,
        u32::from_le_bytes(*b"DXT3"),
    );
    assert_eq!(historical, unhex(VALID[6].3));
    let mut missing = 0;
    for (name, w, h, wire, rgba) in VALID {
        let mut input = unhex(wire);
        let saved = input.clone();
        let want = unhex(rgba);
        let result = assets::decode_image(&input, bounds(w, h, input.len()));
        assert_eq!(input, saved);
        input.fill(0xa5);
        match result {
            Ok(image) => {
                exact(&image, w, h, &want);
                println!(
                    "R104_BC2_VALID case={name} old=false width={w} height={h} wire={wire} rgba={} owned=true",
                    hex(&image.pixels)
                );
            }
            Err(error) => {
                assert_eq!(error, unsupported(OLD));
                missing += 1;
                println!(
                    "R104_BC2_VALID case={name} old=true width={w} height={h} wire={wire} error={}",
                    hex(error.to_string().as_bytes())
                );
            }
        }
    }
    println!("R104_BC2_VALID_DONE missing={missing} total=7");
    assert_eq!(missing, 0, "R104_BC2_REQUIRED valid");
}

fn denial(name: &str, wire: &[u8], limit: Limits, want: AssetError) -> usize {
    let actual = assets::decode_image(wire, limit).unwrap_err();
    let old = actual != want;
    if old {
        assert_eq!(
            actual,
            unsupported(OLD),
            "{name} only historical unsupported"
        );
    }
    println!(
        "R104_BC2_DENIAL case={name} old={old} bytes_cap={} dimension_cap={} pixels_cap={} wire={} error={}",
        limit.max_buffer_bytes,
        limit.max_image_dimension,
        limit.max_image_pixels,
        hex(wire),
        hex(actual.to_string().as_bytes())
    );
    usize::from(old)
}

#[test]
fn r104_dds_bc2_malformed_and_caps() {
    let raw = unhex(VALID[0].3);
    let mut extra = raw.clone();
    extra.push(0);
    let mut short_block = raw[..136].to_vec();
    short_block[20..24].copy_from_slice(&8_u32.to_le_bytes());
    let old_bc1 = patch(
        &unhex(
            "444453207c00000007100800040000000400000008000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000002000000004000000445854310000000000000000000000000000000000000000001000000000000000000000000000000000000000f81f00e4e4e4e4",
        ),
        84,
        u32::from_le_bytes(*b"DXT3"),
    );
    let profile = || unsupported("DDS supports only ordinary single-level 2D textures");
    let payload = || decode("DDS block payload length mismatch");
    let mut missing = 0;
    for (name, wire, error) in [
        (
            "short-header",
            raw[..127].to_vec(),
            decode("invalid or truncated DDS header"),
        ),
        (
            "header-size",
            patch(&raw, 4, 123),
            decode("invalid DDS header sizes"),
        ),
        (
            "pixel-format-size",
            patch(&raw, 76, 31),
            decode("invalid DDS header sizes"),
        ),
        (
            "flags-extra-pitch",
            patch(&raw, 8, 0x8100f),
            decode("invalid ordinary DDS header flags"),
        ),
        ("volume", patch(&raw, 24, 2), profile()),
        ("mip-count-two", patch(&raw, 28, 2), profile()),
        ("cube", patch(&raw, 112, 0x200), profile()),
        (
            "dxt2-premultiplied",
            patch(&raw, 84, u32::from_le_bytes(*b"DXT2")),
            unsupported(OLD),
        ),
        (
            "dxt4-premultiplied",
            patch(&raw, 84, u32::from_le_bytes(*b"DXT4")),
            unsupported(OLD),
        ),
        (
            "dx10-unsupported",
            patch(&raw, 84, u32::from_le_bytes(*b"DX10")),
            unsupported(OLD),
        ),
        ("format-flags", patch(&raw, 80, 5), unsupported(OLD)),
        (
            "zero-width",
            patch(&raw, 16, 0),
            decode("zero-sized DDS image"),
        ),
        (
            "zero-height",
            patch(&raw, 12, 0),
            decode("zero-sized DDS image"),
        ),
        (
            "huge-width",
            patch(&raw, 16, u32::MAX),
            AssetError::Limit("DDS image dimensions"),
        ),
        ("linear-size-short", patch(&raw, 20, 8), payload()),
        ("linear-size-long", patch(&raw, 20, 32), payload()),
        ("truncated-block", raw[..143].to_vec(), payload()),
        ("forged-bc1-size", short_block, payload()),
        ("r88-r90-bc1-dxt3-malformed", old_bc1, payload()),
        ("extra-byte", extra, payload()),
    ] {
        missing += denial(name, &wire, bounds(4, 4, wire.len()), error);
    }
    for (name, limit, error) in [
        (
            "encoded-cap",
            Limits {
                max_buffer_bytes: raw.len() - 1,
                ..bounds(4, 4, raw.len())
            },
            AssetError::Limit("encoded image bytes"),
        ),
        (
            "dimension-cap",
            Limits {
                max_image_dimension: 3,
                ..bounds(4, 4, raw.len())
            },
            AssetError::Limit("DDS image dimensions"),
        ),
        (
            "pixel-cap",
            Limits {
                max_image_pixels: 15,
                ..bounds(4, 4, raw.len())
            },
            AssetError::Limit("DDS image pixels"),
        ),
    ] {
        missing += denial(name, &raw, limit, error);
    }
    let huge = patch(&patch(&raw, 16, u32::MAX), 12, u32::MAX);
    missing += denial(
        "huge-grid-pixel-cap",
        &huge,
        Limits {
            max_image_dimension: u32::MAX,
            ..bounds(4, 4, huge.len())
        },
        AssetError::Limit("DDS image pixels"),
    );
    println!("R104_BC2_DENIAL_DONE missing={missing} total=24");
    assert_eq!(missing, 0, "R104_BC2_REQUIRED typed-negative");
}

const OBJ: &str = "mtllib dxt3.mtl\no dxt3\nv -.8 -.8 .25\nv .8 -.8 .25\nv .8 .8 .25\nv -.8 .8 .25\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n";
const MTL: &[u8] = b"newmtl Ink\nKd 1 1 1\nPm 0\nPr 1\nd .75\nmap_Kd ./color map.dds\n";

fn tga(w: u32, h: u32, want: &[u8]) -> Vec<u8> {
    let mut out = vec![0; 18];
    out[2] = 2;
    out[12..14].copy_from_slice(&(w as u16).to_le_bytes());
    out[14..16].copy_from_slice(&(h as u16).to_le_bytes());
    out[16] = 32;
    out[17] = 0x28;
    for &[r, g, b, a] in want.as_chunks::<4>().0 {
        out.extend([b, g, r, a]);
    }
    out
}

fn asset(wire: &[u8]) -> (Asset, usize) {
    let mut requests = Vec::new();
    let a = assets::load_obj_with(OBJ, Limits::default(), |uri| {
        requests.push(uri.to_owned());
        match uri {
            "dxt3.mtl" => Some(MTL),
            "./color map.dds" => Some(wire),
            _ => panic!("unexpected R104 resolver URI {uri:?}"),
        }
    })
    .unwrap();
    assert_eq!(requests, ["dxt3.mtl", "./color map.dds"]);
    assert_eq!(a.meshes[0].primitives[0].mesh.indices(), [0, 1, 2, 0, 2, 3]);
    assert_eq!(a.meshes[0].primitives[0].material, Some(0));
    assert_eq!(a.materials[0].base_color, [1., 1., 1., 0.75]);
    assert_eq!(a.materials[0].alpha_mode, assets::AlphaMode::Blend);
    let slot = a.materials[0].base_color_texture.unwrap();
    assert!(matches!(&a.images[a.textures[slot].image], assets::Image::Encoded(b) if b == wire));
    (a, slot)
}

fn checked_glb(a: &Asset, model: &Imported, w: u32, h: u32, want: &[u8]) -> Vec<u8> {
    let size = want.len();
    assert!(matches!(
        Imported::from_asset_with_texture_budget(a, size - 1),
        Err(ImportError::Asset(AssetError::Limit(
            "decoded stage textures"
        )))
    ));
    assert!(Imported::from_asset_with_texture_budget(a, size).is_ok());
    let mut found = None;
    for &n in model.nodes.iter().flatten() {
        for b in model.stage.node_bindings(n) {
            assert!(found.is_none());
            found = model.stage.materials.get(b.material);
        }
    }
    let m = found.unwrap();
    assert_eq!(m.base_color, [1., 1., 1., 0.75]);
    assert!(m.blend && m.alpha_cutoff.is_none());
    let tx = m.texture.as_ref().unwrap();
    assert_eq!([tx.width(), tx.height()], [w, h]);
    assert_eq!(tx.rgba(), want);
    assert_eq!(tx.color_space(), ColorSpace::Srgb);
    assert_eq!(tx.address_modes(), [AddressMode::Repeat; 2]);
    assert_eq!(tx.filter(), TextureFilter::Linear);
    let glb = GlbExport::new(&model.stage).to_bytes().unwrap();
    let parsed = assets::load_glb(&glb).unwrap();
    let m = &parsed.materials[0];
    assert_eq!(m.alpha_mode, assets::AlphaMode::Blend);
    assert_eq!(m.base_color, [1., 1., 1., 0.75]);
    exact(
        &parsed
            .decode_texture(m.base_color_texture.unwrap())
            .unwrap(),
        w,
        h,
        want,
    );
    let reopened = Imported::glb(&glb).unwrap();
    let mut textures = 0;
    for &n in reopened.nodes.iter().flatten() {
        for b in reopened.stage.node_bindings(n) {
            let m = reopened.stage.materials.get(b.material).unwrap();
            let tx = m.texture.as_ref().unwrap();
            assert_eq!([tx.width(), tx.height()], [w, h]);
            assert_eq!(tx.rgba(), want);
            assert!(m.blend);
            textures += 1;
        }
    }
    assert_eq!(textures, 1);
    glb
}

#[test]
fn r104_dds_bc2_mtl_stage_glb() {
    let mut missing = 0;
    for i in [0, 3, 6] {
        let (name, w, h, wire, rgba) = VALID[i];
        let want = unhex(rgba);
        let control = tga(w, h, &want);
        let (a, slot) = asset(&control);
        exact(&a.decode_texture(slot).unwrap(), w, h, &want);
        let healthy = checked_glb(&a, &Imported::from_asset(&a).unwrap(), w, h, &want);
        println!(
            "R104_BC2_MTL case=healthy-{name} old=false wire={} rgba={rgba} glb={} resource_exact=true budget_exact=true reopen_exact=true",
            hex(&control),
            hex(&healthy)
        );
        let mut input = unhex(wire);
        let (b, slot) = asset(&input);
        let len = input.len();
        input.fill(0xa5);
        let cap = bounds(w, h, len);
        assert_eq!(
            b.decode_texture_with_limits(
                slot,
                Limits {
                    max_buffer_bytes: len - 1,
                    ..cap
                }
            )
            .unwrap_err(),
            AssetError::Limit("encoded image bytes")
        );
        match (
            b.decode_texture_with_limits(slot, cap),
            Imported::from_asset(&b),
        ) {
            (Ok(image), Ok(model)) => {
                exact(&image, w, h, &want);
                let glb = checked_glb(&b, &model, w, h, &want);
                assert_eq!(glb, healthy);
                println!(
                    "R104_BC2_MTL case=target-{name} old=false wire={wire} rgba={rgba} glb={} resource_exact=true budget_exact=true reopen_exact=true",
                    hex(&glb)
                );
            }
            (Err(error), Err(ImportError::Asset(stage_error))) => {
                assert_eq!(error, unsupported(OLD));
                assert_eq!(stage_error, error);
                missing += 1;
                println!(
                    "R104_BC2_MTL case=target-{name} old=true wire={wire} error={} resource_exact=true",
                    hex(error.to_string().as_bytes())
                );
            }
            _ => panic!("R104 decoder and actual MTL stage admission disagree"),
        }
    }
    println!("R104_BC2_MTL_DONE missing={missing} total=3");
    assert_eq!(missing, 0, "R104_BC2_REQUIRED facade");
}
