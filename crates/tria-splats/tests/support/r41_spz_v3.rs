//! Independently authored SPZ v3 test wire and numeric Classic 3DGS PLY oracle.
//! No external model, producer code, or sample asset. Test-only support.

use tria_math::Vec3;
use tria_splats::{GaussianSplat, SplatCloud};

/// Literal grouped v3 stream, 2 splats, degree 3, 12 fractional bits, AA flag.
/// Each channel/degree and signed axis is intentionally distinguishable.
pub(super) const WIRE_D3: [u8; 146] = [
    0x4e, 0x47, 0x53, 0x50, 0x03, 0x00, 0x00, 0x00, 0x02, 0x00, 0x00, 0x00,
    0x03, 0x0c, 0x01, 0x00,
    // positions: signed 24-bit little-endian, point-major xyz
    0x00, 0xf0, 0xff, 0x00, 0x08, 0x00, 0x00, 0x04, 0x00,
    0x00, 0x0c, 0x00, 0x00, 0xfc, 0xff, 0x00, 0x08, 0x00,
    // alpha, DC color, scale, rotation (grouped attributes, not interleaved)
    0x80, 0xff, 0x64, 0x80, 0xa0, 0x00, 0xff, 0x40,
    0x80, 0x90, 0xa0, 0x70, 0x88, 0x98, 0x00, 0x00, 0x00, 0xc0, 0xff, 0x03,
    0x00, 0xc0,
    // first splat: red basis 1 = .25, blue basis 5 = -.25, green basis 11 = .125
    128, 128, 128, 160, 128, 128, 128, 128, 128,
    128, 128, 128, 128, 128, 128, 128, 128, 96,
    128, 128, 128, 128, 128, 128, 128, 128, 128,
    128, 128, 128, 128, 128, 128, 128, 144, 128,
    128, 128, 128, 128, 128, 128, 128, 128, 128,
    // second: blue basis 0 = -.5, red basis 1 = 127/128, green basis 8 = .5
    128, 128, 64, 255, 128, 128, 128, 128, 128,
    128, 128, 128, 128, 128, 128, 128, 128, 128,
    128, 128, 128, 128, 128, 128, 128, 192, 128,
    128, 128, 128, 128, 128, 128, 128, 128, 128,
    128, 128, 128, 128, 128, 128, 128, 128, 128,
];

/// A real fixed-Huffman DEFLATE gzip member of exactly WIRE_D3, produced by
/// Python stdlib gzip.compress(..., compresslevel=9, mtime=0), not SPZ code.
pub(super) const COMPRESSED_D3: [u8; 94] = [
    0x1f, 0x8b, 0x08, 0x00, 0x00, 0x00, 0x00, 0x00, 0x02, 0x03, 0xf3, 0x73,
    0x0f, 0x0e, 0x60, 0x66, 0x60, 0x60, 0x60, 0x02, 0x62, 0x66, 0x1e, 0x46,
    0x06, 0x86, 0x0f, 0xff, 0x19, 0x38, 0x18, 0x18, 0x58, 0x18, 0x18, 0x78,
    0x18, 0x18, 0xfe, 0x80, 0xd8, 0x0d, 0xff, 0x53, 0x1a, 0x16, 0x30, 0xfc,
    0x77, 0x68, 0x98, 0xb0, 0xa0, 0xa0, 0x63, 0x06, 0x50, 0xd9, 0x81, 0xff,
    0xcc, 0x0c, 0x07, 0x1a, 0x1a, 0x1a, 0x16, 0x34, 0x20, 0x83, 0x84, 0x06,
    0x34, 0x30, 0x01, 0x99, 0xe3, 0xf0, 0xbf, 0x01, 0x1b, 0x38, 0x80, 0x45,
    0x0c, 0x00, 0x6a, 0x0b, 0xcb, 0x23, 0x92, 0x00, 0x00, 0x00,
];

pub(super) fn coefficients(degree: u8) -> usize {
    (usize::from(degree) + 1).pow(2) - 1
}

pub(super) fn wire(degree: u8, flags: u8) -> Vec<u8> {
    let mut bytes = WIRE_D3[..56].to_vec();
    bytes[12] = degree;
    bytes[14] = flags;
    let sh_bytes = 3 * coefficients(degree);
    bytes.extend_from_slice(&WIRE_D3[56..56 + sh_bytes]);
    bytes.extend_from_slice(&WIRE_D3[101..101 + sh_bytes]);
    bytes
}

/// Independent standard CRC-32/IEEE for the test-only gzip stored members.
pub(super) fn crc32(bytes: &[u8]) -> u32 {
    let mut state = !0_u32;
    for &byte in bytes {
        state ^= u32::from(byte);
        for _ in 0..8 {
            state = if state & 1 == 0 {
                state >> 1
            } else {
                (state >> 1) ^ 0xedb8_8320
            };
        }
    }
    !state
}

/// Deterministic single gzip member with one final stored DEFLATE block.
/// Payload is limited to 65535 bytes; all fixtures here are tiny.
pub(super) fn gzip_stored(payload: &[u8]) -> Vec<u8> {
    let len = u16::try_from(payload.len()).unwrap();
    let mut bytes = vec![0x1f, 0x8b, 8, 0, 0, 0, 0, 0, 0, 255, 1];
    bytes.extend_from_slice(&len.to_le_bytes());
    bytes.extend_from_slice(&(!len).to_le_bytes());
    bytes.extend_from_slice(payload);
    bytes.extend_from_slice(&crc32(payload).to_le_bytes());
    bytes.extend_from_slice(&u32::from(len).to_le_bytes());
    bytes
}

fn expected_rest(degree: u8) -> [[[f32; 3]; 15]; 2] {
    let mut rest = [[[0.; 3]; 15]; 2];
    if degree >= 1 {
        rest[0][1][0] = 0.25;
        rest[1][0][2] = -0.5;
        rest[1][1][0] = 127. / 128.;
    }
    if degree >= 2 {
        rest[0][5][2] = -0.25;
    }
    if degree >= 3 {
        rest[0][11][1] = 0.125;
        rest[1][8][1] = 0.5;
    }
    rest
}

/// Independent numeric oracle. This PLY is NOT produced by decoding the SPZ
/// bytes. Columns are authored in Classic 3DGS channel-major SH order, WXYZ
/// quaternion, log scale and opacity logits, from independently calculated
/// quantized values. Degree zero clamps negative DC in the existing loader.
pub(super) fn reference_ply(degree: u8, transparent_first: bool) -> Vec<u8> {
    let count = coefficients(degree);
    let mut bytes = b"ply\nformat binary_little_endian 1.0\nelement vertex 2\n".to_vec();
    for n in ["x", "y", "z", "f_dc_0", "f_dc_1", "f_dc_2"] {
        bytes.extend_from_slice(format!("property float {n}\n").as_bytes());
    }
    for i in 0..3 * count {
        bytes.extend_from_slice(format!("property float f_rest_{i}\n").as_bytes());
    }
    for n in [
        "opacity", "scale_0", "scale_1", "scale_2", "rot_0", "rot_1", "rot_2", "rot_3",
    ] {
        bytes.extend_from_slice(format!("property float {n}\n").as_bytes());
    }
    bytes.extend_from_slice(b"end_header\n");
    let half = core::f32::consts::FRAC_1_SQRT_2;
    let first_logit = if transparent_first {
        f32::NEG_INFINITY
    } else {
        0.007_843_177
    };
    let start: [[f32; 6]; 2] = [
        [-1., 0.5, 0.25, -0.718_954_26, 0.013_071_895, 0.849_673_2],
        [0.75, -0.25, 0.5, -3.333_333_3, 3.333_333_3, -1.660_130_7],
    ];
    let end = [
        [first_logit, -2., -1., 0., 1., 0., 0., 0.],
        [f32::INFINITY, -3., -1.5, -0.5, half, 0., 0., -half],
    ];
    let rest = expected_rest(degree);
    for point in 0..2 {
        let mut row = start[point].to_vec();
        for rgb in 0..3 {
            row.extend(
                rest[point][..count]
                    .iter()
                    .map(|coefficient| coefficient[rgb]),
            );
        }
        row.extend(end[point]);
        for value in row {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
    }
    bytes
}

pub(super) fn close(actual: f32, expected: f32) {
    let tolerance = 2e-6 * expected.abs().max(1.);
    assert!(
        (actual - expected).abs() <= tolerance,
        "actual {actual:?} expected {expected:?}"
    );
}

pub(super) fn close_array<const N: usize>(actual: [f32; N], expected: [f32; N]) {
    for (a, e) in actual.into_iter().zip(expected) {
        close(a, e);
    }
}

fn check_splat(
    splat: &GaussianSplat,
    position: [f32; 3],
    scale: [f32; 3],
    rotation_xyzw: [f32; 4],
    color: [f32; 3],
    opacity: f32,
) {
    close_array(splat.position.to_array(), position);
    close_array(splat.scale.to_array(), scale);
    let q = splat.rotation;
    close_array([q.x, q.y, q.z, q.w], rotation_xyzw);
    close_array(splat.color, color);
    close(splat.opacity, opacity);
}

/// Numeric ground truth used on prior PLY and the proposed decoded SPZ cloud.
pub(super) fn assert_numeric(cloud: &SplatCloud, degree: u8, transparent_first: bool) {
    assert_eq!(cloud.len(), 2);
    assert_eq!(cloud.sh_degree(), degree);
    assert_eq!(
        cloud.bounds().unwrap().min(),
        Vec3::new(-1., -0.25, 0.25)
    );
    assert_eq!(
        cloud.bounds().unwrap().max(),
        Vec3::new(0.75, 0.5, 0.5)
    );
    let half = core::f32::consts::FRAC_1_SQRT_2;
    let base0 = [0.297_186_76, 0.503_687_5, 0.739_688_4];
    let base1 = [
        if degree == 0 { 0. } else { -0.440_315_96 },
        1.440_316,
        0.031_685_77,
    ];
    check_splat(
        &cloud.splats()[0],
        [-1., 0.5, 0.25],
        [0.135_335_28, 0.367_879_45, 1.],
        [0., 0., 0., 1.],
        base0,
        if transparent_first { 0. } else { 128. / 255. },
    );
    check_splat(
        &cloud.splats()[1],
        [0.75, -0.25, 0.5],
        [0.049_787_067, 0.223_130_17, 0.606_530_67],
        [0., 0., -half, half],
        base1,
        1.,
    );
    let rotated = cloud.splats()[1].covariance_3d();
    close(rotated.mul_vec3(Vec3::X).x, (-3.0_f32).exp());
    close(rotated.mul_vec3(Vec3::Y).y, (-6.0_f32).exp());
    close(rotated.mul_vec3(Vec3::Z).z, (-1.0_f32).exp());

    if degree == 0 {
        assert!(cloud.sh_rest().is_none());
        close_array(cloud.evaluate_color(0, Vec3::Z), base0);
        close_array(cloud.evaluate_color(1, -Vec3::Z), base1);
        return;
    }
    assert_eq!(cloud.sh_rest().unwrap(), &expected_rest(degree));
    let red = 0.122_150_625;
    let green = if degree == 3 { 0.093_294_084 } else { 0. };
    let blue = if degree >= 2 { 0.581_992_6 } else { base0[2] };
    close_array(
        cloud.evaluate_color(0, Vec3::Z),
        [base0[0] + red, base0[1] + green, blue],
    );
    close_array(
        cloud.evaluate_color(0, -Vec3::Z),
        [base0[0] - red, base0[1] - green, blue],
    );
    let rescued = -0.440_315_96 + 0.488_602_5 * (127. / 128.);
    assert!(rescued > 0.);
    close(cloud.evaluate_color(1, Vec3::Z)[0], rescued);
    assert_eq!(cloud.evaluate_color(1, -Vec3::Z)[0], 0.);
    // The higher-order path must not clamp a valid HDR base to 1.0.
    close(cloud.evaluate_color(1, Vec3::Z)[1], 1.440_316);
}
