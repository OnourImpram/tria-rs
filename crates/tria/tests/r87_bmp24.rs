//! Independently authored Windows BITMAPINFOHEADER/BI_RGB, RGBTRIPLE fixtures.
//! Selected scope: exact 14+40-byte header, 24-bit uncompressed BGR, signed row
//! order, padded scanlines, owned RGBA8. No Windows palette, extended header,
//! alpha BMP, compressed BMP, or general OS/2 BMP support is implied.
//! Reference: Microsoft Win32 BITMAPFILEHEADER, BITMAPINFOHEADER, RGBTRIPLE.
//! These literal fixtures do not copy any external decoder implementation.
#![cfg(feature = "assets")]

use std::fmt::Write as _;
use tria::{
    ImportError,
    assets::{self, Asset, AssetError, Limits, RgbaImage},
    export::GlbExport,
    prelude::*,
};

const OLD: &str = "The image format Bmp is not supported";
const UNKNOWN: &str = "unrecognized image encoding (expected PNG, JPEG, WebP or TGA)";
const RGBA: &str = "112233ff445566ff778899ffaabbccffddeeffff09c811ff";
const TGA: &str = "000002000000000000000000030002001820332211665544998877ccbbaaffeedd11c809";
const PNG: &str = "89504e470d0a1a0a0000000d49484452000000030000000208020000001216f14d0000001d4944415478da6310543276094d2bef98c9b06af799bbeffe739e10040049dd08db8f5b41310000000049454e44ae426082";
const GRAY_ALPHA: &str = "00000300000000000000000002000100102811007fff";
const SIZE: [u32; 2] = [65, 49];

type ValidCase = (&'static str, u32, u32, &'static str, &'static str);
const VALID: [ValidCase; 10] = [
    (
        "w1-bottom",
        1,
        2,
        "424d3e0000000000000036000000280000000100000002000000010018000000000008000000c40e0000c40e00000000000000000000ccbbaaa1332211d4",
        "112233ffaabbccff",
    ),
    (
        "w1-top",
        1,
        2,
        "424d3e00000000000000360000002800000001000000feffffff010018000000000000000000c40e0000c40e00000000000000000000332211a1ccbbaad4",
        "112233ffaabbccff",
    ),
    (
        "w2-bottom",
        2,
        2,
        "424d460000000000000036000000280000000200000002000000010018000000000010000000c40e0000c40e00000000000000000000ccbbaaffeedda1b2332211665544d4e5",
        "112233ff445566ffaabbccffddeeffff",
    ),
    (
        "w2-top",
        2,
        2,
        "424d4600000000000000360000002800000002000000feffffff010018000000000000000000c40e0000c40e00000000000000000000332211665544a1b2ccbbaaffeeddd4e5",
        "112233ff445566ffaabbccffddeeffff",
    ),
    (
        "w3-bottom",
        3,
        2,
        "424d4e0000000000000036000000280000000300000002000000010018000000000018000000c40e0000c40e00000000000000000000ccbbaaffeedd11c809a1b2c3332211665544998877d4e5f6",
        "112233ff445566ff778899ffaabbccffddeeffff09c811ff",
    ),
    (
        "w3-top",
        3,
        2,
        "424d4e00000000000000360000002800000003000000feffffff010018000000000000000000c40e0000c40e00000000000000000000332211665544998877a1b2c3ccbbaaffeedd11c809d4e5f6",
        "112233ff445566ff778899ffaabbccffddeeffff09c811ff",
    ),
    (
        "w4-bottom",
        4,
        2,
        "424d4e0000000000000036000000280000000400000002000000010018000000000018000000c40e0000c40e00000000000000000000ccbbaaffeedd11c8090b46f03322116655449988777f9e21",
        "112233ff445566ff778899ff219e7fffaabbccffddeeffff09c811fff0460bff",
    ),
    (
        "w4-top",
        4,
        2,
        "424d4e00000000000000360000002800000004000000feffffff010018000000000000000000c40e0000c40e000000000000000000003322116655449988777f9e21ccbbaaffeedd11c8090b46f0",
        "112233ff445566ff778899ff219e7fffaabbccffddeeffff09c811fff0460bff",
    ),
    (
        "w3-bottom-zero-size-dpi",
        3,
        2,
        "424d4e000000000000003600000028000000030000000200000001001800000000000000000000000000000000000000000000000000ccbbaaffeedd11c809a1b2c3332211665544998877d4e5f6",
        "112233ff445566ff778899ffaabbccffddeeffff09c811ff",
    ),
    (
        "w3-top-exact-size-dpi",
        3,
        2,
        "424d4e00000000000000360000002800000003000000feffffff01001800000000001800000000000000000000000000000000000000332211665544998877a1b2c3ccbbaaffeedd11c809d4e5f6",
        "112233ff445566ff778899ffaabbccffddeeffff09c811ff",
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

fn err_hex(error: &AssetError) -> String {
    hex(error.to_string().as_bytes())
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

#[test]
fn r87_bmp24_legacy_controls() {
    let rgba = from_hex(RGBA);
    let gray = from_hex("111111007f7f7fff");
    for (name, w, source, want) in [
        ("tga24", 3, TGA, rgba.as_slice()),
        ("png-rgb", 3, PNG, rgba.as_slice()),
        ("r86-gray-alpha", 2, GRAY_ALPHA, gray.as_slice()),
    ] {
        let h = if name == "r86-gray-alpha" { 1 } else { 2 };
        let bytes = from_hex(source);
        let mut owned = bytes.clone();
        let got = assets::decode_image(&owned, bounds(w, h, bytes.len())).unwrap();
        assert_eq!(owned, bytes);
        owned.fill(0xa5);
        exact(&got, w, h, want);
        println!(
            "R87_BMP_LEGACY case={name} width={w} height={h} wire={source} rgba={} source_owned=true",
            hex(&got.pixels)
        );
    }
    // Non-BM unknown data remains the existing generic detection route,
    // including the common outer encoded-byte cap's priority over guessing.
    let mut wrong = from_hex(VALID[4].3);
    wrong[..2].copy_from_slice(b"ZZ");
    let cap = bounds(3, 2, wrong.len());
    let unknown = assets::decode_image(&wrong, cap).unwrap_err();
    assert_eq!(unknown, unsupported(UNKNOWN));
    let capped = assets::decode_image(
        &wrong,
        Limits {
            max_buffer_bytes: wrong.len() - 1,
            ..cap
        },
    )
    .unwrap_err();
    assert_eq!(capped, AssetError::Limit("encoded image bytes"));
    println!(
        "R87_BMP_LEGACY_DENIAL case=wrong-magic wire={} error={} capped={}",
        hex(&wrong),
        err_hex(&unknown),
        err_hex(&capped)
    );
}

#[test]
fn r87_bmp24_valid_owned_pixels() {
    let mut missing = 0;
    for (name, w, h, source, expected) in VALID {
        let mut bytes = from_hex(source);
        let original = bytes.clone();
        let image = assets::decode_image(&bytes, bounds(w, h, bytes.len()));
        assert_eq!(bytes, original);
        bytes.fill(0xa5);
        match image {
            Ok(image) => {
                exact(&image, w, h, &from_hex(expected));
                println!(
                    "R87_BMP_VALID case={name} old=false width={w} height={h} wire={source} rgba={} source_owned=true",
                    hex(&image.pixels)
                );
            }
            Err(error) => {
                assert_eq!(error, decode(OLD), "{name} exact old missing codec");
                missing += 1;
                println!(
                    "R87_BMP_VALID case={name} old=true width={w} height={h} wire={source} rgba=none error={}",
                    err_hex(&error)
                );
            }
        }
    }
    println!("R87_BMP_VALID_TERMINAL missing={missing} total=10");
    assert_eq!(missing, 0, "R87_BMP24_REQUIRED valid");
}

fn replace(bytes: &[u8], offset: usize, replacement: &[u8]) -> Vec<u8> {
    let mut b = bytes.to_vec();
    b[offset..offset + replacement.len()].copy_from_slice(replacement);
    b
}

fn sized(mut bytes: Vec<u8>) -> Vec<u8> {
    let length = u32::try_from(bytes.len()).unwrap().to_le_bytes();
    bytes[2..6].copy_from_slice(&length);
    bytes
}

fn denial(name: &str, bytes: &[u8], cap: Limits, expected: AssetError) -> bool {
    let result = assets::decode_image(bytes, cap).unwrap_err();
    let old = result == decode(OLD);
    if !old {
        assert_eq!(result, expected, "{name} corrected typed error");
    }
    println!(
        "R87_BMP_DENIAL case={name} old={old} bytes_cap={} dimension_cap={} pixels_cap={} wire={} error={}",
        cap.max_buffer_bytes,
        cap.max_image_dimension,
        cap.max_image_pixels,
        hex(bytes),
        err_hex(&result)
    );
    old
}

#[test]
fn r87_bmp24_malformed_and_caps() {
    let raw = from_hex(VALID[4].3);
    let cap = bounds(3, 2, raw.len());
    let mut extra = raw.clone();
    extra.push(0x6d);
    let mut gap = raw.clone();
    gap.insert(54, 0xcc);
    let gap = replace(&sized(gap), 10, &55_u32.to_le_bytes());
    let mut missing = 0;
    let dim = || decode("invalid BMP dimensions");
    let layout = || unsupported("BMP image layout (expected 24-bit BI_RGB)");
    for (name, bytes, expected) in [
        (
            "short-magic-only",
            raw[..2].to_vec(),
            decode("truncated BMP header"),
        ),
        (
            "short-file-header",
            raw[..13].to_vec(),
            decode("truncated BMP header"),
        ),
        (
            "short-dib",
            raw[..53].to_vec(),
            decode("truncated BMP header"),
        ),
        (
            "file-size-short",
            replace(&raw, 2, &77_u32.to_le_bytes()),
            decode("BMP file size mismatch"),
        ),
        (
            "file-size-long",
            replace(&raw, 2, &79_u32.to_le_bytes()),
            decode("BMP file size mismatch"),
        ),
        (
            "reserved-one",
            replace(&raw, 6, &[1]),
            decode("invalid BMP reserved fields"),
        ),
        (
            "reserved-two",
            replace(&raw, 8, &[1]),
            decode("invalid BMP reserved fields"),
        ),
        (
            "offset-inside",
            replace(&raw, 10, &53_u32.to_le_bytes()),
            unsupported("BMP pixel offset (expected 54)"),
        ),
        (
            "offset-gap",
            replace(&raw, 10, &55_u32.to_le_bytes()),
            unsupported("BMP pixel offset (expected 54)"),
        ),
        (
            "offset-real-gap",
            gap,
            unsupported("BMP pixel offset (expected 54)"),
        ),
        (
            "offset-huge",
            replace(&raw, 10, &u32::MAX.to_le_bytes()),
            unsupported("BMP pixel offset (expected 54)"),
        ),
        (
            "dib-os2",
            replace(&raw, 14, &12_u32.to_le_bytes()),
            unsupported("BMP DIB header (expected 40-byte BITMAPINFOHEADER)"),
        ),
        (
            "dib-v4",
            replace(&raw, 14, &108_u32.to_le_bytes()),
            unsupported("BMP DIB header (expected 40-byte BITMAPINFOHEADER)"),
        ),
        (
            "dib-v5",
            replace(&raw, 14, &124_u32.to_le_bytes()),
            unsupported("BMP DIB header (expected 40-byte BITMAPINFOHEADER)"),
        ),
        ("width-zero", replace(&raw, 18, &0_i32.to_le_bytes()), dim()),
        (
            "width-negative",
            replace(&raw, 18, &(-3_i32).to_le_bytes()),
            dim(),
        ),
        (
            "height-zero",
            replace(&raw, 22, &0_i32.to_le_bytes()),
            dim(),
        ),
        (
            "height-min",
            replace(&raw, 22, &i32::MIN.to_le_bytes()),
            dim(),
        ),
        (
            "planes-zero",
            replace(&raw, 26, &0_u16.to_le_bytes()),
            decode("invalid BMP plane count"),
        ),
        (
            "planes-two",
            replace(&raw, 26, &2_u16.to_le_bytes()),
            decode("invalid BMP plane count"),
        ),
        (
            "indexed8",
            replace(&raw, 28, &8_u16.to_le_bytes()),
            layout(),
        ),
        ("rgb16", replace(&raw, 28, &16_u16.to_le_bytes()), layout()),
        (
            "bgrx32-truncated-payload",
            sized(replace(&raw[..raw.len() - 1], 28, &32_u16.to_le_bytes())),
            decode("BMP pixel payload length mismatch"),
        ),
        ("rle8", replace(&raw, 30, &1_u32.to_le_bytes()), layout()),
        (
            "bitfields",
            replace(&raw, 30, &3_u32.to_le_bytes()),
            layout(),
        ),
        (
            "image-size-short",
            replace(&raw, 34, &23_u32.to_le_bytes()),
            decode("BMP image size mismatch"),
        ),
        (
            "image-size-long",
            replace(&raw, 34, &25_u32.to_le_bytes()),
            decode("BMP image size mismatch"),
        ),
        (
            "palette-used",
            replace(&raw, 46, &1_u32.to_le_bytes()),
            unsupported("BMP palette metadata"),
        ),
        (
            "palette-important",
            replace(&raw, 50, &1_u32.to_le_bytes()),
            unsupported("BMP palette metadata"),
        ),
        (
            "truncated-pixel",
            sized(raw[..raw.len() - 4].to_vec()),
            decode("BMP pixel payload length mismatch"),
        ),
        (
            "truncated-padding",
            sized(raw[..raw.len() - 1].to_vec()),
            decode("BMP pixel payload length mismatch"),
        ),
        (
            "trailing-byte",
            sized(extra),
            decode("BMP pixel payload length mismatch"),
        ),
        (
            "width-huge",
            replace(&raw, 18, &i32::MAX.to_le_bytes()),
            AssetError::Limit("BMP image dimensions"),
        ),
        (
            "height-huge",
            replace(&raw, 22, &(-i32::MAX).to_le_bytes()),
            AssetError::Limit("BMP image dimensions"),
        ),
    ] {
        missing += usize::from(denial(name, &bytes, bounds(3, 2, bytes.len()), expected));
    }
    for (name, lim, expected) in [
        (
            "dimension-cap",
            Limits {
                max_image_dimension: 2,
                ..cap
            },
            AssetError::Limit("BMP image dimensions"),
        ),
        (
            "pixel-cap",
            Limits {
                max_image_pixels: 5,
                ..cap
            },
            AssetError::Limit("BMP image pixels"),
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
        missing += usize::from(denial(name, &raw, lim, expected));
    }
    let huge_grid = replace(
        &replace(&raw, 18, &i32::MAX.to_le_bytes()),
        22,
        &(-i32::MAX).to_le_bytes(),
    );
    missing += usize::from(denial(
        "huge-grid-pixel-cap",
        &huge_grid,
        Limits {
            max_image_dimension: u32::MAX,
            ..cap
        },
        AssetError::Limit("BMP image pixels"),
    ));
    // R109 replaces exactly one formerly unsupported-but-legal BGRX wire
    // with a genuinely malformed 32-bit payload. Historical R87 witnesses
    // and the original source remain independently retained.
    println!("R109_R87_BMP_DENIAL_TERMINAL missing={missing} total=38");
    assert_eq!(missing, 0, "R87_BMP24_REQUIRED content");
}

// The original R87 rgba32 case relabeled a complete width-3 BMP24
// scanline array as BI_RGB 32bpp. Both strides are 12 bytes, so it is
// semantically valid BGRX. Preserve its exact prior wire as a positive test,
// not a silently changed malformed fixture. Bitfields and incomplete arrays
// remain negative controls in R109.
#[test]
fn r109_r87_original_rgba32_reclassified_bgrx() {
    let raw = replace(&from_hex(VALID[4].3), 28, &32_u16.to_le_bytes());
    let original = "424d4e0000000000000036000000280000000300000002000000010020000000000018000000c40e0000c40e00000000000000000000ccbbaaffeedd11c809a1b2c3332211665544998877d4e5f6";
    let rgba = "112233ff994455ffe5d477ffaabbccff11ddeeffb2a109ff";
    assert_eq!(hex(&raw), original);
    let image = assets::decode_image(&raw, bounds(3, 2, raw.len())).unwrap();
    exact(&image, 3, 2, &from_hex(rgba));
    println!("R109_R87_RECLASSIFIED formerly=rgba32 wire={original} rgba={rgba} opaque=true");
}

const OBJ: &str = "mtllib bmp-test.mtl\no r87-sheet\nv -.8 -.8 .25\nv .8 -.8 .25\nv .8 .8 .25\nv -.8 .8 .25\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Ink\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n";
const MTL: &[u8] = b"newmtl Ink\nKd 1 1 1\nPm 0\nPr 1\nd .75\nmap_Kd ./rgb map.bmp\n";

fn asset(bytes: &[u8]) -> (Asset, usize) {
    let mut requests = Vec::new();
    let a = assets::load_obj_with(OBJ, Limits::default(), |uri| {
        requests.push(uri.to_owned());
        match uri {
            "bmp-test.mtl" => Some(MTL),
            "./rgb map.bmp" => Some(bytes),
            _ => panic!("unexpected R87 resolver URI {uri:?}"),
        }
    })
    .unwrap();
    assert_eq!(requests, ["bmp-test.mtl", "./rgb map.bmp"]);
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
        "R87_BMP_MTL case={label} old=false source={} mtl={} wire={} rgba={} frame={} depth={} glb={} covered={} resource_exact=true stage_budget_exact=true workers_exact=true reopen_exact=true",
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
fn r87_bmp24_mtl_stage_and_glb() {
    let want = from_hex(RGBA);
    let control = from_hex(TGA);
    let (a, slot) = asset(&control);
    exact(&a.decode_texture(slot).unwrap(), 3, 2, &want);
    let healthy = snapshot(&a, &Imported::from_asset(&a).unwrap(), &want);
    report("healthy-tga24", &control, &want, &healthy);
    let mut missing = 0;
    for (label, source) in [("target-bottom", VALID[4].3), ("target-top", VALID[5].3)] {
        let mut wire = from_hex(source);
        let (b, slot) = asset(&wire);
        let saved = wire.clone();
        wire.fill(0xa5);
        match (b.decode_texture(slot), Imported::from_asset(&b)) {
            (Ok(image), Ok(model)) => {
                exact(&image, 3, 2, &want);
                let shot = snapshot(&b, &model, &want);
                assert_eq!(shot, healthy);
                report(label, &saved, &want, &shot);
            }
            (Err(error), Err(ImportError::Asset(stage_error))) => {
                assert_eq!(error, decode(OLD));
                assert_eq!(stage_error, error);
                missing += 1;
                println!(
                    "R87_BMP_MTL case={label} old=true source={} mtl={} wire={} error={} resource_exact=true",
                    hex(OBJ.as_bytes()),
                    hex(MTL),
                    hex(&saved),
                    err_hex(&error)
                );
            }
            _ => panic!("R87 asset decoder and stage admission differ"),
        }
    }
    println!("R87_BMP_MTL_TERMINAL missing={missing} total=2");
    assert_eq!(missing, 0, "R87_BMP24_REQUIRED facade");
}
