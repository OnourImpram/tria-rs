use super::r76_position_range_controls::*;
use super::*;
use std::sync::Arc;
use tria::geometry::MorphTarget;

fn edit(e: &mut TriaEngine, id: u32, start: u32, p: &[f32], cap: u32) -> Result<()> {
    e.update_geometry_positions_range(id, start, p, cap)
}

#[test]
fn r76_position_range_native_same_identity_and_streams() {
    let mut f = fixture(false);
    let mut r = fixture(true);
    let before = image(&mut f, false);
    let reference = image(&mut r, true);
    assert_ne!(before, reference);
    let g = f.g;
    let copy = f.copy;
    let old = allocation(&f.e, g);
    let id = handle(&f.e, g);
    let counts = (f.e.geometries.len(), f.e.stage.meshes.len());
    let telemetry = f.e.telemetry_json();
    edit(&mut f.e, g, 3, &P[9..], PAYLOAD).unwrap();
    assert!(Arc::ptr_eq(&old, &allocation(&f.e, g)));
    edit(&mut f.e, g, 3, &PATCH, PAYLOAD).unwrap();
    let actual = allocation(&f.e, g);
    assert_ne!(old.as_ref(), actual.as_ref());
    assert_eq!(actual.as_ref(), allocation(&r.e, r.g).as_ref());
    same_streams(&old, &actual);
    assert_eq!(&actual.vertices()[..3], &old.vertices()[..3]);
    assert_eq!(actual.vertices().len(), 6);
    assert_eq!(actual.indices(), &I);
    assert!(Arc::ptr_eq(&old, &allocation(&f.e, copy)));
    assert_eq!(handle(&f.e, g), id);
    assert_eq!((f.e.geometries.len(), f.e.stage.meshes.len()), counts);
    assert_eq!(f.e.telemetry_json(), telemetry);
    assert_eq!(f.e.node_geometries(f.a).unwrap(), vec![g]);
    assert_eq!(f.e.node_geometries(f.b).unwrap(), vec![g]);
    assert_eq!(f.e.node_geometries(f.c).unwrap(), vec![copy]);
    assert_eq!(image(&mut f, true), reference);
    println!(
        "R76_POSITION_RANGE_NATIVE same_id=true literal_range=true complete_other_streams=true hidden_uv0=true full_rgba=true analytic_picks_bounds=true all_users=true clone_unchanged=true exact_noop=true no_render=true"
    );
}

#[test]
fn r76_position_range_native_auto_normals_and_primitive_policy() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let source = authored(&mut e, &P, true);
    let reference = authored(&mut e, &P, true);
    let before = allocation(&e, source);
    let angled = [0.25, -0.625, 0., 0.5, -0.625, 0., 0.375, -0.375, 0.25];
    let full = [P[..9].to_vec(), angled.to_vec()].concat();
    whole_update(&mut e, reference, full);
    edit(&mut e, source, 3, &angled, PAYLOAD).unwrap();
    let actual = allocation(&e, source);
    assert_eq!(actual.as_ref(), allocation(&e, reference).as_ref());
    assert!(e.geometries.get(source).unwrap().smooth);
    assert_ne!(actual.vertices()[3].normal, before.vertices()[3].normal);
    same_streams(&before, &actual);
    for (topo, count) in [("lines", 2), ("points", 1)] {
        let src = e
            .create_geometry(
                P[..count * 3].to_vec(),
                None,
                None,
                None,
                None,
                None,
                None,
                Some(topo.into()),
            )
            .unwrap();
        let old = allocation(&e, src);
        let mut position = old.vertices()[0].position.to_array();
        position[2] = 0.5;
        edit(&mut e, src, 0, &position, CAP).unwrap();
        let new = allocation(&e, src);
        same_streams(&old, &new);
        assert_eq!(new.vertices()[0].position.to_array(), position);
        assert_eq!(&new.vertices()[1..], &old.vertices()[1..]);
    }
    let point = e
        .create_geometry(
            vec![0., 0., 0.],
            None,
            None,
            None,
            None,
            None,
            None,
            Some("points".into()),
        )
        .unwrap();
    let zero = allocation(&e, point);
    edit(&mut e, point, 0, &[0., 0., -0.0], CAP).unwrap();
    let negative_zero = allocation(&e, point);
    assert!(!Arc::ptr_eq(&zero, &negative_zero));
    assert_eq!(
        negative_zero.vertices()[0].position.z.to_bits(),
        (-0.0_f32).to_bits()
    );
    let primitive = e.primitive_geometry("box").unwrap();
    let old = allocation(&e, primitive);
    let p = old.vertices()[0].position.to_array();
    edit(&mut e, primitive, 0, &p, CAP).unwrap();
    assert_eq!(e.primitive_geometry("box").unwrap(), primitive);
    assert!(Arc::ptr_eq(&old, &allocation(&e, primitive)));
    let mut changed = p;
    changed[2] += 0.25;
    edit(&mut e, primitive, 0, &changed, CAP).unwrap();
    assert_ne!(e.primitive_geometry("box").unwrap(), primitive);
    assert_eq!(
        allocation(&e, primitive).vertices()[0].position.to_array(),
        changed
    );
    println!(
        "R76_POSITION_RANGE_NATIVE auto_normal_policy=true independent_whole_reference=true line_point=true signed_zero_exact=true primitive_noop=true real_edit_cache_eviction=true"
    );
}

#[test]
fn r76_position_range_native_atomic_denials() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let id = authored(&mut e, &P, false);
    let retired = e.clone_geometry(id).unwrap();
    e.remove_geometry(retired).unwrap();
    let joint = authored(&mut e, &P, false);
    let mut j = allocation(&e, joint).as_ref().clone();
    j.set_joints(Some(vec![[0; 4]; 6])).unwrap();
    replace(&mut e, joint, j);
    let weight = authored(&mut e, &P, false);
    let mut w = allocation(&e, weight).as_ref().clone();
    w.set_weights(Some(vec![[1., 0., 0., 0.]; 6])).unwrap();
    replace(&mut e, weight, w);
    let morph = authored(&mut e, &P, false);
    let mut m = allocation(&e, morph).as_ref().clone();
    m.set_morph_targets(vec![MorphTarget {
        name: Some("empty".into()),
        ..Default::default()
    }])
    .unwrap();
    replace(&mut e, morph, m);
    let ids = [id, joint, weight, morph];
    let before = ids.map(|g| allocation(&e, g));
    let counts = (e.geometries.len(), e.stage.meshes.len());
    let shapes = e.shapes.clone();
    let telemetry = e.telemetry_json();
    for (g, first, p, cap) in [
        (id, 0, &[][..], CAP),
        (id, 0, &[1.][..], CAP),
        (id, 6, &PATCH[..3], CAP),
        (id, 5, &PATCH[..], CAP),
        (id, u32::MAX, &PATCH[..3], CAP),
        (id, 0, &[f32::NAN, 0., 0.][..], CAP),
        (id, 0, &[0., f32::INFINITY, 0.][..], CAP),
        (id, 3, &PATCH[..], PAYLOAD - 1),
        (id, 3, &PATCH[..], CAP + 1),
        (id, 0, &PATCH[..3], 0),
        (retired, 0, &PATCH[..3], CAP),
        (u32::MAX, 0, &PATCH[..3], CAP),
        (joint, 0, &PATCH[..3], CAP),
        (weight, 0, &PATCH[..3], CAP),
        (morph, 0, &PATCH[..3], CAP),
    ] {
        assert!(edit(&mut e, g, first, p, cap).is_err());
        for (g, old) in ids.iter().zip(&before) {
            assert!(Arc::ptr_eq(old, &allocation(&e, *g)));
        }
        assert_eq!((e.geometries.len(), e.stage.meshes.len()), counts);
        assert_eq!(e.shapes, shapes);
        assert_eq!(e.telemetry_json(), telemetry);
    }
    let valid = e.clone_geometry(id).unwrap();
    assert_eq!(valid, morph + 1);
    println!(
        "R76_POSITION_RANGE_NATIVE denials=15 zero_partial_mutation=true range_and_cap=true no_deformation=true stale=true ids_unconsumed=true actual_arcs_preserved=true"
    );
}
