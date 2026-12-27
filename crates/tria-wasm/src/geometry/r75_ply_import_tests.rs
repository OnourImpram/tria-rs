//! Desired bounded raw ordinary PLY adoption, separate old compile-absence declaration.
use super::r75_ply_controls::*;
use super::*;
use tria::geometry::parse_ply;

const CAP: usize = 8 * 1024 * 1024;
fn import(e: &mut TriaEngine, b: &[u8]) -> Result<u32> {
    e.import_ply(b)
}
#[test]
fn r75_ply_raw_formats_ownership_and_full_cpu() {
    let mut e = owner();
    let initial = state(&e);
    let mut ids = Vec::new();
    for enc in ["ascii", "le", "be"] {
        for (name, mode) in modes() {
            let mut bytes = wire(enc, name, true);
            let id = import(&mut e, &bytes).unwrap();
            assert!(!e.geometries.get(id).unwrap().smooth);
            analytic(&mesh(&e, id), mode);
            assert_eq!(mesh(&e, id).as_ref(), &parse_ply(&bytes).unwrap());
            bytes.fill(0);
            analytic(&mesh(&e, id), mode);
            ids.push(id);
        }
    }
    let seam = import(&mut e, SEAM).unwrap();
    analytic_seam(&mesh(&e, seam));
    let after = state(&e);
    assert_eq!(
        (after.0[0], after.0[1]),
        (initial.0[0] + 10, initial.0[1] + 10)
    );
    assert_eq!(&after.0[2..], &initial.0[2..]);
    assert_eq!(after.1, initial.1);
    let first = ids[0];
    let peer = ids[3];
    assert_ne!(
        e.geometries.get(first).unwrap().handle,
        e.geometries.get(peer).unwrap().handle
    );
    let n = bind(&mut e, first, "triangle");
    let material = e.node_materials(n).unwrap()[0];
    let expected = frame(&mut e);
    let mut reference = owner();
    let id = literal(&mut reference, "triangles", Topology::TriangleList);
    bind(&mut reference, id, "triangle");
    assert_eq!(frame(&mut reference), expected);
    let glb = e.export_scene_glb(false).unwrap();
    assert_eq!(reference.export_scene_glb(false).unwrap(), glb);
    let original = mesh(&e, first);
    let updated = POS
        .into_iter()
        .flat_map(|p| [p[0] + 0.125, p[1], p[2]])
        .collect();
    e.update_geometry(
        peer,
        Some(updated),
        None,
        None,
        None,
        None,
        None,
        None,
        None,
    )
    .unwrap();
    assert_ne!(mesh(&e, peer).vertices(), original.vertices());
    assert_eq!(mesh(&e, peer).colors(), Some(RGBA.as_slice()));
    assert_eq!(frame(&mut e), expected);
    assert!(e.remove_geometry(first).is_err());
    e.remove_node(n).unwrap();
    e.remove_material(material).unwrap();
    for id in ids.into_iter().chain([seam]) {
        e.remove_geometry(id).unwrap();
    }
    assert_eq!(state(&e).0, initial.0);
    println!(
        "R75_PLY_NATIVE corrected=adoption forms=10 owned=true independent=true full_cpu=true glb=true rgba={:016x} depth_count={} glb_bytes={}",
        fnv(&expected.0),
        expected.1.iter().filter(|&&z| z < 1.).count(),
        glb.len()
    );
}
fn capped_headers() -> Vec<(Vec<u8>, &'static str)> {
    let start = "ply\nformat ascii 1.0\n";
    let xyz = "property float x\nproperty float y\nproperty float z\n";
    let mut out=vec![
        (format!("{start}element vertex 250001\n{xyz}end_header\n").into_bytes(),"source vertex"),
        (format!("{start}element vertex 3\n{xyz}element junk 1000000\nproperty uchar x\nend_header\n").into_bytes(),"record"),
        (format!("{start}element vertex 3\n{xyz}element edge 375001\nproperty int vertex1\nproperty int vertex2\nend_header\n").into_bytes(),"index"),
        (format!("{start}comment {}\nelement vertex 1\n{xyz}end_header\n"," ".repeat(65536)).into_bytes(),"header"),
    ];
    let mut elements = format!("{start}element vertex 1\n{xyz}");
    for i in 0..64 {
        elements.push_str(&format!("element element{i} 0\nproperty uchar p\n"));
    }
    elements.push_str("end_header\n");
    out.push((elements.into_bytes(), "element"));
    let mut fields = format!("{start}element vertex 1\n{xyz}");
    for i in 0..510 {
        fields.push_str(&format!("property uchar p{i}\n"));
    }
    fields.push_str("end_header\n");
    out.push((fields.into_bytes(), "propert"));
    let poly = format!(
        "{start}element vertex 3\n{xyz}element face 1\nproperty list uint int vertex_indices\nend_header\n0 0 0\n1 0 0\n0 1 0\n1025\n"
    );
    out.push((poly.into_bytes(), "polygon corner"));
    out
}
#[test]
fn r75_ply_raw_caps_and_atomic_denials() {
    let mut e = owner();
    let id = literal(&mut e, "triangles", Topology::TriangleList);
    let before = state(&e);
    let old = mesh(&e, id);
    for b in bad_files() {
        assert!(import(&mut e, &b).is_err());
        assert_eq!(state(&e), before);
        assert_eq!(mesh(&e, id).as_ref(), old.as_ref());
    }
    for (b, kind) in capped_headers() {
        let err = import(&mut e, &b).unwrap_err().0.to_ascii_lowercase();
        assert!(
            err.contains("ply") && err.contains(kind) && err.contains("limit"),
            "cap={kind} error={err}"
        );
        assert_eq!(state(&e), before);
    }
    let mut data = wire("ascii", "triangles", true);
    data.resize(CAP, b' ');
    let exact = import(&mut e, &data).unwrap();
    assert_eq!(exact, id + 1);
    analytic(&mesh(&e, exact), Topology::TriangleList);
    let admitted = state(&e);
    data.push(b' ');
    let error = import(&mut e, &data).unwrap_err().0.to_ascii_lowercase();
    assert!(error.contains("ply") && error.contains("source") && error.contains("limit"));
    assert_eq!(state(&e), admitted);
    let next = import(&mut e, &wire("be", "lines", true)).unwrap();
    assert_eq!(next, exact + 1);
    analytic(&mesh(&e, next), Topology::LineList);
    e.remove_geometry(next).unwrap();
    e.remove_geometry(exact).unwrap();
    assert_eq!(state(&e), before);
    println!(
        "R75_PLY_NATIVE corrected=denials malformed=5 early_caps=7 bytes_exact=8388608 one_over=true atomic=true no_id_consumed=true"
    );
}
