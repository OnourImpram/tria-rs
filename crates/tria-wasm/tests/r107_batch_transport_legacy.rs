//! Existing native packed write contract: transport hardening must not change these bytes or atomic semantics.
use tria_wasm::TriaEngine;

fn trs(x: f32) -> [f32; 10] {
    [x, -0., f32::from_bits(1), 0., -0., 0., 2., -1., 0., 3.]
}
fn matrix(x: f32) -> [f32; 16] {
    [
        1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1., 0., x, 0., 0., 1.,
    ]
}
fn bits(v: &[f32]) -> Vec<u32> {
    v.iter().map(|x| x.to_bits()).collect()
}
fn state(e: &TriaEngine, a: u32, b: u32) -> [Vec<u32>; 2] {
    [
        bits(&e.node_values(a).unwrap()),
        bits(&e.node_values(b).unwrap()),
    ]
}
#[test]
fn r107_existing_trs_packed_atomic_order_and_exact_bits() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let a = e.add_node("a", None, None, None, &trs(1.), true).unwrap();
    let b = e.add_node("b", None, None, None, &trs(2.), true).unwrap();
    assert_eq!([a, b], [0, 1]);
    let old = state(&e, a, b);
    let mut bad = trs(99.);
    bad[6] = 0.;
    assert!(
        e.update_transforms_batch(&[a, b], &[trs(9.), bad].concat())
            .is_err()
    );
    assert_eq!(state(&e, a, b), old);
    assert!(
        e.update_transforms_batch(&[a, u32::MAX], &[trs(9.), trs(10.)].concat())
            .is_err()
    );
    assert_eq!(state(&e, a, b), old);
    assert_eq!(
        e.update_transforms_batch(&[a, a], &[trs(3.), trs(4.)].concat())
            .unwrap(),
        2
    );
    assert_eq!(bits(&e.node_values(a).unwrap()), bits(&trs(4.)));
    assert_eq!(bits(&e.node_values(b).unwrap()), old[1]);
    assert_eq!(e.update_transforms_batch(&[], &[]).unwrap(), 0);
    e.remove_node(b).unwrap();
    let retained = bits(&e.node_values(a).unwrap());
    assert!(
        e.update_transforms_batch(&[a, b], &[trs(9.), trs(10.)].concat())
            .is_err()
    );
    assert_eq!(bits(&e.node_values(a).unwrap()), retained);
    println!(
        "R107_BATCH_NATIVE_LEGACY trs exact_bits=true duplicate_last=true invalid_later=true unknown_later=true stale_later=true empty=true"
    );
}
#[test]
fn r107_existing_matrix_packed_atomic_order_and_exact_position() {
    let mut e = TriaEngine::new(24, 24).unwrap();
    let a = e.add_node("a", None, None, None, &trs(1.), true).unwrap();
    let b = e.add_node("b", None, None, None, &trs(2.), true).unwrap();
    let old = state(&e, a, b);
    let mut singular = matrix(99.);
    singular[0] = 0.;
    assert!(
        e.update_instances_batch(&[a, b], &[matrix(9.), singular].concat())
            .is_err()
    );
    assert_eq!(state(&e, a, b), old);
    assert!(
        e.update_instances_batch(&[a, u32::MAX], &[matrix(9.), matrix(10.)].concat())
            .is_err()
    );
    assert_eq!(state(&e, a, b), old);
    assert_eq!(
        e.update_instances_batch(&[a, a], &[matrix(3.), matrix(4.)].concat())
            .unwrap(),
        2
    );
    assert_eq!(e.node_world(a).unwrap(), matrix(4.));
    assert_eq!(bits(&e.node_values(b).unwrap()), old[1]);
    assert_eq!(e.update_instances_batch(&[], &[]).unwrap(), 0);
    e.remove_node(b).unwrap();
    let retained = bits(&e.node_values(a).unwrap());
    assert!(
        e.update_instances_batch(&[a, b], &[matrix(9.), matrix(10.)].concat())
            .is_err()
    );
    assert_eq!(bits(&e.node_values(a).unwrap()), retained);
    println!(
        "R107_BATCH_NATIVE_LEGACY matrix exact_position=true duplicate_last=true invalid_later=true unknown_later=true stale_later=true empty=true"
    );
}
