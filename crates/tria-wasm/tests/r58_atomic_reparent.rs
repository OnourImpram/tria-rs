//! R58 raw bridge: existing native atomic scene edit, not a caller's loop.
use tria_wasm::TriaEngine;

fn node(
    engine: &mut TriaEngine,
    name: &str,
    parent: Option<u32>,
    position: [f32; 3],
    rotation: [f32; 4],
    scale: [f32; 3],
) -> u32 {
    let trs: Vec<_> = position.into_iter().chain(rotation).chain(scale).collect();
    engine
        .add_node(name, parent, None, None, &trs, true)
        .unwrap()
}

const IDENTITY: [f32; 4] = [0., 0., 0., 1.];
const ONE: [f32; 3] = [1., 1., 1.];

#[derive(Debug, PartialEq)]
struct NodeState {
    id: u32,
    parent: Option<u32>,
    children: Vec<u32>,
    local: Vec<f32>,
    world: Vec<f32>,
}

#[derive(Debug, PartialEq)]
struct Snapshot {
    scene: String,
    telemetry: String,
    roots: Vec<u32>,
    nodes: Vec<NodeState>,
}

fn snapshot(engine: &TriaEngine, ids: &[u32]) -> Snapshot {
    Snapshot {
        scene: engine.export_scene_json().unwrap(),
        telemetry: engine.telemetry_json(),
        roots: engine.node_children(None).unwrap(),
        nodes: ids
            .iter()
            .map(|&id| NodeState {
                id,
                parent: engine.node_parent(id).unwrap(),
                children: engine.node_children(Some(id)).unwrap(),
                local: engine.node_values(id).unwrap(),
                world: engine.node_world(id).unwrap(),
            })
            .collect(),
    }
}

fn near(a: &[f32], b: &[f32]) {
    assert_eq!(a.len(), b.len());
    for (&x, &y) in a.iter().zip(b) {
        assert!(
            (x - y).abs() <= 2e-5 * x.abs().max(y.abs()).max(1.),
            "{a:?} vs {b:?}"
        );
    }
}

#[test]
fn r58_raw_atomic_reparent_rejects_shear_and_late_bad_ids_without_any_edit() {
    let mut engine = TriaEngine::new(32, 32).unwrap();
    let destination = node(
        &mut engine,
        "destination",
        None,
        [0.25, -0.25, 0.],
        IDENTITY,
        [2., 1., 1.],
    );
    let existing = node(
        &mut engine,
        "existing",
        Some(destination),
        [0.; 3],
        IDENTITY,
        ONE,
    );
    let good = node(
        &mut engine,
        "good",
        None,
        [-0.75, 0.25, 0.],
        IDENTITY,
        [2., 1., 1.],
    );
    let child = node(
        &mut engine,
        "child",
        Some(good),
        [0., 0.125, 0.],
        IDENTITY,
        ONE,
    );
    let angle = std::f32::consts::FRAC_PI_8;
    let bad = node(
        &mut engine,
        "bad",
        None,
        [0.75, 0.25, 0.],
        [0., 0., angle.sin(), angle.cos()],
        ONE,
    );
    let stale = node(&mut engine, "retire", None, [0.; 3], IDENTITY, ONE);
    engine.remove_node(stale).unwrap();
    let m = engine.node_world(bad).unwrap();
    // Independent known diagonal inverse and normalized represented local shear in f64.
    let x = [f64::from(m[0]) / 2., f64::from(m[1]), f64::from(m[2])];
    let y = [f64::from(m[4]) / 2., f64::from(m[5]), f64::from(m[6])];
    let dot = |a: [f64; 3], b: [f64; 3]| a.into_iter().zip(b).map(|(a, b)| a * b).sum::<f64>();
    let shear = dot(x, y) / (dot(x, x) * dot(y, y)).sqrt();
    assert!((shear - 0.6).abs() < 2e-6);
    let ids = [destination, existing, good, child, bad];
    let before = snapshot(&engine, &ids);
    for (selection, parent, message) in [
        (vec![good, bad], Some(destination), "transform"),
        (vec![bad, good], Some(destination), "transform"),
        (vec![good, good], Some(destination), "duplicate"),
        (vec![good, child], Some(destination), "descendant"),
        (vec![good], Some(child), "descendants"),
        (vec![good, stale], Some(destination), "no such object"),
        (vec![good], Some(stale), "no such object"),
    ] {
        let error = engine
            .reparent_many_preserving_world(&selection, parent)
            .unwrap_err();
        assert!(
            format!("{error:?}").to_lowercase().contains(message),
            "{error:?}"
        );
        assert_eq!(snapshot(&engine, &ids), before);
    }
    engine
        .reparent_many_preserving_world(&[], Some(stale))
        .unwrap();
    assert_eq!(snapshot(&engine, &ids), before);
    println!("R58_RAW_ATOMIC shear={shear:.6} errors=7 exact=true empty=true");
}

#[test]
fn r58_raw_preserves_order_registered_ids_and_promotes_existing_roots() {
    let mut engine = TriaEngine::new(32, 32).unwrap();
    let destination = node(
        &mut engine,
        "destination",
        None,
        [0.5, -0.25, 0.],
        IDENTITY,
        [2.; 3],
    );
    let first = node(
        &mut engine,
        "first",
        Some(destination),
        [0.; 3],
        IDENTITY,
        ONE,
    );
    let noop = node(
        &mut engine,
        "no-op",
        Some(destination),
        [-0.125, 0.5, 0.],
        IDENTITY,
        [-1., 0., 1.],
    );
    let last = node(
        &mut engine,
        "last",
        Some(destination),
        [0.; 3],
        IDENTITY,
        ONE,
    );
    let a = node(&mut engine, "A", None, [-0.75, 0.5, 0.], IDENTITY, ONE);
    let a_child = node(
        &mut engine,
        "child",
        Some(a),
        [0., -0.125, 0.],
        IDENTITY,
        ONE,
    );
    let b = node(&mut engine, "B", None, [0.75, -0.5, 0.], IDENTITY, ONE);
    let ids = [destination, first, noop, last, a, a_child, b];
    let before = snapshot(&engine, &ids);
    engine
        .reparent_many_preserving_world(&[b, noop, a], Some(destination))
        .unwrap();
    assert_eq!(
        engine.node_children(Some(destination)).unwrap(),
        [first, noop, last, b, a]
    );
    assert_eq!(engine.node_children(None).unwrap(), [destination]);
    assert_eq!(engine.node_parent(a).unwrap(), Some(destination));
    assert_eq!(engine.node_parent(b).unwrap(), Some(destination));
    near(&engine.node_values(a).unwrap()[..3], &[-0.625, 0.375, 0.]);
    near(&engine.node_values(b).unwrap()[..3], &[0.125, -0.125, 0.]);
    for n in &before.nodes {
        near(&engine.node_world(n.id).unwrap(), &n.world);
        if n.id != a && n.id != b {
            assert_eq!(engine.node_values(n.id).unwrap(), n.local);
        }
    }
    let grouped = snapshot(&engine, &ids);
    engine
        .reparent_many_preserving_world(&[noop, a, b], Some(destination))
        .unwrap();
    assert_eq!(snapshot(&engine, &ids), grouped);
    engine
        .reparent_many_preserving_world(&[a, b], None)
        .unwrap();
    assert_eq!(engine.node_children(None).unwrap(), [destination, a, b]);
    assert_eq!(
        engine.node_children(Some(destination)).unwrap(),
        [first, noop, last]
    );
    for n in &before.nodes {
        near(&engine.node_world(n.id).unwrap(), &n.world);
    }
    assert_eq!(engine.node_parent(a_child).unwrap(), Some(a));
    println!("R58_RAW_ORDER stable_ids=7 caller_order=true same_parent_exact=true promoted=true");
}
