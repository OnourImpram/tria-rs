//! Test-only authored animation clock/action controls on an independently literal GLB.
use super::*;

pub(super) const W: u32 = 96;
pub(super) const H: u32 = 72;
pub(super) const SOURCE: &str = r#"{"asset":{"version":"2.0","generator":"Tria R87 literal action clocks"},"buffers":[{"byteLength":72}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":8},{"buffer":0,"byteOffset":8,"byteLength":24},{"buffer":0,"byteOffset":32,"byteLength":24},{"buffer":0,"byteOffset":56,"byteLength":4},{"buffer":0,"byteOffset":60,"byteLength":12}],"accessors":[{"bufferView":0,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[2]},{"bufferView":1,"componentType":5126,"count":2,"type":"VEC3"},{"bufferView":2,"componentType":5126,"count":2,"type":"VEC3"},{"bufferView":3,"componentType":5126,"count":1,"type":"SCALAR","min":[0],"max":[0]},{"bufferView":4,"componentType":5126,"count":1,"type":"VEC3"}],"nodes":[{"name":"Panel"}],"scenes":[{"nodes":[0]}],"scene":0,"animations":[{"name":"A","samplers":[{"input":0,"output":1,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":0,"path":"translation"}}]},{"name":"B","samplers":[{"input":0,"output":2,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":0,"path":"translation"}}]},{"name":"C","samplers":[{"input":3,"output":4,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":0,"path":"translation"}}]}]}"#;
pub(super) const WORDS: [f32; 18] = [
    0., 2., 0., 0., 0., 8., 0., 0., 0., 0., 0., 0., 4., 0., 0., 0., 0., 1.,
];

pub(super) fn wire() -> Vec<u8> {
    let json_len = SOURCE.len().next_multiple_of(4);
    let mut out = b"glTF".to_vec();
    out.extend(2_u32.to_le_bytes());
    out.extend(((28 + json_len + WORDS.len() * 4) as u32).to_le_bytes());
    out.extend((json_len as u32).to_le_bytes());
    out.extend(b"JSON");
    out.extend(SOURCE.as_bytes());
    out.resize(20 + json_len, b' ');
    out.extend(((WORDS.len() * 4) as u32).to_le_bytes());
    out.extend(b"BIN\0");
    for v in WORDS {
        out.extend(v.to_le_bytes());
    }
    assert_eq!(out.len(), 1312);
    out
}

pub(super) fn literal() -> Vec<u8> {
    let mut out = [0u8, 0, 0, 255].repeat((W * H) as usize);
    let i = (4 * (H / 2 * W + W / 2)) as usize;
    out[i..i + 4].copy_from_slice(&[255, 0, 0, 255]);
    out
}

pub(super) fn fixture() -> (TriaEngine, u32, u32) {
    let mut e = TriaEngine::new(W, H).unwrap();
    e.set_camera_with_up(&[0., 0., 8.], &[0.; 3], &[0., 1., 0.], 0.9, 0.25, 32.)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e.set_post_process("toneMap", &[5.]).unwrap();
    let marker = e
        .create_geometry(
            vec![0.; 3],
            Some(vec![0]),
            Some(vec![0., 0., 1.]),
            None,
            None,
            None,
            None,
            Some("points".into()),
        )
        .unwrap();
    let mat = e
        .set_material(None, "unlit,baseColor", &[1., 1., 0., 0., 1.])
        .unwrap();
    e.add_node(
        "visible red marker",
        None,
        Some(marker),
        Some(mat),
        &[0., 0., 0., 0., 0., 0., 1., 1., 1., 1.],
        true,
    )
    .unwrap();
    let mut glb = wire();
    let model = e.load_glb(&glb, "R87 action fixture", false).unwrap();
    glb.fill(0);
    assert_eq!(e.model_clips(model).unwrap(), ["A", "B", "C"]);
    assert_eq!(e.model_durations(model).unwrap(), [2., 2., 0.]);
    let panel = e
        .find_nodes(Some("Panel".into()), Some(e.model_root(model).unwrap()))
        .unwrap();
    assert_eq!(panel.len(), 1);
    assert_eq!(e.render_cpu().unwrap(), literal());
    (e, model, panel[0])
}

#[derive(Debug, PartialEq)]
pub(super) struct State {
    json: String,
    glb: Vec<u8>,
    active_glb: Vec<u8>,
    telemetry: String,
    camera: Vec<f32>,
    resources: [usize; 7],
}
pub(super) fn state(e: &TriaEngine) -> State {
    State {
        json: e.export_scene_json().unwrap(),
        glb: e.export_scene_glb(false).unwrap(),
        active_glb: e.export_scene_glb(true).unwrap(),
        telemetry: e.telemetry_json(),
        camera: e.camera_values(),
        resources: [
            e.models.len(),
            e.nodes.len(),
            e.geometries.len(),
            e.materials.len(),
            e.textures.len(),
            e.stage.scene.len(),
            e.stage.meshes.len(),
        ],
    }
}
pub(super) fn bits_eq(a: &[f64], b: &[f64]) {
    assert_eq!(a.len(), b.len());
    for (x, y) in a.iter().zip(b) {
        assert_eq!(x.to_bits(), y.to_bits());
    }
}

// Read existing private fields, not the new bridge. Independently authored
// literal rows below are the actual expected clock/weight/action oracle.
pub(super) fn stored(e: &TriaEngine, id: u32) -> Vec<f64> {
    let m = e.models.get(id).unwrap();
    let mut out = Vec::new();
    for (i, a) in m.actions.iter().enumerate() {
        let duration = m.clips[a.clip].0.duration;
        let code = match a.playback {
            Playback::Once => 0.,
            Playback::Repeat => 1.,
            Playback::PingPong => 2.,
        };
        out.extend([
            a.clip as f64,
            a.time,
            f64::from(a.sample_time(duration)),
            f64::from(duration),
            f64::from(a.speed),
            code,
            f64::from(a.weight),
            f64::from(a.goal),
            f64::from(u8::from(a.moves(duration))),
            f64::from(u8::from(i + 1 == m.actions.len() && a.goal > 0.)),
        ]);
    }
    out
}

pub(super) fn primary(packet: &[f64]) -> Vec<f64> {
    packet
        .as_chunks::<10>()
        .0
        .iter()
        .find(|r| r[9] == 1.)
        .map_or_else(Vec::new, |r| vec![r[0], r[1], r[4]])
}

pub(super) fn drive(
    e: &mut TriaEngine,
    m: u32,
    n: u32,
    mut observe: impl FnMut(&TriaEngine, u32, &str, &[f64]),
) {
    let mut at = |e: &mut TriaEngine, name: &str, pose: [f32; 3], words: &[f64]| {
        bits_eq(&stored(e, m), words);
        bits_eq(&e.clip_state(m).unwrap(), &primary(words));
        assert_eq!(e.node_local_to_world(n, &[0.; 3]).unwrap(), pose, "{name}");
        assert_eq!(e.render_cpu().unwrap(), literal(), "{name}");
        observe(e, m, name, words);
    };
    at(e, "idle", [0.; 3], &[]);
    e.play_clip_at(m, 0, "repeat", 0., 0.25, 0.).unwrap();
    at(
        e,
        "a",
        [1., 0., 0.],
        &[0., 0.25, 0.25, 2., 0., 1., 1., 1., 0., 1.],
    );
    e.play_clip_at(m, 1, "once", 0., 0.5, 1.).unwrap();
    at(
        e,
        "cross",
        [1., 0., 0.],
        &[
            0., 0.25, 0.25, 2., 0., 1., 1., 0., 1., 0., 1., 0.5, 0.5, 2., 0., 0., 0., 1., 1., 1.,
        ],
    );
    assert!(e.update(0.25).unwrap());
    at(
        e,
        "quarter",
        [0.75, 0.25, 0.],
        &[
            0., 0.25, 0.25, 2., 0., 1., 0.75, 0., 1., 0., 1., 0.5, 0.5, 2., 0., 0., 0.25, 1., 1.,
            1.,
        ],
    );
    e.stop_clips(m, 1.).unwrap();
    at(
        e,
        "stop",
        [0.75, 0.25, 0.],
        &[
            0., 0.25, 0.25, 2., 0., 1., 0.75, 0., 1., 0., 1., 0.5, 0.5, 2., 0., 0., 0.25, 0., 1.,
            0.,
        ],
    );
    assert!(e.update(0.25).unwrap());
    at(
        e,
        "stop-quarter",
        [0.5, 0., 0.],
        &[0., 0.25, 0.25, 2., 0., 1., 0.5, 0., 1., 0.],
    );
    assert!(!e.update(0.5).unwrap());
    at(e, "drain", [0.; 3], &[]);
    e.play_clip_at(m, 0, "repeat", 0., 0.25, 1.).unwrap();
    at(
        e,
        "zero-in",
        [0.; 3],
        &[0., 0.25, 0.25, 2., 0., 1., 0., 1., 1., 1.],
    );
    e.stop_clips(m, 1.).unwrap();
    at(
        e,
        "zero-out",
        [0.; 3],
        &[0., 0.25, 0.25, 2., 0., 1., 0., 0., 0., 0.],
    );
    assert!(!e.update(0.).unwrap());
    at(e, "zero-pruned", [0.; 3], &[]);
    e.play_clip_at(m, 0, "pingpong", -1., 16_777_219.25, 0.)
        .unwrap();
    at(
        e,
        "ping",
        [3., 0., 0.],
        &[0., 3.25, 0.75, 2., -1., 2., 1., 1., 1., 1.],
    );
    assert!(e.update(0.5).unwrap());
    at(
        e,
        "ping-step",
        [5., 0., 0.],
        &[0., 2.75, 1.25, 2., -1., 2., 1., 1., 1., 1.],
    );
    e.set_clip_state(m, 2.75, -0.).unwrap();
    at(
        e,
        "paused",
        [5., 0., 0.],
        &[0., 2.75, 1.25, 2., -0., 2., 1., 1., 0., 1.],
    );
    e.play_clip_at(m, 0, "once", 1., 2., 0.).unwrap();
    assert!(!e.update(0.).unwrap());
    at(
        e,
        "once-end",
        [8., 0., 0.],
        &[0., 2., 2., 2., 1., 0., 1., 1., 0., 1.],
    );
    e.play_clip_at(m, 0, "once", -1., 0., 0.).unwrap();
    assert!(!e.update(0.).unwrap());
    at(
        e,
        "once-start",
        [0.; 3],
        &[0., 0., 0., 2., -1., 0., 1., 1., 0., 1.],
    );
    e.play_clip_at(m, 2, "repeat", f32::MAX, 1e100, 0.).unwrap();
    at(
        e,
        "zero-duration",
        [0., 0., 1.],
        &[2., 0., 0., 0., f64::from(f32::MAX), 1., 1., 1., 0., 1.],
    );
    assert!(!e.update(f32::MAX).unwrap());
    at(
        e,
        "zero-duration-tick",
        [0., 0., 1.],
        &[2., 0., 0., 0., f64::from(f32::MAX), 1., 1., 1., 0., 1.],
    );
    e.stop_clips(m, 0.).unwrap();
    at(e, "reset", [0.; 3], &[]);
    e.play_clip_at(m, 0, "once", 0., 0.25, 0.).unwrap();
    e.play_clip_at(m, 1, "once", 0., 0.5, 1.).unwrap();
    assert!(e.update(0.25).unwrap());
    at(
        e,
        "interrupt",
        [0.75, 0.25, 0.],
        &[
            0., 0.25, 0.25, 2., 0., 0., 0.75, 0., 1., 0., 1., 0.5, 0.5, 2., 0., 0., 0.25, 1., 1.,
            1.,
        ],
    );
    e.play_clip_at(m, 0, "repeat", 0., 0.5, 1.).unwrap();
    at(
        e,
        "replay-a",
        [1.5, 0.25, 0.],
        &[
            1., 0.5, 0.5, 2., 0., 0., 0.25, 0., 1., 0., 0., 0.5, 0.5, 2., 0., 1., 0.75, 1., 1., 1.,
        ],
    );
    assert!(e.update(0.125).unwrap());
    at(
        e,
        "replay-step",
        [1.75, 0.125, 0.],
        &[
            1., 0.5, 0.5, 2., 0., 0., 0.125, 0., 1., 0., 0., 0.5, 0.5, 2., 0., 1., 0.875, 1., 1.,
            1.,
        ],
    );
}

#[test]
fn r87_model_actions_native_existing_controls() {
    let (mut e, m, n) = fixture();
    drive(&mut e, m, n, |e, m, name, words| {
        let actual = stored(e, m);
        let p = e.clip_state(m).unwrap();
        bits_eq(&actual, words);
        println!("R87_ACTION_NATIVE_CONTROL {name} packet={actual:?} primary={p:?}");
    });
    println!(
        "R87_ACTION_NATIVE old_controls=true actual_stored_actions=true frame_exact=true native_primary_unchanged=true"
    );
}
