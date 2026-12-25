//! Retained imported clips, without baking the live clock or rest geometry.
use super::*;

#[cfg(feature = "assets")]
#[test]
fn r54_ribbon_retains_skin_morph_and_original_clip_in_explicit_snapshot() {
    use tria::assets::{Limits, load_gltf_with_sampler_filters};
    let source = include_bytes!("../../tria-assets/fixtures/ribbon.glb");
    let make = || {
        let mut e = TriaEngine::new(65, 65).unwrap();
        e.set_camera(0., 0., 4., 0., 0., 0., 0.9, 0.1, 100.)
            .unwrap();
        e.set_clear_color(0., 0., 0., 1.).unwrap();
        e
    };
    let mut e = make();
    let default = e.export_scene_glb(false).unwrap();
    assert_eq!(e.export_scene_glb_with_animations(false).unwrap(), default);
    let model = e.load_glb(source, "Original", false).unwrap();
    let root = e.model_root(model).unwrap();
    e.play_clip_at(model, 0, "once", 0., 0.5, 0.).unwrap();
    let snapshot = e.export_scene_glb(false).unwrap();
    let prior = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    let clock = e.clip_state(model).unwrap();
    let glb = e.export_scene_glb_with_animations(false).unwrap();
    assert_eq!(e.export_scene_glb_with_animations(false).unwrap(), glb);
    assert_eq!(e.export_scene_glb(false).unwrap(), snapshot);
    assert_eq!(e.export_scene_json().unwrap(), prior);
    assert_eq!(e.telemetry_json(), telemetry);
    assert_eq!(e.clip_state(model).unwrap(), clock);
    let parse = |bytes: &[u8]| {
        load_gltf_with_sampler_filters(bytes, Limits::default(), |_| {
            panic!("no external dependency")
        })
        .unwrap()
    };
    let old = parse(&snapshot);
    assert!(old.asset().animations.is_empty());
    let original = parse(source);
    let parsed = parse(&glb);
    let old = &original.asset().animations[0];
    let new = &parsed.asset().animations[0];
    assert_eq!(parsed.asset().animations.len(), 1);
    assert_eq!(new.name, "Lift and billow");
    assert_eq!(new.duration, old.duration);
    let weights: Vec<_> = new.morph_channels().collect();
    let prior_weights: Vec<_> = old.morph_channels().collect();
    assert_eq!(weights.len(), prior_weights.len());
    assert!(!weights.is_empty());
    for (a, b) in weights.iter().zip(prior_weights) {
        assert_eq!(a.target_count, b.target_count);
        assert_eq!(a.interpolation, b.interpolation);
        assert_eq!(a.times, b.times);
        assert_eq!(a.values, b.values);
    }
    assert!(!parsed.asset().skins.is_empty());

    let mut back = make();
    let next = back.load_glb(&glb, "Re-imported", false).unwrap();
    let new_root = back.model_root(next).unwrap();
    assert_eq!(
        back.model_clips(next).unwrap(),
        e.model_clips(model).unwrap()
    );
    assert_eq!(
        back.model_durations(next).unwrap(),
        e.model_durations(model).unwrap()
    );
    for time in [0., 0.25, 0.5, 0.75, 1.] {
        e.play_clip_at(model, 0, "once", 0., time, 0.).unwrap();
        back.play_clip_at(next, 0, "once", 0., time, 0.).unwrap();
        let a = e.world_bounds(Some(root)).unwrap();
        let b = back.world_bounds(Some(new_root)).unwrap();
        for (x, y) in a.iter().zip(&b) {
            assert!((x - y).abs() < 1e-5, "{time}: {a:?} vs {b:?}");
        }
        assert_eq!(e.render_cpu().unwrap(), back.render_cpu().unwrap());
    }
}

#[cfg(not(feature = "assets"))]
#[test]
fn r54_base_module_explicit_imported_animation_capability_is_rejected() {
    let e = TriaEngine::new(8, 8).unwrap();
    let prior = e.export_scene_glb(false).unwrap();
    let error = e.export_scene_glb_with_animations(false).unwrap_err().0;
    assert!(error.contains("asset-capable module"), "{error}");
    assert_eq!(e.export_scene_glb(false).unwrap(), prior);
}
