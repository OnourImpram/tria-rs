//! Desired two authored normal directions; deliberately missing on the old bridge.
use super::r82_normal_world_controls::*;
use super::*;
fn local(e: &TriaEngine, id: u32, n: &[f32]) -> Result<Vec<f32>> {
    e.node_local_normal_to_world(id, n)
}
fn world(e: &TriaEngine, id: u32, n: &[f32]) -> Result<Vec<f32>> {
    e.node_world_normal_to_local(id, n)
}
fn both(e: &TriaEngine, id: u32, n: [f32; 3], w: [f32; 3]) {
    let mut result = local(e, id, &n).unwrap();
    near(&result, &w);
    let unit_n = unit(n);
    near(&world(e, id, &w).unwrap(), &unit_n);
    near(&world(e, id, &result).unwrap(), &unit_n);
    near(
        &[Vec3::from_array(<[f32; 3]>::try_from(result.clone()).unwrap()).length()],
        &[1.],
    );
    result[0] = 123.;
    near(&local(e, id, &n).unwrap(), &w);
}
#[test]
fn r82_normal_world_native_reflection_shear_and_ownership() {
    let mut f = fixture();
    let initial = frame(&mut f);
    let before = state(&f.engine);
    old_controls(&f);
    both(&f.engine, f.mirror, MIRROR_NORMAL, MIRROR_WORLD);
    both(&f.engine, f.shear, SHEAR_NORMAL, shear_world());
    both(&f.engine, f.marker, [0., 3., 4.], [0., 0.6, 0.8]);
    let normal = Vec3::from_array(
        <[f32; 3]>::try_from(local(&f.engine, f.mirror, &MIRROR_NORMAL).unwrap()).unwrap(),
    );
    let m = Mat4::from_cols(<[f32; 16]>::try_from(f.engine.node_world(f.mirror).unwrap()).unwrap());
    for tangent in [Vec3::new(16., 3., 0.), Vec3::new(2., 0., -9.)] {
        assert!(normal.dot(m.transform_vector(tangent)).abs() < 2e-5);
    }
    assert_eq!(state(&f.engine), before);
    f.engine
        .set_node_position(f.shear_parent, -10., 5., 7.)
        .unwrap();
    both(&f.engine, f.shear, SHEAR_NORMAL, shear_world());
    near(
        &f.engine.node_local_to_world(f.shear, &INPUT_POINT).unwrap(),
        &EDIT_POINT,
    );
    f.engine
        .set_node_position(f.shear_parent, 3., -2., 1.)
        .unwrap();
    assert_eq!(f.engine.export_scene_json().unwrap(), before.json);
    assert_eq!(f.engine.export_scene_glb(false).unwrap(), before.glb);
    assert_eq!(f.engine.find_nodes(None, None).unwrap(), before.ids);
    assert_eq!(frame(&mut f), initial);
    println!(
        "R82_NORMAL_WORLD_NATIVE hierarchy_rows=4 reflected=true sheared=true hidden_group=true identity_mesh=true tangent_dots=2 translation_invariant=true both_directions=true owned=true complete_rgba=true glb_json_exact=true no_render_query=true"
    );
}
#[test]
fn r82_normal_world_native_represented_extremes() {
    let mut e = TriaEngine::new(W, H).unwrap();
    let huge = group(
        &mut e,
        "huge translation",
        None,
        [f32::MAX, 0., 0.],
        IDENTITY,
        [0.5, 2., 4.],
        true,
    );
    let identity = group(&mut e, "identity", None, [0.; 3], IDENTITY, [1.; 3], true);
    let matrices = [e.node_world(huge).unwrap(), e.node_world(identity).unwrap()];
    let ids = e.find_nodes(None, None).unwrap();
    let telemetry = e.telemetry_json();
    assert!(e.node_world_to_local(huge, &[f32::MAX, 0., 0.]).is_err());
    both(&e, huge, [1.; 3], unit([8., 2., 1.]));
    for n in [
        [f32::MAX, f32::MAX, 0.],
        [f32::from_bits(1), f32::from_bits(1), 0.],
    ] {
        both(&e, identity, n, unit([1., 1., 0.]));
    }
    assert_eq!(
        [e.node_world(huge).unwrap(), e.node_world(identity).unwrap()],
        matrices
    );
    assert_eq!(e.find_nodes(None, None).unwrap(), ids);
    assert_eq!(e.telemetry_json(), telemetry);
    println!(
        "R82_NORMAL_WORLD_NATIVE extreme_rows=3 translation_inverse_ignored=true point_inverse_still_rejected=true max_normal=true min_subnormal_normal=true both_directions=true no_render_query=true"
    );
}
#[test]
fn r82_normal_world_native_fail_closed() {
    let mut f = fixture();
    let singular = group(
        &mut f.engine,
        "collapsed",
        None,
        [3., 4., 5.],
        IDENTITY,
        [0., 2., 3.],
        true,
    );
    let tiny = group(
        &mut f.engine,
        "unrepresentable inverse",
        None,
        [0.; 3],
        IDENTITY,
        [f32::from_bits(1), 1., 1.],
        true,
    );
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
    for n in [
        vec![],
        vec![1., 2.],
        vec![1., 2., 3., 4.],
        vec![f32::NAN, 0., 0.],
        vec![0., f32::INFINITY, 0.],
        vec![0., 0., f32::NEG_INFINITY],
        vec![0.; 3],
        vec![-0., 0., 0.],
    ] {
        assert!(local(&f.engine, f.mirror, &n).is_err());
        assert!(world(&f.engine, f.mirror, &n).is_err());
    }
    for id in [singular, tiny, stale] {
        assert!(local(&f.engine, id, &SHEAR_NORMAL).is_err());
        assert!(world(&f.engine, id, &SHEAR_NORMAL).is_err());
    }
    near(
        &f.engine
            .node_local_to_world(singular, &INPUT_POINT)
            .unwrap(),
        &[3., 8., 14.],
    );
    assert!(
        f.engine
            .node_world_to_local(singular, &[3., 8., 14.])
            .is_err()
    );
    assert_eq!(state(&f.engine), before);
    assert_eq!(frame(&mut f), initial);
    let mut e = TriaEngine::new(W, H).unwrap();
    let a = group(
        &mut e,
        "large scale",
        None,
        [0.; 3],
        IDENTITY,
        [f32::MAX, 1., 1.],
        true,
    );
    let b = group(
        &mut e,
        "invalid represented world",
        Some(a),
        [0.; 3],
        IDENTITY,
        [2., 1., 1.],
        true,
    );
    assert!(e.node_world(b).is_err());
    let ids = e.find_nodes(None, None).unwrap();
    let t = e.telemetry_json();
    let local_values = e.node_values(b).unwrap();
    assert!(local(&e, b, &SHEAR_NORMAL).is_err());
    assert!(world(&e, b, &SHEAR_NORMAL).is_err());
    assert_eq!(e.find_nodes(None, None).unwrap(), ids);
    assert_eq!(e.node_values(b).unwrap(), local_values);
    assert_eq!(e.telemetry_json(), t);
    println!(
        "R82_NORMAL_WORLD_NATIVE invalid_normals=16 invalid_nodes=6 invalid_world=2 singular_point_forward_retained=true atomic=true complete_rgba=true glb_json_exact=true no_render_query=true"
    );
}
