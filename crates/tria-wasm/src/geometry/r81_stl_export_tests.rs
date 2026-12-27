//! Desired additive native writer and raw bridge; old healthy projection excludes this module.
use super::r81_stl_export_controls::*;
use super::*;
use std::sync::Arc;
use tria::geometry::{MorphTarget, parse_stl, to_stl, to_stl_bounded};

const FACET_CAP: usize = 167_770;
const FACET_BYTES: usize = 8_388_584;
fn single_face() -> Vec<u8> {
    let mut b = header(1);
    b.extend_from_slice(&literal(false)[84..134]);
    b
}
fn export(e: &TriaEngine, id: u32, cap: u32) -> Result<Vec<u8>> {
    e.export_geometry_stl(id, cap)
}

#[test]
fn r81_stl_export_native_owned_exact_local_and_range() {
    let mut e = owner();
    let m = mesh(&TRI, Topology::TriangleList);
    let g = install(&mut e, m.clone());
    let wire = literal(false);
    let edited = literal(true);
    for cap in [234, CAP] {
        assert_eq!(to_stl_bounded(&m, cap as usize).unwrap(), wire);
        assert_eq!(export(&e, g, cap).unwrap(), wire);
    }
    assert_eq!(to_stl(&m).unwrap(), wire);
    assert!(to_stl_bounded(&m, 233).is_err());
    assert!(export(&e, g, 233).is_err());
    bind(&mut e, g);
    let image = frame(&mut e);
    let before = state(&e);
    let glb = e.export_scene_glb(false).unwrap();
    let original = allocation(&e, g);
    let bytes = export(&e, g, CAP).unwrap();
    let mut second = export(&e, g, CAP).unwrap();
    second.fill(0);
    assert_eq!(bytes, wire);
    assert_eq!(export(&e, g, CAP).unwrap(), wire);
    assert_eq!(state(&e), before);
    assert!(Arc::ptr_eq(&original, &allocation(&e, g)));
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    assert_eq!(frame(&mut e), image);
    let round = parse_stl(&bytes).unwrap();
    assert_roundtrip(&round, false);
    let id = e.import_stl(&bytes).unwrap();
    assert_eq!(id, g + 1);
    assert_eq!(allocation(&e, id).as_ref(), &round);
    assert_eq!(export(&e, id, CAP).unwrap(), wire);
    e.remove_geometry(id).unwrap();
    let clone = e.clone_geometry(g).unwrap();
    edit(&mut e, g);
    assert_eq!(export(&e, g, CAP).unwrap(), edited);
    assert_eq!(export(&e, clone, CAP).unwrap(), wire);
    assert_eq!(to_stl_bounded(&original, CAP as usize).unwrap(), wire);
    e.remove_geometry(clone).unwrap();
    drop(e);
    assert_eq!(bytes, wire);
    println!(
        "R81_STL_EXPORT_NATIVE case=owned wire={} edited={} rgba={:016x} depth={} glb={} local=true owned=true range=true reimport=true no_render=true",
        hex(&wire),
        hex(&edited),
        fnv(&image.0),
        image.1.iter().filter(|&&z| z < 1.).count(),
        glb.len()
    );
}

#[test]
fn r81_stl_export_native_loss_and_domain_denials_are_atomic() {
    let mut e = owner();
    let m = mesh(&TRI, Topology::TriangleList);
    let g = install(&mut e, m.clone());
    let original = allocation(&e, g);
    let mut losses = vec![
        mesh(&[0, 1], Topology::LineList),
        mesh(&[0, 1, 2], Topology::PointList),
        mesh(&[], Topology::TriangleList),
        MeshData::from_vertices(Vec::new(), Vec::new()).unwrap(),
    ];
    let mut v = m.clone();
    v.set_colors(Some(vec![[1., 0., 0., 1.]; 5])).unwrap();
    losses.push(v);
    let mut v = m.clone();
    v.set_tangents(Some(vec![[1., 0., 0., 1.]; 5])).unwrap();
    losses.push(v);
    let mut v = m.clone();
    v.set_uv1(Some(vec![[0.25, 0.5]; 5])).unwrap();
    losses.push(v);
    let mut v = m.clone();
    v.set_source_uv0(Some(vec![[0.25, 0.5]; 5])).unwrap();
    losses.push(v);
    let mut v = m.clone();
    v.set_joints(Some(vec![[0; 4]; 5])).unwrap();
    losses.push(v);
    let mut v = m.clone();
    v.set_weights(Some(vec![[1., 0., 0., 0.]; 5])).unwrap();
    losses.push(v);
    let mut v = m.clone();
    v.set_morph_targets(vec![MorphTarget {
        position_deltas: vec![[0.125, 0., 0.]; 5],
        ..Default::default()
    }])
    .unwrap();
    losses.push(v);
    let ids: Vec<_> = losses.into_iter().map(|v| install(&mut e, v)).collect();
    let retained: Vec<_> = ids.iter().map(|&id| allocation(&e, id)).collect();
    let stale = e.clone_geometry(g).unwrap();
    e.remove_geometry(stale).unwrap();
    bind(&mut e, g);
    let image = frame(&mut e);
    let before = state(&e);
    let glb = e.export_scene_glb(false).unwrap();
    for (&id, old) in ids.iter().zip(&retained) {
        assert!(to_stl_bounded(old, CAP as usize).is_err(), "loss {id}");
        assert!(export(&e, id, CAP).is_err(), "raw loss {id}");
        assert!(Arc::ptr_eq(old, &allocation(&e, id)));
        assert_eq!(state(&e), before);
    }
    for cap in [0, 233, CAP + 1] {
        assert!(to_stl_bounded(&m, cap as usize).is_err());
        assert!(export(&e, g, cap).is_err());
        assert_eq!(state(&e), before);
    }
    for id in [stale, u32::MAX] {
        assert!(export(&e, id, CAP).is_err());
        assert_eq!(state(&e), before);
    }
    assert_eq!(export(&e, g, 234).unwrap(), literal(false));
    assert!(Arc::ptr_eq(&original, &allocation(&e, g)));
    assert_eq!(e.export_scene_glb(false).unwrap(), glb);
    assert_eq!(frame(&mut e), image);
    assert_eq!(install(&mut e, m), stale + 1);
    println!(
        "R81_STL_EXPORT_NATIVE case=denials losses={} domain=5 native_and_raw=true unchanged=true retained_arcs=true no_id_consumed=true",
        ids.len()
    );
}

#[test]
fn r81_stl_export_native_bounded_exact_records_and_output() {
    let mut e = owner();
    let m = mesh(&TRI, Topology::TriangleList);
    let vertices = m.vertices().to_vec();
    let mut at_vertices = vertices.clone();
    at_vertices.resize(250_000, vertices[4]);
    let at = MeshData::from_vertices(at_vertices.clone(), vec![2, 0, 1]).unwrap();
    at_vertices.push(vertices[4]);
    let over = MeshData::from_vertices(at_vertices, vec![2, 0, 1]).unwrap();
    let faces = MeshData::from_vertices(vertices.clone(), [2, 0, 1].repeat(FACET_CAP)).unwrap();
    let over_faces = MeshData::from_vertices(vertices, [2, 0, 1].repeat(FACET_CAP + 1)).unwrap();
    let good_vertex = install(&mut e, at);
    let bad_vertex = install(&mut e, over);
    let good_faces = install(&mut e, faces);
    let bad_faces = install(&mut e, over_faces);
    let ids = [good_vertex, bad_vertex, good_faces, bad_faces];
    let prior: Vec<_> = ids.iter().map(|&id| allocation(&e, id)).collect();
    assert_eq!(prior[0].vertices().len(), 250_000);
    assert_eq!(prior[1].vertices().len(), 250_001);
    assert_eq!(prior[2].indices().len(), 503_310);
    assert_eq!(prior[3].indices().len(), 503_313);
    let before = (
        e.geometries.len(),
        e.stage.meshes.len(),
        e.nodes.len(),
        e.telemetry_json(),
    );
    assert_eq!(to_stl_bounded(&prior[0], 134).unwrap(), single_face());
    assert_eq!(export(&e, good_vertex, 134).unwrap(), single_face());
    for (id, mesh) in [(bad_vertex, &prior[1]), (bad_faces, &prior[3])] {
        assert!(to_stl_bounded(mesh, CAP as usize).is_err());
        assert!(export(&e, id, CAP).is_err());
    }
    assert!(to_stl_bounded(&prior[2], FACET_BYTES - 1).is_err());
    assert!(export(&e, good_faces, FACET_BYTES as u32 - 1).is_err());
    let b = to_stl_bounded(&prior[2], FACET_BYTES).unwrap();
    assert_eq!(b.len(), FACET_BYTES);
    assert_eq!(&b[..84], header(FACET_CAP as u32));
    let one = single_face();
    let record = &one[84..];
    let (all, rem) = b[84..].as_chunks::<50>();
    assert!(rem.is_empty());
    assert_eq!(all.len(), FACET_CAP);
    assert!(all.iter().all(|face| face.as_slice() == record));
    assert_eq!(fnv(&b), 0x024ba6f96b59e8de);
    assert_eq!(export(&e, good_faces, CAP).unwrap(), b);
    assert_eq!(
        (
            e.geometries.len(),
            e.stage.meshes.len(),
            e.nodes.len(),
            e.telemetry_json()
        ),
        before
    );
    for (&id, old) in ids.iter().zip(&prior) {
        assert!(Arc::ptr_eq(old, &allocation(&e, id)));
    }
    println!(
        "R81_STL_EXPORT_NATIVE case=records vertices=250000 vertex_over=250001 facets={FACET_CAP} indices=503310 bytes={FACET_BYTES} over_bytes=8388634 fnv={:016x} all_records_exact=true unchanged=true",
        fnv(&b)
    );
}
