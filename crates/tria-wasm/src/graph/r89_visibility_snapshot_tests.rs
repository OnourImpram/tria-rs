//! Desired bounded visibility snapshot, intentionally absent from the old source.
use super::r89_visibility_snapshot_controls::*;
use super::*;

fn query(e: &TriaEngine, cap: u32, under: Option<u32>) -> Result<Vec<u32>> {
    e.node_visibility_snapshot(cap, under)
}

fn exact(e: &TriaEngine, case: &str, cap: u32, under: Option<u32>, rows: &[[u32; 5]]) -> Vec<u32> {
    let got = query(e, cap, under).unwrap();
    assert_eq!(got, old_reference(e, under, rows));
    assert_eq!(got, words(rows));
    println!("R89_VISIBILITY_NATIVE_PACKET {case} words={got:?}");
    got
}

#[test]
fn r89_visibility_native_full_and_subtree() {
    let mut e = fixture();
    frame(&mut e);
    let prior = state(&e);
    let mut got = exact(&e, "base", 11, None, &BASE);
    let _ = exact(&e, "root0", 6, Some(0), &BASE[..6]);
    let _ = exact(&e, "child2", 3, Some(2), &BASE[1..3]);
    let _ = exact(&e, "branch3", 4, Some(3), &BASE[7..10]);
    let _ = exact(&e, "leaf5", 3, Some(5), &BASE[8..9]);
    let _ = exact(&e, "offscreen8", 1, Some(8), &BASE[10..]);
    assert_eq!(query(&e, CAP, None).unwrap(), words(&BASE));
    got[0] = u32::MAX;
    got[4] = 0;
    assert_eq!([got[0], got[4]], [u32::MAX, 0]);
    assert_eq!(query(&e, 11, None).unwrap(), words(&BASE));
    assert_eq!(state(&e), prior);
    frame(&mut e);
    println!(
        "R89_VISIBILITY_NATIVE full=true subtree=true external_ancestors_counted=true parent_id_zero=true ordered=true hidden_descendants=true mask_independent=true offcamera=true owned=true complete_rgba=true no_render=true"
    );
}

#[test]
fn r89_visibility_native_edits_order_and_retirement() {
    let mut e = fixture();
    frame(&mut e);
    let owned = query(&e, 11, None).unwrap();
    e.set_node_visible(0, false).unwrap();
    let s = state(&e);
    let _ = exact(&e, "hidden", 11, None, &HIDDEN);
    assert_eq!(state(&e), s);
    e.set_node_visible(0, true).unwrap();
    e.set_node_parent(3, Some(0), false).unwrap();
    let s = state(&e);
    let _ = exact(&e, "moved", 11, None, &MOVED);
    assert_eq!(query(&e, 4, Some(3)).unwrap(), words(&MOVED[6..9]));
    assert_eq!(state(&e), s);
    e.set_node_parent(3, Some(0), false).unwrap();
    assert_eq!(query(&e, 11, None).unwrap(), words(&MOVED));
    e.set_node_parent(3, None, false).unwrap();
    let s = state(&e);
    let _ = exact(&e, "promoted", 11, None, &PROMOTED);
    assert_eq!(query(&e, 3, Some(3)).unwrap(), words(&PROMOTED[8..]));
    assert_eq!(state(&e), s);
    e.set_node_parent(3, Some(1), false).unwrap();
    let _ = exact(&e, "restored", 11, None, &BASE);
    assert_eq!(owned, words(&BASE));
    assert_eq!(e.remove_node(10).unwrap(), 1);
    assert!(query(&e, CAP, Some(10)).is_err());
    assert_eq!(group(&mut e, "fresh", Some(3), false), 11);
    let mut retired = BASE;
    retired[9][0] = 11;
    let s = state(&e);
    let _ = exact(&e, "retired", 11, None, &retired);
    assert_eq!(state(&e), s);
    assert_eq!(owned, words(&BASE));
    frame(&mut e);
    println!(
        "R89_VISIBILITY_NATIVE local_toggle=true reparent_append=true same_parent_order=true promote_append=true prior_owned=true retired_denied=true fresh_id=true complete_rgba=true no_render=true"
    );
}

#[test]
fn r89_visibility_native_bounds_and_registry() {
    let mut e = fixture();
    frame(&mut e);
    let prior = state(&e);
    for (cap, under) in [
        (0, None),
        (CAP + 1, None),
        (10, None),
        (5, Some(0)),
        (2, Some(2)),
        (3, Some(3)),
        (2, Some(5)),
        (CAP, Some(u32::MAX)),
    ] {
        assert!(query(&e, cap, under).is_err());
        assert_eq!(state(&e), prior);
    }
    let empty = TriaEngine::new(W, H).unwrap();
    assert!(query(&empty, 1, None).unwrap().is_empty());
    assert!(query(&empty, 0, None).is_err());
    assert!(query(&empty, CAP, Some(0)).is_err());
    println!("R89_VISIBILITY_NATIVE_PACKET empty words=[]");

    // A sparse selection is bounded by visited authored nodes, not all live IDs.
    let mut wide = TriaEngine::new(W, H).unwrap();
    for i in 0..=CAP {
        assert_eq!(group(&mut wide, "wide", None, true), i);
    }
    let rev = wide.stage.scene.revision();
    assert!(query(&wide, CAP, None).is_err());
    assert_eq!(query(&wide, 1, Some(CAP)).unwrap(), [CAP, 0, 0, 1, 1]);
    assert_eq!(wide.stage.scene.revision(), rev);
    assert_eq!(wide.remove_node(CAP).unwrap(), 1);
    let rev = wide.stage.scene.revision();
    let rows = query(&wide, CAP, None).unwrap();
    assert_eq!(rows.len(), CAP as usize * 5);
    let (chunks, remainder) = rows.as_chunks::<5>();
    assert!(remainder.is_empty());
    for (id, row) in chunks.iter().enumerate() {
        assert_eq!(*row, [id as u32, 0, 0, 1, 1]);
    }
    println!(
        "R89_VISIBILITY_NATIVE_BOUND wide_count={CAP} first={:?} last={:?}",
        &rows[..5],
        &rows[rows.len() - 5..]
    );
    assert_eq!(wide.stage.scene.revision(), rev);
    assert_eq!(group(&mut wide, "fresh", None, true), CAP + 1);

    // Hidden root must not short-circuit counting the entire outside ancestry.
    let mut deep = TriaEngine::new(W, H).unwrap();
    assert_eq!(group(&mut deep, "hidden", None, false), 0);
    for id in 1..128 {
        assert_eq!(group(&mut deep, "chain", Some(id - 1), true), id);
    }
    let rev = deep.stage.scene.revision();
    assert!(query(&deep, 127, Some(127)).is_err());
    let leaf = query(&deep, 128, Some(127)).unwrap();
    assert_eq!(leaf, [127, 1, 126, 1, 0]);
    println!("R89_VISIBILITY_NATIVE_PACKET deep words={leaf:?}");
    assert_eq!(deep.stage.scene.revision(), rev);

    // Private corruption fixture only. The old getters filter absent reverse
    // registration; the new bounded route must never publish a partial snapshot.
    let mut bad = fixture();
    let ancestor = *bad.nodes.get(1).unwrap();
    assert_eq!(bad.node_numbers.remove(&ancestor), Some(1));
    let rev = bad.stage.scene.revision();
    assert!(query(&bad, CAP, None).is_err());
    assert!(query(&bad, 4, Some(3)).is_err());
    assert_eq!(query(&bad, 6, Some(0)).unwrap(), words(&BASE[..6]));
    assert_eq!(bad.stage.scene.revision(), rev);
    assert_eq!(bad.node_numbers.insert(ancestor, 0), None);
    assert!(query(&bad, 4, Some(3)).is_err());
    assert_eq!(bad.node_numbers.insert(ancestor, 1), Some(0));
    assert_eq!(query(&bad, 11, None).unwrap(), words(&BASE));
    assert!(bad.nodes.remove(5).is_some());
    assert!(query(&bad, 4, Some(3)).is_err());
    assert_eq!(bad.stage.scene.revision(), rev);

    assert_eq!(state(&e), prior);
    frame(&mut e);
    println!(
        "R89_VISIBILITY_NATIVE denials=8 empty=true cap16384=true wide_bound=true deep_ancestor_budget=true registry_denials=4 sparse_scope=true next_id=true atomic=true complete_rgba=true"
    );
}
