//! R106 old public authored-local controls; no reference to the missing batch read ABI.
use tria_wasm::TriaEngine;

const A: [f32; 10] = [-0., 2., 3., 0., -0., 0., 2., 2., -0., -3.];
const B: [f32; 10] = [1., -0., 5., -0., 0., 0., -2., -1., 0., 4.];
const OTHER: [f32; 10] = [4., 5., 6., 0., 0., 0., 1., 1., 2., -1.];

fn same_bits(actual: &[f32], expected: &[f32]) {
    assert_eq!(actual.len(), expected.len());
    assert!(
        actual
            .iter()
            .zip(expected)
            .all(|(a, b)| a.to_bits() == b.to_bits())
    );
}

#[test]
fn r106_existing_local_bits_and_packed_update_controls() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let a = e.add_node("zero", None, None, None, &A, false).unwrap();
    let b = e.add_node("child", Some(a), None, None, &B, true).unwrap();
    assert_eq!([a, b], [0, 1]);
    let before = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    same_bits(&e.node_values(a).unwrap(), &A);
    same_bits(&e.node_values(b).unwrap(), &B);
    assert_eq!(e.node_parent(b).unwrap(), Some(a));
    assert_eq!(e.node_children(Some(a)).unwrap(), vec![b]);
    assert!(!e.node_visible(a).unwrap());
    assert!(e.node_visible(b).unwrap());
    assert_eq!(
        e.update_transforms_batch(&[a, a, b], &[OTHER, A, OTHER].concat())
            .unwrap(),
        3
    );
    same_bits(&e.node_values(a).unwrap(), &A);
    same_bits(&e.node_values(b).unwrap(), &OTHER);
    assert_eq!(
        e.update_transforms_batch(&[a, b], &[A, B].concat())
            .unwrap(),
        2
    );
    same_bits(&e.node_values(a).unwrap(), &A);
    same_bits(&e.node_values(b).unwrap(), &B);
    assert_eq!(e.export_scene_json().unwrap(), before);
    assert_eq!(e.telemetry_json(), telemetry);
    println!(
        "R106_TRANSFORM_BATCH_NATIVE_LEGACY local_words=20 signed_zero=true nonunit=true duplicate_update=true round_trip=true id_zero=true unchanged=true no_absent_symbol=true"
    );
}

#[test]
fn r106_existing_local_values_do_not_require_valid_world() {
    let mut e = TriaEngine::new(16, 16).unwrap();
    let parent = e
        .add_node(
            "overflow parent",
            None,
            None,
            None,
            &[0., 0., 0., 0., 0., 0., 1., f32::MAX, 1., 1.],
            false,
        )
        .unwrap();
    let local = [-0., 3., 4., 0., 0., 0., 2., 2., 1., 1.];
    let child = e
        .add_node("valid local", Some(parent), None, None, &local, true)
        .unwrap();
    let before = e.telemetry_json();
    assert_eq!(parent, 0);
    same_bits(&e.node_values(child).unwrap(), &local);
    assert!(e.node_world(child).is_err());
    assert!(e.node_hierarchy_snapshot(16, 4096, None).is_err());
    assert_eq!(e.node_parent(child).unwrap(), Some(parent));
    same_bits(&e.node_values(child).unwrap(), &local);
    assert_eq!(e.telemetry_json(), before);
    let stale = e.add_node("retired", None, None, None, &A, false).unwrap();
    e.remove_node(stale).unwrap();
    assert!(e.node_values(stale).is_err());
    same_bits(&e.node_values(child).unwrap(), &local);
    println!(
        "R106_TRANSFORM_BATCH_NATIVE_LEGACY world_denied=true hierarchy_denied=true local_valid=true stale_denied=true id_zero=true no_absent_symbol=true"
    );
}
