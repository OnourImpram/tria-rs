//! Bounded ordinary PCD v0.7, no compressed/organized/automatic loading.
#![cfg(feature = "assets")]
mod r78_pcd_support;
use r78_pcd_support::{CAP, HEADER_CAP, POINT_CAP, SAMPLES, healthy, prove};
use tria::geometry::parse_pcd;

#[test]
fn r78_pcd_desired_ordered_ascii_binary_and_native_exchange() {
    let old = healthy();
    for s in &SAMPLES {
        let actual = parse_pcd(s.bytes).expect(s.name);
        let proof = prove(&actual, s.colored);
        assert_eq!(proof, old[usize::from(s.colored)]);
        println!(
            "R78_PCD_DESIRED case={} bytes={} wire={} rgba={} depth={} covered={} glb={} glb_bytes={} ply={} ordered=true no_weld=true owned=true",
            s.name,
            s.len,
            s.fnv,
            proof.rgba,
            proof.depth,
            proof.covered,
            proof.glb,
            proof.glb_bytes,
            proof.ply
        );
    }
    // A distinct source allocation, CRLF, and an explicit final body LF may be consumed.
    let crlf = std::str::from_utf8(SAMPLES[0].bytes)
        .unwrap()
        .replace('\n', "\r\n")
        .into_bytes();
    let mut source = crlf.clone();
    let m = parse_pcd(&source).unwrap();
    source.fill(0);
    assert_eq!(prove(&m, false), old[0]);
    let offset = SAMPLES[1]
        .bytes
        .windows(12)
        .position(|w| w == b"DATA binary\n")
        .unwrap()
        + 12;
    let mut binary = std::str::from_utf8(&SAMPLES[1].bytes[..offset])
        .unwrap()
        .replace('\n', "\r\n")
        .into_bytes();
    binary.extend_from_slice(&SAMPLES[1].bytes[offset..]);
    assert_eq!(prove(&parse_pcd(&binary).unwrap(), false), old[0]);
    println!("R78_PCD_DESIRED crlf_ascii=true crlf_binary=true copied_source=true");
}

fn deny(name: &str, bytes: &[u8]) {
    assert!(parse_pcd(bytes).is_err(), "unexpected admitted PCD: {name}");
    println!("R78_PCD_DENY case={name} rejected=true");
}
fn replace(src: &[u8], a: &str, b: &str) -> Vec<u8> {
    let s = std::str::from_utf8(src).unwrap();
    assert_eq!(s.matches(a).count(), 1);
    s.replace(a, b).into_bytes()
}
fn binary_header(points: usize) -> Vec<u8> {
    format!("VERSION 0.7\nFIELDS x y z\nSIZE 4 4 4\nTYPE F F F\nCOUNT 1 1 1\nWIDTH {points}\nHEIGHT 1\nPOINTS {points}\nDATA binary\n").into_bytes()
}
#[test]
fn r78_pcd_desired_rejects_lossy_malformed_and_bounds() {
    let plain = SAMPLES[0].bytes;
    let rgb = SAMPLES[2].bytes;
    let float = SAMPLES[4].bytes;
    for (name, needle, want) in [
        ("version", "VERSION .7", "VERSION .6"),
        ("duplicate-key", "VERSION .7", "VERSION .7\nVERSION .7"),
        ("missing-key", "SIZE 4 4 4\n", ""),
        ("duplicate-field", "FIELDS z x y", "FIELDS z x x"),
        ("unknown-field", "FIELDS z x y", "FIELDS z x label"),
        ("wrong-size", "SIZE 4 4 4", "SIZE 8 4 4"),
        ("wrong-type", "TYPE F F F", "TYPE F I F"),
        ("invalid-count", "WIDTH 4", "COUNT 1 2 1\nWIDTH 4"),
        ("count-schema", "WIDTH 4", "COUNT 1 1\nWIDTH 4"),
        ("width-mismatch", "WIDTH 4", "WIDTH 5"),
        ("organized", "HEIGHT 1", "HEIGHT 2"),
        ("zero-points", "POINTS 4", "POINTS 0"),
        ("huge-dimension", "WIDTH 4", "WIDTH 18446744073709551615"),
        ("compressed", "DATA ascii", "DATA binary_compressed"),
        ("unknown-data", "DATA ascii", "DATA text"),
        ("missing-data", "DATA ascii\n", ""),
        (
            "nan-coordinate",
            "0 -0.75 -0.5\n0.25",
            "NaN -0.75 -0.5\n0.25",
        ),
        ("infinite-coordinate", "0.25 0.75 -0.5", "inf 0.75 -0.5"),
        ("overflow-coordinate", "0.25 0.75 -0.5", "1e50 0.75 -0.5"),
        ("missing-scalar", "0.25 0.75 -0.5", "0.25 0.75"),
        ("extra-scalar", "0.25 0.75 -0.5", "0.25 0.75 -0.5 1"),
    ] {
        deny(name, &replace(plain, needle, want));
    }
    deny("row-truncated", &plain[..plain.len() - 12]);
    let mut extra = plain.to_vec();
    extra.extend_from_slice(b"0 0 0\n");
    deny("extra-row", &extra);
    for (name, needle, want) in [
        (
            "partial-normal",
            "normal_y x normal_z y normal_x",
            "normal_y x normal_z y label",
        ),
        (
            "nonidentity-viewpoint",
            "VIEWPOINT 0 0 0 1 0 0 0",
            "VIEWPOINT 1 0 0 1 0 0 0",
        ),
        ("rgb-range", "16711680", "4294967296"),
        ("rgb-high-byte", "16711680", "4294901760"),
        ("rgb-negative", "16711680", "-1"),
        ("rgb-fractional", "16711680", "16711680.5"),
        ("nan-normal", "16711680 0 -0.75", "16711680 NaN -0.75"),
    ] {
        deny(name, &replace(rgb, needle, want));
    }
    deny("float-rgb-nan", &replace(float, "2.34180515e-38", "NaN"));
    deny(
        "float-rgb-overflow",
        &replace(float, "2.34180515e-38", "1e50"),
    );
    let binary = SAMPLES[1].bytes;
    deny("binary-short", &binary[..binary.len() - 1]);
    let mut excess = binary.to_vec();
    excess.push(0);
    deny("binary-extra", &excess);
    let mut nonfinite = binary.to_vec();
    let data = nonfinite.len() - 48;
    nonfinite[data..data + 4].copy_from_slice(&f32::NAN.to_le_bytes());
    deny("binary-nan", &nonfinite);
    let mut high = SAMPLES[3].bytes.to_vec();
    let data = high.len() - 112;
    high[data + 7] = 255;
    deny("binary-rgb-high-byte", &high);
    // Header and point budget boundaries use modest, bounded resident fixtures.
    let mut exact = vec![b' '; HEADER_CAP - (plain.len() - 58)];
    exact[0] = b'#';
    let last = exact.len() - 1;
    exact[last] = b'\n';
    exact.extend_from_slice(plain);
    assert_eq!(parse_pcd(&exact).unwrap().vertices().len(), 4);
    let mut too_long = exact.clone();
    too_long.insert(1, b' ');
    deny("header-cap-plus-one", &too_long);
    let mut at_cap = binary_header(POINT_CAP);
    at_cap.resize(at_cap.len() + 12 * POINT_CAP, 0);
    let capped = parse_pcd(&at_cap).unwrap();
    assert_eq!(capped.vertices().len(), POINT_CAP);
    assert_eq!(capped.indices().len(), POINT_CAP);
    assert_eq!(capped.indices().last().copied(), Some(249_999));
    assert_eq!(capped.indices().first().copied(), Some(0));
    let mut excess_points = binary_header(POINT_CAP + 1);
    excess_points.resize(excess_points.len() + 12 * (POINT_CAP + 1), 0);
    drop(capped);
    deny("point-cap-plus-one", &excess_points);
    // Otherwise valid ASCII record bytes, with legal inter-field whitespace, exceed only the file budget.
    let oversized = replace(plain, "0.25 0.75 -0.5", "0.25  0.75 -0.5");
    let offset = oversized.windows(5).position(|w| w == b"0.25 ").unwrap() + 5;
    let mut padded = oversized[..offset].to_vec();
    padded.resize(CAP + 1 - (oversized.len() - offset), b' ');
    padded.extend_from_slice(&oversized[offset..]);
    assert_eq!(padded.len(), CAP + 1);
    deny("file-cap-plus-one", &padded);
    println!(
        "R78_PCD_BOUNDS header_exact={HEADER_CAP} points_exact={POINT_CAP} file_cap={CAP} identity=true malformed_rejected=true"
    );
}
