//! Test-only: the native imported multi-clip animation already has independent
//! durations and a real PingPong sampler. The browser timeline must select them.
use super::*;

const MOVING: &str = "R76AnimatedTriangle";
const ANCHOR: &str = "R76StaticTriangle";
const SHORT: &str = "Short 1s";
const LONG: &str = "Long 3s";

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
        0.0_f32, 1.0, 0.0, 3.0, -0.375, 0.0, 0.0, 0.125, 0.0, 0.0, -0.375, 0.0, 0.0, 0.375, 0.0,
        0.0,
    ] {
        bin.extend_from_slice(&value.to_le_bytes());
    }
    assert_eq!(bin.len(), 144);
    let short = r#"{"name":"Short 1s","samplers":[{"input":3,"output":5,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":0,"path":"translation"}}]}"#;
    let long = r#"{"name":"Long 3s","samplers":[{"input":4,"output":6,"interpolation":"LINEAR"}],"channels":[{"sampler":0,"target":{"node":0,"path":"translation"}}]}"#;
    let animations = match which {
        0 => String::new(),
        1 => format!(r#","animations":[{short}]"#),
        2 => format!(r#","animations":[{short},{long}]"#),
        _ => panic!("unknown fixture"),
    };
    let template = r#"{"asset":{"version":"2.0","generator":"Tria R76 authored clip timing"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0,1]}],"nodes":[{"name":"R76AnimatedTriangle","mesh":0,"translation":[-0.375,0,0]},{"name":"R76StaticTriangle","mesh":1,"translation":[0,-0.75,0]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]}],"materials":[{"extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1]}},{"extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0,0,1,1]}}],"buffers":[{"byteLength":144}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":6,"target":34963},{"buffer":0,"byteOffset":80,"byteLength":8},{"buffer":0,"byteOffset":88,"byteLength":8},{"buffer":0,"byteOffset":96,"byteLength":24},{"buffer":0,"byteOffset":120,"byteLength":24}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.375,-0.375,0],"max":[0.375,0.5,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"},{"bufferView":3,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[1]},{"bufferView":4,"componentType":5126,"count":2,"type":"SCALAR","min":[0],"max":[3]},{"bufferView":5,"componentType":5126,"count":2,"type":"VEC3"},{"bufferView":6,"componentType":5126,"count":2,"type":"VEC3"}]__ANIM__}"#;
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

fn sample(e: &mut Exhibit, clip: usize, time: f32, x: f32) -> Vec<u8> {
    e.set_clip(clip);
    let (frame, _) = e.frame_sized(96, 72, time, 0.0, 0.0, 1.0, -0.28).unwrap();
    let world = e.stage.scene.world_nodes().unwrap();
    let node = |name| {
        world
            .iter()
            .find_map(|w| {
                let node = e.stage.scene.node(w.id).unwrap();
                (node.name() == name).then_some(node)
            })
            .unwrap()
    };
    assert_eq!(
        node(MOVING).transform().translation(),
        Vec3::new(x, 0.0, 0.0)
    );
    assert_eq!(
        node(ANCHOR).transform().translation(),
        Vec3::new(0.0, -0.75, 0.0)
    );
    assert!(e.selected_name().is_empty() && !e.can_undo() && !e.can_redo());
    let mut fb = SoftwareFramebuffer::new(96, 72).unwrap();
    fb.render(&frame).unwrap();
    let p = fb.rgba8();
    assert_eq!(p.len(), 96 * 72 * 4);
    assert!(p.as_chunks::<4>().0.iter().any(|v| v != &p[..4]));
    p.to_vec()
}

fn save(out: &Option<std::path::PathBuf>, name: &str, bytes: &[u8]) {
    if let Some(dir) = out {
        let path = dir.join(name);
        assert!(!path.exists());
        std::fs::write(path, bytes).unwrap();
    }
}

#[test]
fn r76_native_distinct_clip_durations_and_pingpong_poses() {
    let out = std::env::var_os("TRIA_R76_CLIP_TIMELINE_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    let fixtures = [glb(0), glb(1), glb(2)];
    let names = ["r76-no-clips.glb", "r76-one-clip.glb", "r76-two-clips.glb"];
    for (name, bytes) in names.into_iter().zip(&fixtures) {
        save(&out, name, bytes);
    }
    let mut e = Exhibit::load(&fixtures[2]).unwrap();
    assert_eq!(
        e.clips_json(),
        r#"[{"index":0,"name":"Short 1s","duration":1.0000},{"index":1,"name":"Long 3s","duration":3.0000}]"#
    );
    let mut rows = Vec::new();
    let mut previous = None;
    for (name, clip, t, x) in [
        ("short-zero", 0, 0.0, -0.375),
        ("short-turn", 0, 1.0, 0.125),
        ("short-return", 0, 2.0, -0.375),
        ("long-zero", 1, 0.0, -0.375),
        ("long-old-reachable", 1, 2.0, 0.125),
        ("long-turn", 1, 3.0, 0.375),
        ("long-reverse", 1, 4.0, 0.125),
        ("long-return", 1, 6.0, -0.375),
        ("short-again", 0, 1.0, 0.125),
    ] {
        let p = sample(&mut e, clip, t, x);
        let mut independent = Exhibit::load(&fixtures[2]).unwrap();
        assert_eq!(p, sample(&mut independent, clip, t, x));
        if let Some((prior, last_x)) = previous.as_ref() {
            if *last_x != x {
                assert_ne!(prior, &p);
            }
        }
        save(&out, &format!("native-{name}.rgba"), &p);
        let row = format!(
            r#"{{"name":"{name}","clip":{clip},"clock":{t},"movingX":{x},"rgbaBytes":{},"exactIndependent":true}}"#,
            p.len()
        );
        println!("R76_CLIP_NATIVE {row}");
        rows.push(row);
        previous = Some((p, x));
    }
    let mut none = Exhibit::load(&fixtures[0]).unwrap();
    assert_eq!(none.clips_json(), "[]");
    let mut one = Exhibit::load(&fixtures[1]).unwrap();
    assert_eq!(
        one.clips_json(),
        r#"[{"index":0,"name":"Short 1s","duration":1.0000}]"#
    );
    let none_pixels = sample(&mut none, 0, 0.0, -0.375);
    let one_pixels = sample(&mut one, 0, 1.0, 0.125);
    save(&out, "native-none.rgba", &none_pixels);
    save(&out, "native-one.rgba", &one_pixels);
    assert!(
        !e.can_export_static_glb() && !one.can_export_static_glb() && none.can_export_static_glb()
    );
    let oracle = format!(
        r#"{{"schema":"tria-r76-native-clip-timeline-v1","viewport":[96,72],"clips":[{{"index":0,"name":"{SHORT}","duration":1}},{{"index":1,"name":"{LONG}","duration":3}}],"rows":[{}],"zeroClipStaticExport":true,"animatedStaticExportDenied":true,"singleClipRetained":true}}"#,
        rows.join(",")
    );
    save(&out, "oracle.json", &(oracle + "\n").into_bytes());
    println!("R76_CLIP_CONTROL none=true single=true multi=true pingpong=true");
}
