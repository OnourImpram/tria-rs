//! New additive raw local export. The old projection removes only this declaration.
use super::r77_ply_export_controls::*;
use super::*;
use std::sync::Arc;
use tria::geometry::{MorphTarget, to_ply};

fn export(e: &TriaEngine, id: u32, cap: u32) -> Result<Vec<u8>> {
    e.export_geometry_ply(id, cap)
}

#[test]
fn r77_ply_export_native_owned_exact_local_and_range() {
    let mut e = owner();
    let g = create(&mut e, "triangles", &TRI, None);
    let p = create(&mut e, "points", &TRI, None);
    let c = create(&mut e, "triangles", &TRI, Some(RGBA));
    let other = create(&mut e, "triangles", &TRI, Some(COLOR_OTHER));
    let triangle = literal_file(false, false);
    let point = literal_file(true, false);
    let first = export(&e, g, CAP).unwrap();
    assert_eq!(first, triangle);
    bind(&mut e, g, 0.125);
    let rendered = frame(&mut e);
    let before = state(&e);
    let glb = e.export_scene_glb(false).unwrap();
    let old = allocation(&e, g);
    for (id, bytes) in [(g, &triangle), (p, &point)] {
        let exact = u32::try_from(bytes.len()).unwrap();
        assert_eq!(export(&e, id, exact).unwrap(), *bytes);
        assert!(export(&e, id, exact - 1).is_err());
        assert_eq!(export(&e, id, CAP).unwrap(), *bytes);
    }
    let colored = export(&e, c, 512).unwrap();
    let nonendpoint = export(&e, other, 512).unwrap();
    for (id, bytes, colors) in [(c, &colored, RGBA), (other, &nonendpoint, COLOR_OTHER)] {
        assert_eq!(to_ply(&allocation(&e, id)).unwrap(), *bytes);
        check_color_file(bytes, colors);
        assert!(export(&e, id, 511).is_err());
    }
    let mut owned = export(&e, g, CAP).unwrap();
    owned.fill(0);
    assert_eq!(export(&e, g, CAP).unwrap(), triangle);
    assert!(Arc::ptr_eq(&old, &allocation(&e, g)));
    assert_eq!(state(&e), before);
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    assert_eq!(frame(&mut e), rendered);
    let imported = e.import_ply(&triangle).unwrap();
    assert_eq!(imported, other + 1);
    assert_eq!(export(&e, imported, CAP).unwrap(), triangle);
    e.remove_geometry(imported).unwrap();
    for (file, expected) in [(&colored, RGBA), (&nonendpoint, COLOR_OTHER)] {
        let id = e.import_ply(file).unwrap();
        let round = allocation(&e, id);
        assert_eq!(round.vertices(), old.vertices());
        assert_eq!(round.indices(), TRI);
        for (row, want) in round.colors().unwrap().iter().zip(expected) {
            for (actual, reference) in row[..3].iter().zip(&want[..3]) {
                assert!((actual - reference).abs() <= 0.000_002);
            }
            assert_eq!(row[3], want[3]);
        }
        e.remove_geometry(id).unwrap();
    }
    let copy = e.clone_geometry(g).unwrap();
    edit(&mut e, g);
    assert_eq!(export(&e, g, CAP).unwrap(), literal_file(false, true));
    assert_eq!(export(&e, copy, CAP).unwrap(), triangle);
    assert_eq!(first, triangle);
    e.remove_geometry(copy).unwrap();
    assert_eq!(first, triangle);
    println!(
        "R77_PLY_EXPORT_NATIVE corrected=owned tri={} point={} edited={} colors={} other={} rgba={:016x} depth={} glb={} local=true immutable=true",
        fnv(&triangle),
        fnv(&point),
        fnv(&literal_file(false, true)),
        fnv(&colored),
        fnv(&nonendpoint),
        fnv(&rendered.0),
        rendered.1.iter().filter(|&&z| z < 1.).count(),
        glb.len()
    );
}

#[test]
fn r77_ply_export_native_loss_and_domain_denials_are_atomic() {
    let mut e = owner();
    let g = create(&mut e, "triangles", &TRI, None);
    let original = allocation(&e, g);
    let mut ids = Vec::new();
    for (mode, indices) in [
        ("lines", &[0, 1][..]),
        ("triangles", &[][..]),
        ("points", &[2, 0, 2][..]),
        ("points", &[0, 1][..]),
        ("points", &[2, 1, 0][..]),
        ("points", &[][..]),
    ] {
        ids.push(create(&mut e, mode, indices, None));
    }
    ids.push(install(
        &mut e,
        MeshData::from_vertices(Vec::new(), Vec::new()).unwrap(),
    ));
    let mut m = original.as_ref().clone();
    m.set_tangents(Some(vec![[1., 0., 0., 1.]; 3])).unwrap();
    ids.push(install(&mut e, m));
    let mut m = original.as_ref().clone();
    m.set_uv1(Some(vec![[0.25, 0.5]; 3])).unwrap();
    ids.push(install(&mut e, m));
    let mut m = original.as_ref().clone();
    m.set_source_uv0(Some(vec![[0.25, 0.5]; 3])).unwrap();
    ids.push(install(&mut e, m));
    let mut m = original.as_ref().clone();
    m.set_joints(Some(vec![[0; 4]; 3])).unwrap();
    ids.push(install(&mut e, m));
    let mut m = original.as_ref().clone();
    m.set_weights(Some(vec![[1., 0., 0., 0.]; 3])).unwrap();
    ids.push(install(&mut e, m));
    let mut m = original.as_ref().clone();
    m.set_morph_targets(vec![MorphTarget {
        position_deltas: vec![[0.125, 0., 0.]; 3],
        ..Default::default()
    }])
    .unwrap();
    ids.push(install(&mut e, m));
    for value in [
        [1.01, 0., 0., 1.],
        [-0.125, 0., 0., 1.],
        [0., 0., 0., 1.01],
        [0., 0., 0., -0.125],
    ] {
        ids.push(create(&mut e, "triangles", &TRI, Some([value; 3])));
    }
    // Retain the exact stored allocations even for intentionally unsupported data.
    let allocations: Vec<_> = ids.iter().map(|&i| allocation(&e, i)).collect();
    let stale = e.clone_geometry(g).unwrap();
    e.remove_geometry(stale).unwrap();
    bind(&mut e, g, 0.125);
    let rendered = frame(&mut e);
    let before = state(&e);
    let glb = e.export_scene_glb(false).unwrap();
    for &id in &ids {
        assert!(export(&e, id, CAP).is_err(), "loss case {id}");
        assert_eq!(state(&e), before);
    }
    for (id, expected) in ids.iter().zip(&allocations) {
        assert!(Arc::ptr_eq(expected, &allocation(&e, *id)));
    }
    for (id, cap) in [
        (g, 0),
        (g, 382),
        (g, CAP + 1),
        (stale, CAP),
        (u32::MAX, CAP),
    ] {
        assert!(export(&e, id, cap).is_err());
        assert_eq!(state(&e), before);
    }
    assert!(Arc::ptr_eq(&original, &allocation(&e, g)));
    assert_eq!(export(&e, g, 383).unwrap(), literal_file(false, false));
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    assert_eq!(frame(&mut e), rendered);
    let next = create(&mut e, "triangles", &TRI, None);
    assert_eq!(next, stale + 1);
    println!(
        "R77_PLY_EXPORT_NATIVE corrected=denials loss={} domain=5 unchanged=true all_streams=true no_id_consumed=true",
        ids.len()
    );
}

#[test]
fn r77_ply_export_native_bounded_record_counts_precede_output() {
    let mut e = owner();
    let g = create(&mut e, "triangles", &TRI, None);
    let v = allocation(&e, g).vertices()[0];
    // These inputs are modest, and their legacy file payload would fit 8MiB.
    // They are nevertheless outside the ordinary bounded import record domain.
    let excessive_vertices = MeshData::from_vertices(vec![v; 250_001], TRI.to_vec()).unwrap();
    let a = install(&mut e, excessive_vertices);
    let excessive_indices =
        MeshData::from_vertices(allocation(&e, g).vertices().to_vec(), TRI.repeat(250_001))
            .unwrap();
    let b = install(&mut e, excessive_indices);
    let first = allocation(&e, a);
    let second = allocation(&e, b);
    assert_eq!(
        (first.vertices().len(), second.indices().len()),
        (250_001, 750_003)
    );
    let before = state(&e);
    assert!(export(&e, a, CAP).is_err());
    assert!(export(&e, b, CAP).is_err());
    assert_eq!(state(&e), before);
    assert!(Arc::ptr_eq(&first, &allocation(&e, a)));
    assert!(Arc::ptr_eq(&second, &allocation(&e, b)));
    assert_eq!(export(&e, g, 383).unwrap(), literal_file(false, false));
    println!(
        "R77_PLY_EXPORT_NATIVE corrected=records vertex_count=250001 index_count=750003 unchanged=true"
    );
}
