//! R41 provider-neutral SPZ v3 fixture and existing Classic PLY boundary.
//! No SPZ decoder exists at the R40 baseline. These are positive/unsupported
//! controls, not a compile-red claim for an absent API.

#[path = "support/r41_spz_v3.rs"]
mod fixture;

use fixture::{
    COMPRESSED_D3, WIRE_D3, assert_numeric, coefficients, crc32, gzip_stored, reference_ply, wire,
};
use tria_splats::SplatCloud;

#[test]
fn r41_self_authored_wire_has_exact_grouped_streams_and_gzip_framing() {
    assert_eq!(&WIRE_D3[..16], b"NGSP\x03\0\0\0\x02\0\0\0\x03\x0c\x01\0");
    assert_eq!(
        &WIRE_D3[16..34],
        &[
            0, 240, 255, 0, 8, 0, 0, 4, 0, 0, 12, 0, 0, 252, 255, 0, 8, 0
        ]
    );
    assert_eq!(&WIRE_D3[34..36], &[128, 255]);
    assert_eq!(&WIRE_D3[36..42], &[100, 128, 160, 0, 255, 64]);
    assert_eq!(&WIRE_D3[42..48], &[128, 144, 160, 112, 136, 152]);
    assert_eq!(&WIRE_D3[48..56], &[0, 0, 0, 192, 255, 3, 0, 192]);
    assert_eq!(WIRE_D3[56 + 3], 160);
    assert_eq!(WIRE_D3[56 + 3 * 5 + 2], 96);
    assert_eq!(WIRE_D3[56 + 3 * 11 + 1], 144);
    assert_eq!(WIRE_D3[101 + 2], 64);
    assert_eq!(WIRE_D3[101 + 3], 255);
    assert_eq!(WIRE_D3[101 + 3 * 8 + 1], 192);
    assert_eq!(crc32(b"123456789"), 0xcbf4_3926);
    assert_eq!(crc32(&WIRE_D3), 0x23cb_0b6a);
    assert_eq!(wire(3, 1), WIRE_D3);
    assert_eq!(COMPRESSED_D3[10] & 7, 3); // final, fixed-Huffman DEFLATE
    assert_eq!(&COMPRESSED_D3[86..90], &0x23cb_0b6a_u32.to_le_bytes());
    assert_eq!(&COMPRESSED_D3[90..94], &146_u32.to_le_bytes());
    for (degree, len) in [(0, 56), (1, 74), (2, 104), (3, 146)] {
        let payload = wire(degree, 0);
        assert_eq!(payload.len(), len);
        assert_eq!(len, 16 + 2 * (20 + 3 * coefficients(degree)));
        let bytes = gzip_stored(&payload);
        assert_eq!(&bytes[..11], &[31, 139, 8, 0, 0, 0, 0, 0, 0, 255, 1]);
        let n = u16::try_from(len).unwrap();
        assert_eq!(&bytes[11..13], &n.to_le_bytes());
        assert_eq!(&bytes[13..15], &(!n).to_le_bytes());
        assert_eq!(&bytes[15..15 + len], payload);
        assert_eq!(&bytes[15 + len..19 + len], &crc32(&payload).to_le_bytes());
        assert_eq!(&bytes[19 + len..], &u32::from(n).to_le_bytes());
        println!(
            "R41_SPZ_BASELINE_WIRE degree={degree} decoded={len} gzip={}",
            bytes.len()
        );
    }
}

#[test]
fn r41_independent_quantized_classic_ply_oracle_all_degrees() {
    for degree in 0..=3 {
        let cloud = SplatCloud::parse_3dgs_ply(&reference_ply(degree, false), 2).unwrap();
        assert_numeric(&cloud, degree, false);
        println!("R41_SPZ_BASELINE_PLY degree={degree} splats=2 sh=exact");
    }
}

#[test]
fn r41_existing_ply_accepts_opacity_endpoints_and_enforces_count() {
    let bytes = reference_ply(3, true);
    let cloud = SplatCloud::parse_3dgs_ply(&bytes, 2).unwrap();
    assert_numeric(&cloud, 3, true);
    assert_eq!(cloud.splats()[0].opacity, 0.);
    assert_eq!(cloud.splats()[1].opacity, 1.);
    assert_eq!(
        SplatCloud::parse_3dgs_ply(&bytes, 1).unwrap_err(),
        "3dgs vertex count exceeds safety limit or is malformed"
    );
    println!("R41_SPZ_BASELINE_PLY_ENDPOINTS alpha=0,1 count_limit=checked");
}

#[test]
fn r41_prior_strict_and_legacy_ply_intentionally_reject_spz_gzip() {
    for bytes in [gzip_stored(&WIRE_D3), COMPRESSED_D3.to_vec()] {
        let strict = SplatCloud::parse_3dgs_ply(&bytes, 2).unwrap_err();
        let legacy = SplatCloud::parse_ply(&bytes, 2).unwrap_err();
        assert_eq!(strict, "unterminated ply header");
        assert_eq!(legacy, "unterminated ply header");
        println!(
            "R41_SPZ_BASELINE_UNSUPPORTED gzip_bytes={} strict={strict:?} legacy={legacy:?}",
            bytes.len()
        );
    }
}
