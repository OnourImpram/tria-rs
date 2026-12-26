//! Prospective model morph methods isolated for exact old compile diagnostics.
use super::r73_manual_morph_controls::*;
use super::*;
fn get(e: &TriaEngine, m: u32, n: u32) -> Result<Vec<f32>> {
    e.model_morph_weights(m, n)
}
fn set(e: &mut TriaEngine, m: u32, n: u32, w: &[f32]) -> Result<()> {
    e.set_model_morph_weights(m, n, w)
}
#[test]
fn r73_manual_morph_native_edit_and_playback_handoff() {
    let mut e = engine();
    let (m, a, b) = load(&mut e, "ours");
    let rest = check_pose(&mut e, a, b, A, B);
    let mut snap = get(&e, m, a).unwrap();
    assert_eq!(snap, A);
    snap[0] = 0.;
    assert_eq!(get(&e, m, a).unwrap(), A);
    let before = e.telemetry_json();
    set(&mut e, m, a, &EDIT).unwrap();
    assert_eq!(e.telemetry_json(), before);
    assert_eq!(get(&e, m, a).unwrap(), EDIT);
    assert_eq!(get(&e, m, b).unwrap(), B);
    let edited = check_pose(&mut e, a, b, EDIT, B);
    assert_ne!(edited, rest);
    exported(&e, EDIT, B);
    e.stop_clips(m, 0.).unwrap();
    assert_eq!(get(&e, m, a).unwrap(), EDIT);
    e.play_clip_at(m, 0, "once", 0., 0.5, 0.).unwrap();
    assert_eq!(get(&e, m, a).unwrap(), HALF);
    check_pose(&mut e, a, b, HALF, B);
    e.stop_clips(m, 0.).unwrap();
    assert_eq!(get(&e, m, a).unwrap(), A);
    assert_eq!(check_pose(&mut e, a, b, A, B), rest);
    println!(
        "R73_MANUAL_MORPH native_edit=true owned=true peer=true no_render=true playback_handoff=true glb_current=true full_baked_rgba=true"
    );
}
#[test]
fn r73_manual_morph_native_denials() {
    let mut e = engine();
    let (m, a, b) = load(&mut e, "ours");
    let (other, foreign, _) = load(&mut e, "other");
    let other_root = e.model_root(other).unwrap();
    e.set_node_visible(other_root, false).unwrap();
    let root = e.model_root(m).unwrap();
    let stale = e
        .add_node(
            "retired",
            Some(root),
            None,
            None,
            &[0., 0., 0., 0., 0., 0., 1., 1., 1., 1.],
            true,
        )
        .unwrap();
    e.remove_node(stale).unwrap();
    let rgba = check_pose(&mut e, a, b, A, B);
    let before = e.export_scene_glb_with_animations(false).unwrap();
    let stats = e.telemetry_json();
    for w in [
        &[][..],
        &[0.][..],
        &[0., 0., 0.][..],
        &[f32::NAN, 0.][..],
        &[f32::INFINITY, 0.][..],
        &[-0.125, 0.][..],
        &[1.125, 0.][..],
    ] {
        assert!(set(&mut e, m, a, w).is_err());
    }
    for n in [root, stale, foreign] {
        assert!(get(&e, m, n).is_err());
        assert!(set(&mut e, m, n, &EDIT).is_err());
    }
    assert!(get(&e, u32::MAX, a).is_err());
    assert!(set(&mut e, u32::MAX, a, &EDIT).is_err());
    assert_eq!(e.telemetry_json(), stats);
    assert_eq!(e.export_scene_glb_with_animations(false).unwrap(), before);
    assert_eq!(check_pose(&mut e, a, b, A, B), rgba);
    e.play_clip_at(m, 0, "once", 0., 0.5, 0.).unwrap();
    let clock = e.clip_state(m).unwrap();
    let frame = check_pose(&mut e, a, b, HALF, B);
    assert!(set(&mut e, m, a, &EDIT).is_err());
    assert_eq!(e.clip_state(m).unwrap(), clock);
    e.stop_clips(m, 0.25).unwrap();
    assert!(e.clip_state(m).unwrap().is_empty());
    assert!(set(&mut e, m, a, &EDIT).is_err());
    assert_eq!(check_pose(&mut e, a, b, HALF, B), frame);
    e.play_models(0.25).unwrap();
    set(&mut e, m, a, &EDIT).unwrap();
    // Native admission traps: modify only the test's shared geometry schema,
    // record the current weights, and require every denial to leave them intact.
    let geom = e.node_geometries(a).unwrap()[0];
    let handle = e.geometries.get(geom).unwrap().handle;
    let original = (**e.stage.meshes.get(handle).unwrap()).clone();
    let mut abnormal = original.clone();
    let mut targets = abnormal.morph_targets().to_vec();
    targets[0].normal_deltas = vec![[1., 0., 0.]; 3];
    abnormal.set_morph_targets(targets).unwrap();
    assert!(e.stage.meshes.replace(handle, abnormal).is_some());
    assert!(set(&mut e, m, a, &EDIT).is_err());
    assert_eq!(weights(&e, a), EDIT);
    let mut mismatch = original.clone();
    mismatch
        .set_morph_targets(original.morph_targets()[..1].to_vec())
        .unwrap();
    assert!(e.stage.meshes.replace(handle, mismatch).is_some());
    assert!(set(&mut e, m, a, &EDIT).is_err());
    assert_eq!(weights(&e, a), EDIT);
    // Strict overflow before state update, not a renderer failure afterward.
    let mut oversized = original.clone();
    let mut targets = oversized.morph_targets().to_vec();
    targets[0].position_deltas = vec![[2., 0., 0.]; 3];
    oversized.set_morph_targets(targets).unwrap();
    assert!(e.stage.meshes.replace(handle, oversized).is_some());
    let native = *e.nodes.get(a).unwrap();
    e.stage.set_node_morph_weights(native, vec![0., 0.]);
    e.set_node_scale(a, f32::MAX / 2., 1., 1.).unwrap();
    assert!(set(&mut e, m, a, &[1., 0.]).is_err());
    assert_eq!(weights(&e, a), [0., 0.]);
    e.set_node_scale(a, 1., 1., 1.).unwrap();
    assert!(e.stage.meshes.replace(handle, original).is_some());
    set(&mut e, m, a, &EDIT).unwrap();
    let g = e
        .create_geometry(
            vec![-0.1, -0.1, 0., 0.1, -0.1, 0., 0., 0.1, 0.],
            Some(vec![0, 1, 2]),
            None,
            None,
            None,
            None,
            None,
            None,
        )
        .unwrap();
    let mat = e.node_materials(a).unwrap()[0];
    e.set_node_mesh(a, g, mat).unwrap();
    assert!(get(&e, m, a).is_err());
    assert!(set(&mut e, m, a, &EDIT).is_err());
    // Real previously admitted authored skin + morph import, not manufactured metadata.
    let ribbon = include_bytes!("../../../tria-assets/fixtures/ribbon.glb");
    let skin_model = e.load_glb(ribbon, "skin", false).unwrap();
    let skin_root = e.model_root(skin_model).unwrap();
    let cloth = e
        .find_nodes(Some("Ribbon".into()), Some(skin_root))
        .unwrap()[0];
    let skin_weights = get(&e, skin_model, cloth).unwrap();
    assert!(!skin_weights.is_empty());
    assert!(set(&mut e, skin_model, cloth, &vec![0.5; skin_weights.len()]).is_err());
    assert_eq!(get(&e, skin_model, cloth).unwrap(), skin_weights);
    println!(
        "R73_MANUAL_MORPH native_denials=true invalid_weights=7 invalid_owner=4 active_and_fading=true normal_mismatch_overflow_skin=true replaced=true no_partial_commit=true"
    );
}
