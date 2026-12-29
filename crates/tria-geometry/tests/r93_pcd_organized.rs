//! Test-only ordinary organized PCD: consistent dimensions, row-major order,
//! complete independent owned static streams and explicit flat PCD export.
use std::fmt::Write as _;
use tria_geometry::{MeshData, MeshFileError, Topology, parse_pcd, to_pcd_bounded};
mod r93_pcd_organized_support;
use r93_pcd_organized_support::*;

const CAP: usize = 8 * 1024 * 1024;
const POS: [[f32; 3]; 6] = [
    [-1., 0., 0.5],
    [1., -0., 0.25],
    [-1., 0., 0.5],
    [0.25, 0.75, -0.5],
    [0.5, -0.5, 0.125],
    [-0.25, 0.625, -0.25],
];
fn unhex(s: &str) -> Vec<u8> {
    let (words, rest) = s.as_bytes().as_chunks::<2>();
    assert!(rest.is_empty());
    words
        .iter()
        .map(|w| u8::from_str_radix(std::str::from_utf8(w).unwrap(), 16).unwrap())
        .collect()
}
fn hex(b: &[u8]) -> String {
    let mut s = String::with_capacity(b.len() * 2);
    for x in b {
        write!(s, "{x:02x}").unwrap();
    }
    s
}
fn fnv(b: &[u8]) -> u64 {
    b.iter().fold(0xcbf29ce484222325, |h, x| {
        (h ^ u64::from(*x)).wrapping_mul(0x100000001b3)
    })
}
fn packet(m: &MeshData) -> Vec<u8> {
    assert_eq!(m.topology(), Topology::PointList);
    assert_eq!(m.indices(), [0, 1, 2, 3, 4, 5]);
    assert_eq!(m.vertices().len(), 6);
    assert_eq!(m.colors().unwrap().len(), 6);
    assert!(m.tangents().is_none() && m.uv1().is_none() && m.source_uv0().is_none());
    assert!(m.joints().is_none() && m.weights().is_none() && m.morph_targets().is_empty());
    let mut b = Vec::new();
    for n in [1_u32, 2, 6, 6, 4] {
        b.extend(n.to_le_bytes());
    }
    for v in m.vertices() {
        b.extend(v.position.to_array().into_iter().flat_map(f32::to_le_bytes));
    }
    for v in m.vertices() {
        b.extend(v.normal.to_array().into_iter().flat_map(f32::to_le_bytes));
    }
    for v in m.vertices() {
        b.extend(v.uv.into_iter().flat_map(f32::to_le_bytes));
    }
    for c in m.colors().unwrap() {
        b.extend(c.iter().copied().flat_map(f32::to_le_bytes));
    }
    for i in m.indices() {
        b.extend(i.to_le_bytes());
    }
    assert_eq!(b, unhex(PACKET));
    b
}
fn exact_export(m: &MeshData) -> Vec<u8> {
    let want = unhex(EXPORT);
    let old = packet(m);
    let out = to_pcd_bounded(m, want.len()).unwrap();
    assert_eq!(out, want);
    let mut second = to_pcd_bounded(m, CAP).unwrap();
    assert_eq!(second, out);
    second.fill(0);
    assert_eq!(to_pcd_bounded(m, CAP).unwrap(), out);
    assert_eq!(
        to_pcd_bounded(m, want.len() - 1),
        Err(MeshFileError::Format(
            "PCD export exceeds maxBytes (352)".into()
        ))
    );
    assert_eq!(packet(m), old);
    assert_eq!(packet(&parse_pcd(&out).unwrap()), old);
    out
}
fn message(r: Result<MeshData, MeshFileError>) -> String {
    match r {
        Err(MeshFileError::Format(s)) => s,
        other => panic!("expected exact PCD format error, got {other:?}"),
    }
}
fn report_denials(cases: &[(&str, &str, &str)]) -> (Vec<String>, String) {
    let mut row = String::new();
    let mut actual = Vec::new();
    for (name, wire, _) in cases {
        let s = message(parse_pcd(&unhex(wire)));
        if !row.is_empty() {
            row.push('|');
        }
        write!(row, "{}:{}:{}", name, wire, hex(s.as_bytes())).unwrap();
        actual.push(s);
    }
    (actual, row)
}
#[test]
fn r93_pcd_flat_existing_all_encodings() {
    for wire in [ASCII_6X1, BINARY_6X1, BINARY_COMPRESSED_6X1] {
        let mut src = unhex(wire);
        let m = parse_pcd(&src).unwrap();
        let snapshot = packet(&m);
        assert_eq!(hex(&exact_export(&m)), EXPORT);
        src.fill(0);
        assert_eq!(packet(&m), snapshot);
    }
    println!(
        "R93_PCD_ORGANIZED_NATIVE case=flat ascii={ASCII_6X1} binary={BINARY_6X1} compressed={BINARY_COMPRESSED_6X1} packet={PACKET} export={EXPORT} source_owned=true signed_zero=true retained=true"
    );
}
fn organized(label: &str, wide: &str, tall: &str) {
    let mut sources = [unhex(wide), unhex(tall)];
    let results = sources.each_ref().map(|b| parse_pcd(b));
    if results
        .iter()
        .all(|r| matches!(r, Err(MeshFileError::Format(s)) if s == DIM))
    {
        println!(
            "R93_PCD_ORGANIZED_NATIVE case=old_{label} wide={wide} tall={tall} error={} count=2",
            hex(DIM.as_bytes())
        );
        panic!("R93_PCD_ORGANIZED_REQUIRED {label}");
    }
    for (r, b) in results.into_iter().zip(&mut sources) {
        let m = r.unwrap();
        let p = packet(&m);
        assert_eq!(hex(&exact_export(&m)), EXPORT);
        b.fill(0);
        assert_eq!(packet(&m), p);
    }
    println!(
        "R93_PCD_ORGANIZED_NATIVE case={label} wide={wide} tall={tall} packet={PACKET} export={EXPORT} rows=6 source_owned=true flattened=true"
    );
}
#[test]
fn r93_pcd_organized_ascii_row_major() {
    organized("ascii", ASCII_3X2, ASCII_2X3);
}
#[test]
fn r93_pcd_organized_binary_row_major() {
    organized("binary", BINARY_3X2, BINARY_2X3);
}
#[test]
fn r93_pcd_organized_lzf_row_major() {
    organized("compressed", BINARY_COMPRESSED_3X2, BINARY_COMPRESSED_2X3);
}
#[test]
fn r93_pcd_organized_retained_dimension_denials() {
    let mut cases = DIMENSIONS.to_vec();
    let overflow = if usize::BITS == 64 {
        OVERFLOW64
    } else {
        OVERFLOW32
    };
    cases.push(("native-overflow", overflow, DIM));
    let (actual, raw) = report_denials(&cases);
    assert_eq!(actual, cases.iter().map(|v| v.2).collect::<Vec<_>>());
    assert_eq!(cases.len(), 19);
    let flat = parse_pcd(&unhex(ASCII_6X1)).unwrap();
    assert_eq!(hex(&exact_export(&flat)), EXPORT);
    println!(
        "R93_PCD_ORGANIZED_NATIVE case=dimensions rows={raw} count=19 pointer_bits={} packet={PACKET} export={EXPORT} retained=true",
        usize::BITS
    );
}
#[test]
fn r93_pcd_organized_typed_body_denials() {
    let (actual, raw) = report_denials(&BODIES);
    if actual.iter().all(|s| s == DIM) {
        println!("R93_PCD_ORGANIZED_NATIVE case=old_body rows={raw} count=15");
        panic!("R93_PCD_ORGANIZED_REQUIRED body");
    }
    assert_eq!(actual, BODIES.iter().map(|v| v.2).collect::<Vec<_>>());
    let good = parse_pcd(&unhex(ASCII_3X2)).unwrap();
    assert_eq!(hex(&exact_export(&good)), EXPORT);
    println!(
        "R93_PCD_ORGANIZED_NATIVE case=body rows={raw} count=15 packet={PACKET} export={EXPORT} exact_typed=true"
    );
}
#[test]
fn r93_pcd_organized_exact_250000_boundary() {
    let mut src=b"VERSION .7\nFIELDS x y z\nSIZE 4 4 4\nTYPE F F F\nWIDTH 500\nHEIGHT 500\nPOINTS 250000\nDATA binary\n".to_vec();
    for p in POS.iter().cycle().take(250000) {
        src.extend(p.iter().copied().flat_map(f32::to_le_bytes));
    }
    assert_eq!((src.len(), fnv(&src)), (3000093, 0x3f4f9639a872be1a));
    let m = parse_pcd(&src);
    if matches!(&m,Err(MeshFileError::Format(s))if s==DIM) {
        println!(
            "R93_PCD_ORGANIZED_NATIVE case=old_boundary points=250000 width=500 height=500 input_bytes=3000093 input_fnv=3f4f9639a872be1a error={}",
            hex(DIM.as_bytes())
        );
        panic!("R93_PCD_ORGANIZED_REQUIRED boundary");
    }
    let m = m.unwrap();
    src.fill(0);
    assert_eq!(m.topology(), Topology::PointList);
    assert_eq!(m.vertices().len(), 250000);
    assert_eq!(m.indices().len(), 250000);
    assert!(m.colors().is_none());
    let mut gold=b"# Tria.rs\nVERSION .7\nFIELDS x y z normal_x normal_y normal_z\nSIZE 4 4 4 4 4 4\nTYPE F F F F F F\nCOUNT 1 1 1 1 1 1\nWIDTH 250000\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS 250000\nDATA binary\n".to_vec();
    for (i, (v, &index)) in m.vertices().iter().zip(m.indices()).enumerate() {
        let p = POS[i % 6];
        assert_eq!(index as usize, i);
        assert_eq!(v.position.to_array().map(f32::to_bits), p.map(f32::to_bits));
        assert_eq!(v.normal.to_array().map(f32::to_bits), [0; 3]);
        assert_eq!(v.uv.map(f32::to_bits), [0; 2]);
        gold.extend(p.into_iter().chain([0.; 3]).flat_map(f32::to_le_bytes));
    }
    assert_eq!((gold.len(), fnv(&gold)), (6000185, 0x5014614442b2933c));
    assert_eq!(to_pcd_bounded(&m, gold.len()).unwrap(), gold);
    let over=b"VERSION .7\nFIELDS x y z\nSIZE 4 4 4\nTYPE F F F\nWIDTH 500\nHEIGHT 501\nPOINTS 250500\nDATA binary\n";
    assert_eq!(message(parse_pcd(over)), DIM);
    println!(
        "R93_PCD_ORGANIZED_NATIVE case=boundary points=250000 width=500 height=500 input_bytes=3000093 input_fnv=3f4f9639a872be1a export_bytes=6000185 export_fnv=5014614442b2933c over_points=250500 all_records=true flattened=true source_owned=true"
    );
}
