//! TEST-FIRST CONTRACT ONLY: this module is not an automatic Cargo test target.
//! After approval and implementation, add an explicit tests/r41_spz_v3_decode.rs
//! with #[path = "support/r41_spz_v3_decode_contract.rs"] mod contract;
//! This proposed additive interface does not exist at R40:
//! SplatCloud::parse_spz_v3(&[u8], usize) -> Result<DecodedSpz, &'static str>,
//! with cloud(), version(), antialiased() accessors. Missing API is not runtime red.

#[path = "r41_spz_v3.rs"]
mod fixture;

use fixture::{
    COMPRESSED_D3, WIRE_D3, assert_numeric, close, close_array, gzip_stored, reference_ply, wire,
};
use tria_math::{Mat4, Vec3};
use tria_splats::{GaussianSplat, MAX_3DGS_DECODED_BYTES, SplatCloud};

fn expect_error(payload: &[u8], limit: usize, expected: &str) {
    let bytes = gzip_stored(payload);
    let err = SplatCloud::parse_spz_v3(&bytes, limit).err();
    assert_eq!(err, Some(expected));
}

#[test]
fn r41_spz_v3_decodes_all_degrees_and_preserves_metadata_and_data() {
    for degree in 0..=3 {
        let antialiased = SplatCloud::parse_spz_v3(&gzip_stored(&wire(degree, 1)), 2).unwrap();
        let plain = SplatCloud::parse_spz_v3(&gzip_stored(&wire(degree, 0)), 2).unwrap();
        assert_eq!(antialiased.version(), 3);
        assert_eq!(plain.version(), 3);
        assert!(antialiased.antialiased());
        assert!(!plain.antialiased());
        let cloud = antialiased.cloud();
        assert_numeric(cloud, degree, false);
        assert_numeric(plain.cloud(), degree, false);
        assert_eq!(cloud.splats(), plain.cloud().splats());
        assert_eq!(cloud.sh_rest(), plain.cloud().sh_rest());
        assert_eq!(cloud.bounds(), plain.cloud().bounds());
        println!("R41_SPZ_DECODE degree={degree} splats=2 antialias_metadata=0,1");
    }
}

#[test]
fn r41_spz_v3_real_fixed_huffman_member_matches_stored_wire() {
    let fixed = SplatCloud::parse_spz_v3(&COMPRESSED_D3, 2).unwrap();
    let stored = SplatCloud::parse_spz_v3(&gzip_stored(&WIRE_D3), 2).unwrap();
    assert!(fixed.antialiased() && stored.antialiased());
    assert_eq!(fixed.version(), 3);
    assert_numeric(fixed.cloud(), 3, false);
    assert_eq!(fixed.cloud().splats(), stored.cloud().splats());
    assert_eq!(fixed.cloud().sh_rest(), stored.cloud().sh_rest());
    println!("R41_SPZ_FIXED_HUFFMAN compressed=94 decoded=146 splats=2");
}

#[test]
fn r41_spz_quantized_cloud_matches_independent_ply_projection() {
    for degree in 0..=3 {
        let spz = SplatCloud::parse_spz_v3(&gzip_stored(&wire(degree, 1)), 2).unwrap();
        let ply = SplatCloud::parse_3dgs_ply(&reference_ply(degree, false), 2).unwrap();
        let projection = Mat4::perspective_rh_zo(1.1, 96. / 80., 0.1, 20.).unwrap();
        for eye in [Vec3::Z * 4., -Vec3::Z * 4.] {
            let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
            let observed = spz
                .cloud()
                .project_and_sort(view, projection, 96, 80, 0.001);
            let reference = ply.project_and_sort(view, projection, 96, 80, 0.001);
            assert_eq!(observed.len(), 2);
            assert_eq!(reference.len(), 2);
            for (actual, expected) in observed.iter().zip(reference) {
                assert_eq!(actual.source_index, expected.source_index);
                close_array(actual.ndc_pos, expected.ndc_pos);
                close_array(actual.conic, expected.conic);
                close(actual.radius_px, expected.radius_px);
                close_array(actual.rgba, expected.rgba);
                assert!(actual.radius_px > 0.);
            }
            println!("R41_SPZ_PROJECT degree={degree} eye_z={} splats=2", eye.z);
        }
    }
}

#[test]
fn r41_spz_v3_exact_alpha_endpoints_and_signed_24bit_extrema() {
    let mut bytes = wire(3, 1);
    bytes[34] = 0;
    let cloud = SplatCloud::parse_spz_v3(&gzip_stored(&bytes), 2).unwrap();
    assert_numeric(cloud.cloud(), 3, true);
    assert_eq!(cloud.cloud().splats()[0].opacity, 0.);
    assert_eq!(cloud.cloud().splats()[1].opacity, 1.);
    let mut extreme = wire(0, 0);
    extreme[16..19].copy_from_slice(&[0, 0, 128]);
    extreme[19..22].copy_from_slice(&[255, 255, 127]);
    extreme[22..25].copy_from_slice(&[255, 255, 255]);
    let extrema = SplatCloud::parse_spz_v3(&gzip_stored(&extreme), 2).unwrap();
    assert_eq!(
        extrema.cloud().splats()[0].position,
        Vec3::new(-2048., 2047.999_8, -1. / 4096.)
    );
    println!("R41_SPZ_ENDPOINTS alpha=0,1 signed24_extrema=exact");
}

#[test]
fn r41_spz_v3_smallest_three_all_largest_axes_and_impossible_rotation() {
    for i in 0..4_u32 {
        let mut bytes = wire(0, 0);
        bytes[48..52].copy_from_slice(&(i << 30).to_le_bytes());
        let decoded = SplatCloud::parse_spz_v3(&gzip_stored(&bytes), 2).unwrap();
        let q = decoded.cloud().splats()[0].rotation;
        let mut expected = [0.; 4];
        expected[usize::try_from(i).unwrap()] = 1.;
        close_array([q.x, q.y, q.z, q.w], expected);
    }
    let mut bad = wire(3, 1);
    // Three largest signed-magnitude fields: reconstructed square would be -0.5.
    bad[48..52].copy_from_slice(&0xdff7_fdff_u32.to_le_bytes());
    expect_error(&bad, 2, "invalid spz rotation");
    println!("R41_SPZ_ROTATION largest_axes=4 impossible_sum=rejected");
}

#[test]
fn r41_spz_v3_declared_headers_and_budgets_fail_before_large_allocation() {
    // Exact wording is the proposed narrow native &'static str contract.
    // Use header-only tiny gzip members to distinguish preflight from body errors.
    let mut header = WIRE_D3[..16].to_vec();
    expect_error(
        &header,
        SplatCloud::DEFAULT_MAX_SPLATS + 1,
        "spz caller count limit exceeds hard limit",
    );
    expect_error(
        &header,
        1,
        "spz vertex count exceeds safety limit or is zero",
    );
    expect_error(
        &header,
        0,
        "spz vertex count exceeds safety limit or is zero",
    );
    for (offset, value, expected) in [
        (0, b'X', "invalid spz magic"),
        (4, 1, "unsupported spz version"),
        (4, 2, "unsupported spz version"),
        (4, 4, "unsupported spz version"),
        (12, 4, "unsupported spz SH degree"),
        (13, 0, "unsupported spz fractional bits"),
        (13, 13, "unsupported spz fractional bits"),
        (14, 2, "unsupported spz flags"),
        (14, 128, "unsupported spz flags"),
        (15, 1, "nonzero spz reserved header byte"),
    ] {
        let mut invalid = header.clone();
        invalid[offset] = value;
        expect_error(&invalid, 2, expected);
    }
    for count in [0, u32::MAX] {
        header[8..12].copy_from_slice(&count.to_le_bytes());
        expect_error(
            &header,
            SplatCloud::DEFAULT_MAX_SPLATS,
            "spz vertex count exceeds safety limit or is zero",
        );
    }
    let record_bytes =
        core::mem::size_of::<GaussianSplat>() + core::mem::size_of::<[[f32; 3]; 15]>();
    let too_many = MAX_3DGS_DECODED_BYTES / record_bytes + 1;
    assert!(too_many < SplatCloud::DEFAULT_MAX_SPLATS);
    header[8..12].copy_from_slice(&u32::try_from(too_many).unwrap().to_le_bytes());
    expect_error(
        &header,
        SplatCloud::DEFAULT_MAX_SPLATS,
        "spz decoded size exceeds safety limit",
    );
    println!("R41_SPZ_BUDGET preflight_tiny=true count={too_many} record_bytes={record_bytes}");
}

#[test]
fn r41_spz_v3_exact_member_length_crc_and_payload_rejection() {
    let valid = gzip_stored(&WIRE_D3);
    let mut cases = vec![
        Vec::new(),
        b"not a gzip member".to_vec(),
        gzip_stored(&[]),
        gzip_stored(&WIRE_D3[..15]),
        gzip_stored(&WIRE_D3[..145]),
    ];
    for len in [1, 10, 14, 16, valid.len() - 9, valid.len() - 1] {
        cases.push(valid[..len].to_vec());
    }
    let mut overlong_payload = WIRE_D3.to_vec();
    overlong_payload.push(0);
    cases.push(gzip_stored(&overlong_payload));
    let mut wrong_declared_count = WIRE_D3;
    wrong_declared_count[8] = 3;
    cases.push(gzip_stored(&wrong_declared_count));
    let mut wrong_crc = valid.clone();
    let crc_at = wrong_crc.len() - 8;
    wrong_crc[crc_at] ^= 1;
    cases.push(wrong_crc);
    let mut wrong_size = valid.clone();
    let size_at = wrong_size.len() - 4;
    wrong_size[size_at] ^= 1;
    cases.push(wrong_size);
    let mut trailing = valid.clone();
    trailing.push(0);
    cases.push(trailing);
    let mut concatenated = valid.clone();
    concatenated.extend_from_slice(&gzip_stored(&[]));
    cases.push(concatenated);
    let mut concatenated_data = valid.clone();
    concatenated_data.extend_from_slice(&valid);
    cases.push(concatenated_data);
    assert_eq!(cases.len(), 18);
    for (i, bytes) in cases.iter().enumerate() {
        assert!(
            SplatCloud::parse_spz_v3(bytes, 4).is_err(),
            "invalid gzip/member case {i} was accepted"
        );
    }
    // Same fixture remains valid after every independent failed admission.
    let cloud = SplatCloud::parse_spz_v3(&valid, 2).unwrap();
    assert_numeric(cloud.cloud(), 3, false);
    println!("R41_SPZ_GZIP malformed_cases=18 valid_after_rejections=true");
}

#[test]
fn r41_spz_v3_gzip_optional_metadata_is_bounded_and_crc_checked() {
    let minimal = gzip_stored(&WIRE_D3);
    let mut named = minimal[..10].to_vec();
    named[3] = 0x1e; // FEXTRA, FNAME, FCOMMENT, FHCRC
    named.extend_from_slice(&[3, 0, 1, 2, 3]); // little-endian XLEN, three extra bytes
    named.extend_from_slice(b"independent.spz\0synthetic fixture\0");
    let header_crc = fixture::crc32(&named) as u16;
    let crc_at = named.len();
    named.extend_from_slice(&header_crc.to_le_bytes());
    named.extend_from_slice(&minimal[10..]);
    let actual = SplatCloud::parse_spz_v3(&named, 2).unwrap();
    assert_eq!(actual.version(), 3);
    assert!(actual.antialiased());
    assert_numeric(actual.cloud(), 3, false);
    assert_numeric(&actual.into_cloud(), 3, false);
    named[crc_at] ^= 1;
    assert!(SplatCloud::parse_spz_v3(&named, 2).is_err());

    // 64 KiB of metadata instead of splat data: never reserve or decode the
    // declared cloud just to find the end of an untrusted gzip filename.
    let mut oversized = minimal[..10].to_vec();
    oversized[3] = 8;
    oversized.extend(std::iter::repeat_n(b'x', 64 * 1024));
    oversized.push(0);
    oversized.extend_from_slice(&minimal[10..]);
    assert_eq!(
        SplatCloud::parse_spz_v3(&oversized, 2).err(),
        Some("spz gzip metadata exceeds safety limit or is malformed")
    );
    println!("R41_SPZ_GZIP_METADATA valid_optional=true header_crc=rejected oversized=rejected");
}
