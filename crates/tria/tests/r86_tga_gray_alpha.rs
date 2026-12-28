//! Independent original bounded TGA luminance+alpha import fixtures.
//! No codec, API or dependency added by this test-only source.
#![cfg(feature = "assets")]

use std::fmt::Write as _;
use tria::{
    ImportError,
    assets::{self, Asset, AssetError, Limits, RgbaImage},
    export::GlbExport,
    prelude::*,
};

const RGBA: &str = "11111100111111004040407fffffffff000000ff8080804080808040c8c8c801";
const FOOTER: &str = "000000000000000054525545564953494f4e2d5846494c452e00";
const UNKNOWN: &str = "unrecognized image encoding (expected PNG, JPEG, WebP or TGA)";
const PAYLOAD: &str = "TGA grayscale-alpha payload length mismatch";
const METADATA: &str = "TGA grayscale-alpha extension or developer data";
const WRAP: &str = "TGA grayscale-alpha RLE repeat exceeds scanline";
const SIZE: [u32; 2] = [65, 49];

const VALID: [(&str, u32, u32, &str); 13] = [
    (
        "raw-ul",
        4,
        2,
        "03000300000000000000000004000200102852383611001100407fffff00ff80408040c801",
    ),
    (
        "rle-ul",
        4,
        2,
        "03000b00000000000000000004000200102852383681110001407fffff0000ff81804000c801",
    ),
    (
        "raw-ur",
        4,
        2,
        "030003000000000000000000040002001038523836ffff407f11001100c8018040804000ff",
    ),
    (
        "rle-ur",
        4,
        2,
        "03000b00000000000000000004000200103852383601ffff407f81110000c8018180400000ff",
    ),
    (
        "raw-bl",
        4,
        2,
        "03000300000000000000000004000200100852383600ff80408040c80111001100407fffff",
    ),
    (
        "rle-bl",
        4,
        2,
        "03000b0000000000000000000400020010085238360000ff81804000c80181110001407fffff",
    ),
    (
        "raw-br",
        4,
        2,
        "030003000000000000000000040002001018523836c8018040804000ffffff407f11001100",
    ),
    (
        "rle-br",
        4,
        2,
        "03000b00000000000000000004000200101852383600c8018180400000ff01ffff407f811100",
    ),
    (
        "raw-v2",
        4,
        2,
        "03000300000000000000000004000200102852383611001100407fffff00ff80408040c801000000000000000054525545564953494f4e2d5846494c452e00",
    ),
    (
        "rle-v2",
        4,
        2,
        "03000b00000000000000000004000200103852383601ffff407f81110000c8018180400000ff000000000000000054525545564953494f4e2d5846494c452e00",
    ),
    (
        "literal-cross-row",
        4,
        2,
        "03000b0000000000000000000400020010285238360711001100407fffff00ff80408040c801",
    ),
    (
        "repeat128",
        128,
        1,
        "00000b000000000000000000800001001028ff4d00",
    ),
    (
        "repeat129",
        129,
        1,
        "00000b000000000000000000810001001028ff4d00004d00",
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

fn err_hex(e: &AssetError) -> String {
    hex(e.to_string().as_bytes())
}

fn decode(message: &str) -> AssetError {
    AssetError::Decode(message.to_owned())
}

fn unsupported(kind: u8, bpp: u8) -> AssetError {
    AssetError::Unsupported(format!("TGA image type {kind} with {bpp} bpp"))
}

fn unknown() -> AssetError {
    AssetError::Unsupported(UNKNOWN.into())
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

fn legacy(kind: u8, depth: u8, descriptor: u8, body: &[u8]) -> Vec<u8> {
    let mut b = vec![0; 18];
    b[2] = kind;
    b[12] = 4;
    b[14] = 2;
    b[16] = depth;
    b[17] = descriptor;
    b.extend(body);
    b
}

fn legacy_bgra() -> Vec<u8> {
    // The independent literal equal-RGBA control has all three color channels
    // equal, including nonzero luminance under completely transparent alpha.
    legacy(2, 32, 0x28, &from_hex(RGBA))
}

#[test]
fn r86_tga_gray_alpha_legacy_controls() {
    let rgba = from_hex(RGBA);
    let gray = [17_u8, 17, 64, 255, 0, 128, 128, 200];
    let opaque: Vec<u8> = gray.iter().flat_map(|g| [*g, *g, *g, 255]).collect();
    let bgr: Vec<u8> = gray.iter().flat_map(|g| [*g; 3]).collect();
    let mut indexed = legacy(1, 8, 0x20, &[]);
    indexed[1] = 1;
    indexed[3] = 17;
    indexed[5] = 6;
    indexed[7] = 24;
    for g in [17_u8, 64, 255, 0, 128, 200] {
        indexed.extend([g; 3]);
    }
    indexed.extend([17, 17, 18, 19, 20, 21, 21, 22]);
    for (name, wire, want) in [
        ("gray8", legacy(3, 8, 0x20, &gray), opaque.clone()),
        ("rgb24", legacy(2, 24, 0x20, &bgr), opaque.clone()),
        ("rgba32", legacy_bgra(), rgba),
        ("indexed", indexed, opaque),
    ] {
        let cap = bounds(4, 2, wire.len());
        let a = assets::decode_tga(&wire, cap).unwrap();
        let b = assets::decode_image(&wire, cap).unwrap();
        exact(&a, 4, 2, &want);
        exact(&b, 4, 2, &want);
        println!(
            "R86_TGA_LEGACY case={name} wire={} rgba={} direct_detected_exact=true",
            hex(&wire),
            hex(&a.pixels)
        );
    }
}

#[test]
fn r86_tga_gray_alpha_valid_owned_pixels() {
    let mut missing = 0;
    for (name, w, h, source) in VALID {
        let mut bytes = from_hex(source);
        let orig = bytes.clone();
        let cap = bounds(w, h, bytes.len());
        let direct = assets::decode_tga(&bytes, cap);
        let detected = assets::decode_image(&bytes, cap);
        assert_eq!(bytes, orig, "{name} read-only source");
        bytes.fill(0xa5);
        let want = if w == 4 {
            from_hex(RGBA)
        } else {
            [77, 77, 77, 0].repeat(w as usize)
        };
        match (direct, detected) {
            (Ok(a), Ok(b)) => {
                exact(&a, w, h, &want);
                exact(&b, w, h, &want);
                println!(
                    "R86_TGA_VALID case={name} old=false width={w} height={h} wire={source} rgba={} source_owned=true",
                    hex(&a.pixels)
                );
            }
            (Err(a), Err(b)) => {
                assert_eq!(a, unsupported(orig[2], 16), "{name} exact old direct");
                assert_eq!(b, unknown(), "{name} exact old detected");
                missing += 1;
                println!(
                    "R86_TGA_VALID case={name} old=true width={w} height={h} wire={source} rgba=none direct={} detected={}",
                    err_hex(&a),
                    err_hex(&b)
                );
            }
            _ => panic!("{name} inconsistent direct and detected admission"),
        }
    }
    println!("R86_TGA_VALID_TERMINAL missing={missing} total=13");
    assert_eq!(missing, 0, "R86_TGA_GRAY_ALPHA_REQUIRED valid");
}

#[test]
fn r86_tga_gray_alpha_unselected_domain() {
    let raw = from_hex(VALID[0].3);
    for (name, offset, value, direct) in [
        ("palette", 1, 1, unsupported(3, 16)),
        ("palette-index", 3, 1, unsupported(3, 16)),
        ("palette-length", 5, 1, unsupported(3, 16)),
        ("palette-bits", 7, 24, unsupported(3, 16)),
        ("palette-type2", 1, 2, decode("invalid TGA header flags")),
        ("attribute0", 17, 0x20, unsupported(3, 16)),
        ("attribute7", 17, 0x27, unsupported(3, 16)),
        ("attribute9", 17, 0x29, unsupported(3, 16)),
        ("interleave", 17, 0x68, decode("invalid TGA header flags")),
        ("truecolor16", 2, 2, unsupported(2, 16)),
        ("indexed16", 2, 1, unsupported(1, 16)),
    ] {
        let mut bytes = raw.clone();
        bytes[offset] = value;
        let cap = bounds(4, 2, bytes.len());
        let a = assets::decode_tga(&bytes, cap).unwrap_err();
        let b = assets::decode_image(&bytes, cap).unwrap_err();
        assert_eq!(a, direct, "{name} direct");
        assert_eq!(b, unknown(), "{name} detected");
        println!(
            "R86_TGA_DOMAIN case={name} wire={} direct={} detected={}",
            hex(&bytes),
            err_hex(&a),
            err_hex(&b)
        );
    }
    let short = &raw[..17];
    let cap = bounds(4, 2, short.len());
    let a = assets::decode_tga(short, cap).unwrap_err();
    let b = assets::decode_image(short, cap).unwrap_err();
    assert_eq!(a, decode("truncated TGA header"));
    assert_eq!(b, unknown());
    println!(
        "R86_TGA_DOMAIN case=short-header wire={} direct={} detected={}",
        hex(short),
        err_hex(&a),
        err_hex(&b)
    );
}

fn replace(bytes: &[u8], i: usize, value: u8) -> Vec<u8> {
    let mut b = bytes.to_vec();
    b[i] = value;
    b
}

fn joined(a: &[u8], b: &[u8]) -> Vec<u8> {
    [a, b].concat()
}

fn selected_error(
    name: &str,
    bytes: &[u8],
    lim: Limits,
    corrected: (AssetError, AssetError),
) -> bool {
    let a = assets::decode_tga(bytes, lim).unwrap_err();
    let b = assets::decode_image(bytes, lim).unwrap_err();
    let old = a == unsupported(bytes[2], 16) && b == unknown();
    if !old {
        assert_eq!(a, corrected.0, "{name} corrected direct");
        assert_eq!(b, corrected.1, "{name} corrected detected");
    }
    println!(
        "R86_TGA_CONTENT case={name} old={old} bytes_cap={} dimension_cap={} pixels_cap={} wire={} direct={} detected={}",
        lim.max_buffer_bytes,
        lim.max_image_dimension,
        lim.max_image_pixels,
        hex(bytes),
        err_hex(&a),
        err_hex(&b)
    );
    old
}

#[test]
fn r86_tga_gray_alpha_selected_content_and_caps() {
    let raw = from_hex(VALID[0].3);
    let rle = from_hex(VALID[3].3);
    let footer = from_hex(FOOTER);
    let cap = bounds(4, 2, raw.len());
    let rle_prefix = &rle[..21];
    let content = |b: &[u8]| joined(rle_prefix, b);
    let both = |e: AssetError| (e.clone(), e);
    let mut missing = 0;
    for (name, bytes, expect) in [
        (
            "short-id",
            raw[..20].to_vec(),
            both(decode(
                "truncated TGA header/metadata: need 21 bytes, got 20",
            )),
        ),
        (
            "short-raw",
            raw[..raw.len() - 1].to_vec(),
            both(decode(PAYLOAD)),
        ),
        ("extra-raw", joined(&raw, &[0xaa]), both(decode(PAYLOAD))),
        (
            "short-raw-footer",
            joined(&raw[..raw.len() - 1], &footer),
            both(decode(PAYLOAD)),
        ),
        (
            "missing-rle-header",
            content(&[]),
            both(decode("truncated TGA RLE packet header")),
        ),
        (
            "short-rle-repeat",
            content(&[0x81, 17]),
            both(decode("truncated TGA RLE pixel")),
        ),
        (
            "short-rle-literal",
            content(&[7, 17, 0]),
            both(decode("truncated TGA RLE literal run")),
        ),
        (
            "rle-overrun",
            content(&[0x88, 17, 0]),
            both(decode("TGA RLE packet exceeds image size")),
        ),
        (
            "rle-repeat-wrap",
            content(&[0x84, 17, 0, 2, 17, 0, 17, 0, 17, 0]),
            both(decode(WRAP)),
        ),
        ("extra-rle", joined(&rle, &[0xaa]), both(decode(PAYLOAD))),
        (
            "short-rle-footer",
            joined(&rle[..rle.len() - 1], &footer),
            both(decode("truncated TGA RLE literal run")),
        ),
        (
            "extension-footer",
            joined(&raw, &replace(&footer, 0, 1)),
            both(AssetError::Unsupported(METADATA.into())),
        ),
        (
            "developer-footer",
            joined(&raw, &replace(&footer, 4, 1)),
            both(AssetError::Unsupported(METADATA.into())),
        ),
        (
            "zero-width",
            replace(&raw, 12, 0),
            (decode("zero-sized TGA image"), unknown()),
        ),
        (
            "zero-height",
            replace(&raw, 14, 0),
            (decode("zero-sized TGA image"), unknown()),
        ),
    ] {
        let cap = bounds(4, 2, bytes.len());
        missing += usize::from(selected_error(name, &bytes, cap, expect));
    }
    for (name, lim, expect) in [
        (
            "dimension-cap",
            Limits {
                max_image_dimension: 3,
                ..cap
            },
            both(AssetError::Limit("TGA image dimensions")),
        ),
        (
            "pixel-cap",
            Limits {
                max_image_pixels: 7,
                ..cap
            },
            both(AssetError::Limit("TGA image pixels")),
        ),
        (
            "encoded-cap",
            Limits {
                max_buffer_bytes: raw.len() - 1,
                ..cap
            },
            (
                AssetError::Limit("encoded TGA bytes"),
                AssetError::Limit("encoded image bytes"),
            ),
        ),
    ] {
        missing += usize::from(selected_error(name, &raw, lim, expect));
    }
    println!("R86_TGA_CONTENT_TERMINAL missing={missing} total=18");
    assert_eq!(missing, 0, "R86_TGA_GRAY_ALPHA_REQUIRED content");
}

const OBJ: &str = "mtllib gray-alpha.mtl\no r86-sheet\nv -.8 -.8 .25\nv .8 -.8 .25\nv .8 .8 .25\nv -.8 .8 .25\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n";
const MTL: &[u8] = b"newmtl Ink\nKd 1 1 1\nPm 0\nPr 1\nd .75\nmap_Kd ./gray alpha.tga\n";

fn asset(bytes: &[u8]) -> (Asset, usize) {
    let mut requests = Vec::new();
    let a = assets::load_obj_with(OBJ, Limits::default(), |uri| {
        requests.push(uri.to_owned());
        match uri {
            "gray-alpha.mtl" => Some(MTL),
            "./gray alpha.tga" => Some(bytes),
            _ => panic!("unexpected R86 resolver URI {uri:?}"),
        }
    })
    .unwrap();
    assert_eq!(requests, ["gray-alpha.mtl", "./gray alpha.tga"]);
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
    assert_eq!([tx.width(), tx.height()], [4, 2]);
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
        Imported::from_asset_with_texture_budget(a, 31),
        Err(ImportError::Asset(AssetError::Limit(
            "decoded stage textures"
        )))
    ));
    texture(
        &Imported::from_asset_with_texture_budget(a, 32).unwrap(),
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
        "R86_TGA_MTL case={label} old=false source={} mtl={} wire={} rgba={} frame={} depth={} glb={} covered={} resource_exact=true stage_budget_exact=true workers_exact=true reopen_exact=true",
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
fn r86_tga_gray_alpha_mtl_stage_and_glb() {
    let want = from_hex(RGBA);
    let control = legacy_bgra();
    let (a, slot) = asset(&control);
    exact(&a.decode_texture(slot).unwrap(), 4, 2, &want);
    let healthy = snapshot(&a, &Imported::from_asset(&a).unwrap(), &want);
    report("healthy-rgba32", &control, &want, &healthy);
    let wire = from_hex(VALID[9].3); // Genuine Pillow-style footer, RLE UR.
    let (b, slot) = asset(&wire);
    match (b.decode_texture(slot), Imported::from_asset(&b)) {
        (Ok(image), Ok(model)) => {
            exact(&image, 4, 2, &want);
            let shot = snapshot(&b, &model, &want);
            assert_eq!(shot, healthy);
            report("target-rle-v2", &wire, &want, &shot);
        }
        (Err(error), Err(ImportError::Asset(stage_error))) => {
            assert_eq!(error, unknown());
            assert_eq!(stage_error, error);
            println!(
                "R86_TGA_MTL case=target-rle-v2 old=true source={} mtl={} wire={} error={} resource_exact=true",
                hex(OBJ.as_bytes()),
                hex(MTL),
                hex(&wire),
                err_hex(&error)
            );
            panic!("R86_TGA_GRAY_ALPHA_REQUIRED facade");
        }
        _ => panic!("R86 asset decoder and stage admission differ"),
    }
}
