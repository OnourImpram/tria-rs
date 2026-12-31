//! Bounded legacy DDS DXT1/BC1 test-first native memory and MTL interoperability.
//! Independent little-endian block wires and explicit straight RGBA8 rows.
//! Four-color and legacy one-bit alpha selector modes, exact single-level 2D
//! profile only. No DX10, mips, DDS export, other BC codecs or GPU upload.
#![cfg(feature = "assets")]

use std::fmt::Write as _;
use tria::{
    ImportError,
    assets::{self, Asset, AssetError, Limits, RgbaImage},
    export::GlbExport,
    prelude::*,
};

const OLD: &str = "DDS supports only the legacy DXT5/BC3 FourCC";
const UNKNOWN: &str = "unrecognized image encoding (expected PNG, JPEG, WebP or TGA)";
const PAYLOAD: &str = "DDS DXT1/BC1 block payload length mismatch";
const RGBA: &str = "112233ff445566ff778899ffaabbccffddeeffff09c811ff";
const TGA: &str = "000002000000000000000000030002001820332211665544998877ccbbaaffeedd11c809";
const BMP: &str = "424d4e0000000000000036000000280000000300000002000000010018000000000018000000c40e0000c40e00000000000000000000ccbbaaffeedd11c809a1b2c3332211665544998877d4e5f6";
const PNG: &str = "89504e470d0a1a0a0000000d49484452000000030000000208020000001216f14d0000001d4944415478da6310543276094d2bef98c9b06af799bbeffe739e10040049dd08db8f5b41310000000049454e44ae426082";
const GRAY_ALPHA: &str = "00000300000000000000000002000100102811007fff";
const SIZE: [u32; 2] = [65, 49];

type ValidCase = (&'static str, u32, u32, &'static str, &'static str);
const VALID: [ValidCase; 8] = [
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
        "R88_BC1_LEGACY case={name} width={w} height={h} wire={} rgba={} source_owned=true",
        hex(wire),
        hex(&image.pixels)
    );
}

#[test]
fn r88_dds_bc1_legacy_controls() {
    for (name, w, h, wire, want) in BC3 {
        retained(name, w, h, wire, want);
    }
    for (name, w, h, wire, want) in [
        ("tga24", 3, 2, TGA, RGBA),
        ("bmp24", 3, 2, BMP, RGBA),
        ("png-rgb", 3, 2, PNG, RGBA),
        ("r86-gray-alpha", 2, 1, GRAY_ALPHA, "111111007f7f7fff"),
    ] {
        retained(name, w, h, &from_hex(wire), &from_hex(want));
    }
    // EXACT R79 malformed DXT1 control: FourCC mutated on a 32-byte BC3
    // crop payload, not the 16-byte valid BC1 extent. Retain typed denial,
    // not a blanket denial of valid newly admitted DXT1 blocks.
    let forged = patch(BC3[1].3, 84, u32::from_le_bytes(*b"DXT1"));
    let e = assets::decode_image(&forged, Limits::default()).unwrap_err();
    assert!(matches!(e, AssetError::Unsupported(_)));
    println!(
        "R88_BC1_PRIOR_FORGERY case=r79-dxt1-forgery wire={} kind=unsupported rejected=true",
        hex(&forged)
    );
}

#[test]
fn r88_dds_bc1_valid_owned_pixels() {
    let mut missing = 0;
    for (name, w, h, source, want) in VALID {
        let mut input = from_hex(source);
        let original = input.clone();
        let decoded = assets::decode_image(&input, bounds(w, h, input.len()));
        assert_eq!(input, original);
        input.fill(0xa5);
        match decoded {
            Ok(image) => {
                exact(&image, w, h, &from_hex(want));
                println!(
                    "R88_BC1_VALID case={name} old=false width={w} height={h} wire={source} rgba={} source_owned=true",
                    hex(&image.pixels)
                );
            }
            Err(error) => {
                assert_eq!(error, unsupported(OLD), "{name} exact old missing DXT1");
                missing += 1;
                println!(
                    "R88_BC1_VALID case={name} old=true width={w} height={h} wire={source} rgba=none error={}",
                    error_hex(&error)
                );
            }
        }
    }
    println!("R88_BC1_VALID_TERMINAL missing={missing} total=8");
    assert_eq!(missing, 0, "R88_DDS_BC1_REQUIRED valid");
}

fn denial(name: &str, wire: &[u8], cap: Limits, expected: AssetError) -> bool {
    let e = assets::decode_image(wire, cap).unwrap_err();
    let old = e == unsupported(OLD) && expected != unsupported(OLD);
    if !old {
        assert_eq!(e, expected, "{name} exact corrected denial");
    }
    println!(
        "R88_BC1_DENIAL case={name} old={old} bytes_cap={} dimension_cap={} pixels_cap={} wire={} error={}",
        cap.max_buffer_bytes,
        cap.max_image_dimension,
        cap.max_image_pixels,
        hex(wire),
        error_hex(&e)
    );
    old
}

#[test]
fn r88_dds_bc1_malformed_and_caps() {
    let raw = from_hex(VALID[0].3);
    let mut wrong = raw.clone();
    wrong[..4].copy_from_slice(b"XDDS");
    let mut extra = raw.clone();
    extra.push(0);
    let header = || decode("invalid or truncated DDS header");
    let sizes = || decode("invalid DDS header sizes");
    let flags = || decode("invalid ordinary DDS header flags");
    let profile = || unsupported("DDS supports only ordinary single-level 2D textures");
    let layout = || unsupported(OLD);
    let payload = || unsupported(PAYLOAD);
    let dim = || AssetError::Limit("DDS image dimensions");
    let mut missing = 0;
    for (name, wire, error) in [
        ("wrong-magic", wrong, unsupported(UNKNOWN)),
        ("short-header", raw[..127].to_vec(), header()),
        ("header-size", patch(&raw, 4, 123), sizes()),
        ("pixel-format-size", patch(&raw, 76, 31), sizes()),
        ("flags-missing", patch(&raw, 8, 0x80007), flags()),
        ("flags-extra", patch(&raw, 8, 0x8100f), flags()),
        ("depth", patch(&raw, 24, 2), profile()),
        ("mip-count", patch(&raw, 28, 2), profile()),
        ("mip-flag-no-count", patch(&raw, 8, 0xa1007), profile()),
        ("no-caps-texture", patch(&raw, 108, 0), profile()),
        ("cube", patch(&raw, 112, 0x200), profile()),
        ("volume", patch(&raw, 112, 0x200000), profile()),
        ("caps3", patch(&raw, 116, 1), profile()),
        ("caps4", patch(&raw, 120, 1), profile()),
        ("pixel-format-flags", patch(&raw, 80, 5), layout()),
        (
            "dxt2",
            patch(&raw, 84, u32::from_le_bytes(*b"DXT2")),
            layout(),
        ),
        (
            "dxt3",
            patch(&raw, 84, u32::from_le_bytes(*b"DXT3")),
            // R104 recognizes DXT3, but this exact BC1-sized block is too short.
            decode("DDS block payload length mismatch"),
        ),
        (
            "dxt4",
            patch(&raw, 84, u32::from_le_bytes(*b"DXT4")),
            layout(),
        ),
        (
            "dx10",
            patch(&raw, 84, u32::from_le_bytes(*b"DX10")),
            layout(),
        ),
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
        ("huge-width", patch(&raw, 16, u32::MAX), dim()),
        ("huge-height", patch(&raw, 12, u32::MAX), dim()),
        ("linear-size-short", patch(&raw, 20, 7), payload()),
        ("linear-size-long", patch(&raw, 20, 16), payload()),
        ("truncated-block", raw[..raw.len() - 1].to_vec(), payload()),
        ("extra-payload", extra, payload()),
    ] {
        missing += usize::from(denial(name, &wire, bounds(4, 4, wire.len()), error));
    }
    let cap = bounds(4, 4, raw.len());
    for (name, lim, error) in [
        (
            "dimension-cap",
            Limits {
                max_image_dimension: 3,
                ..cap
            },
            dim(),
        ),
        (
            "pixel-cap",
            Limits {
                max_image_pixels: 15,
                ..cap
            },
            AssetError::Limit("DDS image pixels"),
        ),
        (
            "encoded-cap",
            Limits {
                max_buffer_bytes: raw.len() - 1,
                ..cap
            },
            AssetError::Limit("encoded image bytes"),
        ),
    ] {
        missing += usize::from(denial(name, &raw, lim, error));
    }
    let huge = patch(&patch(&raw, 16, u32::MAX), 12, u32::MAX);
    missing += usize::from(denial(
        "huge-grid-pixel-cap",
        &huge,
        Limits {
            max_image_dimension: u32::MAX,
            ..cap
        },
        AssetError::Limit("DDS image pixels"),
    ));
    println!("R88_BC1_DENIAL_TERMINAL missing={missing} total=31");
    assert_eq!(missing, 0, "R88_DDS_BC1_REQUIRED content");
}

const OBJ: &str = "mtllib bc1-sheet.mtl\no r88-sheet\nv -.8 -.8 .25\nv .8 -.8 .25\nv .8 .8 .25\nv -.8 .8 .25\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n";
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
            "bc1-sheet.mtl" => Some(MTL),
            "./color map.dds" => Some(bytes),
            _ => panic!("unexpected R88 resolver URI {uri:?}"),
        }
    })
    .unwrap();
    assert_eq!(requests, ["bc1-sheet.mtl", "./color map.dds"]);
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
    assert_eq!([tx.width(), tx.height()], [4, 4]);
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
        Imported::from_asset_with_texture_budget(a, 63),
        Err(ImportError::Asset(AssetError::Limit(
            "decoded stage textures"
        )))
    ));
    texture(
        &Imported::from_asset_with_texture_budget(a, 64).unwrap(),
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
        4,
        4,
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
        "R88_BC1_MTL case={label} old=false source={} mtl={} wire={} rgba={} frame={} depth={} glb={} covered={} resource_exact=true stage_budget_exact=true workers_exact=true reopen_exact=true",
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
fn r88_dds_bc1_mtl_stage_and_glb() {
    let mut missing = 0;
    for (healthy_label, target_label, sample) in [
        ("healthy-tga-opaque", "target-opaque", VALID[0]),
        ("healthy-tga-alpha", "target-alpha", VALID[1]),
    ] {
        let want = from_hex(sample.4);
        let control = tga(4, 4, &want);
        let (a, slot) = asset(&control);
        exact(&a.decode_texture(slot).unwrap(), 4, 4, &want);
        let healthy = snapshot(&a, &Imported::from_asset(&a).unwrap(), &want);
        report(healthy_label, &control, &want, &healthy);
        let mut wire = from_hex(sample.3);
        let (b, slot) = asset(&wire);
        let saved = wire.clone();
        wire.fill(0xa5);
        match (b.decode_texture(slot), Imported::from_asset(&b)) {
            (Ok(image), Ok(model)) => {
                exact(&image, 4, 4, &want);
                let shot = snapshot(&b, &model, &want);
                assert_eq!(shot, healthy);
                report(target_label, &saved, &want, &shot);
            }
            (Err(error), Err(ImportError::Asset(stage_error))) => {
                assert_eq!(error, unsupported(OLD));
                assert_eq!(stage_error, error);
                missing += 1;
                println!(
                    "R88_BC1_MTL case={target_label} old=true source={} mtl={} wire={} error={} resource_exact=true",
                    hex(OBJ.as_bytes()),
                    hex(MTL),
                    hex(&saved),
                    error_hex(&error)
                );
            }
            _ => panic!("R88 memory decoder and actual MTL stage admission disagree"),
        }
    }
    println!("R88_BC1_MTL_TERMINAL missing={missing} total=2");
    assert_eq!(missing, 0, "R88_DDS_BC1_REQUIRED facade");
}
