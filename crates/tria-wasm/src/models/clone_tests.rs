//! Copies of a loaded model: what they share, what is their own, and when it goes away.
use super::*;

const RIBBON: &[u8] = include_bytes!("../../../tria-assets/fixtures/ribbon.glb");
const GALLERY: &[u8] = include_bytes!("../../../tria-assets/fixtures/gallery.glb");
const STILL: [f32; 10] = [0., 0., 0., 0., 0., 0., 1., 1., 1., 1.];
const LEFT: [f32; 10] = [-0.6, 0.1, 0., 0., 0.6, 0., 0.8, 0.5, 0.5, 0.5];

fn engine() -> TriaEngine {
    let mut e = TriaEngine::new(64, 64).unwrap();
    e.set_camera(0., 0., 4., 0., 0., 0., 0.9, 0.1, 100.)
        .unwrap();
    e
}

fn place(e: &mut TriaEngine, model: u32, trs: &[f32]) {
    let root = *e.nodes.get(e.model_root(model).unwrap()).unwrap();
    *e.stage.scene.node_mut(root).unwrap().transform_mut() = transform_from(trs).unwrap();
}

fn copy(e: &mut TriaEngine, model: u32, trs: &[f32]) -> u32 {
    e.clone_model(model, "copy", None, trs, true, true).unwrap()
}

fn find(e: &TriaEngine, model: u32, name: &str) -> u32 {
    let root = e.model_root(model).unwrap();
    e.find_nodes(Some(name.into()), Some(root)).unwrap()[0]
}

fn remove(e: &mut TriaEngine, model: u32) {
    e.remove_node(e.model_root(model).unwrap()).unwrap();
}

/// Everything that a model can leave behind.
fn held(e: &TriaEngine) -> [usize; 10] {
    [
        e.nodes.len(),
        e.node_numbers.len(),
        e.stage.scene.len(),
        e.models.len(),
        e.geometries.len(),
        e.stage.meshes.len(),
        e.materials.len(),
        e.stage.materials.len(),
        e.textures.len(),
        e.stage.skin_palettes.len() - e.free_palettes.len(),
    ]
}

#[test]
fn a_copy_looks_like_a_second_load_at_every_time() {
    let [mut loaded, mut copied] = [engine(), engine()];
    let a = loaded.load_glb(RIBBON, "a", true).unwrap();
    let b = loaded.load_glb(RIBBON, "b", true).unwrap();
    place(&mut loaded, b, &LEFT);
    let c = copied.load_glb(RIBBON, "a", true).unwrap();
    let d = copy(&mut copied, c, &LEFT);
    let still = copied.render_cpu().unwrap();
    assert_eq!(still, loaded.render_cpu().unwrap());
    assert_eq!(copied.last_draw_count, 2);
    for time in [0., 0.3, 1.] {
        for (e, [first, second]) in [(&mut loaded, [a, b]), (&mut copied, [c, d])] {
            e.play_clip(first, 0, "once", 1., 1. - time, 0.).unwrap();
            e.play_clip(second, 0, "once", 1., time, 0.).unwrap();
        }
        let seen = copied.render_cpu().unwrap();
        assert!(seen == loaded.render_cpu().unwrap(), "differs at {time}");
        assert_ne!(seen, still);
    }
}

#[test]
fn copies_play_by_themselves_also_copies_of_copies() {
    let mut e = engine();
    let a = e.load_glb(RIBBON, "a", true).unwrap();
    let rest = e.node_values(find(&e, a, "Lift")).unwrap();
    e.play_clip(a, 0, "once", 0., 1., 0.).unwrap();
    let up = e.node_values(find(&e, a, "Lift")).unwrap();
    assert_ne!(up, rest);

    // The source plays, the copy does not and stands in the pose of the file.
    let b = copy(&mut e, a, &LEFT);
    let c = copy(&mut e, b, &STILL);
    let lifts = [a, b, c].map(|id| find(&e, id, "Lift"));
    let cloths = [a, b, c].map(|id| find(&e, id, "Ribbon"));
    let pose = |e: &TriaEngine| lifts.map(|id| e.node_values(id).unwrap());
    let weights = |e: &TriaEngine| {
        [(a, 0), (b, 1), (c, 2)].map(|(id, at)| e.model_morph_weights(id, cloths[at]).unwrap())
    };
    assert_eq!(pose(&e), [up.clone(), rest.clone(), rest.clone()]);
    assert_ne!(weights(&e)[0], weights(&e)[1]);
    assert_eq!(weights(&e)[1], weights(&e)[2]);
    for id in [b, c] {
        assert!(e.clip_state(id).unwrap().is_empty());
        assert_eq!(e.model_clips(id).unwrap(), e.model_clips(a).unwrap());
        assert_eq!(
            e.model_materials(id).unwrap(),
            e.model_materials(a).unwrap()
        );
    }

    e.play_clip(c, 0, "once", 0., 1., 0.).unwrap();
    assert_eq!(pose(&e), [up.clone(), rest.clone(), up.clone()]);
    e.stop_clips(a, 0.).unwrap();
    assert_eq!(pose(&e), [rest.clone(), rest.clone(), up.clone()]);
    e.play_clip(b, 0, "repeat", 1., 0.25, 0.).unwrap();
    assert!(e.update(0.25).unwrap());
    assert_eq!(e.clip_state(b).unwrap(), [0., 0.5, 1.]);
    let now = pose(&e);
    assert!(now[1] != rest && now[1] != up);
    assert_eq!([&now[0], &now[2]], [&rest, &up]);

    // The copies go on without the model that the clips were loaded for.
    remove(&mut e, a);
    e.play_clip(b, 0, "once", 0., 1., 0.).unwrap();
    assert_eq!(e.node_values(lifts[1]).unwrap(), up);
}

#[test]
fn a_still_model_gives_its_pose_and_changes_to_the_copy() {
    let mut e = engine();
    let a = e.load_glb(RIBBON, "a", true).unwrap();
    let (lift, cloth) = (find(&e, a, "Lift"), find(&e, a, "Ribbon"));
    e.set_node_position(lift, 0.1, 0.7, 0.).unwrap();
    let paint = e
        .set_material(None, "unlit,baseColor", &[1., 1., 0., 0., 1.])
        .unwrap();
    e.set_node_material(cloth, paint).unwrap();
    let ball = e.primitive_geometry("sphere").unwrap();
    // On a bone: a thing, and another model.
    e.add_node("held", Some(lift), Some(ball), Some(paint), &STILL, true)
        .unwrap();
    let sword = e.load_glb(RIBBON, "sword", true).unwrap();
    e.set_node_parent(e.model_root(sword).unwrap(), Some(lift), false)
        .unwrap();
    let before = held(&e);

    let b = copy(&mut e, a, &STILL);
    let root = e.model_root(b).unwrap();
    assert_eq!(
        e.node_values(find(&e, b, "Lift")).unwrap(),
        e.node_values(lift).unwrap()
    );
    assert_eq!(e.node_materials(find(&e, b, "Ribbon")).unwrap(), [paint]);
    assert_eq!(e.node_geometries(find(&e, b, "held")).unwrap(), [ball]);
    let names = |name: &str| e.find_nodes(Some(name.into()), Some(root)).unwrap().len();
    assert_eq!([names("Ribbon"), names("sword")], [1, 0]);
    let after = held(&e);
    assert_eq!(after[3], before[3] + 1);
    assert_eq!(after[4..9], before[4..9]);
    assert_eq!(after[9], before[9] + 1);

    // Below its own source it is a model like the sword: not copied, but removed with it.
    let inner = e
        .clone_model(a, "inner", Some(lift), &STILL, true, true)
        .unwrap();
    let c = copy(&mut e, a, &STILL);
    let count = |id| e.subtree(Some(e.model_root(id).unwrap())).unwrap().len();
    assert_eq!(count(c), count(b));
    remove(&mut e, a);
    assert!(e.model_root(inner).is_err() && e.model_root(sword).is_err());
    remove(&mut e, b);
    remove(&mut e, c);
    assert_eq!(held(&e), [0, 0, 0, 0, 1, 1, 1, 1, 0, 0]);
}

#[test]
fn shared_resources_go_with_the_last_user_in_any_order() {
    for file in [RIBBON, GALLERY] {
        for order in [[0, 1, 2], [2, 1, 0], [1, 0, 2], [1, 2, 0]] {
            let mut e = engine();
            let empty = held(&e);
            let a = e.load_glb(file, "a", true).unwrap();
            let one = held(&e);
            let b = copy(&mut e, a, &LEFT);
            let models = [a, b, copy(&mut e, b, &STILL)];
            let three = held(&e);
            assert_eq!(three[4..9], one[4..9]);
            assert_eq!([three[0], three[9]], [one[0] * 3, one[9] * 3]);

            // What the last one does not show itself must stay for it as well.
            let last = models[order[2]];
            let materials = e.model_materials(last).unwrap();
            let shown = e.subtree(Some(e.model_root(last).unwrap())).unwrap();
            for node in shown {
                e.stage.restore_node_bindings(node, Vec::new()).unwrap();
            }
            for at in &order[..2] {
                remove(&mut e, models[*at]);
                assert_eq!(held(&e)[4..9], one[4..9]);
            }
            assert_eq!(e.model_materials(last).unwrap(), materials);
            remove(&mut e, last);
            assert_eq!(held(&e), empty);
            assert!(e.free_palettes.is_empty());
        }
        // All in one go.
        let mut e = engine();
        let empty = held(&e);
        let group = e.add_node("all", None, None, None, &STILL, true).unwrap();
        let a = e.load_glb(file, "a", true).unwrap();
        e.set_node_parent(e.model_root(a).unwrap(), Some(group), false)
            .unwrap();
        e.clone_model(a, "b", Some(group), &STILL, true, true)
            .unwrap();
        e.remove_node(group).unwrap();
        assert_eq!(held(&e), empty);
    }
}

#[test]
fn a_refused_copy_changes_nothing() {
    let mut e = engine();
    let a = e.load_glb(RIBBON, "a", true).unwrap();
    let gone = copy(&mut e, a, &STILL);
    let gone_root = e.model_root(gone).unwrap();
    remove(&mut e, gone);
    let nan = [f32::NAN, 0., 0., 0., 0., 0., 1., 1., 1., 1.];
    let flat = [0.; 10];
    let refuse = |e: &mut TriaEngine, id, parent, trs: &[f32], what: &str| {
        let revision = e.stage.scene.revision();
        let (before, json) = (held(e), e.export_scene_json().unwrap());
        let error = e
            .clone_model(id, "copy", parent, trs, true, true)
            .unwrap_err()
            .0;
        assert!(error.contains(what), "{error}");
        assert_eq!(held(e), before);
        assert_eq!(e.stage.scene.revision(), revision);
        assert_eq!(e.export_scene_json().unwrap(), json);
        assert!(e.free_palettes.is_empty());
    };
    refuse(&mut e, gone, None, &STILL, "`modelId`");
    refuse(&mut e, a, Some(gone_root), &STILL, "`nodeId`");
    refuse(&mut e, a, None, &nan, "`position`");
    refuse(&mut e, a, None, &flat, "`rotation`");
    refuse(&mut e, a, None, &STILL[..9], "10 numbers");
    // A mesh cannot follow a joint that the copy would not have.
    let lift = find(&e, a, "Lift");
    let home = e.node_parent(lift).unwrap();
    e.set_node_parent(lift, None, true).unwrap();
    refuse(&mut e, a, None, &STILL, "joint");
    // Nor a mesh in the model that another model moves.
    e.set_node_parent(lift, home, true).unwrap();
    let other = e.load_glb(RIBBON, "other", true).unwrap();
    let foreign = find(&e, other, "Ribbon");
    e.set_node_parent(foreign, Some(lift), true).unwrap();
    refuse(&mut e, a, None, &STILL, "skin");
    e.remove_node(foreign).unwrap();
    copy(&mut e, a, &STILL);
}

#[test]
fn a_copy_without_removed_and_moved_parts_plays_the_rest() {
    let mut e = engine();
    let a = e.load_glb(RIBBON, "a", true).unwrap();
    // The mesh is outside: the model still bends it, but a copy has only the skeleton.
    let cloth = find(&e, a, "Ribbon");
    e.set_node_parent(cloth, None, true).unwrap();
    let b = copy(&mut e, a, &STILL);
    let root = e.model_root(b).unwrap();
    assert!(
        e.find_nodes(Some("Ribbon".into()), Some(root))
            .unwrap()
            .is_empty()
    );
    e.play_clip(b, 0, "once", 0., 1., 0.).unwrap();
    // Without the animated bone there is nothing left to move.
    let lift = find(&e, a, "Lift");
    e.remove_node(lift).unwrap();
    let c = copy(&mut e, a, &STILL);
    e.play_clip(c, 0, "once", 1., 0.5, 0.).unwrap();
    e.update(0.1).unwrap();
    e.render_cpu().unwrap();
    assert_eq!(e.model_durations(c).unwrap(), [1.0]);
}

#[test]
fn a_copy_has_the_lights_of_the_model_or_none() {
    let json = r#"{"asset":{"version":"2.0"},"extensionsUsed":["KHR_lights_punctual"],
      "extensions":{"KHR_lights_punctual":{"lights":[{"type":"directional"},{"type":"point"}]}},
      "nodes":[{"name":"sun","extensions":{"KHR_lights_punctual":{"light":0}}},
      {"name":"lamp","translation":[0,2,0],"extensions":{"KHR_lights_punctual":{"light":1}}}],
      "scenes":[{"nodes":[0,1]}],"scene":0}"#;
    let mut e = engine();
    e.clear_sun();
    let a = e.gltf_from(json, "a", true, |_| None).unwrap();
    let turned = [3., 0., 0., 0., 1., 0., 0., 1., 1., 1.];
    let dark = e.clone_model(a, "b", None, &turned, true, false).unwrap();
    e.move_lights().unwrap();
    assert_eq!(e.stage.lights.sun.unwrap().direction.z, 1.);
    assert_eq!(e.stage.lights.points.len(), 1);
    // Nothing to copy from one that has no lights itself.
    let none = copy(&mut e, dark, &STILL);
    assert_eq!(e.stage.lights.points.len(), 1);

    e.stage.lights.points[0].intensity = 7.;
    let b = copy(&mut e, a, &turned);
    e.move_lights().unwrap();
    let ids = e.light_ids();
    assert_eq!(ids.len(), 2);
    assert_ne!(ids[0], ids[1]);
    let lamp = e.stage.lights.points[1];
    assert_eq!(
        (lamp.position.x, lamp.position.y, lamp.intensity),
        (3., 2., 7.)
    );
    assert_eq!(e.stage.lights.sun.unwrap().direction.z, -1.);
    remove(&mut e, b);
    assert_eq!(e.light_ids(), ids[..1]);
    assert_eq!(e.stage.lights.sun.unwrap().direction.z, 1.);
    // The sun of the source goes, that of a copy stays.
    let b = copy(&mut e, a, &turned);
    for id in [a, dark, none] {
        remove(&mut e, id);
    }
    e.move_lights().unwrap();
    assert_eq!(e.stage.lights.sun.unwrap().direction.z, -1.);
    remove(&mut e, b);
    assert!(e.stage.lights.sun.is_none() && e.light_ids().is_empty());
}

#[test]
fn an_export_has_the_skins_and_clips_of_the_copies() {
    let mut e = engine();
    let a = e.load_glb(RIBBON, "a", true).unwrap();
    copy(&mut e, a, &LEFT);
    let glb = e.export_scene_glb_with_animations(false).unwrap();
    let mut again = engine();
    let model = again.load_glb(&glb, "again", false).unwrap();
    assert_eq!(again.model_clips(model).unwrap().len(), 2);
    assert_eq!(again.stage.skin_palettes.len(), 2);
    let root = again.model_root(model).unwrap();
    let lifts = again.find_nodes(Some("Lift".into()), Some(root)).unwrap();
    let rest = lifts
        .clone()
        .into_iter()
        .map(|id| again.node_values(id).unwrap());
    let rest: Vec<_> = rest.collect();
    again.play_clip(model, 1, "once", 0., 1., 0.).unwrap();
    assert_eq!(again.node_values(lifts[0]).unwrap(), rest[0]);
    assert_ne!(again.node_values(lifts[1]).unwrap(), rest[1]);
}

#[test]
fn skins_are_computed_only_after_a_node_changed() {
    let mut e = engine();
    let a = e.load_glb(RIBBON, "a", true).unwrap();
    e.pose_skins().unwrap();
    let mark = SkinPalette::new(vec![Mat4::IDENTITY; 7]);
    e.stage.skin_palettes[0] = mark.clone();
    e.pose_skins().unwrap();
    assert_eq!(e.stage.skin_palettes[0], mark);
    let b = copy(&mut e, a, &STILL);
    e.pose_skins().unwrap();
    assert_ne!(e.stage.skin_palettes[0], mark);
    assert_eq!(e.stage.skin_palettes[0], e.stage.skin_palettes[1]);
    // A palette that another model had before.
    remove(&mut e, b);
    e.pose_skins().unwrap();
    let c = e.load_glb(RIBBON, "c", true).unwrap();
    e.play_clip(c, 0, "once", 0., 1., 0.).unwrap();
    e.pose_skins().unwrap();
    assert!(!e.stage.skin_palettes[1].matrices.is_empty());
    assert_ne!(e.stage.skin_palettes[0], e.stage.skin_palettes[1]);
}

#[test]
fn a_copy_names_its_own_nodes_for_the_cameras_of_the_file() {
    use super::r83_authored_cameras_controls::{LIMIT, SOURCE, glb};
    let live = |e: &TriaEngine, model: u32| -> Vec<(u32, u32)> {
        let packet = e.model_authored_camera_snapshot(model, LIMIT).unwrap();
        let word = |at: usize| u32::from_le_bytes(packet[at..at + 4].try_into().unwrap());
        let at = 16 + 32 * word(4) as usize;
        (0..word(8) as usize)
            .map(|i| (word(at + 16 * i + 8), word(at + 16 * i + 12)))
            .collect()
    };
    let mut e = engine();
    let first = e.load_glb(&glb(SOURCE), "first", false).unwrap();
    let before = live(&e, first);
    let copy = e.clone_model(first, "copy", None, &LEFT, true, false);
    let copy = copy.unwrap();
    let copied = live(&e, copy);
    assert_eq!(copied.len(), before.len());
    for (old, new) in before.iter().zip(&copied) {
        assert_eq!(old.0, new.0);
        if old.0 == 1 {
            assert_ne!(old.1, new.1);
            let name = e.node_name(old.1).unwrap();
            assert_eq!(e.node_name(new.1).unwrap(), name);
        }
    }
    // The copy keeps its cameras when the first model goes.
    e.remove_node(e.model_root(first).unwrap()).unwrap();
    assert_eq!(live(&e, copy), copied);
}
