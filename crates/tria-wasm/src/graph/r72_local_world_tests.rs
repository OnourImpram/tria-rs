use super::r72_local_world_controls::*;
use super::*;

// These two calls are the only intended old native missing-method diagnostics.
fn local(e: &TriaEngine, id: u32, point: &[f32]) -> Result<Vec<f32>> {
    e.node_local_to_world(id, point)
}
fn world(e: &TriaEngine, id: u32, point: &[f32]) -> Result<Vec<f32>> {
    e.node_world_to_local(id, point)
}

#[test]
fn r72_local_world_native_current_reflection_shear_and_ownership() {
    let mut f = fixture();
    matrix_controls(&f);
    let frame = frame_control(&mut f);
    let json = f.engine.export_scene_json().unwrap();
    let telemetry = f.engine.telemetry_json();
    let ids = f.engine.find_nodes(None, None).unwrap();
    let glb = f.engine.export_scene_glb(false).unwrap();
    for (id, reference) in [(f.child, MIRROR_POINT), (f.shear_child, SHEAR_POINT)] {
        let mut result = local(&f.engine, id, &P).unwrap();
        near(&result, &reference);
        near(&world(&f.engine, id, &reference).unwrap(), &P);
        near(&world(&f.engine, id, &result).unwrap(), &P);
        result[0] = 123.;
        near(&local(&f.engine, id, &P).unwrap(), &reference);
    }
    near(
        &local(&f.engine, f.parent, &[0.; 3]).unwrap(),
        &[3., -2., 1.],
    );
    near(&local(&f.engine, f.mesh, &P).unwrap(), &P);
    assert_eq!(f.engine.telemetry_json(), telemetry);
    assert_eq!(f.engine.export_scene_json().unwrap(), json);
    assert_eq!(f.engine.export_scene_glb(false).unwrap(), glb);
    f.engine
        .set_node_position(f.shear_parent, 7., -3., 2.)
        .unwrap();
    near(&local(&f.engine, f.shear_child, &P).unwrap(), &EDITED_POINT);
    near(&world(&f.engine, f.shear_child, &EDITED_POINT).unwrap(), &P);
    f.engine
        .set_node_position(f.shear_parent, 3., -2., 1.)
        .unwrap();
    assert_eq!(f.engine.export_scene_json().unwrap(), json);
    assert_eq!(f.engine.export_scene_glb(false).unwrap(), glb);
    assert_eq!(f.engine.find_nodes(None, None).unwrap(), ids);
    assert_eq!(frame_control(&mut f), frame);
    println!(
        "R72_LOCAL_WORLD native_current=true independent_reflection_shear=true both_directions=true current_edit=true owned_tuple=true no_render_json_glb_ids_rgba_retained=true"
    );
}
#[test]
fn r72_local_world_native_fail_closed_and_singular_forward() {
    let mut f = fixture();
    let singular = add_group(
        &mut f.engine,
        "collapsed",
        None,
        [3., 4., 5.],
        [0., 0., 0., 1.],
        [0., 2., 3.],
    );
    let large = add_group(
        &mut f.engine,
        "large",
        None,
        [0.; 3],
        [0., 0., 0., 1.],
        [4., 1., 1.],
    );
    let small = add_group(
        &mut f.engine,
        "small",
        None,
        [0.; 3],
        [0., 0., 0., 1.],
        [0.25, 1., 1.],
    );
    let stale = add_group(
        &mut f.engine,
        "retired",
        None,
        [0.; 3],
        [0., 0., 0., 1.],
        [1.; 3],
    );
    f.engine.remove_node(stale).unwrap();
    let frame = frame_control(&mut f);
    let json = f.engine.export_scene_json().unwrap();
    let ids = f.engine.find_nodes(None, None).unwrap();
    let telemetry = f.engine.telemetry_json();
    near(&local(&f.engine, singular, &P).unwrap(), &[3., 0., 17.]);
    assert!(world(&f.engine, singular, &[3., 0., 17.]).is_err());
    for bad in [
        vec![],
        vec![1., 2.],
        vec![1., 2., 3., 4.],
        vec![f32::NAN, 0., 0.],
        vec![0., f32::INFINITY, 0.],
        vec![0., 0., f32::NEG_INFINITY],
    ] {
        assert!(local(&f.engine, f.child, &bad).is_err());
        assert!(world(&f.engine, f.child, &bad).is_err());
    }
    assert!(local(&f.engine, large, &[f32::MAX, 0., 0.]).is_err());
    assert!(world(&f.engine, small, &[f32::MAX, 0., 0.]).is_err());
    assert!(local(&f.engine, stale, &P).is_err());
    assert!(world(&f.engine, stale, &P).is_err());
    assert_eq!(f.engine.telemetry_json(), telemetry);
    assert_eq!(f.engine.export_scene_json().unwrap(), json);
    assert_eq!(f.engine.find_nodes(None, None).unwrap(), ids);
    assert_eq!(frame_control(&mut f), frame);
    println!(
        "R72_LOCAL_WORLD native_denials=true singular_forward=true inverse_rejected=true invalid_points=12 overflow=2 stale=2 no_render_json_ids_rgba_retained=true"
    );
}
