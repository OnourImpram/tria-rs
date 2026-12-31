//! Test-first bounded ordinary legacy uncompressed DDS BGR24/BGRA32 memory and MTL.
//! Exact tight row pitch only, one 2D level, complete straight RGBA8, no DDS export,
//! RGB masks/mip/cube/DX10/renderer generalization. Independent authored wires.
#![cfg(feature = "assets")]

use std::fmt::Write as _;
use tria::{
    ImportError,
    assets::{self, Asset, AssetError, Limits, RgbaImage},
    export::GlbExport,
    prelude::*,
};

const OLD: &str = "invalid ordinary DDS header flags";
const LEGACY_LAYOUT: &str = "DDS supports only the legacy DXT5/BC3 FourCC";
const RAW_LAYOUT: &str = "DDS supports only tightly packed legacy BGR24 or BGRA32";
const PROFILE: &str = "DDS supports only ordinary single-level 2D textures";
const UNKNOWN: &str = "unrecognized image encoding (expected PNG, JPEG, WebP or TGA)";
const RGBA: &str = "112233ff445566ff778899ffaabbccffddeeffff09c811ff";
const TGA: &str = "000002000000000000000000030002001820332211665544998877ccbbaaffeedd11c809";
const BMP: &str = "424d4e0000000000000036000000280000000300000002000000010018000000000018000000c40e0000c40e00000000000000000000ccbbaaffeedd11c809a1b2c3332211665544998877d4e5f6";
const PNG: &str = "89504e470d0a1a0a0000000d49484452000000030000000208020000001216f14d0000001d4944415478da6310543276094d2bef98c9b06af799bbeffe739e10040049dd08db8f5b41310000000049454e44ae426082";
const GRAY_ALPHA: &str = "00000300000000000000000002000100102811007fff";
const SIZE: [u32; 2] = [65, 49];

type ValidCase = (&'static str, u32, u32, &'static str, &'static str);
const BC1: [ValidCase; 8] = [
    (
        "four-color",
        4,
        4,
        "444453207c00000007100800040000000400000008000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000002000000004000000445854310000000000000000000000000000000000000000001000000000000000000000000000000000000000f81f00e4e4e4e4",
        "ff0000ff0000ffffaa0055ff5500aaffff0000ff0000ffffaa0055ff5500aaffff0000ff0000ffffaa0055ff5500aaffff0000ff0000ffffaa0055ff5500aaff",
    ),
    (
        "punchthrough",
        4,
        4,
        "444453207c0000000710080004000000040000000800000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000000400000044585431000000000000000000000000000000000000000000100000000000000000000000000000000000001f0000f8e41b6c93",
        "0000ffffff0000ff7f007fff00000000000000007f007fffff0000ff0000ffff0000ffff000000007f007fffff0000ff000000000000ffffff0000ff7f007fff",
    ),
    (
        "equal-endpoints",
        4,
        4,
        "444453207c000000071008000400000004000000080000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000020000000040000004458543100000000000000000000000000000000000000000010000000000000000000000000000000000000e007e007e4e4e4e4",
        "00ff00ff00ff00ff00ff00ff0000000000ff00ff00ff00ff00ff00ff0000000000ff00ff00ff00ff00ff00ff0000000000ff00ff00ff00ff00ff00ff00000000",
    ),
    (
        "rgb565-mid",
        4,
        4,
        "444453207c0000000710080004000000040000000800000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000000400000044585431000000000000000000000000000000000000000000100000000000000000000000000000000000003ba53022e41b6c93",
        "a5a6deff214584ff7985c0ff4d65a2ff4d65a2ff7985c0ff214584ffa5a6deffa5a6deff4d65a2ff7985c0ff214584ff4d65a2ffa5a6deff214584ff7985c0ff",
    ),
    (
        "tiny",
        1,
        1,
        "444453207c0000000710080001000000010000000800000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000000400000044585431000000000000000000000000000000000000000000100000000000000000000000000000000000001f0000f803ffffff",
        "00000000",
    ),
    (
        "crop5x3",
        5,
        3,
        "444453207c00000007100800030000000500000010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000002000000004000000445854310000000000000000000000000000000000000000001000000000000000000000000000000000000000f81f00e4e4e4e41f0000f80055aaff",
        "ff0000ff0000ffffaa0055ff5500aaff0000ffffff0000ff0000ffffaa0055ff5500aaffff0000ffff0000ff0000ffffaa0055ff5500aaff7f007fff",
    ),
    (
        "crop5x7",
        5,
        7,
        "444453207c00000007100800070000000500000020000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000002000000004000000445854310000000000000000000000000000000000000000001000000000000000000000000000000000000000f81f00e41b6c931f0000f80055aaffe007e007e4e4e4e43ba530220055aaff",
        "ff0000ff0000ffffaa0055ff5500aaff0000ffff5500aaffaa0055ff0000ffffff0000ffff0000ffff0000ff5500aaffaa0055ff0000ffff7f007fff5500aaffff0000ff0000ffffaa0055ff0000000000ff00ff00ff00ff00ff00ff00000000a5a6deff00ff00ff00ff00ff00ff00ff00000000214584ff00ff00ff00ff00ff00ff00ff000000007985c0ff",
    ),
    (
        "mip-one",
        4,
        4,
        "444453207c00000007100a00040000000400000008000000000000000100000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000002000000004000000445854310000000000000000000000000000000000000000001000000000000000000000000000000000000000f81f00e4e4e4e4",
        "ff0000ff0000ffffaa0055ff5500aaffff0000ff0000ffffaa0055ff5500aaffff0000ff0000ffffaa0055ff5500aaffff0000ff0000ffffaa0055ff5500aaff",
    ),
];
type PriorCase = (&'static str, u32, u32, &'static [u8], &'static [u8]);
const BC3: [PriorCase; 5] = [
    (
        "bc3-one",
        4,
        4,
        include_bytes!("../fixtures/r79-dds-bc3/one.dds"),
        include_bytes!("../fixtures/r79-dds-bc3/one.rgba"),
    ),
    (
        "bc3-crop",
        5,
        3,
        include_bytes!("../fixtures/r79-dds-bc3/crop.dds"),
        include_bytes!("../fixtures/r79-dds-bc3/crop.rgba"),
    ),
    (
        "bc3-tiny",
        1,
        1,
        include_bytes!("../fixtures/r79-dds-bc3/tiny.dds"),
        include_bytes!("../fixtures/r79-dds-bc3/tiny.rgba"),
    ),
    (
        "bc3-rows",
        8,
        8,
        include_bytes!("../fixtures/r79-dds-bc3/rows.dds"),
        include_bytes!("../fixtures/r79-dds-bc3/rows.rgba"),
    ),
    (
        "bc3-endpoints",
        4,
        1,
        include_bytes!("../fixtures/r79-dds-bc3/endpoints.dds"),
        include_bytes!("../fixtures/r79-dds-bc3/endpoints.rgba"),
    ),
];

const VALID: [ValidCase; 2] = [
    (
        "bgr24",
        3,
        2,
        "444453207c0000000f10000002000000030000000900000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000004000000000000000180000000000ff0000ff0000ff0000000000000000100000000000000000000000000000000000000000ff00ff00ff00004121110380ff090502",
        "ff0000ff00ff00ff0000ffff112141ffff8003ff020509ff",
    ),
    (
        "bgra32",
        3,
        2,
        "444453207c0000000f10000002000000030000000c00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000200000004100000000000000200000000000ff0000ff0000ff000000000000ff00100000000000000000000000000000000000000000ff0000ff0001ff00007f412111800380fffe090502ff",
        "ff00000000ff00010000ff7f11214180ff8003fe020509ff",
    ),
];

fn from_hex(text: &str) -> Vec<u8> {
    let (chunks, rem) = text.as_bytes().as_chunks::<2>();
    assert!(rem.is_empty());
    chunks
        .iter()
        .map(|x| u8::from_str_radix(std::str::from_utf8(x).unwrap(), 16).unwrap())
        .collect()
}

fn hex(bytes: &[u8]) -> String {
    let mut out = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        write!(&mut out, "{b:02x}").unwrap();
    }
    out
}

fn error_hex(e: &AssetError) -> String {
    hex(e.to_string().as_bytes())
}

fn decode(message: &str) -> AssetError {
    AssetError::Decode(message.to_owned())
}

fn unsupported(message: &str) -> AssetError {
    AssetError::Unsupported(message.to_owned())
}

fn bounds(w: u32, h: u32, encoded: usize) -> Limits {
    Limits {
        max_image_dimension: w.max(h),
        max_image_pixels: (w * h) as usize,
        max_buffer_bytes: encoded,
        ..Limits::default()
    }
}

fn exact(image: &RgbaImage, w: u32, h: u32, want: &[u8]) {
    assert_eq!([image.width, image.height], [w, h]);
    assert_eq!(image.pixels, want);
    assert_eq!(want.len(), (w * h * 4) as usize);
}

fn patch(bytes: &[u8], offset: usize, word: u32) -> Vec<u8> {
    let mut v = bytes.to_vec();
    v[offset..offset + 4].copy_from_slice(&word.to_le_bytes());
    v
}

fn retained(name: &str, w: u32, h: u32, wire: &[u8], want: &[u8]) {
    let mut owned = wire.to_vec();
    let image = assets::decode_image(&owned, bounds(w, h, wire.len())).unwrap();
    assert_eq!(owned, wire);
    owned.fill(0xa5);
    exact(&image, w, h, want);
    println!(
        "R90_DDS_RGB_LEGACY case={name} width={w} height={h} wire={} rgba={} source_owned=true",
        hex(wire),
        hex(&image.pixels)
    );
}

#[test]
fn r90_dds_rgb_legacy_controls() {
    for (name, w, h, wire, want) in BC3 {
        retained(name, w, h, wire, want);
    }
    for (name, w, h, wire, want) in BC1 {
        retained(name, w, h, &from_hex(wire), &from_hex(want));
    }
    for (name, w, h, wire, want) in [
        ("tga24", 3, 2, TGA, RGBA),
        ("bmp24", 3, 2, BMP, RGBA),
        ("png-rgb", 3, 2, PNG, RGBA),
        ("r86-gray-alpha", 2, 1, GRAY_ALPHA, "111111007f7f7fff"),
    ] {
        retained(name, w, h, &from_hex(wire), &from_hex(want));
    }
    // Retain the exact former R79 DXT3 denial as a positive ordinary
    // BC2 control. Its authored packed pixels are not BC3's alpha palette.
    let dxt3 = patch(BC3[1].3, 84, u32::from_le_bytes(*b"DXT3"));
    retained(
        "r79-dxt3-legacy",
        BC3[1].1,
        BC3[1].2,
        &dxt3,
        &from_hex(
            "ff00002200ff00ddaa55000055aa0000aa005500ff00008800ff0088aa55006655aa00ccaa005577ff0000aa00ff00ffaa55008855aa0088aa005511",
        ),
    );
    let bc1 = from_hex(BC1[0].3);
    for (name, wire, want) in [
        (
            "r79-dxt1-forgery",
            patch(BC3[1].3, 84, u32::from_le_bytes(*b"DXT1")),
            unsupported("DDS DXT1/BC1 block payload length mismatch"),
        ),
        (
            "r79-pf-rgb-legacy-fourcc",
            patch(BC3[1].3, 80, 0x40),
            unsupported(LEGACY_LAYOUT),
        ),
        (
            "r88-mixed-pitch-linear",
            patch(&bc1, 8, 0x8100f),
            decode(OLD),
        ),
        (
            "r88-bc1-dxt3",
            patch(&bc1, 84, u32::from_le_bytes(*b"DXT3")),
            decode("DDS block payload length mismatch"),
        ),
    ] {
        let e = assets::decode_image(&wire, Limits::default()).unwrap_err();
        assert_eq!(e, want, "{name} exact retained typed error");
        println!(
            "R90_DDS_RGB_PRIOR_DENIAL case={name} wire={} error={} rejected=true",
            hex(&wire),
            error_hex(&e)
        );
    }
}

#[test]
fn r90_dds_rgb_valid_owned_pixels() {
    let mut missing = 0;
    for (name, w, h, wire, want) in VALID {
        let mut input = from_hex(wire);
        let original = input.clone();
        let decoded = assets::decode_image(&input, bounds(w, h, input.len()));
        assert_eq!(input, original);
        input.fill(0xa5);
        match decoded {
            Ok(image) => {
                exact(&image, w, h, &from_hex(want));
                println!(
                    "R90_DDS_RGB_VALID case={name} old=false width={w} height={h} wire={wire} rgba={} source_owned=true",
                    hex(&image.pixels)
                );
            }
            Err(error) => {
                assert_eq!(error, decode(OLD), "{name} exact old missing raw DDS");
                missing += 1;
                println!(
                    "R90_DDS_RGB_VALID case={name} old=true width={w} height={h} wire={wire} rgba=none error={}",
                    error_hex(&error)
                );
            }
        }
    }
    println!("R90_DDS_RGB_VALID_TERMINAL missing={missing} total=2");
    assert_eq!(missing, 0, "R90_DDS_RGB_REQUIRED valid");
}

fn denial(name: &str, wire: &[u8], cap: Limits, expected: AssetError) -> usize {
    let e = assets::decode_image(wire, cap).unwrap_err();
    let old = e == decode(OLD) && expected != decode(OLD);
    if !old {
        assert_eq!(e, expected, "{name} exact corrected denial");
    }
    println!(
        "R90_DDS_RGB_DENIAL case={name} old={old} bytes_cap={} dimension_cap={} pixels_cap={} wire={} error={}",
        cap.max_buffer_bytes,
        cap.max_image_dimension,
        cap.max_image_pixels,
        hex(wire),
        error_hex(&e)
    );
    usize::from(old)
}

#[test]
fn r90_dds_rgb_malformed_and_caps() {
    let bgr = from_hex(VALID[0].3);
    let bgra = from_hex(VALID[1].3);
    let mut wrong = bgr.clone();
    wrong[..4].copy_from_slice(b"XDDS");
    let mut extra = bgra.clone();
    extra.push(0);
    let flags = || decode(OLD);
    let profile = || unsupported(PROFILE);
    let layout = || unsupported(RAW_LAYOUT);
    let dim = || AssetError::Limit("DDS image dimensions");
    let pitch = || decode("DDS row pitch mismatch");
    let payload = || decode("DDS raw pixel payload length mismatch");
    let mut missing = 0;
    for (name, wire, error) in [
        ("wrong-magic", wrong, unsupported(UNKNOWN)),
        (
            "short-header",
            bgr[..127].to_vec(),
            decode("invalid or truncated DDS header"),
        ),
        (
            "header-size",
            patch(&bgr, 4, 123),
            decode("invalid DDS header sizes"),
        ),
        (
            "pixel-format-size",
            patch(&bgr, 76, 31),
            decode("invalid DDS header sizes"),
        ),
        ("flags-missing-pitch", patch(&bgr, 8, 0x1007), flags()),
        ("flags-missing-format", patch(&bgr, 8, 0xf), flags()),
        ("flags-mixed", patch(&bgr, 8, 0x8100f), flags()),
        ("flags-extra", patch(&bgr, 8, 0x101f), flags()),
        ("flags-mip", patch(&bgr, 8, 0x2100f), flags()),
        ("depth", patch(&bgr, 24, 2), profile()),
        ("mip-count", patch(&bgr, 28, 2), profile()),
        ("no-caps-texture", patch(&bgr, 108, 0), profile()),
        ("cube", patch(&bgr, 112, 0x200), profile()),
        ("volume", patch(&bgr, 112, 0x200000), profile()),
        ("caps3", patch(&bgr, 116, 1), profile()),
        ("caps4", patch(&bgr, 120, 1), profile()),
        ("bgr-pf-flags", patch(&bgr, 80, 0x41), layout()),
        ("bgra-pf-flags", patch(&bgra, 80, 0x40), layout()),
        (
            "fourcc",
            patch(&bgra, 84, u32::from_le_bytes(*b"DXT5")),
            layout(),
        ),
        ("bit-count", patch(&bgr, 88, 16), layout()),
        ("red-mask", patch(&bgr, 92, 0xff), layout()),
        ("green-mask", patch(&bgr, 96, 0xff0000), layout()),
        ("blue-mask", patch(&bgra, 100, 0xff00), layout()),
        ("bgr-alpha-mask", patch(&bgr, 104, 0xff000000), layout()),
        ("bgra-alpha-mask", patch(&bgra, 104, 0), layout()),
        (
            "zero-width",
            patch(&bgr, 16, 0),
            decode("zero-sized DDS image"),
        ),
        (
            "zero-height",
            patch(&bgra, 12, 0),
            decode("zero-sized DDS image"),
        ),
        ("huge-width", patch(&bgr, 16, u32::MAX), dim()),
        ("huge-height", patch(&bgra, 12, u32::MAX), dim()),
        ("pitch-short", patch(&bgr, 20, 8), pitch()),
        ("pitch-long", patch(&bgr, 20, 12), pitch()),
        ("pitch-zero", patch(&bgra, 20, 0), pitch()),
        (
            "truncated-payload",
            bgra[..bgra.len() - 1].to_vec(),
            payload(),
        ),
        ("extra-payload", extra, payload()),
    ] {
        missing += denial(name, &wire, bounds(3, 2, wire.len()), error);
    }
    let cap = bounds(3, 2, bgra.len());
    for (name, wire, limits, error) in [
        (
            "dimension-cap",
            bgra.clone(),
            Limits {
                max_image_dimension: 2,
                ..cap
            },
            dim(),
        ),
        (
            "pixel-cap",
            bgra.clone(),
            Limits {
                max_image_pixels: 5,
                ..cap
            },
            AssetError::Limit("DDS image pixels"),
        ),
        (
            "encoded-cap",
            bgra.clone(),
            Limits {
                max_buffer_bytes: bgra.len() - 1,
                ..cap
            },
            AssetError::Limit("encoded image bytes"),
        ),
        (
            "encoded-cap-short-header",
            bgra[..127].to_vec(),
            Limits {
                max_buffer_bytes: 126,
                ..cap
            },
            AssetError::Limit("encoded image bytes"),
        ),
        (
            "huge-grid-pixel-cap",
            patch(&patch(&bgra, 16, u32::MAX), 12, u32::MAX),
            Limits {
                max_image_dimension: u32::MAX,
                ..cap
            },
            AssetError::Limit("DDS image pixels"),
        ),
    ] {
        missing += denial(name, &wire, limits, error);
    }
    println!("R90_DDS_RGB_DENIAL_TERMINAL missing={missing} total=39");
    assert_eq!(missing, 0, "R90_DDS_RGB_REQUIRED content");
}

const OBJ: &str = "mtllib dds-rgb-sheet.mtl\no r90-sheet\nv -.8 -.8 .25\nv .8 -.8 .25\nv .8 .8 .25\nv -.8 .8 .25\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n";
const MTL: &[u8] = b"newmtl Ink\nKd 1 1 1\nPm 0\nPr 1\nd .75\nmap_Kd ./color map.dds\n";

fn tga(w: u32, h: u32, want: &[u8]) -> Vec<u8> {
    let mut b = vec![0; 18];
    b[2] = 2;
    b[12..14].copy_from_slice(&(w as u16).to_le_bytes());
    b[14..16].copy_from_slice(&(h as u16).to_le_bytes());
    b[16] = 32;
    b[17] = 0x28;
    for &[r, g, blue, a] in want.as_chunks::<4>().0 {
        b.extend([blue, g, r, a]);
    }
    b
}

fn asset(bytes: &[u8]) -> (Asset, usize) {
    let mut requests = Vec::new();
    let a = assets::load_obj_with(OBJ, Limits::default(), |uri| {
        requests.push(uri.to_owned());
        match uri {
            "dds-rgb-sheet.mtl" => Some(MTL),
            "./color map.dds" => Some(bytes),
            _ => panic!("unexpected R90 resolver URI {uri:?}"),
        }
    })
    .unwrap();
    assert_eq!(requests, ["dds-rgb-sheet.mtl", "./color map.dds"]);
    assert_eq!(a.meshes.len(), 1);
    assert_eq!(a.meshes[0].primitives.len(), 1);
    let p = &a.meshes[0].primitives[0];
    assert_eq!(p.material, Some(0));
    assert_eq!(p.mesh.indices(), [0, 1, 2, 0, 2, 3]);
    assert_eq!(p.mesh.vertices().len(), 4);
    for (v, uv) in p
        .mesh
        .vertices()
        .iter()
        .zip([[0., 1.], [1., 1.], [1., 0.], [0., 0.]])
    {
        assert_eq!(v.uv, uv);
        assert_eq!(v.normal, Vec3::Z);
    }
    assert_eq!(a.materials.len(), 1);
    let m = &a.materials[0];
    assert_eq!(m.base_color, [1., 1., 1., 0.75]);
    assert_eq!(m.alpha_mode, assets::AlphaMode::Blend);
    assert_eq!(a.images.len(), 1);
    assert_eq!(a.textures.len(), 1);
    let slot = m.base_color_texture.unwrap();
    let texture = &a.textures[slot];
    assert_eq!(texture.wrap_s, assets::WrapMode::Repeat);
    assert_eq!(texture.wrap_t, assets::WrapMode::Repeat);
    assert!(matches!(&a.images[texture.image], assets::Image::Encoded(b) if b == bytes));
    (a, slot)
}

fn material(model: &Imported) -> &Material {
    let mut found = None;
    for &n in model.nodes.iter().flatten() {
        for b in model.stage.node_bindings(n) {
            assert!(found.is_none());
            found = Some(model.stage.materials.get(b.material).unwrap());
        }
    }
    found.unwrap()
}

fn texture(model: &Imported, want: &[u8]) {
    let m = material(model);
    assert_eq!(m.base_color, [1., 1., 1., 0.75]);
    assert!(m.blend && m.alpha_cutoff.is_none());
    let tx = m.texture.as_ref().unwrap();
    assert_eq!([tx.width(), tx.height()], [3, 2]);
    assert_eq!(tx.rgba(), want);
    assert_eq!(tx.color_space(), ColorSpace::Srgb);
    assert_eq!(tx.address_modes(), [AddressMode::Repeat; 2]);
    assert_eq!(tx.filter(), TextureFilter::Linear);
    assert!(!tx.uses_secondary_uv());
}

fn render(stage: &Stage, workers: usize) -> SoftwareFramebuffer {
    let mut f = stage.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
    f.clear = [0.; 4];
    f.ambient = [0.3; 3];
    f.sun.direction = Vec3::Z;
    f.sun.color = [0.8; 3];
    f.lights.sun = Some(f.sun);
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.lights.directionals.clear();
    f.lights.points.clear();
    f.lights.spots.clear();
    f.lights.rects.clear();
    f.lights.point_shadows.clear();
    f.lights.spot_shadows.clear();
    f.environment = None;
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    let mut fb = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    fb.render_with_workers(&f, workers).unwrap();
    fb
}

#[derive(Debug, PartialEq, Eq)]
struct Shot {
    frame: Vec<u8>,
    depth: Vec<u8>,
    glb: Vec<u8>,
    covered: usize,
}

fn snapshot(a: &Asset, model: &Imported, want: &[u8]) -> Shot {
    texture(model, want);
    assert!(matches!(
        Imported::from_asset_with_texture_budget(a, 23),
        Err(ImportError::Asset(AssetError::Limit(
            "decoded stage textures"
        )))
    ));
    texture(
        &Imported::from_asset_with_texture_budget(a, 24).unwrap(),
        want,
    );
    let f = render(&model.stage, 1);
    let parallel = render(&model.stage, 4);
    assert_eq!(f.pixels(), parallel.pixels());
    assert_eq!(f.depth(), parallel.depth());
    let covered = f
        .pixels()
        .iter()
        .filter(|p| p[..3].iter().any(|&v| v != 0))
        .count();
    assert!(covered > 100);
    let glb = GlbExport::new(&model.stage).to_bytes().unwrap();
    let parsed = assets::load_glb(&glb).unwrap();
    let m = &parsed.materials[0];
    assert_eq!(m.alpha_mode, assets::AlphaMode::Blend);
    assert_eq!(m.base_color, [1., 1., 1., 0.75]);
    exact(
        &parsed
            .decode_texture(m.base_color_texture.unwrap())
            .unwrap(),
        3,
        2,
        want,
    );
    let reopened = Imported::glb(&glb).unwrap();
    texture(&reopened, want);
    let back = render(&reopened.stage, 1);
    assert_eq!(back.pixels(), f.pixels());
    assert_eq!(back.depth(), f.depth());
    Shot {
        frame: f.pixels().iter().flatten().copied().collect(),
        depth: f.depth().iter().flat_map(|d| d.to_le_bytes()).collect(),
        glb,
        covered,
    }
}

fn report(label: &str, wire: &[u8], want: &[u8], shot: &Shot) {
    println!(
        "R90_DDS_RGB_MTL case={label} old=false source={} mtl={} wire={} rgba={} frame={} depth={} glb={} covered={} resource_exact=true stage_budget_exact=true workers_exact=true reopen_exact=true",
        hex(OBJ.as_bytes()),
        hex(MTL),
        hex(wire),
        hex(want),
        hex(&shot.frame),
        hex(&shot.depth),
        hex(&shot.glb),
        shot.covered
    );
}

#[test]
fn r90_dds_rgb_mtl_stage_and_glb() {
    let mut missing = 0;
    for (healthy_label, target_label, sample) in [
        ("healthy-tga-bgr24", "target-bgr24", VALID[0]),
        ("healthy-tga-bgra32", "target-bgra32", VALID[1]),
    ] {
        let want = from_hex(sample.4);
        let control = tga(3, 2, &want);
        let (a, slot) = asset(&control);
        exact(&a.decode_texture(slot).unwrap(), 3, 2, &want);
        let healthy = snapshot(&a, &Imported::from_asset(&a).unwrap(), &want);
        report(healthy_label, &control, &want, &healthy);
        let mut wire = from_hex(sample.3);
        let (b, slot) = asset(&wire);
        let saved = wire.clone();
        wire.fill(0xa5);
        assert_eq!(
            b.decode_texture_with_limits(
                slot,
                Limits {
                    max_buffer_bytes: saved.len() - 1,
                    ..bounds(3, 2, saved.len())
                },
            )
            .unwrap_err(),
            AssetError::Limit("encoded image bytes")
        );
        match (
            b.decode_texture_with_limits(slot, bounds(3, 2, saved.len())),
            Imported::from_asset(&b),
        ) {
            (Ok(image), Ok(model)) => {
                exact(&image, 3, 2, &want);
                let shot = snapshot(&b, &model, &want);
                assert_eq!(shot, healthy);
                report(target_label, &saved, &want, &shot);
            }
            (Err(error), Err(ImportError::Asset(stage_error))) => {
                assert_eq!(error, decode(OLD));
                assert_eq!(stage_error, error);
                missing += 1;
                println!(
                    "R90_DDS_RGB_MTL case={target_label} old=true source={} mtl={} wire={} error={} resource_exact=true",
                    hex(OBJ.as_bytes()),
                    hex(MTL),
                    hex(&saved),
                    error_hex(&error)
                );
            }
            _ => panic!("R90 memory decoder and actual MTL stage admission disagree"),
        }
    }
    println!("R90_DDS_RGB_MTL_TERMINAL missing={missing} total=2");
    assert_eq!(missing, 0, "R90_DDS_RGB_REQUIRED facade");
}
