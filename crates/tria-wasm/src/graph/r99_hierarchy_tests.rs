//! R99 desired raw THS1 encoder; one old missing-method diagnostic.
use super::r75_geometry_at_controls::STILL;
use super::r98_world_matrix_controls::{snapshot, world};
use super::r99_hierarchy_controls::{
    BYTES, CAP, expected, fixture, fnv, frame, group, local, manual, marker, row, wire,
};
use super::{Result, TriaEngine};
use tria::scene::Node;

fn query(e: &TriaEngine, visited: u32, bytes: u32, under: Option<u32>) -> Result<Vec<u8>> {
    e.node_hierarchy_snapshot(visited, bytes, under)
}

#[test]
fn r99_hierarchy_native_packet_and_ownership() {
    let mut e = fixture();
    let rgba = frame(&mut e);
    let before = snapshot(&e);
    let want = expected();
    let gold = wire(&want, 6);
    let mut packet = query(&e, 6, gold.len() as u32, None).unwrap();
    assert_eq!(packet, gold);
    assert_eq!(manual(&e, None, 6), want);
    marker("PACKET_FULL", &packet);
    for (tag, id, visited, rows) in [
        ("PACKET_ROOT0", 0, 5, &want[..5]),
        ("PACKET_CHILD", 2, 4, &want[1..4]),
        ("PACKET_HIDDEN", 3, 4, &want[2..4]),
        ("PACKET_LEAF", 4, 4, &want[3..4]),
        ("PACKET_SIDE", 5, 2, &want[4..5]),
        ("PACKET_PEER", 6, 1, &want[5..]),
    ] {
        let expected = wire(rows, visited);
        let actual = query(&e, visited, expected.len() as u32, Some(id)).unwrap();
        assert_eq!(actual, expected);
        assert!(query(&e, visited, expected.len() as u32 - 1, Some(id)).is_err());
        marker(tag, &actual);
    }
    assert_eq!(snapshot(&e), before);
    let held = packet.clone();
    packet[0] = 0;
    assert_eq!(query(&e, CAP, BYTES, None).unwrap(), gold);
    let stable = snapshot(&e);
    assert_eq!(stable, before);
    e.set_node_name(4, "renamed").unwrap();
    e.set_node_parent(4, Some(6), false).unwrap();
    let rev = e.stage.scene.revision();
    let after = wire(
        &[
            want[5].clone(),
            row(
                4,
                Some(6),
                [true, true],
                "renamed",
                local([0., 0., 1.], [1.; 3]),
                world(1., 0.75, 1.),
            ),
        ],
        2,
    );
    assert_eq!(query(&e, 2, BYTES, Some(6)).unwrap(), after);
    assert_eq!(e.stage.scene.revision(), rev);
    assert_eq!(e.remove_node(4).unwrap(), 1);
    assert!(query(&e, CAP, BYTES, Some(4)).is_err());
    assert_eq!(held, gold);
    marker("PACKET_AFTER", &after);
    marker("CURRENT_GLB", &stable.glb);
    marker("CURRENT_RGBA", &rgba);
    println!(
        "R99_HIERARCHY_NATIVE OWNED full=6 scopes=6 one_short=6 owned=true parent_zero=true names=true retained_after_edit_delete=true no_read_mutation=true"
    );
}

#[test]
fn r99_hierarchy_native_limits_and_registry() {
    let mut e = fixture();
    frame(&mut e);
    let before = snapshot(&e);
    let gold = wire(&expected(), 6);
    for (v, b, u) in [
        (0, BYTES, None),
        (CAP + 1, BYTES, None),
        (6, 15, None),
        (6, BYTES + 1, None),
        (5, BYTES, None),
        (6, gold.len() as u32 - 1, None),
        (3, BYTES, Some(4)),
        (CAP, BYTES, Some(1)),
        (CAP, BYTES, Some(u32::MAX)),
    ] {
        assert!(query(&e, v, b, u).is_err());
        assert_eq!(snapshot(&e), before);
    }
    let empty = TriaEngine::new(8, 8).unwrap();
    let header = query(&empty, 1, 16, None).unwrap();
    assert_eq!(header, wire(&[], 0));
    assert!(query(&empty, 1, 16, Some(0)).is_err());
    marker("PACKET_EMPTY", &header);
    // Internal registry corruption only; exact restoration before ordinary read.
    let root = *e.nodes.get(0).unwrap();
    let mesh = *e.nodes.get(2).unwrap();
    let peer = *e.nodes.get(6).unwrap();
    let rev = e.stage.scene.revision();
    assert_eq!(e.node_numbers.remove(&root), Some(0));
    assert!(query(&e, CAP, BYTES, None).is_err());
    assert!(query(&e, CAP, BYTES, Some(4)).is_err());
    assert_eq!(
        query(&e, 1, BYTES, Some(6)).unwrap(),
        wire(&expected()[5..], 1)
    );
    assert_eq!(e.node_numbers.insert(root, 6), None);
    assert!(query(&e, CAP, BYTES, Some(4)).is_err());
    assert_eq!(e.node_numbers.insert(root, 0), Some(6));
    *e.nodes.get_mut(2).unwrap() = peer;
    assert!(query(&e, CAP, BYTES, Some(4)).is_err());
    assert!(query(&e, CAP, BYTES, Some(2)).is_err());
    *e.nodes.get_mut(2).unwrap() = mesh;
    assert_eq!(e.stage.scene.revision(), rev);
    assert_eq!(query(&e, CAP, BYTES, None).unwrap(), gold);
    assert_eq!(snapshot(&e), before);
    let unregistered = e.stage.scene.add_root(Node::new("unregistered")).unwrap();
    let rev = e.stage.scene.revision();
    assert!(query(&e, CAP, BYTES, None).is_err());
    assert_eq!(
        query(&e, 1, BYTES, Some(6)).unwrap(),
        wire(&expected()[5..], 1)
    );
    assert_eq!(e.stage.scene.revision(), rev);
    e.stage.scene.remove_subtree(unregistered).unwrap();
    assert_eq!(query(&e, CAP, BYTES, None).unwrap(), gold);
    let bad = group(
        &mut e,
        "bad",
        None,
        local([0.; 3], [f32::MAX / 4., 1., 1.]),
        false,
    );
    let bad_child = group(
        &mut e,
        "overflow",
        Some(bad),
        local([0.; 3], [8., 1., 1.]),
        true,
    );
    assert_eq!([bad, bad_child], [7, 8]);
    let rev = e.stage.scene.revision();
    assert!(e.node_world(bad_child).is_err());
    assert!(query(&e, CAP, BYTES, None).is_err());
    assert!(query(&e, 2, BYTES, Some(bad_child)).is_err());
    assert_eq!(
        query(&e, 1, BYTES, Some(6)).unwrap(),
        wire(&expected()[5..], 1)
    );
    assert_eq!(
        e.node_visibility_snapshot(2, Some(bad_child)).unwrap(),
        [8, 1, 7, 1, 0]
    );
    assert_eq!(e.stage.scene.revision(), rev);
    println!(
        "R99_HIERARCHY_NATIVE DENIAL bounded=10 registry=6 overflow=2 restored=true sparse=true empty16=true next_id=true legacy_visibility=true no_read_mutation=true"
    );
}

#[test]
fn r99_hierarchy_native_exact_maximum() {
    let mut wide = TriaEngine::new(8, 8).unwrap();
    for id in 0..CAP {
        assert_eq!(group(&mut wide, "", None, STILL, true), id);
    }
    let rev = wide.stage.scene.revision();
    let rows = (0..CAP)
        .map(|id| row(id, None, [true, true], "", STILL, world(0., 0., 0.)))
        .collect::<Vec<_>>();
    let expected = wire(&rows, CAP);
    let actual = query(&wide, CAP, expected.len() as u32, None).unwrap();
    assert_eq!(actual, expected);
    assert_eq!(actual.len(), 2_031_632);
    assert!(query(&wide, CAP - 1, BYTES, None).is_err());
    assert!(query(&wide, CAP, actual.len() as u32 - 1, None).is_err());
    assert_eq!(wide.stage.scene.revision(), rev);
    let extra = group(&mut wide, "", None, STILL, true);
    let rev = wide.stage.scene.revision();
    assert_eq!(extra, CAP);
    assert!(query(&wide, CAP, BYTES, None).is_err());
    assert_eq!(
        query(&wide, 1, 140, Some(extra)).unwrap(),
        wire(
            &[row(extra, None, [true, true], "", STILL, world(0., 0., 0.))],
            1
        )
    );
    assert_eq!(wide.stage.scene.revision(), rev);
    println!(
        "R99_HIERARCHY_NATIVE WIDE rows={CAP} bytes={} fnv={:016x}",
        actual.len(),
        fnv(&actual)
    );
    // High byte limit is independently exact on one safe stored ASCII name;
    // entire output checked without including a giant raw marker in TAP/Cargo.
    let mut high = TriaEngine::new(8, 8).unwrap();
    let name = "x".repeat(BYTES as usize - 140);
    let id = group(&mut high, &name, None, STILL, true);
    let rev = high.stage.scene.revision();
    let large = query(&high, 1, BYTES, Some(id)).unwrap();
    let expect = wire(
        &[row(id, None, [true, true], &name, STILL, world(0., 0., 0.))],
        1,
    );
    assert_eq!(large, expect);
    assert_eq!(large.len(), BYTES as usize);
    assert!(query(&high, 1, BYTES - 1, Some(id)).is_err());
    assert_eq!(high.stage.scene.revision(), rev);
    println!(
        "R99_HIERARCHY_NATIVE BYTE_CAP rows=1 bytes={} fnv={:016x}",
        large.len(),
        fnv(&large)
    );
    let mut deep = TriaEngine::new(8, 8).unwrap();
    assert_eq!(group(&mut deep, "", None, STILL, false), 0);
    for id in 1..128 {
        assert_eq!(
            group(
                &mut deep,
                "",
                Some(id - 1),
                local([1., 0., 0.], [1.; 3]),
                true
            ),
            id
        );
    }
    let rev = deep.stage.scene.revision();
    assert!(query(&deep, 127, BYTES, Some(127)).is_err());
    let leaf = query(&deep, 128, 140, Some(127)).unwrap();
    assert_eq!(
        leaf,
        wire(
            &[row(
                127,
                Some(126),
                [true, false],
                "",
                local([1., 0., 0.], [1.; 3]),
                world(127., 0., 0.)
            )],
            128
        )
    );
    assert_eq!(deep.stage.scene.revision(), rev);
    marker("PACKET_DEEP", &leaf);
    println!(
        "R99_HIERARCHY_NATIVE MAX work=16384 bytes=16777216 wide=true deep=128 extra_denied=true sparse=true exact_high_byte_cap=true"
    );
}
