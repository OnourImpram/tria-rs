// Independent frozen authored bytes, not product-generated.
use std::fmt::Write as _;
pub(super) const CAP: usize = 8 * 1024 * 1024;
pub(super) const POS: [[f32; 3]; 5] = [
    [-1., 0., 0.5],
    [1., -0.0, 0.25],
    [-1., 0., 0.5],
    [0.25, 0.75, -0.5],
    [0.5, -0.5, 0.125],
];
pub(super) const ONE: &[u8] = b"0 0 -0\n";
pub(super) const ERR_LINE: &str = "XYZ physical line exceeds 4096 bytes";
pub(super) const ERR_POINTS: &str = "XYZ requires 1 to 250000 points";
pub(super) const ERR_BYTES: &str = "XYZ source byte limit exceeded";
pub(super) const CASES: [(&str, &str, &str); 3] = [
    (
        "plain",
        "200923206f7264696e617279206c6f63616c20636c6f75640d0a20090d0a202d3120302035652d310d0a2b31202d2e30202e323509200a2d31203020302e350a2e3235202b2e3735202d2e350d0a2b2e35202d35652d3120312e3235652d31",
        "2320547269612e72730a56455253494f4e202e370a4649454c445320782079207a206e6f726d616c5f78206e6f726d616c5f79206e6f726d616c5f7a0a53495a452034203420342034203420340a545950452046204620462046204620460a434f554e542031203120312031203120310a574944544820350a48454947485420310a56494557504f494e5420302030203020312030203020300a504f494e545320350a444154412062696e6172790a000080bf000000000000003f0000000000000000000000000000803f000000800000803e000000000000000000000000000080bf000000000000003f0000000000000000000000000000803e0000403f000000bf0000000000000000000000000000003f000000bf0000003e000000000000000000000000",
    ),
    (
        "endpoints",
        "200923206f7264696e617279206c6f63616c20636c6f75640d0a20090d0a202d3120302035652d312032353520303030203030300d0a2b31202d2e30202e3235203020323535203009200a2d31203020302e3520302030203235350a2e3235202b2e3735202d2e35203235352032353520300d0a2b2e35202d35652d3120312e3235652d3120323535203020323535",
        "2320547269612e72730a56455253494f4e202e370a4649454c445320782079207a206e6f726d616c5f78206e6f726d616c5f79206e6f726d616c5f7a207267620a53495a4520342034203420342034203420340a5459504520462046204620462046204620550a434f554e5420312031203120312031203120310a574944544820350a48454947485420310a56494557504f494e5420302030203020312030203020300a504f494e545320350a444154412062696e6172790a000080bf000000000000003f0000000000000000000000000000ff000000803f000000800000803e00000000000000000000000000ff0000000080bf000000000000003f000000000000000000000000ff0000000000803e0000403f000000bf00000000000000000000000000ffff000000003f000000bf0000003e000000000000000000000000ff00ff00",
    ),
    (
        "midtones",
        "200923206f7264696e617279206c6f63616c20636c6f75640d0a20090d0a202d3120302035652d312030313220303634203132380d0a2b31202d2e30202e3235203120372032353009200a2d31203020302e352030203235352033320a2e3235202b2e3735202d2e3520313030203230302033330d0a2b2e35202d35652d3120312e3235652d31203137203235352030",
        "2320547269612e72730a56455253494f4e202e370a4649454c445320782079207a206e6f726d616c5f78206e6f726d616c5f79206e6f726d616c5f7a207267620a53495a4520342034203420342034203420340a5459504520462046204620462046204620550a434f554e5420312031203120312031203120310a574944544820350a48454947485420310a56494557504f494e5420302030203020312030203020300a504f494e545320350a444154412062696e6172790a000080bf000000000000003f00000000000000000000000080400c000000803f000000800000803e000000000000000000000000fa070100000080bf000000000000003f00000000000000000000000020ff00000000803e0000403f000000bf00000000000000000000000021c864000000003f000000bf0000003e00000000000000000000000000ff1100",
    ),
];
pub(super) const PLAIN_PACKET: &str = "0100000002000000050000000500000000000000000080bf000000000000003f0000803f000000800000803e000080bf000000000000003f0000803e0000403f000000bf0000003f000000bf0000003e000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000001000000020000000300000004000000";
pub(super) const END_PACKET: &str = "0100000002000000050000000500000004000000000080bf000000000000003f0000803f000000800000803e000080bf000000000000003f0000803e0000403f000000bf0000003f000000bf0000003e000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000803f00000000000000000000803f000000000000803f000000000000803f00000000000000000000803f0000803f0000803f0000803f000000000000803f0000803f000000000000803f0000803f0000000001000000020000000300000004000000";
pub(super) const PLY: &str = "706c790a666f726d617420617363696920312e300a656c656d656e742076657274657820350a70726f706572747920666c6f617420780a70726f706572747920666c6f617420790a70726f706572747920666c6f6174207a0a656e645f6865616465720a2d3120302035652d310a2b31202d2e30202e32350a2d31203020302e350a2e3235202b2e3735202d2e350a2b2e35202d35652d3120312e3235652d310a";
pub(super) const DENIALS: [(&str, &str, &str); 36] = [
    ("empty", "", "XYZ requires 1 to 250000 points"),
    (
        "comments",
        "20092320636f6d6d656e740d0a090a",
        "XYZ requires 1 to 250000 points",
    ),
    (
        "bare-cr",
        "30203020300d3120302030",
        "XYZ input must be ASCII text with LF or CRLF",
    ),
    (
        "final-cr",
        "30203020300d",
        "XYZ input must be ASCII text with LF or CRLF",
    ),
    (
        "comment-cr",
        "2320610d620a3020302030",
        "XYZ input must be ASCII text with LF or CRLF",
    ),
    (
        "bom",
        "efbbbf3020302030",
        "XYZ input must be ASCII text with LF or CRLF",
    ),
    (
        "nul",
        "3020302000",
        "XYZ input must be ASCII text with LF or CRLF",
    ),
    (
        "comment-nul",
        "232078000a3020302030",
        "XYZ input must be ASCII text with LF or CRLF",
    ),
    (
        "formfeed",
        "300c302030",
        "XYZ input must be ASCII text with LF or CRLF",
    ),
    (
        "vertical-tab",
        "300b302030",
        "XYZ input must be ASCII text with LF or CRLF",
    ),
    (
        "delete",
        "2320787f0a3020302030",
        "XYZ input must be ASCII text with LF or CRLF",
    ),
    (
        "utf8-comment",
        "2320c3a90a3020302030",
        "XYZ input must be ASCII text with LF or CRLF",
    ),
    (
        "invalid-utf8",
        "30203020ff",
        "XYZ input must be ASCII text with LF or CRLF",
    ),
    (
        "short",
        "302030",
        "XYZ requires uniform rows of 3 or 6 fields",
    ),
    (
        "extra",
        "30203020302031",
        "XYZ requires uniform rows of 3 or 6 fields",
    ),
    (
        "alpha",
        "30203020302031203220332034",
        "XYZ requires uniform rows of 3 or 6 fields",
    ),
    (
        "mixed-forward",
        "30203020300a3120322033203020302030",
        "XYZ requires uniform rows of 3 or 6 fields",
    ),
    (
        "mixed-reverse",
        "30203020302030203020300a3120322033",
        "XYZ requires uniform rows of 3 or 6 fields",
    ),
    (
        "inline",
        "30203020302023207461696c",
        "XYZ requires uniform rows of 3 or 6 fields",
    ),
    (
        "header",
        "58595a5247420a3020302030",
        "XYZ requires uniform rows of 3 or 6 fields",
    ),
    (
        "nan",
        "4e614e20302030",
        "XYZ position must be a finite decimal f32",
    ),
    (
        "inf",
        "3020696e662030",
        "XYZ position must be a finite decimal f32",
    ),
    (
        "overflow",
        "302030203165393939",
        "XYZ position must be a finite decimal f32",
    ),
    (
        "hex",
        "30783120302030",
        "XYZ position must be a finite decimal f32",
    ),
    (
        "underscore",
        "315f3020302030",
        "XYZ position must be a finite decimal f32",
    ),
    (
        "exponent",
        "31652b20302030",
        "XYZ position must be a finite decimal f32",
    ),
    (
        "comma",
        "312c3020302030",
        "XYZ position must be a finite decimal f32",
    ),
    (
        "dot",
        "2e20302030",
        "XYZ position must be a finite decimal f32",
    ),
    (
        "late",
        "30203020300a31203120310a2120302030",
        "XYZ position must be a finite decimal f32",
    ),
    (
        "rgb-negative",
        "3020302030202d3120302030",
        "XYZ RGB must be unsigned decimal bytes",
    ),
    (
        "rgb-plus",
        "3020302030202b3120302030",
        "XYZ RGB must be unsigned decimal bytes",
    ),
    (
        "rgb-fraction",
        "302030203020312e3020302030",
        "XYZ RGB must be unsigned decimal bytes",
    ),
    (
        "rgb-exp",
        "30203020302031653120302030",
        "XYZ RGB must be unsigned decimal bytes",
    ),
    (
        "rgb-over",
        "30203020302032353620302030",
        "XYZ RGB must be unsigned decimal bytes",
    ),
    (
        "rgb-malformed",
        "30203020302030307820302030",
        "XYZ RGB must be unsigned decimal bytes",
    ),
    (
        "rgb-huge",
        "302030203020393939393939393939393939393939393939393920302030",
        "XYZ RGB must be unsigned decimal bytes",
    ),
];
pub(super) const LIMITS: [(&str, usize, u64); 10] = [
    ("singleton", 7, 0x3391ef249527c986),
    ("comment4096", 4105, 0xe4da323d5417b71a),
    ("comment4097", 4106, 0xaffaf39f7333e9c6),
    ("data4096", 4096, 0x445fbeebfa9134e8),
    ("data4097", 4097, 0xbfe632fac4bcafd8),
    ("250000", 1750000, 0x78d72a3114b563f5),
    ("250001", 1750007, 0xdda3b343f21847d6),
    ("8388607", 8388607, 0xc6329e9d02457470),
    ("8388608", 8388608, 0x0d778ccadc042998),
    ("8388609", 8388609, 0xe64e1cb3db1327a0),
];
use tria::geometry::{MeshData, Topology, parse_pcd, to_pcd_bounded};

pub(super) fn unhex(s: &str) -> Vec<u8> {
    let (pairs, rem) = s.as_bytes().as_chunks::<2>();
    assert!(rem.is_empty());
    pairs
        .iter()
        .map(|b| u8::from_str_radix(std::str::from_utf8(b).unwrap(), 16).unwrap())
        .collect()
}
pub(super) fn hex(bytes: &[u8]) -> String {
    let mut s = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        write!(s, "{b:02x}").unwrap();
    }
    s
}
pub(super) fn fnv(bytes: &[u8]) -> u64 {
    bytes.iter().fold(0xcbf29ce484222325, |h, &b| {
        (h ^ u64::from(b)).wrapping_mul(0x100000001b3)
    })
}
pub(super) fn packet(mesh: &MeshData) -> Vec<u8> {
    let n = mesh.vertices().len() as u32;
    assert_eq!(mesh.topology(), Topology::PointList);
    assert_eq!(mesh.indices().len(), n as usize);
    assert!(
        mesh.indices()
            .iter()
            .enumerate()
            .all(|(i, &value)| value as usize == i)
    );
    assert!(mesh.tangents().is_none() && mesh.uv1().is_none() && mesh.source_uv0().is_none());
    assert!(mesh.joints().is_none() && mesh.weights().is_none() && mesh.morph_targets().is_empty());
    let mut out = Vec::new();
    for n in [1_u32, 2, n, n, if mesh.colors().is_some() { 4 } else { 0 }] {
        out.extend(n.to_le_bytes());
    }
    for v in mesh.vertices() {
        out.extend(v.position.to_array().into_iter().flat_map(f32::to_le_bytes));
    }
    for v in mesh.vertices() {
        out.extend(v.normal.to_array().into_iter().flat_map(f32::to_le_bytes));
    }
    for v in mesh.vertices() {
        out.extend(v.uv.into_iter().flat_map(f32::to_le_bytes));
    }
    if let Some(colors) = mesh.colors() {
        out.extend(colors.iter().flatten().copied().flat_map(f32::to_le_bytes));
    }
    out.extend(mesh.indices().iter().copied().flat_map(u32::to_le_bytes));
    out
}
pub(super) fn check(
    mesh: &MeshData,
    reference: &MeshData,
    tag: &str,
    expected_pcd: &[u8],
) -> Vec<u8> {
    assert_eq!(mesh.vertices().len(), 5);
    for (i, v) in mesh.vertices().iter().enumerate() {
        assert_eq!(
            v.position.to_array().map(f32::to_bits),
            POS[i].map(f32::to_bits)
        );
        assert_eq!(v.normal.to_array().map(f32::to_bits), [0; 3]);
        assert_eq!(v.uv.map(f32::to_bits), [0; 2]);
    }
    assert_eq!(mesh.colors().is_some(), tag != "plain");
    if let Some(c) = mesh.colors() {
        assert_eq!(c.len(), 5);
        assert!(c.iter().all(|v| v[3].to_bits() == 1_f32.to_bits()));
    }
    let result = packet(mesh);
    assert_eq!(result, packet(reference));
    if tag == "plain" {
        assert_eq!(result, unhex(PLAIN_PACKET));
    }
    if tag == "endpoints" {
        assert_eq!(result, unhex(END_PACKET));
    }
    assert_eq!(
        to_pcd_bounded(mesh, expected_pcd.len()).unwrap(),
        expected_pcd
    );
    assert_eq!(packet(&parse_pcd(expected_pcd).unwrap()), result);
    result
}
pub(super) fn padding(n: usize) -> Vec<u8> {
    let mut b = Vec::with_capacity(n);
    b.extend_from_slice(ONE);
    while n - b.len() >= 4097 {
        b.push(b'#');
        b.extend(std::iter::repeat_n(b'x', 4095));
        b.push(b'\n');
    }
    let r = n - b.len();
    if r > 0 {
        b.push(b'#');
        b.extend(std::iter::repeat_n(b'x', r - 1));
    }
    assert_eq!(b.len(), n);
    b
}
pub(super) fn line(n: usize, comment: bool) -> Vec<u8> {
    if comment {
        let mut b = vec![b'#'];
        b.extend(std::iter::repeat_n(b'x', n - 1));
        b.extend_from_slice(b"\r\n");
        b.extend_from_slice(ONE);
        b
    } else {
        let mut b = b"0 0 -0".to_vec();
        b.resize(n, b' ');
        b
    }
}
pub(super) fn point_bound(mesh: &MeshData, n: usize) {
    assert_eq!(mesh.topology(), Topology::PointList);
    assert_eq!(mesh.vertices().len(), n);
    assert_eq!(mesh.indices().len(), n);
    assert!(mesh.colors().is_none());
    assert!(
        mesh.uv1().is_none()
            && mesh.source_uv0().is_none()
            && mesh.tangents().is_none()
            && mesh.joints().is_none()
            && mesh.weights().is_none()
            && mesh.morph_targets().is_empty()
    );
    for (i, (v, &idx)) in mesh.vertices().iter().zip(mesh.indices()).enumerate() {
        assert_eq!(idx as usize, i);
        assert_eq!(v.position.to_array().map(f32::to_bits), [0, 0, 0x80000000]);
        assert_eq!(v.normal.to_array().map(f32::to_bits), [0; 3]);
        assert_eq!(v.uv.map(f32::to_bits), [0; 2]);
    }
}
pub(super) fn bound_input(name: &str) -> (Vec<u8>, usize, Option<&'static str>) {
    match name {
        "singleton" => (ONE.to_vec(), 1, None),
        "comment4096" => (line(4096, true), 1, None),
        "comment4097" => (line(4097, true), 0, Some(ERR_LINE)),
        "data4096" => (line(4096, false), 1, None),
        "data4097" => (line(4097, false), 0, Some(ERR_LINE)),
        "250000" => (ONE.repeat(250000), 250000, None),
        "250001" => (ONE.repeat(250001), 0, Some(ERR_POINTS)),
        "8388607" => (padding(CAP - 1), 1, None),
        "8388608" => (padding(CAP), 1, None),
        "8388609" => (padding(CAP + 1), 0, Some(ERR_BYTES)),
        _ => panic!("unexpected frozen bound input"),
    }
}

use super::TriaEngine;
use super::r82_pcd_import_controls::{allocation, frame, owner, state};

pub(super) fn bind(e: &mut TriaEngine, id: u32) {
    let m = e.set_material(None, "unlit", &[1.]).unwrap();
    e.add_node(
        "ordinary XYZ",
        None,
        Some(id),
        Some(m),
        &[0., 0., 0., 0., 0., 0., 1., 1., 1., 1.],
        true,
    )
    .unwrap();
}
pub(super) fn reference(e: &mut TriaEngine, tag: &str, pcd: &str) -> u32 {
    let b = unhex(pcd);
    let id = e.import_pcd(&b).unwrap();
    let p = check(&allocation(e, id), &parse_pcd(&b).unwrap(), tag, &b);
    assert_eq!(e.geometry_attributes_snapshot(id, 2048).unwrap(), p);
    assert_eq!(e.export_geometry_pcd(id, CAP as u32).unwrap(), b);
    id
}
#[test]
fn r95_xyz_raw_existing_pcd_ply_controls() {
    let mut e = owner();
    let mut packets = Vec::new();
    for (tag, _, pcd) in CASES {
        let id = reference(&mut e, tag, pcd);
        let p = e.geometry_attributes_snapshot(id, 2048).unwrap();
        packets.push(format!("{tag}:{}", hex(&p)));
        e.remove_geometry(id).unwrap();
    }
    let p = e.import_ply(&unhex(PLY)).unwrap();
    assert_eq!(
        e.geometry_attributes_snapshot(p, 2048).unwrap(),
        unhex(PLAIN_PACKET)
    );
    e.remove_geometry(p).unwrap();
    let mut e = owner();
    let id = reference(&mut e, "endpoints", CASES[1].2);
    let clone = e.clone_geometry(id).unwrap();
    e.update_geometry_positions_range(clone, 0, &[-0.5, 0., 0.5], 2048)
        .unwrap();
    assert_eq!(
        e.geometry_attributes_snapshot(id, 2048).unwrap(),
        unhex(END_PACKET)
    );
    e.remove_geometry(clone).unwrap();
    bind(&mut e, id);
    let image = frame(&mut e);
    let before = state(&e);
    let glb = e.export_scene_glb(false).unwrap();
    assert!(e.import_pcd(b"bad").is_err());
    assert!(e.import_ply(b"bad").is_err());
    assert_eq!(state(&e), before);
    let depth = image
        .1
        .iter()
        .flat_map(|v| v.to_le_bytes())
        .collect::<Vec<_>>();
    println!(
        "R95_XYZ_RAW case=healthy packets={} frame={} depth={} glb={} retained=true",
        packets.join("|"),
        hex(&image.0),
        hex(&depth),
        hex(&glb)
    );
}
