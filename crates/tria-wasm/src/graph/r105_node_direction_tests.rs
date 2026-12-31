//! Independent native regressions for normalized authored linear directions.
use super::r82_normal_world_controls::*;
use super::*;

fn local(e: &TriaEngine, id: u32, direction: &[f32]) -> Result<Vec<f32>> {
    e.node_local_direction_to_world(id, direction)
}

fn world(e: &TriaEngine, id: u32, direction: &[f32]) -> Result<Vec<f32>> {
    e.node_world_direction_to_local(id, direction)
}

fn both(e: &TriaEngine, id: u32, d: [f32; 3], expected: [f32; 3]) {
    let w = unit(expected);
    let want = unit(d);
    let mut actual = local(e, id, &d).unwrap();
    near(&actual, &w);
    near(&world(e, id, &w).unwrap(), &want);
    near(&world(e, id, &actual).unwrap(), &want);
    let len = actual
        .iter()
        .map(|&v| f64::from(v).powi(2))
        .sum::<f64>()
        .sqrt();
    assert!((len - 1.0).abs() < 1e-6);
    actual[0] = 123.;
    near(&local(e, id, &d).unwrap(), &w);
}

#[test]
fn r105_node_direction_native_hierarchy_and_owned_result() {
    let mut f = fixture();
    let initial = frame(&mut f);
    let before = state(&f.engine);
    old_controls(&f);
    assert_eq!(f.marker, 0);
    both(&f.engine, f.marker, INPUT_POINT, INPUT_POINT);
    // Independent analytic column products for the reflected / sheared bases.
    both(&f.engine, f.mirror, INPUT_POINT, [3., 3., -16.]);
    both(&f.engine, f.shear, INPUT_POINT, [-7.12, 8.32, 12.]);
    near(
        &world(&f.engine, f.mirror, &INPUT_POINT).unwrap(),
        &unit([2. / 3., -3. / 8., 1.]),
    );
    near(
        &world(&f.engine, f.shear, &INPUT_POINT).unwrap(),
        &unit([0.62, -0.17, 0.75]),
    );
    let normal = f
        .engine
        .node_local_normal_to_world(f.shear, &INPUT_POINT)
        .unwrap();
    let direction = local(&f.engine, f.shear, &INPUT_POINT).unwrap();
    let difference = normal
        .iter()
        .zip(&direction)
        .map(|(&a, &b)| (a - b).powi(2))
        .sum::<f32>();
    assert!(difference > 0.01);
    assert_eq!(state(&f.engine), before);
    f.engine
        .set_node_position(f.shear_parent, -10., 5., 7.)
        .unwrap();
    both(&f.engine, f.shear, INPUT_POINT, [-7.12, 8.32, 12.]);
    f.engine
        .set_node_position(f.shear_parent, 3., -2., 1.)
        .unwrap();
    f.engine
        .set_node_scale(f.shear_parent, -4., 2., 1.)
        .unwrap();
    both(&f.engine, f.shear, INPUT_POINT, [14.24, 4.16, 1.5]);
    f.engine
        .set_node_scale(f.shear_parent, 2., 4., 8.)
        .unwrap();
    assert_eq!(state(&f.engine), before);
    assert_eq!(frame(&mut f), initial);
    println!(
        "R105_NODE_DIRECTION_NATIVE hierarchy=3 inverse_oracles=2 live_scale=true translation_independent=true normal_distinct=true id_zero=true owned=true unchanged=true complete_frame=true"
    );
}

#[test]
fn r105_node_direction_native_extremes_and_singular_forward() {
    let mut e = TriaEngine::new(W, H).unwrap();
    let min = f32::from_bits(1);
    let id = group(&mut e, "identity", None, [0.; 3], IDENTITY, [1.; 3], true);
    let huge = group(
        &mut e,
        "huge translation",
        None,
        [f32::MAX, 0., 0.],
        IDENTITY,
        [0.5, 2., 4.],
        true,
    );
    let collapse = group(
        &mut e,
        "collapsed",
        None,
        [3., 4., 5.],
        IDENTITY,
        [0., 2., 3.],
        false,
    );
    let tiny = group(&mut e, "tiny", None, [0.; 3], IDENTITY, [min, 1., 1.], true);
    let far = group(
        &mut e,
        "far",
        None,
        [f32::from_bits(0x4e80_0000), 0., 0.], // Exact 2^30.
        IDENTITY,
        [0.5, 2., 4.],
        true,
    );
    let matrices = [id, huge, collapse, tiny, far].map(|n| e.node_world(n).unwrap());
    let ids = e.find_nodes(None, None).unwrap();
    let telemetry = e.telemetry_json();
    for (d, expected) in [
        ([f32::MAX, f32::MAX, 0.], [1., 1., 0.]),
        ([min, min, 0.], [1., 1., 0.]),
        ([-f32::MAX, f32::MAX, min], [-1., 1., 0.]),
    ] {
        both(&e, id, d, expected);
    }
    assert!(e.node_world_to_local(huge, &[f32::MAX, 0., 0.]).is_err());
    both(&e, huge, INPUT_POINT, [0.5, 4., 12.]);
    assert_eq!(
        e.node_local_to_world(far, &[0.; 3]).unwrap(),
        e.node_local_to_world(far, &[1., 0., 0.]).unwrap(),
    );
    both(&e, far, [1., 0., 0.], [1., 0., 0.]);
    near(&local(&e, collapse, &[1., 1., 0.]).unwrap(), &[0., 1., 0.]);
    assert!(local(&e, collapse, &[1., 0., 0.]).is_err());
    assert!(world(&e, collapse, &[0., 1., 0.]).is_err());
    near(&local(&e, tiny, &[min, 0., 0.]).unwrap(), &[1., 0., 0.]);
    assert!(world(&e, tiny, &[1., 0., 0.]).is_err());
    assert_eq!(
        [id, huge, collapse, tiny, far].map(|n| e.node_world(n).unwrap()),
        matrices
    );
    assert_eq!(e.find_nodes(None, None).unwrap(), ids);
    assert_eq!(e.telemetry_json(), telemetry);
    println!(
        "R105_NODE_DIRECTION_NATIVE extreme_inputs=3 large_translation=true point_loss=true singular_nonzero=true collapsed_zero_denied=true singular_inverse_denied=true subnormal_product=true inverse_unrepresentable=true unchanged=true"
    );
}

#[test]
fn r105_node_direction_native_fail_closed_invalid_world() {
    let mut f = fixture();
    let stale = group(
        &mut f.engine,
        "retired",
        None,
        [0.; 3],
        IDENTITY,
        [1.; 3],
        true,
    );
    f.engine.remove_node(stale).unwrap();
    let initial = frame(&mut f);
    let before = state(&f.engine);
    for d in [
        vec![],
        vec![1., 2.],
        vec![1., 2., 3., 4.],
        vec![f32::NAN, 0., 0.],
        vec![0., f32::INFINITY, 0.],
        vec![0., 0., f32::NEG_INFINITY],
        vec![0.; 3],
        vec![-0., 0., 0.],
    ] {
        assert!(local(&f.engine, f.mirror, &d).is_err());
        assert!(world(&f.engine, f.mirror, &d).is_err());
    }
    for id in [stale, u32::MAX] {
        assert!(local(&f.engine, id, &INPUT_POINT).is_err());
        assert!(world(&f.engine, id, &INPUT_POINT).is_err());
    }
    assert_eq!(state(&f.engine), before);
    assert_eq!(frame(&mut f), initial);
    let mut e = TriaEngine::new(W, H).unwrap();
    let parent = group(
        &mut e,
        "max parent",
        None,
        [0.; 3],
        IDENTITY,
        [f32::MAX, 1., 1.],
        true,
    );
    let child = group(
        &mut e,
        "nonfinite world",
        Some(parent),
        [0.; 3],
        IDENTITY,
        [2., 1., 1.],
        true,
    );
    assert!(e.node_world(child).is_err());
    let ids = e.find_nodes(None, None).unwrap();
    let telemetry = e.telemetry_json();
    let values = e.node_values(child).unwrap();
    assert!(local(&e, child, &INPUT_POINT).is_err());
    assert!(world(&e, child, &INPUT_POINT).is_err());
    assert_eq!(e.find_nodes(None, None).unwrap(), ids);
    assert_eq!(e.telemetry_json(), telemetry);
    assert_eq!(e.node_values(child).unwrap(), values);
    println!(
        "R105_NODE_DIRECTION_NATIVE invalid_inputs=16 retired_missing=4 invalid_world=2 unchanged=true complete_frame=true"
    );
}
