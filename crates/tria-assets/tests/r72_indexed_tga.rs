//! Original tiny indexed TGA files, independent of external textures or encoders.
//! The selected contract is 8-bit indices into a 24-bit BGR palette only.
use tria_assets::{
    Asset, AssetError, Image, Limits, RgbaImage, WrapMode, decode_image, decode_tga, load_obj_with,
};

const W: u32 = 4;
const H: u32 = 2;
const ID: &[u8] = b"R72-TGA";
const PALETTE: [[u8; 3]; 4] = [[17, 39, 201], [204, 63, 15], [5, 211, 87], [109, 7, 131]];
const GRAY: [u8; 4] = [21, 170, 63, 248];
const ALPHA: [u8; 4] = [255, 64, 0, 129];
const LOGICAL: [[usize; 4]; 2] = [[0, 1, 1, 2], [3, 3, 0, 2]];
const ORIGINS: [(&str, u8, u16); 4] = [
    ("bl", 0, 0),
    ("br", 0x10, 17),
    ("ul", 0x20, 252),
    ("ur", 0x30, 17),
];
const UNKNOWN: &str = "unrecognized image encoding (expected PNG, JPEG, WebP or TGA)";
const PALETTE_ERROR: &str = "TGA palette index outside color map";
const HEADER_ERROR: &str = "TGA indexed color map";
const OBJ: &str = "mtllib palette.mtl\no plate\nv 0 0 .25\nv 1 0 .25\nv 0 1 .25\nvt .25 .25\nvn 0 0 1\nusemtl Palette\nf 1/1/1 2/1/1 3/1/1\n";
const MTL: &[u8] = b"newmtl Palette\nKd 1 1 1\nmap_Kd ./palette.tga\n";

fn fixture_header(kind: u8, bpp: u8, descriptor: u8, palette: Option<(u16, u16, u8)>) -> Vec<u8> {
    let mut out = vec![0; 18];
    out[0] = ID.len() as u8;
    out[2] = kind;
    if let Some((first, count, bits)) = palette {
        out[1] = 1;
        out[3..5].copy_from_slice(&first.to_le_bytes());
        out[5..7].copy_from_slice(&count.to_le_bytes());
        out[7] = bits;
    }
    out[12..14].copy_from_slice(&(W as u16).to_le_bytes());
    out[14..16].copy_from_slice(&(H as u16).to_le_bytes());
    out[16] = bpp;
    out[17] = descriptor;
    out.extend_from_slice(ID);
    out
}

fn palette_bytes(out: &mut Vec<u8>) {
    for [r, g, b] in PALETTE {
        out.extend([b, g, r]);
    }
}

fn physical(descriptor: u8) -> Vec<usize> {
    let mut out = Vec::new();
    for y in 0..H as usize {
        let src_y = if descriptor & 0x20 != 0 {
            y
        } else {
            H as usize - 1 - y
        };
        for x in 0..W as usize {
            let src_x = if descriptor & 0x10 != 0 {
                W as usize - 1 - x
            } else {
                x
            };
            out.push(LOGICAL[src_y][src_x]);
        }
    }
    out
}

// Pack only independently small, complete rows, with both repeat and literal
// packets. No RLE packet crosses a scanline.
fn emit(out: &mut Vec<u8>, descriptor: u8, records: [[u8; 4]; 4], size: usize, rle: bool) {
    let order = physical(descriptor);
    for row in order.as_chunks::<4>().0 {
        if !rle {
            for &i in row {
                out.extend_from_slice(&records[i][..size]);
            }
            continue;
        }
        let mut i = 0;
        while i < row.len() {
            let run = 1 + row[i + 1..].iter().take_while(|&&v| v == row[i]).count();
            if run > 1 {
                out.push(0x80 | (run - 1) as u8);
                out.extend_from_slice(&records[row[i]][..size]);
                i += run;
            } else {
                let start = i;
                i += 1;
                while i < row.len() && !(i + 1 < row.len() && row[i] == row[i + 1]) {
                    i += 1;
                }
                out.push((i - start - 1) as u8);
                for &v in &row[start..i] {
                    out.extend_from_slice(&records[v][..size]);
                }
            }
        }
    }
}

fn indexed(kind: u8, descriptor: u8, first: u16, footer: bool) -> Vec<u8> {
    let mut out = fixture_header(kind, 8, descriptor, Some((first, 4, 24)));
    palette_bytes(&mut out);
    let records = std::array::from_fn(|i| [u8::try_from(first + i as u16).unwrap(), 0, 0, 0]);
    emit(&mut out, descriptor, records, 1, kind == 9);
    if footer {
        out.extend([0; 8]);
        out.extend_from_slice(b"TRUEVISION-XFILE.\0");
    }
    out
}

fn ordinary(kind: u8, bpp: u8, descriptor: u8, legacy_palette: bool) -> Vec<u8> {
    let mut out = fixture_header(kind, bpp, descriptor, legacy_palette.then_some((17, 4, 24)));
    if legacy_palette {
        palette_bytes(&mut out);
    }
    let records = std::array::from_fn(|i| {
        let [r, g, b] = PALETTE[i];
        if bpp == 8 {
            [GRAY[i], 0, 0, 0]
        } else {
            [b, g, r, ALPHA[i]]
        }
    });
    emit(
        &mut out,
        descriptor,
        records,
        usize::from(bpp / 8),
        matches!(kind, 10 | 11),
    );
    out
}

fn canonical(bpp: u8) -> Vec<u8> {
    LOGICAL
        .into_iter()
        .flatten()
        .flat_map(|i| {
            let [r, g, b] = PALETTE[i];
            match bpp {
                8 => [GRAY[i], GRAY[i], GRAY[i], 255],
                32 => [r, g, b, ALPHA[i]],
                _ => [r, g, b, 255],
            }
        })
        .collect()
}

fn cap(bytes: &[u8]) -> Limits {
    Limits {
        max_image_dimension: W,
        max_image_pixels: (W * H) as usize,
        max_buffer_bytes: bytes.len(),
        ..Limits::default()
    }
}

fn hex(data: &[u8]) -> String {
    use std::fmt::Write as _;
    let mut s = String::with_capacity(data.len() * 2);
    for b in data {
        write!(s, "{b:02x}").unwrap();
    }
    s
}

fn err_hex(e: &AssetError) -> String {
    hex(format!("{e:?}").as_bytes())
}

fn direct_old(kind: u8, bpp: u8) -> AssetError {
    AssetError::Unsupported(format!("TGA image type {kind} with {bpp} bpp"))
}

fn detect_old() -> AssetError {
    AssetError::Unsupported(UNKNOWN.into())
}

fn exact_image(image: &RgbaImage, expected: &[u8]) {
    assert_eq!((image.width, image.height), (W, H));
    assert_eq!(image.pixels, expected);
}

fn ordinary_pair(case: &str, bytes: &[u8], expected: &[u8]) {
    let a = decode_tga(bytes, cap(bytes)).unwrap();
    let b = decode_image(bytes, cap(bytes)).unwrap();
    exact_image(&a, expected);
    exact_image(&b, expected);
    println!(
        "R72_TGA_PRIOR case={case} rgba={} wire={} direct_detected_exact=true",
        hex(&a.pixels),
        hex(bytes)
    );
}

fn indexed_pair(case: &str, bytes: &[u8], expected: &[u8]) -> bool {
    let a = decode_tga(bytes, cap(bytes));
    let b = decode_image(bytes, cap(bytes));
    let (old, rgba) = match (a, b) {
        (Ok(a), Ok(b)) => {
            exact_image(&a, expected);
            exact_image(&b, expected);
            (false, hex(&a.pixels))
        }
        (Err(a), Err(b)) => {
            assert_eq!(a, direct_old(bytes[2], 8));
            assert_eq!(b, detect_old());
            (true, "none".into())
        }
        sides => panic!("unexpected indexed TGA direct/detected result: {sides:?}"),
    };
    println!(
        "R72_TGA_TARGET case={case} old={old} selected={} rgba={rgba} expected={} wire={} direct_detected_exact=true",
        !old,
        hex(expected),
        hex(bytes)
    );
    old
}

#[test]
fn r72_prior_nonindexed_tga_exact() {
    let rgb = canonical(24);
    for (origin, descriptor, _) in ORIGINS {
        for (label, kind) in [("raw", 2), ("rle", 10)] {
            ordinary_pair(
                &format!("rgb_{label}_{origin}"),
                &ordinary(kind, 24, descriptor, false),
                &rgb,
            );
        }
    }
    let gray = canonical(8);
    ordinary_pair("gray_raw_ul", &ordinary(3, 8, 0x20, false), &gray);
    ordinary_pair("gray_rle_br", &ordinary(11, 8, 0x10, false), &gray);
    ordinary_pair(
        "bgra_rle_bl",
        &ordinary(10, 32, 0x08, false),
        &canonical(32),
    );
    // Retain the existing supported nonindexed map-skip behavior. This is
    // an ordinary Tria legacy control, NOT a Three.js parity assertion.
    ordinary_pair("legacy_rgb_map_skip", &ordinary(2, 24, 0x20, true), &rgb);
}

#[test]
fn r72_prior_tga_limits_and_short_payload() {
    let bytes = ordinary(2, 24, 0x20, false);
    let good = cap(&bytes);
    for (case, limits, direct, detected) in [
        (
            "width",
            Limits {
                max_image_dimension: W - 1,
                ..good
            },
            AssetError::Limit("TGA image dimensions"),
            AssetError::Limit("TGA image dimensions"),
        ),
        (
            "pixels",
            Limits {
                max_image_pixels: (W * H - 1) as usize,
                ..good
            },
            AssetError::Limit("TGA image pixels"),
            AssetError::Limit("TGA image pixels"),
        ),
        (
            "encoded",
            Limits {
                max_buffer_bytes: bytes.len() - 1,
                ..good
            },
            AssetError::Limit("encoded TGA bytes"),
            AssetError::Limit("encoded image bytes"),
        ),
    ] {
        assert_eq!(decode_tga(&bytes, limits).unwrap_err(), direct);
        assert_eq!(decode_image(&bytes, limits).unwrap_err(), detected);
        println!(
            "R72_TGA_PRIOR_BOUND case={case} direct={} detected={} wire={}",
            err_hex(&direct),
            err_hex(&detected),
            hex(&bytes)
        );
    }
    let short = &bytes[..bytes.len() - 1];
    let expected = AssetError::Decode(format!(
        "truncated TGA image data: expected {} bytes (4x2 24bpp), got {} (short by 1 bytes)",
        bytes.len(),
        short.len()
    ));
    assert_eq!(decode_tga(short, cap(short)).unwrap_err(), expected);
    assert_eq!(decode_image(short, cap(short)).unwrap_err(), expected);
    println!(
        "R72_TGA_PRIOR_BOUND case=raw_short direct={} detected={} wire={}",
        err_hex(&expected),
        err_hex(&expected),
        hex(short)
    );
}

#[test]
fn r72_desired_indexed_tga_all_origins_raw_rle() {
    let expected = canonical(24);
    let mut unresolved = 0;
    for (origin, descriptor, first) in ORIGINS {
        for (label, kind) in [("raw", 1), ("rle", 9)] {
            let bytes = indexed(kind, descriptor, first, kind == 1 && descriptor == 0x10);
            unresolved += usize::from(indexed_pair(
                &format!("indexed_{label}_{origin}"),
                &bytes,
                &expected,
            ));
        }
    }
    assert_eq!(
        unresolved, 0,
        "R72 valid indexed TGA must expand every palette image"
    );
}

// Valid selected palette headers with malformed content or tight dimensions.
// Old format rejection is classified separately, never as unsafe acceptance.
fn selected_error(case: &str, bytes: &[u8], limits: Limits, expected: AssetError) -> bool {
    let a = decode_tga(bytes, limits).unwrap_err();
    let b = decode_image(bytes, limits).unwrap_err();
    let old = a == direct_old(bytes[2], 8) && b == detect_old();
    if !old {
        assert_eq!(a, expected, "{case} direct");
        assert_eq!(b, expected, "{case} detected");
    }
    println!(
        "R72_TGA_CONTENT case={case} old={old} typed={} direct={} detected={} wire={}",
        !old,
        err_hex(&a),
        err_hex(&b),
        hex(bytes)
    );
    old
}

fn mutate(bytes: &[u8], i: usize, value: u8) -> Vec<u8> {
    let mut out = bytes.to_vec();
    out[i] = value;
    out
}

#[test]
fn r72_desired_indexed_tga_content_and_bounds() {
    let raw = indexed(1, 0x20, 17, false);
    let rle = indexed(9, 0x20, 17, false);
    let offset = 18 + ID.len() + 12;
    let content = |p: &[u8]| {
        let mut bytes = rle[..offset].to_vec();
        bytes.extend_from_slice(p);
        bytes
    };
    let metadata_error = |got| {
        AssetError::Decode(format!(
            "truncated TGA header/metadata: need {offset} bytes, got {got}"
        ))
    };
    let mut unresolved = 0;
    for (case, bytes, expected) in [
        (
            "truncated_id",
            raw[..18 + ID.len() - 1].to_vec(),
            metadata_error(18 + ID.len() - 1),
        ),
        (
            "truncated_palette",
            raw[..offset - 1].to_vec(),
            metadata_error(offset - 1),
        ),
        (
            "raw_short",
            raw[..raw.len() - 1].to_vec(),
            AssetError::Decode(format!(
                "truncated TGA image data: expected {} bytes (4x2 8bpp), got {} (short by 1 bytes)",
                raw.len(),
                raw.len() - 1
            )),
        ),
        (
            "index_below",
            mutate(&raw, offset, 16),
            AssetError::Decode(PALETTE_ERROR.into()),
        ),
        (
            "index_above",
            mutate(&raw, offset, 21),
            AssetError::Decode(PALETTE_ERROR.into()),
        ),
        (
            "rle_index_above",
            content(&[0x87, 21]),
            AssetError::Decode(PALETTE_ERROR.into()),
        ),
        (
            "rle_no_header",
            content(&[]),
            AssetError::Decode("truncated TGA RLE packet header".into()),
        ),
        (
            "rle_no_index",
            content(&[0x87]),
            AssetError::Decode("truncated TGA RLE pixel".into()),
        ),
        (
            "rle_literal_short",
            content(&[7, 17, 18]),
            AssetError::Decode("truncated TGA RLE literal run".into()),
        ),
        (
            "rle_overrun",
            content(&[0x88, 17]),
            AssetError::Decode("TGA RLE packet exceeds image size".into()),
        ),
    ] {
        unresolved += usize::from(selected_error(case, &bytes, cap(&bytes), expected));
    }
    let good = cap(&raw);
    for (case, limits, expected) in [
        (
            "width",
            Limits {
                max_image_dimension: W - 1,
                ..good
            },
            AssetError::Limit("TGA image dimensions"),
        ),
        (
            "pixels",
            Limits {
                max_image_pixels: (W * H - 1) as usize,
                ..good
            },
            AssetError::Limit("TGA image pixels"),
        ),
    ] {
        unresolved += usize::from(selected_error(case, &raw, limits, expected));
    }
    let narrow = Limits {
        max_buffer_bytes: raw.len() - 1,
        ..good
    };
    let a = decode_tga(&raw, narrow).unwrap_err();
    let b = decode_image(&raw, narrow).unwrap_err();
    assert_eq!(a, AssetError::Limit("encoded TGA bytes"));
    assert_eq!(b, AssetError::Limit("encoded image bytes"));
    println!(
        "R72_TGA_CONTENT case=encoded old=false typed=true direct={} detected={} wire={}",
        err_hex(&a),
        err_hex(&b),
        hex(&raw)
    );
    assert_eq!(
        unresolved, 0,
        "R72 selected indexed TGA must enforce precise content and budget bounds"
    );
}

#[test]
fn r72_domain_indexed_tga_invalid_or_unsupported_headers() {
    let raw = indexed(1, 0x20, 17, false);
    let header_error = AssetError::Invalid(HEADER_ERROR);
    let flags = AssetError::Decode("invalid TGA header flags".into());
    for (case, bytes, corrected) in [
        ("no_map", mutate(&raw, 1, 0), header_error.clone()),
        ("empty_map", mutate(&raw, 5, 0), header_error.clone()),
        ("range_overflow", mutate(&raw, 3, 253), header_error.clone()),
        ("palette16", mutate(&raw, 7, 16), direct_old(1, 8)),
        ("index16", mutate(&raw, 16, 16), direct_old(1, 16)),
        ("interleaved", mutate(&raw, 17, 0x60), flags.clone()),
        ("alpha_descriptor", mutate(&raw, 17, 0x21), header_error),
        ("map_type2", mutate(&raw, 1, 2), flags.clone()),
    ] {
        let a = decode_tga(&bytes, cap(&bytes)).unwrap_err();
        let b = decode_image(&bytes, cap(&bytes)).unwrap_err();
        let baseline = if case == "interleaved" || case == "map_type2" {
            flags.clone()
        } else {
            direct_old(1, bytes[16])
        };
        assert_eq!(b, detect_old());
        assert!(a == baseline || a == corrected, "{case}: {a}");
        println!(
            "R72_TGA_DOMAIN case={case} direct={} detected={} wire={}",
            err_hex(&a),
            err_hex(&b),
            hex(&bytes)
        );
    }
}

fn imported_texture(bytes: &[u8]) -> (Asset, usize) {
    let mut calls = Vec::new();
    let asset = load_obj_with(OBJ, Limits::default(), |uri| {
        calls.push(uri.to_owned());
        match uri {
            "palette.mtl" => Some(MTL),
            "./palette.tga" => Some(bytes),
            _ => panic!("unexpected R72 resolver URI {uri:?}"),
        }
    })
    .unwrap();
    assert_eq!(calls, ["palette.mtl", "./palette.tga"]);
    assert_eq!(asset.materials.len(), 1);
    assert_eq!(&asset.materials[0].base_color[..3], &[1.; 3]);
    let slot = asset.materials[0].base_color_texture.unwrap();
    assert_eq!(asset.textures.len(), 1);
    assert_eq!(asset.images.len(), 1);
    let texture = &asset.textures[slot];
    assert_eq!(texture.wrap_s, WrapMode::Repeat);
    assert_eq!(texture.wrap_t, WrapMode::Repeat);
    assert!(matches!(&asset.images[texture.image], Image::Encoded(b) if b == bytes));
    let prim = &asset.meshes[0].primitives[0];
    assert_eq!(prim.material, Some(0));
    assert_eq!(prim.mesh.triangle_count(), 1);
    assert_eq!(prim.mesh.vertices().len(), 3);
    assert!(
        prim.mesh
            .vertices()
            .iter()
            .all(|v| v.uv == [0.25, 0.75] && v.normal.to_array() == [0., 0., 1.])
    );
    (asset, slot)
}

#[test]
fn r72_desired_mtl_indexed_tga_image_decode() {
    let expected = canonical(24);
    let rgb = ordinary(2, 24, 0x20, false);
    let (asset, slot) = imported_texture(&rgb);
    let image = asset.decode_texture_with_limits(slot, cap(&rgb)).unwrap();
    exact_image(&image, &expected);
    println!(
        "R72_TGA_MTL case=rgb_raw_ul old=false selected=true rgba={} expected={} wire={} resource_exact=true",
        hex(&image.pixels),
        hex(&expected),
        hex(&rgb)
    );
    let bytes = indexed(1, 0x20, 252, false);
    let (asset, slot) = imported_texture(&bytes);
    let (old, rgba) = match asset.decode_texture_with_limits(slot, cap(&bytes)) {
        Ok(image) => {
            exact_image(&image, &expected);
            (false, hex(&image.pixels))
        }
        Err(error) => {
            assert_eq!(error, detect_old());
            (true, "none".into())
        }
    };
    println!(
        "R72_TGA_MTL case=indexed_raw_ul old={old} selected={} rgba={rgba} expected={} wire={} resource_exact=true",
        !old,
        hex(&expected),
        hex(&bytes)
    );
    assert_eq!(
        usize::from(old),
        0,
        "R72 MTL indexed TGA texture must decode through ordinary asset image dispatch"
    );
}
