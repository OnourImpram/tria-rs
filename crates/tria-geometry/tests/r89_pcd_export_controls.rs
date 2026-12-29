//! Existing parser and other file exports: independent healthy old controls.
mod r89_pcd_export_support;
use r89_pcd_export_support::*;
use tria_geometry::{
    MeshData, parse_pcd, parse_ply, parse_stl, to_obj, to_obj_bounded, to_ply, to_ply_bounded,
    to_stl, to_stl_bounded,
};

#[test]
fn r89_pcd_export_native_existing_import_wire() {
    let colored = wire(&ROWS, true);
    let plain = wire(&ROWS, false);
    let comp = compressed();
    assert_eq!((colored.len(), plain.len(), comp.len()), (297, 271, 320));
    assert_eq!(fnv(&colored), 0x11a42d9f43ee19a3);
    assert_eq!(fnv(&plain), 0x5d0444e6481c979f);
    let a = parse_pcd(&colored).unwrap();
    let b = parse_pcd(&comp).unwrap();
    let c = parse_pcd(&plain).unwrap();
    compare(&a, &b);
    assert_eq!(a.indices(), &[0, 1, 2, 3]);
    assert_eq!(c.indices(), a.indices());
    assert!(c.colors().is_none());
    assert!(a.colors().is_some());
    for (i, (p, n, rgb)) in ROWS.into_iter().enumerate() {
        let v = a.vertices()[i];
        assert_eq!(v.position.to_array().map(f32::to_bits), p.map(f32::to_bits));
        assert_eq!(v.normal.to_array().map(f32::to_bits), n.map(f32::to_bits));
        assert_eq!(v.uv.map(f32::to_bits), [0; 2]);
        assert_eq!(c.vertices()[i], v);
        for (j, shift) in [16, 8, 0].into_iter().enumerate() {
            let s = f64::from((rgb >> shift) & 255) / 255.;
            let want = if s <= 0.04045 {
                s / 12.92
            } else {
                ((s + 0.055) / 1.055).powf(2.4)
            };
            assert!((f64::from(a.colors().unwrap()[i][j]) - want).abs() < 1e-6);
        }
        assert_eq!(a.colors().unwrap()[i][3], 1.);
    }
    println!(
        "R89_PCD_EXPORT_CORE case=healthy-pcd colored={} plain={} compressed={} exact_order=true authored_normals=true rgb_lattice=true",
        hex(&colored),
        hex(&plain),
        hex(&comp)
    );
}
#[test]
fn r89_pcd_export_native_existing_mesh_exports() {
    let m = MeshData::cuboid(1., 2., 3.).unwrap();
    let ply = to_ply_bounded(&m, CAP).unwrap();
    let stl = to_stl_bounded(&m, CAP).unwrap();
    let obj = to_obj_bounded(&m, CAP).unwrap();
    assert_eq!(ply, to_ply(&m).unwrap());
    assert_eq!(stl, to_stl(&m).unwrap());
    assert_eq!(obj, to_obj(&m).unwrap().into_bytes());
    for b in [parse_stl(&stl).unwrap(), parse_ply(&ply).unwrap()] {
        assert_eq!(b.triangle_count(), 12);
        assert_eq!(b.bounds(), m.bounds());
    }
    println!(
        "R89_PCD_EXPORT_CORE case=healthy-mesh ply={} stl={} obj={} roundtrip=true",
        hex(&ply),
        hex(&stl),
        hex(&obj)
    );
}
