//! Strict declared integer integrity for selected connectivity in bounded PLY only.
//! The historical unbounded parser, ordinary valid geometry and prior routes stay literal.
use std::fmt::Write as _;

use tria_geometry::{
    MeshData, MeshFileError, PlyImportLimits, Topology, parse_ply, parse_ply_with_limits,
};

const TRI: [[f32; 3]; 3] = [[0., 0., 0.], [1., 0., 0.], [0., 1., 0.]];
const QUAD: [[f32; 3]; 4] = [TRI[0], TRI[1], TRI[2], [1., 1., 0.]];
const IX: &[u32] = &[0, 1, 2];
const REV: &[u32] = &[0, 1, 2, 0, 2, 1];
const COUNT: &str = "PLY connectivity list count must be an integer of its declared type";
const INDEX: &str = "PLY connectivity vertex index must be an integer of its declared type";

fn ascii(
    points: &[[f32; 3]],
    element: &str,
    rows: usize,
    count: &str,
    item: &str,
    data: &str,
) -> Vec<u8> {
    let mut s = format!(
        "ply\nformat ascii 1.0\nelement vertex {}\nproperty float x\nproperty float y\nproperty float z\nelement {element} {rows}\nproperty list {count} {item} vertex_indices\nend_header\n",
        points.len()
    );
    for &[x, y, z] in points {
        writeln!(s, "{x} {y} {z}").unwrap();
    }
    s.push_str(data);
    s.into_bytes()
}

fn binary(big: bool, float_count: bool, float_index: bool) -> Vec<u8> {
    let format = if big {
        "binary_big_endian"
    } else {
        "binary_little_endian"
    };
    let count = if float_count { "float" } else { "uchar" };
    let item = if float_index { "float" } else { "int" };
    let mut b = format!("ply\nformat {format} 1.0\nelement vertex 3\nproperty float x\nproperty float y\nproperty float z\nelement face 1\nproperty list {count} {item} vertex_indices\nend_header\n").into_bytes();
    let put = |b: &mut Vec<u8>, bits: u32| {
        b.extend(if big {
            bits.to_be_bytes()
        } else {
            bits.to_le_bytes()
        });
    };
    for x in TRI.into_iter().flatten() {
        put(&mut b, x.to_bits());
    }
    if float_count {
        put(&mut b, 3.5_f32.to_bits());
    } else {
        b.push(3);
    }
    if float_index {
        for x in [0_f32, 1.5, 2.] {
            put(&mut b, x.to_bits());
        }
    } else {
        for x in IX {
            put(&mut b, *x);
        }
    }
    b
}

fn hex(b: &[u8]) -> String {
    let mut out = String::with_capacity(b.len() * 2);
    for x in b {
        write!(out, "{x:02x}").unwrap();
    }
    out
}
fn packet(m: &MeshData) -> Vec<u8> {
    let top = match m.topology() {
        Topology::TriangleList => 0_u32,
        Topology::LineList => 1_u32,
        Topology::PointList => 2_u32,
    };
    let mut b = Vec::new();
    for x in [top, m.vertices().len() as u32, m.indices().len() as u32] {
        b.extend(x.to_le_bytes());
    }
    for v in m.vertices() {
        for x in v.position.to_array() {
            b.extend(x.to_le_bytes());
        }
    }
    for &x in m.indices() {
        b.extend(x.to_le_bytes());
    }
    b
}
fn check(m: &MeshData, positions: &[[f32; 3]], indices: &[u32], top: Topology) {
    assert_eq!(m.topology(), top);
    assert_eq!(m.indices(), indices);
    let got: Vec<_> = m.vertices().iter().map(|v| v.position.to_array()).collect();
    assert_eq!(got, positions);
}
fn healthy(label: &str, wire: &[u8], pos: &[[f32; 3]], indices: &[u32], top: Topology) -> MeshData {
    let old = parse_ply(wire).unwrap();
    let m = parse_ply_with_limits(wire, PlyImportLimits::default()).unwrap();
    assert_eq!(m, old);
    check(&m, pos, indices, top);
    println!(
        "R91_PLY_HEALTHY case={label} wire={} packet={} legacy_equal=true",
        hex(wire),
        hex(&packet(&m))
    );
    m
}
fn denied(label: &str, wire: &[u8], error: &str, limits: PlyImportLimits) {
    let result = parse_ply_with_limits(wire, limits);
    assert_eq!(
        result.unwrap_err(),
        MeshFileError::Format(error.into()),
        "{label}"
    );
    println!(
        "R91_PLY_RETAINED_DENIAL case={label} wire={} error={}",
        hex(wire),
        hex(error.as_bytes())
    );
}
fn desired(
    label: &str,
    wire: &[u8],
    pos: &[[f32; 3]],
    indices: &[u32],
    top: Topology,
    error: &str,
) -> usize {
    // The historic route is never changed, even after bounded malformed input is denied.
    let legacy = parse_ply(wire).unwrap();
    check(&legacy, pos, indices, top);
    let (old, observed) = match parse_ply_with_limits(wire, PlyImportLimits::default()) {
        Ok(m) => {
            assert_eq!(m, legacy);
            check(&m, pos, indices, top);
            (true, hex(&packet(&m)))
        }
        Err(e) => {
            assert_eq!(e, MeshFileError::Format(error.into()), "{label}");
            (false, hex(error.as_bytes()))
        }
    };
    println!(
        "R91_PLY_DESIRED case={label} wire={} legacy_packet={} old={old} observed={observed}",
        hex(wire),
        hex(&packet(&legacy))
    );
    usize::from(old)
}

#[test]
fn r91_ply_connectivity_retained_routes_and_limits() {
    let tri = ascii(&TRI, "face", 1, "uchar", "int", "3 0 1 2\n");
    let t = Topology::TriangleList;
    healthy("clean-ascii", &tri, &TRI, IX, t);
    healthy("clean-le", &binary(false, false, false), &TRI, IX, t);
    healthy("clean-be", &binary(true, false, false), &TRI, IX, t);
    healthy(
        "integral-spelling",
        &ascii(&TRI, "face", 1, "uchar", "int", "3.0 -0.0 1e0 2.0\n"),
        &TRI,
        IX,
        t,
    );
    healthy(
        "signed-strip",
        &ascii(&TRI, "tristrips", 1, "uchar", "int", "7 0 1 2 -1 0 2 1\n"),
        &TRI,
        REV,
        t,
    );
    healthy(
        "strip-winding",
        &ascii(
            &QUAD,
            "tristrips",
            1,
            "uchar",
            "int",
            "10 0 1 2 3 -1 0 0 1 2 2\n",
        ),
        &QUAD,
        &[0, 1, 2, 1, 3, 2, 0, 2, 1],
        t,
    );
    healthy(
        "convex-quad",
        &ascii(&QUAD, "face", 1, "uchar", "int", "4 0 1 3 2\n"),
        &QUAD,
        &[0, 1, 3, 0, 3, 2],
        t,
    );
    let s = std::str::from_utf8(&tri).unwrap();
    let alias = s.replace("vertex_indices", "vertex_index");
    healthy("index-alias", alias.as_bytes(), &TRI, IX, t);
    let ignored = s
        .replace("end_header", "property list uchar float custom\nend_header")
        .replace("3 0 1 2\n", "3 0 1 2 2 .25 .75\n");
    healthy("unknown-list", ignored.as_bytes(), &TRI, IX, t);
    let edge = s
        .replace(
            "element face 1\nproperty list uchar int vertex_indices",
            "element edge 2\nproperty int vertex1\nproperty int vertex2",
        )
        .replace("3 0 1 2\n", "0 1\n1 2\n");
    healthy(
        "edge",
        edge.as_bytes(),
        &TRI,
        &[0, 1, 1, 2],
        Topology::LineList,
    );
    let point = s
        .replace(
            "element face 1\nproperty list uchar int vertex_indices\n",
            "",
        )
        .replace("3 0 1 2\n", "");
    healthy("point", point.as_bytes(), &TRI, IX, Topology::PointList);
    let color=s.replace("end_header","property list uchar float texcoord\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\nend_header").replace("3 0 1 2\n","3 0 1 2 6 0 0 1 0 0 1 255 0 0 128\n");
    let m = healthy("corner-uv-color", color.as_bytes(), &TRI, IX, t);
    assert_eq!(
        m.vertices().iter().map(|v| v.uv).collect::<Vec<_>>(),
        [[0., 1.], [1., 1.], [0., 0.]]
    );
    assert_eq!(m.colors().unwrap(), &[[1., 0., 0., 128.0 / 255.0]; 3]);
    let uv: Vec<_> = m
        .vertices()
        .iter()
        .flat_map(|v| v.uv.into_iter().flat_map(f32::to_le_bytes))
        .collect();
    let rgba: Vec<_> = m
        .colors()
        .unwrap()
        .iter()
        .flat_map(|c| c.iter().copied().flat_map(f32::to_le_bytes))
        .collect();
    println!(
        "R91_PLY_ATTRIBUTES case=corner-uv-color uv={} rgba={} legacy_equal=true",
        hex(&uv),
        hex(&rgba)
    );
    let p = PlyImportLimits::default();
    for (name, wire, error) in [
        (
            "range",
            ascii(&TRI, "face", 1, "uchar", "int", "3 0 1 3\n"),
            "a PLY face uses vertex 3, but the file has 3 before its faces",
        ),
        (
            "negative-face",
            ascii(&TRI, "face", 1, "uchar", "int", "3 0 -1 2\n"),
            "a PLY face uses vertex -1, but the file has 3 before its faces",
        ),
        (
            "negative-count",
            ascii(&TRI, "face", 1, "char", "int", "-1\n"),
            "a PLY list has -1 entries",
        ),
        (
            "truncated",
            ascii(&TRI, "face", 1, "uchar", "int", "3 0 1\n"),
            "the PLY file ends too early",
        ),
        (
            "corner-index",
            color.replace("3 0 1 2 6", "3 0 1.5 2 6").into_bytes(),
            "PLY face texcoord vertex index must be an integer of its declared type",
        ),
        (
            "edge-index",
            edge.replace("0 1\n1 2\n", "0 .5\n1 2\n").into_bytes(),
            "PLY edge endpoint must be a nonnegative integer of its declared type",
        ),
        (
            "face-color-index",
            s.replace(
                "end_header",
                "property uchar red\nproperty uchar green\nproperty uchar blue\nend_header",
            )
            .replace("3 0 1 2\n", "3 0 1.5 2 255 0 0\n")
            .into_bytes(),
            "PLY face-color vertex index must be an integer of its declared type",
        ),
    ] {
        denied(name, &wire, error, p);
    }
    let cap = PlyImportLimits {
        max_file_bytes: tri.len(),
        max_header_bytes: tri.windows(11).position(|w| w == b"end_header\n").unwrap() + 11,
        max_elements: 2,
        max_properties: 4,
        max_records: 4,
        max_source_vertices: 3,
        max_scalar_items: 13,
        max_indices: 3,
        max_output_vertices: 3,
        max_polygon_corners: 3,
    };
    assert_eq!(
        parse_ply_with_limits(&tri, cap).unwrap(),
        parse_ply(&tri).unwrap()
    );
    denied(
        "source-cap",
        &tri,
        "PLY source byte limit exceeded",
        PlyImportLimits {
            max_file_bytes: cap.max_file_bytes - 1,
            ..cap
        },
    );
    denied(
        "scalar-cap",
        &tri,
        "PLY scalar item limit exceeded",
        PlyImportLimits {
            max_scalar_items: 12,
            ..cap
        },
    );
    denied(
        "index-cap",
        &tri,
        "PLY index item limit exceeded",
        PlyImportLimits {
            max_indices: 2,
            ..cap
        },
    );
    denied(
        "corner-cap",
        &tri,
        "PLY polygon corner limit exceeded",
        PlyImportLimits {
            max_polygon_corners: 2,
            ..cap
        },
    );
}

#[test]
fn r91_ply_connectivity_selected_faces() {
    let t = Topology::TriangleList;
    let mut miss = 0;
    for (name, wire, error) in [
        (
            "face-fraction-index",
            ascii(&TRI, "face", 1, "uchar", "int", "3 0 1.5 2\n"),
            INDEX,
        ),
        (
            "face-fraction-count",
            ascii(&TRI, "face", 1, "uchar", "int", "3.5 0 1 2\n"),
            COUNT,
        ),
        (
            "face-float-count-declared",
            ascii(&TRI, "face", 1, "float", "int", "3 0 1 2\n"),
            COUNT,
        ),
        (
            "face-float-index-declared",
            ascii(&TRI, "face", 1, "uchar", "float", "3 0 1 2\n"),
            INDEX,
        ),
        ("face-le-float-count", binary(false, true, false), COUNT),
        ("face-le-float-index", binary(false, false, true), INDEX),
        ("face-be-float-count", binary(true, true, false), COUNT),
        ("face-be-float-index", binary(true, false, true), INDEX),
    ] {
        miss += desired(name, &wire, &TRI, IX, t, error);
    }
    let mut many = vec![TRI[2]; 129];
    many[0] = TRI[0];
    many[1] = TRI[1];
    miss += desired(
        "face-schar-index-domain",
        &ascii(&many, "face", 1, "uchar", "char", "3 0 1 128\n"),
        &many,
        &[0, 1, 128],
        t,
        INDEX,
    );
    miss += desired(
        "face-late-fraction-index",
        &ascii(&TRI, "face", 2, "uchar", "int", "3 0 1 2\n3 0 2.5 1\n"),
        &TRI,
        REV,
        t,
        INDEX,
    );
    println!("R91_PLY_TERMINAL group=face missing={miss} total=10");
    assert_eq!(miss, 0, "R91_PLY_CONNECTIVITY_REQUIRED face");
}

#[test]
fn r91_ply_connectivity_selected_strips() {
    let t = Topology::TriangleList;
    let mut miss = 0;
    for (name, wire, error) in [
        (
            "strip-uint-restart",
            ascii(&TRI, "tristrips", 1, "uchar", "uint", "7 0 1 2 -1 0 2 1\n"),
            INDEX,
        ),
        (
            "strip-fraction-index",
            ascii(&TRI, "tristrips", 1, "uchar", "int", "7 0 1.5 2 -1 0 2 1\n"),
            INDEX,
        ),
        (
            "strip-fraction-count",
            ascii(&TRI, "tristrips", 1, "uchar", "int", "7.5 0 1 2 -1 0 2 1\n"),
            COUNT,
        ),
    ] {
        miss += desired(name, &wire, &TRI, REV, t, error);
    }
    let row = format!("128{}\n", " 0".repeat(128));
    miss += desired(
        "strip-char-count-domain",
        &ascii(&TRI, "tristrips", 1, "char", "int", &row),
        &TRI,
        IX,
        Topology::PointList,
        COUNT,
    );
    println!("R91_PLY_TERMINAL group=strip missing={miss} total=4");
    assert_eq!(miss, 0, "R91_PLY_CONNECTIVITY_REQUIRED strip");
}
