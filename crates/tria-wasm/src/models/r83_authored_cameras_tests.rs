//! Desired owned authored camera snapshot; old compile lane isolates this module.
use super::r83_authored_cameras_controls::*;
use super::*;

fn query(e: &TriaEngine, id: u32, cap: u32) -> Result<Vec<u8>> {
    e.model_authored_camera_snapshot(id, cap)
}

#[test]
fn r83_camera_native_literal_packet_and_no_state_change() {
    let mut e = engine();
    let mut source = glb(SOURCE);
    let prior_frame = frame(&mut e);
    let m = e.load_glb(&source, "camera rig", false).unwrap();
    let live = ids(&e, m);
    let expected = raw_packet(live);
    let prior = snapshot(&e);
    let mut actual = query(&e, m, expected.len() as u32).unwrap();
    assert_eq!(actual, expected);
    let live_words = live
        .map(|id| id.map_or_else(|| "null".to_owned(), |v| v.to_string()))
        .join(",");
    println!(
        "R83_CAM_NATIVE_PACKET ids={live_words} hex={}",
        hex_bytes(&actual)
    );
    assert_eq!(snapshot(&e), prior);
    for cap in [0, (expected.len() - 1) as u32, LIMIT + 1, u32::MAX] {
        assert!(query(&e, m, cap).is_err());
        assert_eq!(snapshot(&e), prior);
    }
    source.fill(0);
    actual.fill(0);
    assert_eq!(query(&e, m, LIMIT).unwrap(), expected);
    assert_eq!(snapshot(&e), prior);
    assert_eq!(frame(&mut e), prior_frame);
    println!(
        "R83_CAM_NATIVE corrected=packet bytes=242 exact=true caps=4 no_state_change=true owned=true"
    );
}

#[test]
fn r83_camera_native_live_source_association_and_retirement() {
    let mut e = engine();
    let source = glb(SOURCE);
    let first = e.load_glb(&source, "first", false).unwrap();
    let second = e.load_glb(&source, "second", false).unwrap();
    let mut first_ids = ids(&e, first);
    let second_ids = ids(&e, second);
    assert_ne!(first_ids, second_ids);
    let front = first_ids[0].unwrap();
    let shared = first_ids[1].unwrap();
    let root = e.model_root(first).unwrap();
    let copied = e.duplicate_unskinned_subtree(front, None).unwrap();
    assert_eq!(copied.len(), 2);
    assert_eq!(copied[0], front);
    assert_ne!(copied[1], front);
    assert_eq!(query(&e, first, LIMIT).unwrap(), raw_packet(first_ids));
    e.set_node_parent(front, None, true).unwrap();
    e.set_node_position(front, 2., 3., 4.).unwrap();
    assert_eq!(
        e.node_local_to_world(front, &[0., 0., 0.]).unwrap(),
        [2., 3., 4.]
    );
    assert_eq!(query(&e, first, LIMIT).unwrap(), raw_packet(first_ids));
    e.remove_node(shared).unwrap();
    let replacement = e
        .add_node("shared", Some(root), None, None, &TRS, true)
        .unwrap();
    assert_ne!(replacement, shared);
    first_ids[1] = None;
    assert_eq!(query(&e, first, LIMIT).unwrap(), raw_packet(first_ids));
    assert_eq!(query(&e, second, LIMIT).unwrap(), raw_packet(second_ids));
    e.remove_node(root).unwrap();
    assert!(e.node_name(front).is_ok());
    assert!(e.node_name(copied[1]).is_ok());
    assert!(query(&e, first, LIMIT).is_err());
    let scene = e.export_scene_json().unwrap();
    e.import_scene_json(&scene).unwrap();
    assert!(query(&e, second, LIMIT).is_err());
    println!(
        "R83_CAM_NATIVE corrected=lifetime twins=true reparent=true duplicate_unbound=true retired_null=true replacement_not_rebound=true model_stale=true scene_replaced=true"
    );
}

#[test]
fn r83_camera_native_text_and_retention_boundaries() {
    let mut e = TriaEngine::new(8, 8).unwrap();
    let source = named_source(r#""\ufeffΚαμέρα Ç📷\"\u0000\n""#);
    let m = e.load_glb(&glb(&source), "names", false).unwrap();
    let expected = named_packet(NAME);
    assert_eq!(query(&e, m, expected.len() as u32).unwrap(), expected);
    e.remove_node(e.model_root(m).unwrap()).unwrap();
    for (n, bound) in [
        (RECORD_LIMIT, false),
        (RECORD_LIMIT + 1, false),
        (RECORD_LIMIT - 1, true),
        (RECORD_LIMIT, true),
    ] {
        let m = e
            .load_glb(&glb(&many_source(n, bound)), "metadata only", false)
            .unwrap();
        let actual = query(&e, m, LIMIT);
        if n + usize::from(bound) <= RECORD_LIMIT {
            let packet = actual.unwrap();
            let mut expected = Vec::new();
            for w in [1, n as u32, u32::from(bound), 0] {
                put(&mut expected, w);
            }
            for _ in 0..n {
                for w in [0, 0, 0, 0, 1_f32.to_bits(), 0.5_f32.to_bits(), 0, 0] {
                    put(&mut expected, w);
                }
            }
            if bound {
                let id = find(&e, e.model_root(m).unwrap(), "cap-bound");
                for w in [0, 0, 1, id] {
                    put(&mut expected, w);
                }
            }
            assert_eq!(packet, expected);
        } else {
            assert!(actual.is_err());
        }
        e.remove_node(e.model_root(m).unwrap()).unwrap();
    }
    for n in [NAME_LIMIT, NAME_LIMIT + 1] {
        let name = "q".repeat(n);
        let source = named_source(&format!("\"{name}\""));
        let m = e.load_glb(&glb(&source), "metadata only", false).unwrap();
        let actual = query(&e, m, LIMIT);
        if n == NAME_LIMIT {
            assert_eq!(actual.unwrap(), named_packet(&name));
        } else {
            assert!(actual.is_err());
        }
        e.remove_node(e.model_root(m).unwrap()).unwrap();
    }
    let obj = e
        .load_obj(
            b"v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n",
            &[],
            &[0],
            &[],
            &[0],
            "ordinary obj",
        )
        .unwrap();
    assert_eq!(
        query(&e, obj, 16).unwrap(),
        [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    );
    assert!(query(&e, obj, 15).is_err());
    println!(
        "R83_CAM_NATIVE corrected=retention count_exact_and_over=true combined_exact_and_over=true names_exact_and_over=true unicode=true obj_empty=true"
    );
}
