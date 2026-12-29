//! Real existing PLY edge import and old exporter refusal, all immutable.
mod r94_ply_edge_export_support;
use r94_ply_edge_export_support::*;
use tria_geometry::{
    MeshData, MeshError, MeshFileError, parse_ply, to_obj, to_ply, to_ply_bounded, to_stl,
};

#[test]
fn r94_ply_edges_native_existing_import_and_export_controls() {
    let plain = wire(false, false);
    let colored = wire(true, false);
    let edited = wire(true, true);
    assert_eq!((plain.len(), colored.len(), edited.len()), (478, 639, 639));
    assert_eq!(
        (fnv(&plain), fnv(&colored), fnv(&edited)),
        (0xc990cd27b9f94dde, 0x5fd763f5bb7dc379, 0x47221637b6ada129)
    );
    for (b, c) in [(&plain, false), (&colored, true)] {
        let m = reopen(b);
        check(&m, c, false);
        let manual = direct(c);
        assert_eq!(m, manual);
        check(&parse_ply(b).unwrap(), c, false);
        let before = m.clone();
        assert_eq!(to_ply(&m), Err(MeshError::InvalidIndexCount));
        assert_eq!(to_stl(&m), Err(MeshError::InvalidIndexCount));
        assert_eq!(
            to_ply_bounded(&m, CAP),
            Err(MeshFileError::Format(
                "PLY export requires nonempty triangles or identity-indexed points".into()
            ))
        );
        let obj = to_obj(&m).unwrap();
        assert_eq!(
            obj.lines()
                .filter(|l| l.starts_with("l "))
                .collect::<Vec<_>>(),
            [
                "l 2/2 1/1",
                "l 1/1 2/2",
                "l 4/4 3/3",
                "l 4/4 3/3",
                "l 3/3 3/3"
            ]
        );
        assert_eq!(m, before);
    }
    check(&reopen(&edited), true, true);
    let m = direct(false);
    let points = MeshData::from_points(m.vertices().to_vec(), vec![0, 1, 2, 3, 4]).unwrap();
    let tri = MeshData::from_vertices(m.vertices().to_vec(), vec![0, 1, 2]).unwrap();
    for q in [&points, &tri] {
        let legacy = to_ply(q).unwrap();
        assert_eq!(to_ply_bounded(q, CAP).unwrap(), legacy);
        assert_eq!(reopen(&legacy).indices(), q.indices());
    }
    println!(
        "R94_PLY_EDGES_CORE case=healthy plain={} colored={} edited={} legacy_denials=true ordered_obj=true point_triangle_retained=true",
        hex(&plain),
        hex(&colored),
        hex(&edited)
    );
}
