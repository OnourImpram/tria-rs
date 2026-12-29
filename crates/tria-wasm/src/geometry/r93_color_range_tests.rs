//! Desired range bridge, intentionally missing on the accepted old implementation.
use super::r93_color_range_controls::*;
use super::*;
use std::sync::Arc;
use tria::geometry::MorphTarget;

fn edit(e: &mut TriaEngine, id: u32, first: u32, rgba: &[f32], cap: u32) -> Result<()> {
    e.update_geometry_colors_range(id, first, rgba, cap)
}
#[test]
fn r93_color_range_native_same_id_raw_reference() {
    let mut f = fixture(GREEN);
    let mut blue = fixture(BLUE);
    let mut masked = fixture(MASK);
    let before = image(&mut f, GREEN);
    let expected_blue = image(&mut blue, BLUE);
    let expected_mask = image(&mut masked, MASK);
    let g = f.g;
    let old = allocation(&f.e, g);
    let h = handle(&f.e, g);
    let counts = (f.e.geometries.len(), f.e.stage.meshes.len());
    let telemetry = f.e.telemetry_json();
    let glb = f.e.export_scene_glb(false).unwrap();
    assert!(edit(&mut f.e, g, 3, &BLUE.repeat(3), PAYLOAD - 1).is_err());
    edit(&mut f.e, g, 3, &GREEN.repeat(3), PAYLOAD).unwrap();
    assert!(Arc::ptr_eq(&old, &allocation(&f.e, g)));
    assert_eq!(f.e.export_scene_glb(false).unwrap(), glb);
    edit(&mut f.e, g, 3, &BLUE.repeat(3), PAYLOAD).unwrap();
    let b = allocation(&f.e, g);
    assert!(!Arc::ptr_eq(&old, &b));
    assert_eq!(b.as_ref(), allocation(&blue.e, blue.g).as_ref());
    other_streams(&old, &b);
    assert!(b.has_constant_vertex_alpha());
    let blue_packet = f.e.geometry_attributes_snapshot(g, PAYLOAD).unwrap();
    assert_eq!(blue_packet, packet(BLUE));
    assert_eq!(
        f.e.export_scene_glb(false).unwrap(),
        blue.e.export_scene_glb(false).unwrap()
    );
    assert_eq!(f.e.telemetry_json(), telemetry);
    assert_eq!(image(&mut f, BLUE), expected_blue);
    let stamp = f.e.telemetry_json();
    edit(&mut f.e, g, 3, &MASK.repeat(3), PAYLOAD).unwrap();
    let m = allocation(&f.e, g);
    assert!(!m.has_constant_vertex_alpha());
    assert_eq!(m.as_ref(), allocation(&masked.e, masked.g).as_ref());
    let mask_packet = f.e.geometry_attributes_snapshot(g, PAYLOAD).unwrap();
    assert_eq!(mask_packet, packet(MASK));
    assert_eq!(
        f.e.export_scene_glb(false).unwrap(),
        masked.e.export_scene_glb(false).unwrap()
    );
    assert_eq!(f.e.telemetry_json(), stamp);
    assert_eq!(image(&mut f, MASK), expected_mask);
    assert!(Arc::ptr_eq(&old, &allocation(&f.e, f.copy)));
    assert_eq!(
        f.e.geometry_attributes_snapshot(f.copy, PAYLOAD).unwrap(),
        packet(GREEN)
    );
    assert_eq!(handle(&f.e, g), h);
    assert_eq!((f.e.geometries.len(), f.e.stage.meshes.len()), counts);
    attachments(&f);
    edit(&mut f.e, g, 3, &GREEN.repeat(3), PAYLOAD).unwrap();
    assert!(allocation(&f.e, g).has_constant_vertex_alpha());
    let restore_packet = f.e.geometry_attributes_snapshot(g, PAYLOAD).unwrap();
    assert_eq!(restore_packet, packet(GREEN));
    assert_eq!(f.e.export_scene_glb(false).unwrap(), glb);
    assert_eq!(image(&mut f, GREEN), before);
    println!(
        "R93_COLOR_RANGE_NATIVE RANGE_PACKET {:?}",
        [blue_packet, mask_packet, restore_packet]
    );
    println!(
        "R93_COLOR_RANGE_NATIVE RANGE same_id=true exact_rgba=true exact_glb=true literal_other_streams=true hidden_uv0=true alpha_cache=true exact_noop=true all_users=true independent_clone=true no_edit_render=true"
    );
}
#[test]
fn r93_color_range_native_static_policy_and_signed_zero() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let id = authored(&mut e, GREEN, true);
    let before = allocation(&e, id);
    edit(&mut e, id, 3, &BLUE.repeat(3), PAYLOAD).unwrap();
    let after = allocation(&e, id);
    assert!(e.geometries.get(id).unwrap().smooth);
    other_streams(&before, &after);
    // Preserve all finite represented values, including non-unit/HDR and signed zero.
    const HI: [f32; 4] = [2., -0.25, -0.0, 1.];
    let mut observed = Vec::new();
    for (topo, count) in [("lines", 2), ("points", 1)] {
        let src = e
            .create_geometry(
                P[..count * 3].to_vec(),
                None,
                None,
                None,
                None,
                Some(GREEN.repeat(count)),
                None,
                Some(topo.into()),
            )
            .unwrap();
        let old = allocation(&e, src);
        edit(&mut e, src, 0, &HI, CAP).unwrap();
        let new = allocation(&e, src);
        other_streams(&old, &new);
        let word = new.colors().unwrap()[0].map(f32::to_bits);
        assert_eq!(word, HI.map(f32::to_bits));
        observed.push(word);
        assert_eq!(&new.colors().unwrap()[1..], &old.colors().unwrap()[1..]);
    }
    let positive = [0., 0., 0., 0.];
    let negative = [0., 0., 0., -0.0];
    let zero = e
        .create_geometry(
            P[..6].to_vec(),
            None,
            None,
            None,
            None,
            Some(positive.repeat(2)),
            None,
            Some("lines".into()),
        )
        .unwrap();
    let a = allocation(&e, zero);
    assert!(a.has_constant_vertex_alpha());
    edit(&mut e, zero, 1, &negative, CAP).unwrap();
    let b = allocation(&e, zero);
    assert!(!Arc::ptr_eq(&a, &b));
    assert!(!b.has_constant_vertex_alpha());
    assert_eq!(b.colors().unwrap()[1][3].to_bits(), 0x80000000);
    edit(&mut e, zero, 1, &negative, CAP).unwrap();
    assert!(Arc::ptr_eq(&b, &allocation(&e, zero)));
    edit(&mut e, zero, 1, &positive, CAP).unwrap();
    assert!(allocation(&e, zero).has_constant_vertex_alpha());
    // Private fixture authors RGBA on a cached primitive. No-op must keep the
    // entry; a changed stream evicts only this entry, preserving earlier Arc.
    let prim = e.primitive_geometry("box").unwrap();
    let other = e.primitive_geometry("sphere").unwrap();
    let mut mesh = allocation(&e, prim).as_ref().clone();
    mesh.set_colors(Some(vec![GREEN; mesh.vertices().len()]))
        .unwrap();
    replace(&mut e, prim, mesh);
    let old = allocation(&e, prim);
    edit(&mut e, prim, 0, &GREEN, CAP).unwrap();
    assert_eq!(e.primitive_geometry("box").unwrap(), prim);
    assert!(Arc::ptr_eq(&old, &allocation(&e, prim)));
    edit(&mut e, prim, 0, &BLUE, CAP).unwrap();
    assert_ne!(e.primitive_geometry("box").unwrap(), prim);
    assert_eq!(e.primitive_geometry("sphere").unwrap(), other);
    assert_eq!(old.colors().unwrap()[0], GREEN);
    assert_eq!(allocation(&e, prim).colors().unwrap()[0], BLUE);
    observed.push(a.colors().unwrap()[1].map(f32::to_bits));
    observed.push(b.colors().unwrap()[1].map(f32::to_bits));
    println!("R93_COLOR_RANGE_NATIVE POLICY_PACKET {:?}", observed);
    println!(
        "R93_COLOR_RANGE_NATIVE POLICY smooth_retained=true line_point=true finite_hdr=true signed_zero=true alpha_bit_cache=true primitive_noop=true changed_cache_only=true"
    );
}
#[test]
fn r93_color_range_native_atomic_denials() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let id = authored(&mut e, GREEN, false);
    let retired = e.clone_geometry(id).unwrap();
    e.remove_geometry(retired).unwrap();
    let no_color = e
        .create_geometry(
            P.to_vec(),
            Some(I.to_vec()),
            None,
            None,
            None,
            None,
            None,
            None,
        )
        .unwrap();
    let joint = authored(&mut e, GREEN, false);
    let mut j = allocation(&e, joint).as_ref().clone();
    j.set_joints(Some(vec![[0; 4]; 6])).unwrap();
    replace(&mut e, joint, j);
    let weight = authored(&mut e, GREEN, false);
    let mut w = allocation(&e, weight).as_ref().clone();
    w.set_weights(Some(vec![[1., 0., 0., 0.]; 6])).unwrap();
    replace(&mut e, weight, w);
    let morph = authored(&mut e, GREEN, false);
    let mut m = allocation(&e, morph).as_ref().clone();
    m.set_morph_targets(vec![MorphTarget {
        name: Some("empty".into()),
        ..Default::default()
    }])
    .unwrap();
    replace(&mut e, morph, m);
    let ids = [id, no_color, joint, weight, morph];
    let before = ids.map(|g| allocation(&e, g));
    let counts = (e.geometries.len(), e.stage.meshes.len());
    let shapes = e.shapes.clone();
    let telemetry = e.telemetry_json();
    let patch = BLUE.repeat(3);
    for (g, first, rgba, cap) in [
        (id, 0, &[][..], CAP),
        (id, 0, &[1.][..], CAP),
        (id, 0, &[1., 1., 1.][..], CAP),
        (id, 6, &BLUE[..], CAP),
        (id, 5, &patch[..], CAP),
        (id, u32::MAX, &BLUE[..], CAP),
        (id, 0, &[f32::NAN, 0., 0., 1.][..], CAP),
        (id, 0, &[0., f32::INFINITY, 0., 1.][..], CAP),
        (id, 0, &[0., 0., f32::NEG_INFINITY, 1.][..], CAP),
        (id, 3, &patch[..], PAYLOAD - 1),
        (id, 3, &patch[..], CAP + 1),
        (id, 0, &BLUE[..], 0),
        (retired, 0, &BLUE[..], CAP),
        (u32::MAX, 0, &BLUE[..], CAP),
        (no_color, 0, &BLUE[..], CAP),
        (joint, 0, &BLUE[..], CAP),
        (weight, 0, &BLUE[..], CAP),
        (morph, 0, &BLUE[..], CAP),
    ] {
        assert!(edit(&mut e, g, first, rgba, cap).is_err());
        for (g, a) in ids.iter().zip(&before) {
            assert!(Arc::ptr_eq(a, &allocation(&e, *g)));
        }
        assert_eq!((e.geometries.len(), e.stage.meshes.len()), counts);
        assert_eq!(e.shapes, shapes);
        assert_eq!(e.telemetry_json(), telemetry);
    }
    assert_eq!(e.clone_geometry(id).unwrap(), morph + 1);
    println!(
        "R93_COLOR_RANGE_NATIVE DENIALS typed=18 no_partial=true existing_color_only=true finite=true no_deformation=true stale=true ids_unconsumed=true exact_arcs=true"
    );
}
