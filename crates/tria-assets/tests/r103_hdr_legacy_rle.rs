//! Radiance RGBE legacy run-length decoding interoperability regressions.
// R103: official Radiance old RGBE run tokens, independent literal flat oracles.
// Run unchanged against the accepted R102 and the candidate decoder.
use serde_json::json;
use tria_assets::{AssetError, HdrImage, Limits, decode_hdr};

type Rgbe = [u8; 4];
const A: Rgbe = [192, 32, 16, 129];
const B: Rgbe = [16, 192, 32, 129];
const C: Rgbe = [32, 16, 192, 130];
const Z: Rgbe = [0; 4];

const fn repeat(n: u8) -> Rgbe {
    [1, 1, 1, n]
}

fn file(y: char, x: char, w: u32, h: u32, body: &[u8]) -> Vec<u8> {
    let mut bytes =
        format!("#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n{y}Y {h} {x}X {w}\n").into_bytes();
    bytes.extend_from_slice(body);
    bytes
}

fn tokens(pixels: &[Rgbe]) -> Vec<u8> {
    pixels.iter().flatten().copied().collect()
}

// This fixture oracle deliberately uses only four dyadic source colors,
// not the product's RGBE exponent routine or old-RLE decoder.
fn oracle(pixels: &[Rgbe]) -> Vec<f32> {
    pixels
        .iter()
        .flat_map(|&p| match p {
            A => [1.5, 0.25, 0.125],
            B => [0.125, 1.5, 0.25],
            C => [0.5, 0.25, 3.0],
            Z => [0.0; 3],
            _ => panic!("unexpected fixture color"),
        })
        .collect()
}

fn checksum(data: &[f32]) -> String {
    let h = data
        .iter()
        .flat_map(|v| v.to_bits().to_le_bytes())
        .fold(0xcbf29ce484222325_u64, |h, b| {
            (h ^ u64::from(b)).wrapping_mul(0x100000001b3)
        });
    format!("{h:016x}")
}

fn decoded(case: &str, w: u32, h: u32, bytes: &[u8], expected: &[Rgbe], limits: Limits) -> bool {
    let desired = oracle(expected);
    let actual = decode_hdr(bytes, limits);
    let (status, hash, error) = match &actual {
        Ok(HdrImage {
            width,
            height,
            data,
        }) => {
            let exact = (*width, *height) == (w, h)
                && data.len() == desired.len()
                && data
                    .iter()
                    .zip(&desired)
                    .all(|(a, b)| a.to_bits() == b.to_bits());
            (
                if exact { "equal" } else { "wrong" },
                Some(checksum(data)),
                None,
            )
        }
        Err(e) => ("error", None, Some(e.to_string())),
    };
    println!(
        "R103_HDR_NATIVE {}",
        json!({"case":case,"width":w,"height":h,"encodedBytes":bytes.len(),
            "expected":"equal","desiredBits":checksum(&desired),"actual":status,
            "actualBits":hash,"error":error})
    );
    status == "equal"
}

fn denied(case: &str, bytes: &[u8], limits: Limits, expected: &str) -> bool {
    let actual = decode_hdr(bytes, limits);
    let (status, hash, error) = match &actual {
        Ok(image) => ("accepted", Some(checksum(&image.data)), None),
        Err(e @ AssetError::Decode(_)) => ("decode", None, Some(e.to_string())),
        Err(e @ AssetError::Limit(_)) => ("limit", None, Some(e.to_string())),
        Err(e) => ("other", None, Some(e.to_string())),
    };
    println!(
        "R103_HDR_NATIVE {}",
        json!({"case":case,"encodedBytes":bytes.len(),"expected":expected,
            "actual":status,"actualBits":hash,"error":error})
    );
    status == expected
}

fn all(cases: &[bool]) {
    assert!(cases.iter().all(|&case| case), "R103_HDR_REQUIRED");
}

fn oriented(rows: &[Vec<Rgbe>], y: char, x: char) -> Vec<Vec<Rgbe>> {
    let mut rows = rows.to_vec();
    if y == '+' {
        rows.reverse();
    }
    if x == '-' {
        for row in &mut rows {
            row.reverse();
        }
    }
    rows
}

fn adaptive_halves(row: &[Rgbe]) -> Vec<u8> {
    assert_eq!(row.len(), 8);
    assert!(row[..4].iter().all(|p| *p == row[0]));
    assert!(row[4..].iter().all(|p| *p == row[4]));
    let mut out = vec![2, 2, 0, 8];
    for i in 0..4 {
        // Use both literal and repeat packets.
        if i == 1 {
            out.push(8);
            out.extend(row.iter().map(|p| p[i]));
        } else {
            out.extend_from_slice(&[132, row[0][i], 132, row[4][i]]);
        }
    }
    out
}

fn legacy_halves(row: &[Rgbe]) -> Vec<u8> {
    assert_eq!(row.len(), 8);
    assert!(row[..4].iter().all(|p| *p == row[0]));
    assert!(row[4..].iter().all(|p| *p == row[4]));
    tokens(&[row[0], repeat(3), row[4], repeat(3)])
}

#[test]
fn healthy_flat_orientations() {
    let rows = vec![vec![A, Z, C, B], vec![B, C, Z, A]];
    let expected: Vec<_> = rows.iter().flatten().copied().collect();
    let mut cases = Vec::new();
    for (y, x) in [('-', '+'), ('-', '-'), ('+', '+'), ('+', '-')] {
        let data: Vec<_> = oriented(&rows, y, x).into_iter().flatten().collect();
        cases.push(decoded(
            &format!("flat{y}{x}"),
            4,
            2,
            &file(y, x, 4, 2, &tokens(&data)),
            &expected,
            Limits::default(),
        ));
    }
    all(&cases);
}

#[test]
fn healthy_adaptive_and_flat_mixed() {
    let row1 = [A, A, A, A, B, B, B, B];
    let row2 = [B, C, A, Z, A, A, C, B];
    let mut encoded = adaptive_halves(&row1);
    encoded.extend(tokens(&row2));
    all(&[decoded(
        "adaptive-flat",
        8,
        2,
        &file('-', '+', 8, 2, &encoded),
        &[row1, row2].concat(),
        Limits::default(),
    )]);
}

#[test]
fn healthy_limits_and_truncation() {
    let flat = file('-', '+', 4, 1, &tokens(&[A, B, C, Z]));
    let adaptive = file('-', '+', 8, 1, &adaptive_halves(&[A, A, A, A, B, B, B, B]));
    all(&[
        decoded(
            "exact-budget",
            4,
            1,
            &flat,
            &[A, B, C, Z],
            Limits {
                max_buffer_bytes: flat.len(),
                max_image_dimension: 4,
                max_image_pixels: 4,
                ..Limits::default()
            },
        ),
        denied(
            "encoded-budget",
            &flat,
            Limits {
                max_buffer_bytes: flat.len() - 1,
                ..Limits::default()
            },
            "limit",
        ),
        denied(
            "dimension-budget",
            &flat,
            Limits {
                max_image_dimension: 3,
                ..Limits::default()
            },
            "limit",
        ),
        denied(
            "pixel-budget",
            &flat,
            Limits {
                max_image_pixels: 3,
                ..Limits::default()
            },
            "limit",
        ),
        denied(
            "truncated-flat",
            &flat[..flat.len() - 1],
            Limits::default(),
            "decode",
        ),
        denied(
            "truncated-adaptive",
            &adaptive[..adaptive.len() - 1],
            Limits::default(),
            "decode",
        ),
        denied(
            "adaptive-width-mismatch",
            &file('-', '+', 8, 1, &[2, 2, 0, 7]),
            Limits::default(),
            "decode",
        ),
        denied(
            "adaptive-overrun",
            &file('-', '+', 8, 1, &[2, 2, 0, 8, 137, 192]),
            Limits::default(),
            "decode",
        ),
    ]);
}

#[test]
fn legacy_short_silent_corruption() {
    // Encoded length equals uncompressed length, so old decoder returns
    // success but silently substitutes the reserved run tokens for pixels.
    all(&[decoded(
        "legacy-silent",
        4,
        1,
        &file('-', '+', 4, 1, &tokens(&[A, repeat(1), B, repeat(1)])),
        &[A, A, B, B],
        Limits::default(),
    )]);
}

#[test]
fn legacy_compact_rows() {
    all(&[decoded(
        "legacy-compact",
        6,
        2,
        &file(
            '-',
            '+',
            6,
            2,
            &tokens(&[A, repeat(2), B, repeat(2), C, repeat(5)]),
        ),
        &[A, A, A, B, B, B, C, C, C, C, C, C],
        Limits::default(),
    )]);
}

#[test]
fn legacy_multibyte_zero_and_shift_reset() {
    let mut first = vec![A; 257];
    first.extend([B; 3]);
    let mut second = vec![C; 258];
    second.extend([Z; 5]);
    let a = file(
        '-',
        '+',
        260,
        1,
        &tokens(&[A, repeat(0), repeat(1), B, repeat(2)]),
    );
    let b = file(
        '-',
        '+',
        263,
        1,
        &tokens(&[C, repeat(1), repeat(1), Z, repeat(4)]),
    );
    all(&[
        decoded(
            "legacy-256-zero-digit",
            260,
            1,
            &a,
            &first,
            Limits {
                max_buffer_bytes: a.len(),
                max_image_dimension: 260,
                max_image_pixels: 260,
                ..Limits::default()
            },
        ),
        decoded("legacy-257-reset", 263, 1, &b, &second, Limits::default()),
    ]);
}

#[test]
fn legacy_mixed_orientations() {
    let rows = vec![
        [vec![A; 4], vec![B; 4]].concat(),
        [vec![C; 4], vec![Z; 4]].concat(),
        vec![A, B, C, Z, B, Z, C, A],
    ];
    let expected: Vec<_> = rows.iter().flatten().copied().collect();
    let mut cases = Vec::new();
    for (y, x) in [('-', '+'), ('-', '-'), ('+', '+'), ('+', '-')] {
        let file_rows = oriented(&rows, y, x);
        let mut bytes = Vec::new();
        for (i, row) in file_rows.iter().enumerate() {
            let original = if y == '+' { rows.len() - 1 - i } else { i };
            bytes.extend(match original {
                0 => legacy_halves(row),
                1 => adaptive_halves(row),
                _ => tokens(row),
            });
        }
        cases.push(decoded(
            &format!("mixed{y}{x}"),
            8,
            3,
            &file(y, x, 8, 3, &bytes),
            &expected,
            Limits::default(),
        ));
    }
    all(&cases);
}

#[test]
fn legacy_first_repeat_each_scanline_rejected() {
    all(&[
        denied(
            "first-repeat",
            &file('-', '+', 3, 1, &tokens(&[repeat(1), A, B])),
            Limits::default(),
            "decode",
        ),
        denied(
            "row-reset",
            &file('-', '+', 3, 2, &tokens(&[A, B, C, repeat(1), A, B])),
            Limits::default(),
            "decode",
        ),
    ]);
}

#[test]
fn legacy_overrun_rejected() {
    all(&[
        denied(
            "repeat-overrun",
            &file('-', '+', 3, 1, &tokens(&[A, repeat(3), B])),
            Limits::default(),
            "decode",
        ),
        denied(
            "repeat-high-overrun",
            &file('-', '+', 4, 1, &tokens(&[A, repeat(0), repeat(1), B])),
            Limits::default(),
            "decode",
        ),
    ]);
}

#[test]
fn legacy_shift_overflow_rejected() {
    // Even all-zero continuation digits cannot advance an unbounded shift.
    // The following ordinary tokens could complete the scanline if a decoder
    // simply ignored unbounded zero digits; this is not a truncation test.
    all(&[denied(
        "repeat-shift-overflow",
        &file(
            '-',
            '+',
            8,
            1,
            &tokens(&[
                A,
                repeat(0),
                repeat(0),
                repeat(0),
                repeat(0),
                repeat(0),
                repeat(0),
                B,
                C,
                Z,
                A,
                B,
                C,
                Z,
            ]),
        ),
        Limits::default(),
        "decode",
    )]);
}
