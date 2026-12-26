//! Tiny, independently assembled KTX2 level-zero RGBA8 orientation witnesses.
//! No external image, copied DFD implementation, codec dependency or GPU claim.
#![cfg(feature = "ktx2")]

use tria_assets::{AssetError, Limits, RgbaImage, decode_image, decode_ktx2};

const W: u32 = 3;
const H: u32 = 2;
const CANONICAL: [[u8; 4]; 6] = [
    [255, 0, 0, 255],
    [0, 128, 255, 64],
    [13, 51, 77, 127],
    [0, 255, 0, 0],
    [201, 7, 100, 255],
    [80, 102, 44, 200],
];

fn pixels(order: [usize; 6]) -> Vec<u8> {
    order.into_iter().flat_map(|i| CANONICAL[i]).collect()
}

fn pair(out: &mut Vec<u8>, key: &str, value: &[u8]) {
    let len = key.len() + 1 + value.len();
    out.extend((len as u32).to_le_bytes());
    out.extend(key.as_bytes());
    out.push(0);
    out.extend(value);
    out.resize(out.len().next_multiple_of(4), 0);
}

// KTX 2.0.4 §§3.1–3.11, 5.2 and KDFS basic DFD layout:
// two-dimensional, uncompressed VK_FORMAT_R8G8B8A8_UNORM (37), one level,
// no array or depth, no supercompression, explicit 8-bit RGBA samples.
fn raw_fixture(data: &[u8], metadata: &[u8]) -> Vec<u8> {
    assert_eq!(data.len(), 24);
    assert_eq!(metadata.len() % 4, 0);
    let mut out = b"\xabKTX 20\xbb\r\n\x1a\n".to_vec();
    let dfd_offset = 104_u32;
    let dfd_length = 92_u32;
    let kvd = dfd_offset + dfd_length;
    for n in [
        37,
        1,
        W,
        H,
        0,
        0,
        1,
        1,
        0,
        dfd_offset,
        dfd_length,
        if metadata.is_empty() { 0 } else { kvd },
        metadata.len() as u32,
    ] {
        out.extend(n.to_le_bytes());
    }
    out.extend([0; 16]); // SGD offset and size, both zero.
    assert_eq!(out.len(), 80);
    let level_offset = u64::from(kvd) + metadata.len() as u64;
    for n in [level_offset, data.len() as u64, data.len() as u64] {
        out.extend(n.to_le_bytes());
    }
    assert_eq!(out.len(), dfd_offset as usize);
    out.extend(dfd_length.to_le_bytes());
    out.extend([0; 4]); // Khronos vendor/basic descriptor, both numerically zero.
    out.extend(2_u16.to_le_bytes()); // DFD version 1.3 (number 2).
    out.extend(88_u16.to_le_bytes());
    out.extend([1, 1, 1, 0]); // RGBSDA, BT709, linear, straight alpha.
    out.extend([0; 4]); // One-texel block in each axis.
    out.extend([4, 0, 0, 0, 0, 0, 0, 0]); // Four bytes in plane zero.
    for (offset, channel) in [(0_u16, 0_u8), (8, 1), (16, 2), (24, 15)] {
        out.extend(offset.to_le_bytes());
        out.extend([7, channel]); // bitLength = eight bits minus one.
        out.extend([0; 4]); // samplePosition.
        out.extend(0_u32.to_le_bytes()); // sampleLower.
        out.extend(255_u32.to_le_bytes()); // sampleUpper.
    }
    assert_eq!(out.len(), kvd as usize);
    out.extend(metadata);
    assert_eq!(out.len(), level_offset as usize);
    out.extend(data);
    out
}

fn orientation(value: &[u8]) -> Vec<u8> {
    let mut out = Vec::new();
    pair(&mut out, "KTXorientation", value);
    out
}

fn limits(bytes: &[u8]) -> Limits {
    Limits {
        max_image_dimension: W,
        max_image_pixels: (W * H) as usize,
        max_buffer_bytes: bytes.len(),
        ..Limits::default()
    }
}

fn load_both(bytes: &[u8]) -> RgbaImage {
    let direct = decode_ktx2(bytes, limits(bytes)).expect("valid independent KTX2 direct");
    let detected = decode_image(bytes, limits(bytes)).expect("valid independent KTX2 detection");
    assert_eq!((direct.width, direct.height), (W, H));
    assert_eq!((detected.width, detected.height), (W, H));
    assert_eq!(direct.pixels, detected.pixels);
    direct
}

fn hex(data: &[u8]) -> String {
    use std::fmt::Write as _;
    let mut out = String::with_capacity(data.len() * 2);
    for byte in data {
        write!(out, "{byte:02x}").unwrap();
    }
    out
}

#[test]
fn r71_prior_ktx2_default_and_explicit_rd() {
    let expected = pixels([0, 1, 2, 3, 4, 5]);
    let mut note = orientation(b"rd\0");
    pair(&mut note, "probe", b"metadata ignored\0");
    for (case, kvd) in [
        ("omitted", Vec::new()),
        ("rd", orientation(b"rd\0")),
        ("rd_with_unknown", note),
    ] {
        let bytes = raw_fixture(&expected, &kvd);
        let image = load_both(&bytes);
        assert_eq!(image.pixels, expected);
        println!(
            "R71_KTX_ORIENTATION_PRIOR case={case} encoded={} rgba={} wire={} direct_detected_exact=true",
            bytes.len(),
            hex(&image.pixels),
            hex(&bytes)
        );
    }
}

#[test]
fn r71_prior_ktx2_orientation_bounds() {
    let canonical = pixels([0, 1, 2, 3, 4, 5]);
    let bytes = raw_fixture(&canonical, &orientation(b"rd\0"));
    assert_eq!(load_both(&bytes).pixels, canonical);
    let cap = limits(&bytes);
    for (case, bound, direct_err, detect_err) in [
        (
            "width",
            Limits {
                max_image_dimension: W - 1,
                ..cap
            },
            AssetError::Limit("KTX2 image dimensions"),
            AssetError::Limit("KTX2 image dimensions"),
        ),
        (
            "pixels",
            Limits {
                max_image_pixels: (W * H - 1) as usize,
                ..cap
            },
            AssetError::Limit("KTX2 image pixels"),
            AssetError::Limit("KTX2 image pixels"),
        ),
        (
            "encoded",
            Limits {
                max_buffer_bytes: bytes.len() - 1,
                ..cap
            },
            AssetError::Limit("encoded KTX2 bytes"),
            AssetError::Limit("encoded image bytes"),
        ),
    ] {
        assert_eq!(decode_ktx2(&bytes, bound).unwrap_err(), direct_err);
        assert_eq!(decode_image(&bytes, bound).unwrap_err(), detect_err);
        println!("R71_KTX_ORIENTATION_BOUND case={case} exact=true");
    }
    let mut out_of_bounds = bytes.clone();
    out_of_bounds[56..60].copy_from_slice(&4096_u32.to_le_bytes());
    let mut zero_size = bytes.clone();
    zero_size[60..64].copy_from_slice(&0_u32.to_le_bytes());
    let mut overlapping = bytes.clone();
    overlapping[56..60].copy_from_slice(&104_u32.to_le_bytes());
    for (case, raw, reason) in [
        (
            "metadata_outside",
            out_of_bounds,
            "KTX2 metadata outside input",
        ),
        (
            "metadata_zero",
            zero_size,
            "KTX2 zero-length metadata offset",
        ),
        (
            "metadata_overlap",
            overlapping,
            "KTX2 metadata outside input",
        ),
    ] {
        let expected = AssetError::Invalid(reason);
        assert_eq!(decode_ktx2(&raw, limits(&raw)).unwrap_err(), expected);
        assert_eq!(decode_image(&raw, limits(&raw)).unwrap_err(), expected);
        println!("R71_KTX_ORIENTATION_BOUND case={case} exact=true");
    }
}

#[test]
fn r71_desired_ktx2_explicit_logical_orientation() {
    let canonical = pixels([0, 1, 2, 3, 4, 5]);
    let mut unnormalized = 0;
    // Physical byte order is independently chosen from §5.2. Each is a
    // distinct encoded image of the SAME logical top-left six-pixel layout.
    for (case, value, order) in [
        ("ru", b"ru\0", [3, 4, 5, 0, 1, 2]),
        ("ld", b"ld\0", [2, 1, 0, 5, 4, 3]),
        ("lu", b"lu\0", [5, 4, 3, 2, 1, 0]),
    ] {
        let physical = pixels(order);
        assert_ne!(physical, canonical, "nonvacuous asymmetric texture");
        let bytes = raw_fixture(&physical, &orientation(value));
        let actual = load_both(&bytes);
        let old = actual.pixels == physical;
        let selected = actual.pixels == canonical;
        assert!(
            old ^ selected,
            "unexpected logical pixel order, not scoped gap"
        );
        unnormalized += usize::from(old);
        println!(
            "R71_KTX_ORIENTATION_TARGET case={case} encoded={} old={old} selected={selected} rgba={} physical={} canonical={} wire={} direct_detected_exact=true",
            bytes.len(),
            hex(&actual.pixels),
            hex(&physical),
            hex(&canonical),
            hex(&bytes)
        );
    }
    assert_eq!(
        unnormalized, 0,
        "R71 explicit KTX2 orientation must produce top-left RGBA8"
    );
}

// Domain observation permits either an already-guarded decoder rejection or
// exact old raw-byte admission, never a panic or unclassified pixel result.
// Corrected mode later must reject every invalid explicit 2D orientation.
#[test]
fn r71_desired_ktx2_invalid_explicit_orientation() {
    let physical = pixels([0, 1, 2, 3, 4, 5]);
    let mut duplicate = orientation(b"rd\0");
    pair(&mut duplicate, "KTXorientation", b"ru\0");
    let mut admitted = 0;
    for (case, kvd) in [
        ("invalid_symbol", orientation(b"rx\0")),
        ("too_short_2d", orientation(b"r\0")),
        ("too_long_2d", orientation(b"rdi\0")),
        ("unterminated", orientation(b"rd")),
        ("duplicate", duplicate),
    ] {
        let bytes = raw_fixture(&physical, &kvd);
        let direct = decode_ktx2(&bytes, limits(&bytes));
        let detected = decode_image(&bytes, limits(&bytes));
        let old = match (direct, detected) {
            (Ok(a), Ok(b)) => {
                assert_eq!((a.width, a.height), (W, H));
                assert_eq!((b.width, b.height), (W, H));
                assert_eq!(a.pixels, physical);
                assert_eq!(a.pixels, b.pixels);
                true
            }
            (
                Err(a @ (AssetError::Invalid(_) | AssetError::Decode(_))),
                Err(b @ (AssetError::Invalid(_) | AssetError::Decode(_))),
            ) => {
                assert_eq!(a, b);
                false
            }
            sides => panic!("unexpected explicit orientation domain result: {sides:?}"),
        };
        admitted += usize::from(old);
        println!(
            "R71_KTX_ORIENTATION_DOMAIN case={case} encoded={} old_admitted={old} rejected={} wire={} direct_detected_exact=true",
            bytes.len(),
            !old,
            hex(&bytes)
        );
    }
    assert_eq!(
        admitted, 0,
        "R71 malformed explicit KTX2 orientation must be rejected"
    );
}
