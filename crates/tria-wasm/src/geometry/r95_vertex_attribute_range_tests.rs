use super::r95_vertex_attribute_range_controls::*;
use super::*;
use std::sync::Arc;
use tria::geometry::MorphTarget;

fn read(e: &TriaEngine, g: u32, attr: u32, first: u32, count: u32, cap: u32) -> Result<Vec<f32>> {
    e.geometry_attribute_range(g, attr, first, count, cap)
}

#[test]
fn r95_vertex_attribute_range_native_exact_selected_streams() {
    let mut f = fixture();
    let _ = image(&mut f, false);
    let before = state(&f);
    let h = handle(&f.e, f.g);
    let a = allocation(&f.e, f.g);
    let cache = f.e.shapes.clone();
    let c = colors(GREEN);
    let streams: [(&[f32], usize); 7] = [
        (&P, 3),
        (&N, 3),
        (&U, 2),
        (&U1, 2),
        (&U0, 2),
        (&c, 4),
        (&T, 4),
    ];
    let mut observed = Vec::new();
    for (attr, (stream, width)) in streams.into_iter().enumerate() {
        let attr = attr as u32;
        let first = read(&f.e, f.g, attr, 0, 1, (width * 4) as u32).unwrap();
        assert_eq!(words(&first), words(&stream[..width]));
        let mut two = read(&f.e, f.g, attr, 1, 2, (width * 8) as u32).unwrap();
        assert_eq!(words(&two), words(&stream[width..width * 3]));
        let last = read(&f.e, f.g, attr, 5, 1, (width * 4) as u32).unwrap();
        assert_eq!(words(&last), words(&stream[width * 5..]));
        assert!(read(&f.e, f.g, attr, 6, 0, 0).unwrap().is_empty());
        assert!(read(&f.e, f.g, attr, 3, 0, 0).unwrap().is_empty());
        assert!(read(&f.e, f.g, attr, 1, 2, (width * 8 - 1) as u32).is_err());
        let two_words = words(&two);
        two.fill(987.);
        assert_eq!(
            words(&read(&f.e, f.g, attr, 1, 2, (width * 8) as u32).unwrap()),
            two_words
        );
        observed.push([words(&first), two_words, words(&last)]);
    }
    assert_eq!(state(&f), before);
    assert_eq!(f.e.shapes, cache);
    assert_eq!(handle(&f.e, f.g), h);
    assert!(Arc::ptr_eq(&a, &allocation(&f.e, f.g)));
    assert!(Arc::ptr_eq(&a, &allocation(&f.e, f.copy)));
    println!("R95_VERTEX_RANGE_NATIVE RANGES {observed:?}");
    println!(
        "R95_VERTEX_RANGE_NATIVE SELECTED seven_streams=true selected_budget_only=true signed_bits=true first_last_empty=true owned=true no_frame_or_id_mutation=true"
    );
}

#[test]
fn r95_vertex_attribute_range_native_topologies_and_lifetime() {
    let mut f = fixture();
    let line = basic(&mut f.e, &P[..6], &[1, 0], "lines");
    let point = basic(&mut f.e, &P[..9], &[2, 0], "points");
    let cube = f.e.primitive_geometry("box").unwrap();
    let empty = f.e.geometry_edges(cube, std::f64::consts::PI).unwrap();
    let mut m = allocation(&f.e, empty).as_ref().clone();
    m.set_uv1(Some(Vec::new())).unwrap();
    replace(&mut f.e, empty, m);
    let p: Vec<f32> = (0..4097).flat_map(|x| [x as f32, 0., -0.0]).collect();
    let wide = basic(&mut f.e, &p, &[0], "points");
    let retired = f.e.clone_geometry(f.g).unwrap();
    let _ = image(&mut f, false);
    let before = state(&f);
    let l = read(&f.e, line, 0, 1, 1, 12).unwrap();
    let q = read(&f.e, point, 0, 2, 1, 12).unwrap();
    let w = read(&f.e, wide, 0, 4096, 1, 12).unwrap();
    assert_eq!(words(&l), words(&P[3..6]));
    assert_eq!(words(&q), words(&P[6..9]));
    assert_eq!(words(&w), words(&[4096., 0., -0.0]));
    assert_eq!(read(&f.e, line, 1, 0, 2, 24).unwrap(), vec![0.; 6]);
    assert_eq!(read(&f.e, point, 2, 1, 2, 16).unwrap(), vec![0.; 4]);
    for a in [0, 1, 2, 3] {
        assert!(read(&f.e, empty, a, 0, 0, 0).unwrap().is_empty());
    }
    for a in [4, 5, 6] {
        assert!(read(&f.e, empty, a, 0, 0, 0).is_err());
    }
    assert!(f.e.geometry_attributes_snapshot(wide, 12).is_err());
    let old = read(&f.e, f.g, 5, 3, 3, 48).unwrap();
    let clone_before = read(&f.e, f.copy, 5, 3, 3, 48).unwrap();
    let owned_retired = read(&f.e, retired, 5, 3, 3, 48).unwrap();
    assert_eq!(words(&old), words(&GREEN.repeat(3)));
    assert_eq!(state(&f), before);
    whole_blue(&mut f.e, f.g);
    let changed = read(&f.e, f.g, 5, 3, 3, 48).unwrap();
    let still = read(&f.e, f.copy, 5, 3, 3, 48).unwrap();
    assert_eq!(words(&changed), words(&BLUE.repeat(3)));
    assert_eq!(words(&still), words(&clone_before));
    assert_eq!(words(&old), words(&GREEN.repeat(3)));
    assert_eq!(f.e.node_geometries(f.nodes[0]).unwrap(), vec![f.g]);
    assert_eq!(f.e.node_geometries(f.nodes[1]).unwrap(), vec![f.g]);
    assert_eq!(f.e.node_geometries(f.nodes[2]).unwrap(), vec![f.copy]);
    f.e.remove_geometry(retired).unwrap();
    assert!(read(&f.e, retired, 5, 3, 3, 48).is_err());
    assert_eq!(words(&owned_retired), words(&old));
    assert_eq!(f.e.primitive_geometry("box").unwrap(), cube);
    let _ = image(&mut f, true);
    println!(
        "R95_VERTEX_RANGE_NATIVE TOPOLOGY {:?}",
        [words(&l), words(&q), words(&w)]
    );
    println!(
        "R95_VERTEX_RANGE_NATIVE EDIT {:?}",
        [
            words(&old),
            words(&changed),
            words(&still),
            words(&owned_retired)
        ]
    );
    println!(
        "R95_VERTEX_RANGE_NATIVE LIFETIME line_point_empty=true optional_present_empty=true wide_vertices=4097 selected_12=true shared_update=true cloned_and_retired_owned=true"
    );
}

#[test]
fn r95_vertex_attribute_range_native_exact_atomic_denials() {
    let mut f = fixture();
    let absent = basic(&mut f.e, &P[..9], &[0, 1, 2], "triangles");
    let retired = f.e.clone_geometry(f.g).unwrap();
    f.e.remove_geometry(retired).unwrap();
    let joint = authored(&mut f.e);
    let mut j = allocation(&f.e, joint).as_ref().clone();
    j.set_joints(Some(vec![[0; 4]; 6])).unwrap();
    replace(&mut f.e, joint, j);
    let weight = authored(&mut f.e);
    let mut w = allocation(&f.e, weight).as_ref().clone();
    w.set_weights(Some(vec![[1., 0., 0., 0.]; 6])).unwrap();
    replace(&mut f.e, weight, w);
    let morph = authored(&mut f.e);
    let mut m = allocation(&f.e, morph).as_ref().clone();
    m.set_morph_targets(vec![MorphTarget {
        name: Some("base".into()),
        ..Default::default()
    }])
    .unwrap();
    replace(&mut f.e, morph, m);
    let missing = authored(&mut f.e);
    let missing_handle = handle(&f.e, missing);
    assert!(f.e.stage.meshes.remove(missing_handle).is_some());
    let cached = f.e.primitive_geometry("box").unwrap();
    let _ = image(&mut f, false);
    let before = state(&f);
    let cache = f.e.shapes.clone();
    let ids = [f.g, f.copy, absent, joint, weight, morph, cached];
    let arcs = ids.map(|id| allocation(&f.e, id));
    let rows = [
        (f.g, 7, 0, 1, 12),
        (f.g, u32::MAX, 0, 0, 0),
        (f.g, 0, 7, 0, 0),
        (f.g, 0, 5, 2, 24),
        (f.g, 0, u32::MAX, 1, CAP),
        (f.g, 5, 1, u32::MAX, CAP),
        (f.g, 0, 1, 1, 11),
        (f.g, 0, 1, 1, 0),
        (f.g, 0, 0, 0, CAP + 1),
        (f.g, 0, 0, 0, u32::MAX),
        (retired, 0, 0, 0, 0),
        (u32::MAX, 0, 0, 0, 0),
        (missing, 0, 0, 0, 0),
        (joint, 0, 0, 1, 12),
        (weight, 0, 0, 1, 12),
        (morph, 0, 0, 1, 12),
        (absent, 3, 0, 1, 8),
        (absent, 4, 0, 0, 0),
        (absent, 5, 0, 1, 16),
        (absent, 6, 0, 0, 0),
    ];
    for (g, a, first, count, cap) in rows {
        assert!(read(&f.e, g, a, first, count, cap).is_err());
        assert_eq!(state(&f), before);
        assert_eq!(f.e.shapes, cache);
        for (id, a) in ids.iter().zip(&arcs) {
            assert!(Arc::ptr_eq(a, &allocation(&f.e, *id)));
        }
    }
    assert_eq!(f.e.clone_geometry(f.g).unwrap(), cached + 1);
    println!(
        "R95_VERTEX_RANGE_NATIVE DENIALS typed=20 exact_u32_and_caps=true absent_and_deforming=true stale_stage_handle=true cache_and_arcs=true no_render_or_id_consumed=true"
    );
}
