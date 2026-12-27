//! Desired additive PCD bridge; old compile isolates exactly this missing call.
use super::r82_pcd_import_controls::*;
use super::*;
use std::sync::Arc;
use tria::geometry::parse_pcd;

fn import(e: &mut TriaEngine, bytes: &[u8]) -> Result<u32> {
    e.import_pcd(bytes)
}
#[test]
fn r82_pcd_native_desired_forms_owned_resources_and_render() {
    let mut e = owner();
    let before = state(&e);
    let mut ids = Vec::new();
    for kind in ENCODINGS {
        let mut bytes = wire(kind);
        let id = import(&mut e, &bytes).unwrap();
        assert!(!e.geometries.get(id).unwrap().smooth);
        let a = allocation(&e, id);
        analytic(&a, false);
        assert_eq!(a.as_ref(), &parse_pcd(&bytes).unwrap());
        assert_eq!(
            e.geometry_attributes_snapshot(id, CAP as u32).unwrap(),
            packet(false, &POS)
        );
        bytes.fill(0);
        analytic(&allocation(&e, id), false);
        ids.push(id);
    }
    let plain = import(&mut e, PLAIN).unwrap();
    analytic(&allocation(&e, plain), true);
    assert_eq!(
        e.geometry_attributes_snapshot(plain, CAP as u32).unwrap(),
        packet(true, &POS[..2])
    );
    let after = state(&e);
    assert_eq!((after.0[0], after.0[1]), (before.0[0] + 4, before.0[1] + 4));
    assert_eq!(&after.0[2..], &before.0[2..]);
    assert_eq!((&after.1, &after.2), (&before.1, &before.2));
    let first = ids[0];
    let peer = ids[1];
    assert_ne!(
        e.geometries.get(first).unwrap().handle,
        e.geometries.get(peer).unwrap().handle
    );
    assert!(!Arc::ptr_eq(&allocation(&e, first), &allocation(&e, peer)));
    let node = bind(&mut e, first);
    let material = e.node_materials(node).unwrap()[0];
    let mut reference = owner();
    let q = literal(&mut reference);
    bind(&mut reference, q);
    let actual = frame(&mut e);
    assert_eq!(actual, frame(&mut reference));
    let glb = e.export_scene_glb(false).unwrap();
    assert_eq!(glb, reference.export_scene_glb(false).unwrap());
    let first_arc = allocation(&e, first);
    let clone = e.clone_geometry(peer).unwrap();
    e.update_geometry_positions_range(peer, 1, &[0.75, -0.0, 0.25], CAP as u32)
        .unwrap();
    let mut edited = POS;
    edited[1][0] = 0.75;
    assert_eq!(
        e.geometry_attributes_snapshot(peer, CAP as u32).unwrap(),
        packet(false, &edited)
    );
    analytic(&allocation(&e, clone), false);
    analytic(&first_arc, false);
    assert_eq!(frame(&mut e), actual);
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    assert!(e.remove_geometry(first).is_err());
    e.remove_node(node).unwrap();
    e.remove_material(material).unwrap();
    for id in ids.into_iter().chain([plain, clone]) {
        e.remove_geometry(id).unwrap();
    }
    assert_eq!(state(&e).0, before.0);
    analytic(&first_arc, false);
    println!(
        "R82_PCD_NATIVE case=owned forms=4 packet={:016x} plain={:016x} rgba={:016x} depth={} glb={} glb_fnv={:016x} independent=true source_copy=true no_implicit=true clone_range=true retired_owned=true",
        fnv(&packet(false, &POS)),
        fnv(&packet(true, &POS[..2])),
        fnv(&actual.0),
        actual.1.iter().filter(|&&z| z < 1.).count(),
        glb.len(),
        fnv(&glb)
    );
}
#[test]
fn r82_pcd_native_desired_denials_are_atomic_and_byte_cap_exact() {
    let mut e = owner();
    let id = literal(&mut e);
    let node = bind(&mut e, id);
    let image = frame(&mut e);
    let old = allocation(&e, id);
    let before = state(&e);
    let glb = e.export_scene_glb(false).unwrap();
    for (bytes, label) in bad_files() {
        let expected = parse_pcd(&bytes).unwrap_err().to_string();
        assert!(expected.contains(label), "{expected}");
        assert_eq!(import(&mut e, &bytes).unwrap_err().0, expected);
        assert_eq!(state(&e), before);
        assert!(Arc::ptr_eq(&old, &allocation(&e, id)));
        assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    }
    let mut b = wire("ascii");
    b.resize(CAP, b' ');
    let valid = import(&mut e, &b).unwrap();
    assert_eq!(valid, id + 1);
    analytic(&allocation(&e, valid), false);
    let admitted = state(&e);
    b.push(b' ');
    assert_eq!(
        import(&mut e, &b).unwrap_err().0,
        parse_pcd(&b).unwrap_err().to_string()
    );
    assert_eq!(state(&e), admitted);
    let next = import(&mut e, &wire("binary")).unwrap();
    assert_eq!(next, valid + 1);
    analytic(&allocation(&e, next), false);
    e.remove_geometry(valid).unwrap();
    e.remove_geometry(next).unwrap();
    assert_eq!(state(&e), before);
    assert_eq!(e.node_geometries(node).unwrap(), [id]);
    assert!(Arc::ptr_eq(&old, &allocation(&e, id)));
    assert_eq!(frame(&mut e), image);
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    println!(
        "R82_PCD_NATIVE case=denials malformed=18 bytes_exact=8388608 one_over=true native_exact=true atomic=true no_id_consumed=true retained_frame=true"
    );
}
