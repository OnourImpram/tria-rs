//! Original bounded PCD binary_compressed fixtures; ordinary owned static point streams.
use tria::geometry::{MeshData, MeshFileError, Topology, parse_pcd};

const HEADER_CAP: usize = 16 * 1024;
const FILE_CAP: usize = 8 * 1024 * 1024;

#[derive(Clone, Copy)]
enum Shape {
    Literal,
    Overlap,
    Window,
    Cap,
}

struct Sample {
    name: &'static str,
    bytes: &'static [u8],
    shape: Shape,
    points: usize,
    header: usize,
    encoded: u32,
    decoded: u32,
    wire_fnv: u64,
    aos_fnv: u64,
    stream_fnv: u64,
}

const SAMPLES: [Sample; 5] = [
    Sample {
        name: "literal-u",
        bytes: include_bytes!("../fixtures/r80-pcd-lzf/literal-u.pcd"),
        shape: Shape::Literal,
        points: 3,
        header: 162,
        encoded: 87,
        decoded: 84,
        wire_fnv: 8975977144063311383,
        aos_fnv: 14493759021494313449,
        stream_fnv: 3421065933711542486,
    },
    Sample {
        name: "literal-f",
        bytes: include_bytes!("../fixtures/r80-pcd-lzf/literal-f.pcd"),
        shape: Shape::Literal,
        points: 3,
        header: 162,
        encoded: 87,
        decoded: 84,
        wire_fnv: 7621563642664034568,
        aos_fnv: 9218350077211786530,
        stream_fnv: 3421065933711542486,
    },
    Sample {
        name: "overlap",
        bytes: include_bytes!("../fixtures/r80-pcd-lzf/overlap.pcd"),
        shape: Shape::Overlap,
        points: 33,
        header: 109,
        encoded: 18,
        decoded: 396,
        wire_fnv: 16785768237320673642,
        aos_fnv: 2001074521357690810,
        stream_fnv: 17574557177413280952,
    },
    Sample {
        name: "window",
        bytes: include_bytes!("../fixtures/r80-pcd-lzf/window.pcd"),
        shape: Shape::Window,
        points: 2048,
        header: 113,
        encoded: 292,
        decoded: 24576,
        wire_fnv: 12482760209431434395,
        aos_fnv: 7912475286232961307,
        stream_fnv: 7913606993954467621,
    },
    Sample {
        name: "cap",
        bytes: include_bytes!("../fixtures/r80-pcd-lzf/cap.pcd"),
        shape: Shape::Cap,
        points: 250_000,
        header: 172,
        encoded: 79_550,
        decoded: 7_000_000,
        wire_fnv: 75015782241186277,
        aos_fnv: 13806932038068827674,
        stream_fnv: 1214115062753314181,
    },
];

const POS: [[f32; 3]; 3] = [[1., -2., 3.], [1., -2., 3.], [-0., 4., -5.]];
const NORMAL: [[f32; 3]; 3] = [[0., 0., 1.], [1., 0., 0.], [0., 2., 0.]];
const RGB: [[f32; 4]; 3] = [[1., 0., 0., 1.], [0., 1., 0., 1.], [0., 0., 1., 1.]];
const PACKED: [u32; 3] = [0xff0000, 0x00ff00, 0x0000ff];

fn expected(shape: Shape, i: usize) -> ([f32; 3], [f32; 3], u32, Option<[f32; 4]>) {
    match shape {
        Shape::Literal => (POS[i], NORMAL[i], PACKED[i], Some(RGB[i])),
        Shape::Overlap => ([1., 0., 0.], [0.; 3], 0, None),
        Shape::Window => ([1., 1., 0.], [0.; 3], 0, None),
        Shape::Cap => ([0.; 3], [0.; 3], 0, Some([0., 0., 0., 1.])),
    }
}

fn words(shape: Shape, i: usize) -> ([u32; 7], usize) {
    let (p, n, rgb, _) = expected(shape, i);
    let p = p.map(f32::to_bits);
    let n = n.map(f32::to_bits);
    match shape {
        Shape::Literal => ([p[2], rgb, p[0], n[1], p[1], n[0], n[2]], 7),
        Shape::Overlap | Shape::Window => ([p[2], p[0], p[1], 0, 0, 0, 0], 3),
        Shape::Cap => ([p[0], p[1], p[2], n[0], n[1], n[2], rgb], 7),
    }
}

fn hash_into(h: &mut u64, bytes: impl IntoIterator<Item = u8>) {
    for b in bytes {
        *h = (*h ^ u64::from(b)).wrapping_mul(0x100000001b3);
    }
}

fn fnv(bytes: &[u8]) -> u64 {
    let mut h = 0xcbf29ce484222325;
    hash_into(&mut h, bytes.iter().copied());
    h
}

fn verify_wire(s: &Sample) {
    assert_eq!(fnv(s.bytes), s.wire_fnv);
    let encoded = usize::try_from(s.encoded).unwrap();
    assert_eq!(s.bytes.len(), s.header + 8 + encoded);
    assert_eq!(&s.bytes[s.header..s.header + 4], &s.encoded.to_le_bytes());
    assert_eq!(
        &s.bytes[s.header + 4..s.header + 8],
        &s.decoded.to_le_bytes()
    );
    assert!(s.bytes[..s.header].ends_with(b"DATA binary_compressed\n"));
}

fn verify_owned_stream(m: &MeshData, s: &Sample) -> u64 {
    assert_eq!(m.topology(), Topology::PointList);
    assert_eq!(m.vertices().len(), s.points);
    assert_eq!(m.indices().len(), s.points);
    let colors = m.colors();
    assert_eq!(
        colors.is_some(),
        matches!(s.shape, Shape::Literal | Shape::Cap)
    );
    if let Some(c) = colors {
        assert_eq!(c.len(), s.points);
    }
    let mut h = 0xcbf29ce484222325;
    for (i, (v, &idx)) in m.vertices().iter().zip(m.indices()).enumerate() {
        let (p, n, _, c) = expected(s.shape, i);
        let position = v.position.to_array().map(f32::to_bits);
        let normal = v.normal.to_array().map(f32::to_bits);
        let uv = v.uv.map(f32::to_bits);
        assert_eq!(position, p.map(f32::to_bits), "position {i}");
        assert_eq!(normal, n.map(f32::to_bits), "normal {i}");
        assert_eq!(uv, [0; 2], "UV {i}");
        assert_eq!(idx, u32::try_from(i).unwrap(), "identity index {i}");
        for word in position.into_iter().chain(normal).chain(uv).chain([idx]) {
            hash_into(&mut h, word.to_le_bytes());
        }
        if let (Some(actual), Some(reference)) = (colors, c) {
            let actual = actual[i].map(f32::to_bits);
            assert_eq!(actual, reference.map(f32::to_bits), "color {i}");
            for word in actual {
                hash_into(&mut h, word.to_le_bytes());
            }
        } else {
            assert!(colors.is_none() && c.is_none());
        }
    }
    if matches!(s.shape, Shape::Literal) {
        assert_eq!(m.vertices()[0].position, m.vertices()[1].position);
        assert_ne!(m.vertices()[0].normal, m.vertices()[1].normal);
        assert_eq!(m.vertices()[2].position.x.to_bits(), (-0.0_f32).to_bits());
    }
    assert!(m.tangents().is_none() && m.uv1().is_none() && m.source_uv0().is_none());
    assert!(m.joints().is_none() && m.weights().is_none() && m.morph_targets().is_empty());
    assert_eq!(h, s.stream_fnv, "full ordered stream");
    h
}

fn header(s: &Sample) -> &str {
    std::str::from_utf8(&s.bytes[..s.header]).unwrap()
}

fn binary_control(s: &Sample) -> Vec<u8> {
    let h = header(s).replace("DATA binary_compressed\n", "DATA binary\n");
    let mut buf = h.into_bytes();
    buf.reserve_exact(usize::try_from(s.decoded).unwrap());
    for i in 0..s.points {
        let (row, len) = words(s.shape, i);
        for word in &row[..len] {
            buf.extend_from_slice(&word.to_le_bytes());
        }
    }
    assert_eq!(fnv(&buf), s.aos_fnv);
    buf
}

#[test]
fn r80_pcd_lzf_legacy_controls() {
    for s in &SAMPLES {
        verify_wire(s);
        let mut control = binary_control(s);
        let len = control.len();
        let m = parse_pcd(&control).expect("retained uncompressed equivalent");
        control.fill(0);
        let stream = verify_owned_stream(&m, s);
        println!(
            "R80_PCD_LZF_HEALTHY case={} points={} aos_bytes={len} aos_fnv={} wire_fnv={} stream_fnv={stream} exact_bits=true owned=true",
            s.name, s.points, s.aos_fnv, s.wire_fnv
        );
    }
}

fn desired(s: &Sample) {
    verify_wire(s);
    let mut source = s.bytes.to_vec();
    let m = match parse_pcd(&source) {
        Ok(m) => m,
        Err(e) => {
            println!(
                "R80_PCD_LZF_RED case={} wire_fnv={} error={e}",
                s.name, s.wire_fnv
            );
            panic!(
                "R80 PCD LZF required valid compressed input: {}: {e}",
                s.name
            );
        }
    };
    source.fill(0);
    let stream = verify_owned_stream(&m, s);
    println!(
        "R80_PCD_LZF_GREEN case={} points={} bytes={} encoded={} decoded={} wire_fnv={} stream_fnv={stream} exact_bits=true owned=true",
        s.name,
        s.points,
        s.bytes.len(),
        s.encoded,
        s.decoded,
        s.wire_fnv
    );
}

fn variant(s: &Sample, h: &[u8], name: &str) {
    let mut v = h.to_vec();
    v.extend_from_slice(&s.bytes[s.header..]);
    let m = parse_pcd(&v).expect(name);
    v.fill(0);
    let stream = verify_owned_stream(&m, s);
    println!(
        "R80_PCD_LZF_HEADER case={name} points={} stream_fnv={stream} exact_bits=true owned=true",
        s.points
    );
}

#[test]
fn r80_pcd_lzf_desired_literal_u() {
    let s = &SAMPLES[0];
    desired(s);
    let h = header(s);
    variant(s, h.replace('\n', "\r\n").as_bytes(), "crlf");
    let optional = h.replace("COUNT 1 1 1 1 1 1 1\n", "").replace(
        "DATA binary_compressed",
        "VIEWPOINT -0 0 0 1e0 0 0 0\nDATA binary_compressed",
    );
    variant(s, optional.as_bytes(), "omitted-count-identity");
    let prefix = HEADER_CAP - s.header;
    let mut exact = vec![b' '; prefix];
    exact[0] = b'#';
    exact[prefix - 1] = b'\n';
    exact.extend_from_slice(h.as_bytes());
    assert_eq!(exact.len(), HEADER_CAP);
    variant(s, &exact, "header-cap-exact");
}

#[test]
fn r80_pcd_lzf_desired_literal_f() {
    desired(&SAMPLES[1]);
}

#[test]
fn r80_pcd_lzf_desired_overlap() {
    desired(&SAMPLES[2]);
}

#[test]
fn r80_pcd_lzf_desired_window() {
    desired(&SAMPLES[3]);
}

#[test]
fn r80_pcd_lzf_desired_cap() {
    desired(&SAMPLES[4]);
}

fn frame(h: &[u8], data: &[u8], encoded: u32, decoded: u32) -> Vec<u8> {
    let mut v = h.to_vec();
    v.extend_from_slice(&encoded.to_le_bytes());
    v.extend_from_slice(&decoded.to_le_bytes());
    v.extend_from_slice(data);
    v
}

fn packet(h: &[u8], data: &[u8], decoded: u32) -> Vec<u8> {
    frame(h, data, u32::try_from(data.len()).unwrap(), decoded)
}

fn literal_stream(data: &[u8]) -> Vec<u8> {
    let mut v = Vec::new();
    for part in data.chunks(32) {
        v.push(u8::try_from(part.len() - 1).unwrap());
        v.extend_from_slice(part);
    }
    v
}

fn deny(name: &str, data: &[u8]) {
    match parse_pcd(data) {
        Err(MeshFileError::Format(message)) => println!(
            "R80_PCD_LZF_DENY case={name} bytes={} wire_fnv={} error={message}",
            data.len(),
            fnv(data)
        ),
        other => panic!("malformed PCD {name} did not return a format error: {other:?}"),
    }
}

fn change_header(h: &str, needle: &str, replacement: &str) -> String {
    assert_eq!(h.matches(needle).count(), 1);
    h.replace(needle, replacement)
}

#[test]
fn r80_pcd_lzf_legacy_malformed() {
    let s = &SAMPLES[0];
    let h = header(s);
    let hb = h.as_bytes();
    let payload = &s.bytes[s.header + 8..];
    for cut in 0..8 {
        deny(&format!("prefix-{cut}"), &s.bytes[..s.header + cut]);
    }
    for (name, encoded, decoded) in [
        ("encoded-zero-mismatch", 0, 84),
        ("encoded-max", u32::MAX, 84),
        ("decoded-zero", 87, 0),
        ("decoded-short", 87, 83),
        ("decoded-long", 87, 85),
        ("decoded-max", 87, u32::MAX),
    ] {
        deny(name, &frame(hb, payload, encoded, decoded));
    }
    deny("encoded-empty", &packet(hb, &[], 84));
    deny("encoded-short", &s.bytes[..s.bytes.len() - 1]);
    let mut trailing = s.bytes.to_vec();
    trailing.push(0);
    deny("encoded-trailing", &trailing);

    let one = b"VERSION .7\nFIELDS z x y\nSIZE 4 4 4\nTYPE F F F\nCOUNT 1 1 1\nWIDTH 1\nHEIGHT 1\nPOINTS 1\nDATA binary_compressed\n";
    let mut overrun = vec![12];
    overrun.resize(14, 0);
    for (name, bad) in [
        ("literal-truncated", &[3, 0, 0][..]),
        ("literal-overrun", overrun.as_slice()),
        ("backref-no-history", &[0x20, 0]),
        ("backref-too-far", &[0, 0, 0x20, 1]),
        ("backref-window-no-history", &[0, 0, 0x3f, 255]),
        ("short-offset-missing", &[0, 0, 0x20]),
        ("extended-length-missing", &[0, 0, 0xe0]),
        ("extended-offset-missing", &[0, 0, 0xe0, 0]),
        ("backref-output-overrun", &[0, 0, 0xe0, 3, 0]),
        ("underfill", &[0, 0, 0x20, 0]),
        ("full-plus-token", &[0, 0, 0xe0, 2, 0, 0, 0]),
    ] {
        deny(name, &packet(one, bad, 12));
    }
    for (name, values) in [
        ("nonfinite-position", [0x7fc00000_u32, 0, 0]),
        ("infinite-position", [0, 0x7f800000, 0]),
    ] {
        let raw: Vec<u8> = values.into_iter().flat_map(u32::to_le_bytes).collect();
        deny(name, &packet(one, &literal_stream(&raw), 12));
    }
    // Independently authored field-major bytes for the shuffled three-point case.
    let mut raw = Vec::new();
    for field in 0..7 {
        for i in 0..3 {
            let (row, _) = words(Shape::Literal, i);
            raw.extend_from_slice(&row[field].to_le_bytes());
        }
    }
    for (name, target, offset, word) in [
        ("nonfinite-normal", s, 36, 0x7f800000_u32),
        ("rgb-high-byte-u", s, 12, 0xffff0000),
        ("rgb-high-byte-f", &SAMPLES[1], 12, 0xffff0000),
    ] {
        let mut bad = raw.clone();
        bad[offset..offset + 4].copy_from_slice(&word.to_le_bytes());
        deny(
            name,
            &packet(header(target).as_bytes(), &literal_stream(&bad), 84),
        );
    }

    for (name, needle, replacement) in [
        (
            "unknown-field",
            "FIELDS z rgb x normal_y y normal_x normal_z",
            "FIELDS z label x normal_y y normal_x normal_z",
        ),
        (
            "duplicate-field",
            "FIELDS z rgb x normal_y y normal_x normal_z",
            "FIELDS z rgb x normal_y y z normal_z",
        ),
        ("organized", "HEIGHT 1", "HEIGHT 2"),
        ("width-mismatch", "WIDTH 3", "WIDTH 4"),
        (
            "nonidentity-viewpoint",
            "DATA binary_compressed",
            "VIEWPOINT 1 0 0 1 0 0 0\nDATA binary_compressed",
        ),
        ("wrong-count", "COUNT 1 1 1 1 1 1 1", "COUNT 1 1 1 2 1 1 1"),
    ] {
        let mut v = change_header(h, needle, replacement).into_bytes();
        v.extend_from_slice(&s.bytes[s.header..]);
        deny(name, &v);
    }
    let partial = b"VERSION .7\nFIELDS z rgb x normal_y y normal_z\nSIZE 4 4 4 4 4 4\nTYPE F U F F F F\nCOUNT 1 1 1 1 1 1\nWIDTH 3\nHEIGHT 1\nPOINTS 3\nDATA binary_compressed\n";
    let mut partial_raw = raw[..60].to_vec();
    partial_raw.extend_from_slice(&raw[72..]);
    deny(
        "partial-normal",
        &packet(partial, &literal_stream(&partial_raw), 72),
    );
    let cap = &SAMPLES[4];
    let h = header(cap);
    let h = change_header(h, "WIDTH 250000", "WIDTH 250001");
    let mut excessive = change_header(&h, "POINTS 250000", "POINTS 250001").into_bytes();
    excessive.extend_from_slice(&cap.bytes[cap.header..]);
    deny("point-cap-plus-one", &excessive);
    deny(
        "decoded-cap-plus-one",
        &packet(
            header(cap).as_bytes(),
            &cap.bytes[cap.header + 8..],
            7_000_001,
        ),
    );
    let prefix = HEADER_CAP - s.header + 1;
    let mut long = vec![b' '; prefix];
    long[0] = b'#';
    long[prefix - 1] = b'\n';
    long.extend_from_slice(s.bytes);
    deny("header-cap-plus-one", &long);
    let mut oversized = s.bytes.to_vec();
    oversized.resize(FILE_CAP + 1, 0);
    deny("file-cap-plus-one", &oversized);
}
