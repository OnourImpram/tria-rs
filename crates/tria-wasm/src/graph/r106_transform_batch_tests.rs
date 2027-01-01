//! Independent R106 selected authored local TRS readback regressions.
use super::*;

const MAGIC: u32 = 0x3153_5442;
const ROW: u32 = 44;
const CAP: u32 = 16 * 1024 * 1024;
const A: [f32; 10] = [-0., f32::from_bits(1), 3., 0., -0., 0., 2., 2., -0., -3.];
const B: [f32; 10] = [1., -0., 5., -0., 0., 0., -2., -1., 0., 4.];
const OTHER: [f32; 10] = [4., 5., 6., 0., 0., 0., 1., 1., 2., -1.];

fn group(e: &mut TriaEngine, name: &str, parent: Option<u32>, local: &[f32; 10]) -> u32 {
    e.add_node(name, parent, None, None, local, false).unwrap()
}

fn oracle(rows: &[(u32, [f32; 10])]) -> Vec<u32> {
    let mut words = vec![MAGIC, u32::try_from(rows.len()).unwrap()];
    for &(id, local) in rows {
        words.push(id);
        words.extend(local.map(f32::to_bits));
    }
    words
}

#[test]
fn r106_transform_batch_native_order_owned_and_exact_authored_bits() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let a = group(&mut e, "zero", None, &A);
    let b = group(&mut e, "child", Some(a), &B);
    assert_eq!([a, b], [0, 1]);
    let before = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    let revision = e.stage.scene.revision();
    let gold = oracle(&[(b, B), (a, A), (b, B)]);
    let mut held = e.node_transforms_batch(&[b, a, b], 3 * ROW).unwrap();
    assert_eq!(held, gold);
    assert_eq!(held[14], 0x8000_0000); // exact position x of node zero
    assert_eq!(held[15], 1); // exact minimum subnormal position y
    assert_eq!(held[20], 2.0_f32.to_bits()); // nonunit authored quaternion w
    assert_eq!(held[22], 0x8000_0000); // signed-zero authored y-scale
    assert_eq!(e.node_transforms_batch(&[], 0).unwrap(), vec![MAGIC, 0]);
    assert_eq!(e.stage.scene.revision(), revision);
    assert_eq!(e.export_scene_json().unwrap(), before);
    assert_eq!(e.telemetry_json(), telemetry);

    let ids = [b, a, b];
    let mut restored = Vec::new();
    for row in gold[2..].as_chunks::<11>().0 {
        restored.extend(row[1..].iter().map(|&v| f32::from_bits(v)));
    }
    held[2] = u32::MAX;
    held[3] = 0x7fc0_0000;
    assert_eq!(e.node_transforms_batch(&ids, 3 * ROW).unwrap(), gold);
    e.update_transforms_batch(&[a, b], &[OTHER, OTHER].concat())
        .unwrap();
    assert_eq!(e.update_transforms_batch(&ids, &restored).unwrap(), 3);
    assert_eq!(e.node_transforms_batch(&ids, 3 * ROW).unwrap(), gold);
    assert_eq!(e.node_parent(b).unwrap(), Some(a));
    assert_eq!(e.node_children(Some(a)).unwrap(), vec![b]);
    assert_eq!(e.export_scene_json().unwrap(), before);
    assert_eq!(e.telemetry_json(), telemetry);
    println!(
        "R106_TRANSFORM_BATCH_NATIVE ordered=3 id_zero=true duplicates=true signed_zero=true subnormal=true nonunit=true round_trip=true owned=true no_read_mutation=true"
    );
}

#[test]
fn r106_transform_batch_native_bounds_stale_and_invalid_world() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let parent = group(
        &mut e,
        "overflow parent",
        None,
        &[0., 0., 0., 0., 0., 0., 1., f32::MAX, 1., 1.],
    );
    let local = [-0., 3., 4., 0., 0., 0., 2., 2., 1., 1.];
    let child = group(&mut e, "valid hidden local", Some(parent), &local);
    let stale = group(&mut e, "retired", None, &A);
    e.remove_node(stale).unwrap();
    let before = e.telemetry_json();
    let revision = e.stage.scene.revision();
    assert!(e.node_world(child).is_err());
    assert!(e.node_hierarchy_snapshot(16, 4096, None).is_err());
    assert_eq!(
        e.node_transforms_batch(&[child], ROW).unwrap(),
        oracle(&[(child, local)])
    );
    let selected = vec![child; 1024];
    let gold = oracle(&vec![(child, local); 1024]);
    assert_eq!(e.node_transforms_batch(&selected, 45_056).unwrap(), gold);
    for (ids, cap) in [
        (selected.as_slice(), 45_055),
        (&[child][..], ROW - 1),
        (&[child, stale][..], 2 * ROW),
        (&[child, u32::MAX][..], 2 * ROW),
        (&[][..], CAP + 1),
    ] {
        assert!(e.node_transforms_batch(ids, cap).is_err());
    }
    assert_eq!(e.node_transforms_batch(&[], CAP).unwrap(), vec![MAGIC, 0]);
    assert_eq!(e.node_transforms_batch(&selected, 45_056).unwrap(), gold);
    assert_eq!(e.node_parent(child).unwrap(), Some(parent));
    assert!(!e.node_visible(parent).unwrap());
    assert_eq!(e.stage.scene.revision(), revision);
    assert_eq!(e.telemetry_json(), before);
    println!(
        "R106_TRANSFORM_BATCH_NATIVE selected=1024 payload=45056 cap_exact=true one_short=true empty_max=true stale_later=true unknown_later=true invalid_world_local=true no_read_mutation=true"
    );
}

#[test]
fn r106_transform_batch_native_registry_and_corrupt_local_denials() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let a = group(&mut e, "zero", None, &A);
    let b = group(&mut e, "peer", None, &B);
    let key = *e.nodes.get(a).unwrap();
    let good_a = oracle(&[(a, A)]);
    let good_b = oracle(&[(b, B)]);
    let before = e.stage.scene.revision();

    assert_eq!(e.node_numbers.remove(&key), Some(a));
    assert!(e.node_transforms_batch(&[b, a], 2 * ROW).is_err());
    assert_eq!(e.node_transforms_batch(&[b], ROW).unwrap(), good_b);
    assert_eq!(e.node_numbers.insert(key, b), None);
    assert!(e.node_transforms_batch(&[a], ROW).is_err());
    assert_eq!(e.node_numbers.insert(key, a), Some(b));
    assert_eq!(e.stage.scene.revision(), before);

    let prior = *e.stage.scene.node(key).unwrap().transform();
    {
        let mut node = e.stage.scene.node_mut(key).unwrap();
        *node.transform_mut() = Transform::new(
            prior.translation(),
            Quat::new(0., 0., 0., 0.),
            prior.scale(),
        );
    }
    let revision = e.stage.scene.revision();
    assert!(e.node_transforms_batch(&[b, a], 2 * ROW).is_err());
    assert_eq!(e.node_transforms_batch(&[b], ROW).unwrap(), good_b);
    assert_eq!(e.stage.scene.revision(), revision);
    {
        let mut node = e.stage.scene.node_mut(key).unwrap();
        *node.transform_mut() = prior;
    }
    let revision = e.stage.scene.revision();
    assert_eq!(e.node_transforms_batch(&[a], ROW).unwrap(), good_a);
    assert_eq!(e.stage.scene.revision(), revision);
    println!(
        "R106_TRANSFORM_BATCH_NATIVE reverse_missing=true reverse_wrong=true corrupt_local=true unrelated_peer_retained=true exact_restore=true no_read_mutation=true"
    );
}
