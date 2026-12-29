//! Desired bounded native binary PCD writer. Historical source has no API.
use tria_geometry::to_pcd_bounded;
use tria_geometry::{MeshData, MeshFileError, MorphTarget, Topology, Vertex, parse_pcd};
use tria_math::Vec3;
mod r89_pcd_export_support;
use r89_pcd_export_support::*;

#[test]
fn r89_pcd_export_native_wire_roundtrip_and_lattice() {
    let colored = wire(&ROWS, true);
    let plain = wire(&ROWS, false);
    let comp = compressed();
    for (input, gold) in [(&colored, &colored), (&plain, &plain), (&comp, &colored)] {
        let m = parse_pcd(input).unwrap();
        let before = m.clone();
        let out = to_pcd_bounded(&m, gold.len()).unwrap();
        assert_eq!(&out, gold);
        assert_eq!(to_pcd_bounded(&m, CAP).unwrap(), out);
        let decoded = parse_pcd(&out).unwrap();
        compare(&m, &decoded);
        compare(&m, &before);
        let mut second = to_pcd_bounded(&m, CAP).unwrap();
        second.fill(0);
        assert_eq!(&out, gold);
        compare(&m, &before);
    }
    let lattice: Vec<_> = (0..256_u32)
        .map(|i| {
            (
                [i as f32, 0., 0.25],
                [0., 0., 1.],
                (i << 16) | ((255 - i) << 8) | ((53 * i) % 256),
            )
        })
        .collect();
    let bytes = wire(&lattice, true);
    let m = parse_pcd(&bytes).unwrap();
    assert_eq!(bytes.len(), 7357);
    assert_eq!(fnv(&bytes), 0xc4d932f6d3ae21d9);
    let out = to_pcd_bounded(&m, CAP).unwrap();
    assert_eq!(out, bytes);
    compare(&m, &parse_pcd(&out).unwrap());
    println!(
        "R89_PCD_EXPORT_CORE case=roundtrip colored={} plain={} lattice={} lattice_entries=256 source_unchanged=true owned=true complete_roundtrip=true",
        hex(&colored),
        hex(&plain),
        hex(&out)
    );
}
fn deny(m: &MeshData, cap: usize, want: &str) {
    let before = m.clone();
    assert_eq!(
        to_pcd_bounded(m, cap),
        Err(MeshFileError::Format(want.into()))
    );
    assert_eq!(m, &before);
}
#[test]
fn r89_pcd_export_native_typed_loss_and_caps() {
    let m = parse_pcd(&wire(&ROWS, true)).unwrap();
    let verts = m.vertices().to_vec();
    let mut cases = Vec::new();
    let topology = "PCD export requires identity-indexed nonempty points";
    let stream = "PCD export would omit an extra vertex stream";
    let uv = "PCD export requires bitwise zero primary UVs";
    let color = "PCD export requires opaque exactly representable sRGB8 colors";
    for ix in [vec![1, 0, 2, 3], vec![0, 0, 2, 3], vec![0, 1, 2], vec![]] {
        cases.push((MeshData::from_points(verts.clone(), ix).unwrap(), topology));
    }
    cases.push((
        MeshData::from_lines(verts.clone(), vec![0, 1]).unwrap(),
        topology,
    ));
    cases.push((
        MeshData::from_vertices(verts.clone(), vec![0, 1, 2]).unwrap(),
        topology,
    ));
    for v in [[0.25, 0.], [-0., 0.]] {
        let mut vs = verts.clone();
        vs[0].uv = v;
        cases.push((MeshData::from_points(vs, vec![0, 1, 2, 3]).unwrap(), uv));
    }
    for c in [
        [0.5, 0., 1., 1.],
        [-0., 0., 1., 1.],
        [-0.125, 0., 1., 1.],
        [1.25, 0., 1., 1.],
        [1., 0., 0., 0.5],
        [1., 0., 0., 1.25],
    ] {
        let mut v = m.clone();
        v.set_colors(Some(vec![c; 4])).unwrap();
        cases.push((v, color));
    }
    let mut v = m.clone();
    v.set_tangents(Some(vec![[1., 0., 0., 1.]; 4])).unwrap();
    cases.push((v, stream));
    let mut v = m.clone();
    v.set_uv1(Some(vec![[0.; 2]; 4])).unwrap();
    cases.push((v, stream));
    let mut v = m.clone();
    v.set_source_uv0(Some(vec![[0.; 2]; 4])).unwrap();
    cases.push((v, stream));
    let mut v = m.clone();
    v.set_joints(Some(vec![[0; 4]; 4])).unwrap();
    cases.push((v, stream));
    let mut v = m.clone();
    v.set_weights(Some(vec![[1., 0., 0., 0.]; 4])).unwrap();
    cases.push((v, stream));
    let mut v = m.clone();
    v.set_morph_targets(vec![MorphTarget {
        position_deltas: vec![[0.125, 0., 0.]; 4],
        ..Default::default()
    }])
    .unwrap();
    cases.push((v, stream));
    assert_eq!(cases.len(), 20);
    for (v, want) in &cases {
        deny(v, CAP, want);
    }
    let empty = MeshData::from_points(Vec::new(), Vec::new()).unwrap();
    deny(&empty, CAP, "PCD export requires 1 to 250000 stored points");
    deny(&m, 0, "PCD export exceeds maxBytes (0)");
    deny(&m, 296, "PCD export exceeds maxBytes (296)");
    deny(&m, CAP + 1, "PCD export maxBytes exceeds 8 MiB");
    let mut invalid = verts;
    invalid[0].position.x = f32::NAN;
    assert!(MeshData::from_points(invalid, vec![0, 1, 2, 3]).is_err());
    assert_eq!(m.topology(), Topology::PointList);
    assert_eq!(to_pcd_bounded(&m, 297).unwrap(), wire(&ROWS, true));
    println!(
        "R89_PCD_EXPORT_CORE case=denials lossy=20 empty=1 caps=3 nonfinite_constructor=true immutable=true"
    );
}
#[test]
fn r89_pcd_export_native_exact_250000_boundary() {
    let row = ([-0., 0., 0.25], [-0., 0., 1.], 0x0080ff);
    let mut expected = header(250000, true, "binary");
    let record = wire(&[row], true);
    let record = &record[record.len() - 28..];
    for _ in 0..250000 {
        expected.extend(record);
    }
    assert_eq!(expected.len(), 7_000_195);
    assert_eq!(fnv(&expected), 0x3651dc1c15e29344);
    let m = parse_pcd(&expected).unwrap();
    assert_eq!(m.vertices().len(), 250000);
    assert!(
        m.indices()
            .iter()
            .enumerate()
            .all(|(i, &v)| i == v as usize)
    );
    let out = to_pcd_bounded(&m, expected.len()).unwrap();
    assert_eq!(out, expected);
    assert_eq!(to_pcd_bounded(&m, CAP).unwrap(), out);
    deny(&m, out.len() - 1, "PCD export exceeds maxBytes (7000194)");
    let v = Vertex {
        position: Vec3::ZERO,
        normal: Vec3::Z,
        uv: [0.; 2],
    };
    let over = MeshData::from_points(vec![v; 250001], (0..250001_u32).collect()).unwrap();
    deny(&over, CAP, "PCD export requires 1 to 250000 stored points");
    println!(
        "R89_PCD_EXPORT_CORE case=boundary points=250000 over=250001 bytes=7000195 one_under=7000194 fnv={:016x} whole_wire_exact=true",
        fnv(&out)
    );
}
