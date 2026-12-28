//! Test-only independent actual default Studio and existing Motion reference for local clip preview.
use super::*;

const MOVING: &str = "R88AnimatedTriangle";
const ANCHOR: &str = "R88StaticTriangle";

fn glb(which: usize) -> Vec<u8> {
    let mut bin = Vec::new();
    for value in [-0.375_f32, -0.375, 0.0, 0.375, -0.375, 0.0, 0.0, 0.5, 0.0] {
        bin.extend_from_slice(&value.to_le_bytes());
    }
    for _ in 0..3 {
        for value in [0.0_f32, 0.0, 1.0] {
            bin.extend_from_slice(&value.to_le_bytes());
        }
    }
    for value in [0_u16, 1, 2] {
        bin.extend_from_slice(&value.to_le_bytes());
    }
    bin.resize(80, 0);
    // Two input time accessors and two distinct linear translation channels.
    for value in [
        0.0_f32, 1.0, 0.0, 2.0, -0.375, 0.0, 0.0, 0.125, 0.0, 0.0, -0.375, 0.0, 0.0, 0.625, 0.0,
        0.0,
    ] {
        bin.extend_from_slice(&value.to_le_bytes());
    }
    assert_eq!(bin.len(), 144);
    let short = r#"{"name":"Short 1s","samplers":[{"input":3,"output":5,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":0,"path":"translation"}}]}"#;
    let long = r#"{"name":"Long 2s","samplers":[{"input":4,"output":6,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":0,"path":"translation"}}]}"#;
    let animations = match which {
        0 => String::new(),
        1 => format!(r#","animations":[{short}]"#),
        2 => format!(r#","animations":[{short},{long}]"#),
        _ => panic!("unknown fixture"),
    };
    let template = r#"{"asset":{"version":"2.0","generator":"Tria R88 authored clip preview"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0,1]}],"nodes":[{"name":"R88AnimatedTriangle","mesh":0,"translation":[-0.375,0,0]},{"name":"R88StaticTriangle","mesh":1,"translation":[0,-0.75,0]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]}],"materials":[{"extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1]}},{"extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0,0,1,1]}}],"buffers":[{"byteLength":144}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":6,"target":34963},{"buffer":0,"byteOffset":80,"byteLength":8},{"buffer":0,"byteOffset":88,"byteLength":8},{"buffer":0,"byteOffset":96,"byteLength":24},{"buffer":0,"byteOffset":120,"byteLength":24}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.375,-0.375,0],"max":[0.375,0.5,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"},{"bufferView":3,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]},{"bufferView":4,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[2]},{"bufferView":5,"componentType":5126,"count":2,"type":"VEC3"},{"bufferView":6,"componentType":5126,"count":2,"type":"VEC3"}]__ANIM__}"#;
    let mut json = template.replace("__ANIM__", &animations).into_bytes();
    json.resize(json.len().next_multiple_of(4), b' ');
    let mut result = b"glTF".to_vec();
    for value in [
        2_u32,
        u32::try_from(28 + json.len() + bin.len()).unwrap(),
        u32::try_from(json.len()).unwrap(),
        0x4e4f534a,
    ] {
        result.extend_from_slice(&value.to_le_bytes());
    }
    result.extend_from_slice(&json);
    result.extend_from_slice(&u32::try_from(bin.len()).unwrap().to_le_bytes());
    result.extend_from_slice(&0x004e4942_u32.to_le_bytes());
    result.extend_from_slice(&bin);
    result
}

fn render(frame: &Frame) -> Vec<u8> {
    let mut fb = SoftwareFramebuffer::new(128, 96).unwrap();
    fb.render(frame).unwrap();
    let p = fb.rgba8();
    assert_eq!(p.len(), 128 * 96 * 4);
    assert!(p.as_chunks::<4>().0.iter().any(|v| v != &p[..4]));
    p.to_vec()
}
fn sample(
    e: &mut Exhibit,
    clip: usize,
    time: f32,
    expected_x: f32,
    policy: Option<Playback>,
) -> (Vec<u8>, String) {
    let nodes = e.stage.scene.world_nodes().unwrap();
    assert_eq!(nodes.len(), 2);
    let ids = [nodes[0].id, nodes[1].id];
    let bindings = ids.map(|id| e.stage.node_bindings(id).to_vec());
    assert_eq!(bindings.each_ref().map(Vec::len), [1, 1]);
    let settings = e.settings;
    e.set_clip(clip);
    let (old_frame, cam) = e.frame_sized(128, 96, time, 0.0, 0.0, 1.0, -0.28).unwrap();
    let before = e.export_scene_json().unwrap();
    // Native reference only: use the existing independent model Motion sampler
    // after a real default Studio capture, at the same scene clock and camera.
    // This is not a candidate preview API or a second implementation of loop math.
    let frame = if let Some(p) = policy {
        e.motion.sample_gpu(&mut e.stage, clip, time, p).unwrap();
        let mut f = e
            .stage
            .extract_with_camera(
                cam.view_matrix().unwrap(),
                cam.projection_matrix().unwrap(),
                cam.eye(),
                false,
            )
            .unwrap();
        f.sun = old_frame.sun;
        f.ambient = old_frame.ambient;
        f.clear = old_frame.clear;
        f
    } else {
        old_frame
    };
    assert_eq!(e.active_clip, clip);
    assert_eq!(e.last_time, Some(time));
    assert_eq!(e.last_camera, Some(cam));
    assert_eq!(frame.time, time);
    assert_eq!(e.settings, settings);
    assert_eq!(
        e.stage
            .scene
            .world_nodes()
            .unwrap()
            .iter()
            .map(|n| n.id)
            .collect::<Vec<_>>(),
        ids
    );
    for (i, id) in ids.into_iter().enumerate() {
        assert_eq!(e.stage.node_bindings(id), bindings[i]);
        let n = e.stage.scene.node(id).unwrap();
        assert_eq!(n.name(), [MOVING, ANCHOR][i]);
        assert!(n.is_visible());
        assert_eq!(
            n.transform().translation(),
            if i == 0 {
                Vec3::new(expected_x, 0.0, 0.0)
            } else {
                Vec3::new(0.0, -0.75, 0.0)
            }
        );
    }
    assert_eq!(frame.draws.len(), 2);
    assert!(e.chosen.is_none() && !e.can_undo() && !e.can_redo());
    let document = e.export_scene_json().unwrap();
    let mut actual = SceneDocument::from_json(&document).unwrap();
    let old = SceneDocument::from_json(&before).unwrap();
    assert_eq!(actual.time, time);
    assert_eq!(actual.nodes[0].translation, [expected_x, 0., 0.]);
    assert_eq!(actual.nodes[1].translation, [0., -0.75, 0.]);
    actual.nodes[0].translation = old.nodes[0].translation;
    assert_eq!(actual, old);
    let has = e.motion.clips().len() > 0;
    assert_eq!(e.can_export_static_glb(), !has);
    if has {
        assert!(e.export_static_glb().is_err());
    }
    (render(&frame), document)
}
fn save(out: &Option<std::path::PathBuf>, name: &str, bytes: &[u8]) {
    if let Some(dir) = out {
        let path = dir.join(name);
        assert!(!path.exists());
        std::fs::write(path, bytes).unwrap();
    }
}

#[test]
fn r88_native_default_ping_pong_and_independent_existing_preview_references() {
    let out = std::env::var_os("TRIA_R88_CLIP_PREVIEW_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    let fixtures = [glb(0), glb(1), glb(2)];
    for (name, bytes) in ["r88-no-clips.glb", "r88-one-clip.glb", "r88-two-clips.glb"]
        .into_iter()
        .zip(&fixtures)
    {
        save(&out, name, bytes);
    }
    let mut e = Exhibit::load(&fixtures[2]).unwrap();
    assert_eq!(
        e.clips_json(),
        r#"[{"index":0,"name":"Short 1s","duration":1.0000},{"index":1,"name":"Long 2s","duration":2.0000}]"#
    );
    let rows = [
        ("short-zero", 2, 0, 0., -0.375, None, "ping-pong"),
        ("short-turn", 2, 0, 1., 0.125, None, "ping-pong"),
        ("short-return", 2, 0, 2., -0.375, None, "ping-pong"),
        ("long-zero", 2, 1, 0., -0.375, None, "ping-pong"),
        ("long-loop-sampled", 2, 1, 0.5, -0.125, None, "ping-pong"),
        ("long-turn", 2, 1, 2., 0.625, None, "ping-pong"),
        ("long-mid", 2, 1, 2.5, 0.375, None, "ping-pong"),
        ("long-return", 2, 1, 4., -0.375, None, "ping-pong"),
        (
            "ref-repeat-mid",
            2,
            1,
            2.5,
            -0.125,
            Some(Playback::Repeat),
            "repeat",
        ),
        (
            "ref-hold-mid",
            2,
            1,
            2.5,
            0.625,
            Some(Playback::Once),
            "hold",
        ),
        (
            "ref-hold-end",
            2,
            1,
            4.,
            0.625,
            Some(Playback::Once),
            "hold",
        ),
        (
            "ref-repeat-turn",
            2,
            1,
            2.,
            -0.375,
            Some(Playback::Repeat),
            "repeat",
        ),
        (
            "ref-short-hold",
            2,
            0,
            2.5,
            0.125,
            Some(Playback::Once),
            "hold",
        ),
        ("short-mid", 2, 0, 2.5, -0.125, None, "ping-pong"),
        ("static", 0, 0, 0., -0.375, None, "ping-pong"),
        ("single", 1, 0, 0., -0.375, None, "ping-pong"),
    ];
    let mut images = std::collections::BTreeMap::new();
    let mut docs = std::collections::BTreeMap::new();
    let mut markers = Vec::new();
    for (name, asset, clip, clock, x, policy, tag) in rows {
        let mut fresh = Exhibit::load(&fixtures[asset]).unwrap();
        assert_eq!(fresh.motion.clips().len(), asset);
        let (pixels, doc) = sample(&mut fresh, clip, clock, x, policy);
        if policy.is_none() && asset == 2 {
            assert_eq!(
                (pixels.clone(), doc.clone()),
                sample(&mut e, clip, clock, x, None)
            );
        }
        if asset == 0 {
            save(
                &out,
                "native-static.glb",
                &fresh.export_static_glb().unwrap(),
            );
        }
        save(&out, &format!("native-{name}.rgba"), &pixels);
        save(&out, &format!("native-{name}.json"), doc.as_bytes());
        let row = format!(
            r#"{{"name":"{name}","asset":{asset},"clip":{clip},"clock":{clock},"movingX":{x},"policy":"{tag}","manualNativeReference":{},"rgbaBytes":{}}}"#,
            policy.is_some(),
            pixels.len()
        );
        println!("R88_CLIP_PREVIEW_NATIVE {row}");
        markers.push(row);
        images.insert(name, pixels);
        docs.insert(name, doc);
    }
    for (a, b) in [
        ("ref-repeat-mid", "long-loop-sampled"),
        ("ref-hold-mid", "long-turn"),
        ("ref-hold-end", "long-turn"),
        ("ref-repeat-turn", "long-zero"),
        ("ref-short-hold", "short-turn"),
    ] {
        assert_eq!(images[a], images[b], "{a} {b}");
    }
    for (a, b) in [
        ("long-mid", "ref-repeat-mid"),
        ("long-mid", "ref-hold-mid"),
        ("ref-repeat-mid", "ref-hold-mid"),
        ("long-return", "ref-hold-end"),
    ] {
        assert_ne!(images[a], images[b], "{a} {b}");
    }
    for (a, b) in [
        ("long-mid", "ref-repeat-mid"),
        ("long-mid", "ref-hold-mid"),
        ("long-return", "ref-hold-end"),
        ("short-mid", "ref-short-hold"),
    ] {
        let mut other = SceneDocument::from_json(&docs[b]).unwrap();
        let baseline = SceneDocument::from_json(&docs[a]).unwrap();
        other.nodes[0].translation = baseline.nodes[0].translation;
        assert_eq!(other, baseline);
    }
    let oracle = format!(
        r#"{{"schema":"tria-r88-native-clip-preview-v1","viewport":[128,96],"rows":[{}],"nativeReferenceOnly":true,"defaultPingPongUnchanged":true,"manualMotionSameClockAndCamera":true,"samePosePixelReference":true,"exactUnrelatedDocumentAndBindings":true,"animatedStaticExportDenied":true,"zeroClipStaticExport":true,"singleClipRetained":true}}"#,
        markers.join(",")
    );
    save(&out, "oracle.json", oracle.as_bytes());
    println!("R88_CLIP_PREVIEW_CONTROL {oracle}");
}
