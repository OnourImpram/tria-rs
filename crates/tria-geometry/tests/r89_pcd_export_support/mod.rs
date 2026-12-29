//! Independent PCD v0.7 binary golden, not the production writer.
use std::fmt::Write as _;
use tria_geometry::{MeshData, Topology};

pub type Row = ([f32; 3], [f32; 3], u32);
pub const CAP: usize = 8 * 1024 * 1024;
pub const ROWS: [Row; 4] = [
    ([-0., 0., 0.25], [-0., 2., -1.], 0x0080ff),
    ([0.75, -0.5, 0.25], [1., 0., -0.], 0xff7f01),
    ([-0., 0., 0.25], [0.; 3], 0x1140f0),
    ([-0.5, 0.75, 0.25], [0.25, 0.5, 0.75], 0x010203),
];

pub fn header(n: usize, colored: bool, mode: &str) -> Vec<u8> {
    let (field, size, kind, count) = if colored {
        (" rgb", " 4", " U", " 1")
    } else {
        ("", "", "", "")
    };
    format!("# Tria.rs\nVERSION .7\nFIELDS x y z normal_x normal_y normal_z{field}\nSIZE 4 4 4 4 4 4{size}\nTYPE F F F F F F{kind}\nCOUNT 1 1 1 1 1 1{count}\nWIDTH {n}\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS {n}\nDATA {mode}\n").into_bytes()
}
pub fn wire(rows: &[Row], colored: bool) -> Vec<u8> {
    let mut b = header(rows.len(), colored, "binary");
    for &(p, n, rgb) in rows {
        for x in p.into_iter().chain(n) {
            b.extend(x.to_le_bytes());
        }
        if colored {
            b.extend(rgb.to_le_bytes());
        }
    }
    b
}
pub fn compressed() -> Vec<u8> {
    let ordinary = wire(&ROWS, true);
    let body = &ordinary[header(4, true, "binary").len()..];
    let mut decoded = Vec::new();
    for f in 0..7 {
        for row in body.as_chunks::<28>().0 {
            decoded.extend(&row[4 * f..4 * f + 4]);
        }
    }
    let mut encoded = Vec::new();
    for chunk in decoded.chunks(32) {
        encoded.push((chunk.len() - 1) as u8);
        encoded.extend(chunk);
    }
    assert_eq!((decoded.len(), encoded.len()), (112, 116));
    let mut out = header(4, true, "binary_compressed");
    out.extend(116_u32.to_le_bytes());
    out.extend(112_u32.to_le_bytes());
    out.extend(encoded);
    out
}
pub fn fnv(b: &[u8]) -> u64 {
    b.iter().fold(0xcbf29ce484222325, |h, v| {
        (h ^ u64::from(*v)).wrapping_mul(0x100000001b3)
    })
}
pub fn hex(b: &[u8]) -> String {
    let mut out = String::with_capacity(b.len() * 2);
    for v in b {
        write!(out, "{v:02x}").unwrap();
    }
    out
}
pub fn compare(a: &MeshData, b: &MeshData) {
    assert_eq!(a.topology(), Topology::PointList);
    assert_eq!(a.topology(), b.topology());
    assert_eq!(a.indices(), b.indices());
    assert_eq!(a.vertices().len(), b.vertices().len());
    for (x, y) in a.vertices().iter().zip(b.vertices()) {
        assert_eq!(
            x.position.to_array().map(f32::to_bits),
            y.position.to_array().map(f32::to_bits)
        );
        assert_eq!(
            x.normal.to_array().map(f32::to_bits),
            y.normal.to_array().map(f32::to_bits)
        );
        assert_eq!(x.uv.map(f32::to_bits), y.uv.map(f32::to_bits));
    }
    match (a.colors(), b.colors()) {
        (Some(x), Some(y)) => {
            assert_eq!(x.len(), y.len());
            for (x, y) in x.iter().zip(y) {
                assert_eq!(x.map(f32::to_bits), y.map(f32::to_bits));
            }
        }
        (None, None) => {}
        _ => panic!("color stream changed"),
    }
    for m in [a, b] {
        assert!(m.tangents().is_none() && m.uv1().is_none() && m.source_uv0().is_none());
        assert!(m.joints().is_none() && m.weights().is_none() && m.morph_targets().is_empty());
    }
}
