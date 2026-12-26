//! R74 test-only healthy native GLB writer controls. No new Studio export API.
use super::*;

const LEFT: &str = "R74StaticLeft";
const RIGHT: &str = "R74StaticRight";
const POSITIONS: [Vec3; 3] = [
    Vec3::new(-0.375, -0.375, 0.0),
    Vec3::new(0.375, -0.375, 0.0),
    Vec3::new(0.0, 0.5, 0.0),
];

fn fixture() -> Vec<u8> {
    // Independently authored, two named static unlit triangles with opposite
    // colors and binary-exact translations, no sidecars or runtime effects.
    let mut data = Vec::new();
    for p in POSITIONS {
        for f in [p.x, p.y, p.z] {
            data.extend_from_slice(&f.to_le_bytes());
        }
    }
    for _ in 0..3 {
        for f in [0.0_f32, 0.0, 1.0] {
            data.extend_from_slice(&f.to_le_bytes());
        }
    }
    for i in [0_u16, 1, 2] {
        data.extend_from_slice(&i.to_le_bytes());
    }
    assert_eq!(data.len(), 78);
    data.resize(80, 0);
    let mut json = br#"{"asset":{"version":"2.0","generator":"Tria R74 independent static pair"},"extensionsUsed":["KHR_materials_unlit"],"scene":0,"scenes":[{"nodes":[0,1]}],"nodes":[{"name":"R74StaticLeft","mesh":0,"translation":[-0.625,0,0]},{"name":"R74StaticRight","mesh":1,"translation":[0.625,0,0]}],"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":0}]},{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1},"indices":2,"material":1}]}],"materials":[{"name":"R74Red","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[1,0,0,1]}},{"name":"R74Blue","extensions":{"KHR_materials_unlit":{}},"pbrMetallicRoughness":{"baseColorFactor":[0,0,1,1]}}],"buffers":[{"byteLength":78}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":72,"byteLength":6,"target":34963}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.375,-0.375,0],"max":[0.375,0.5,0]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"},{"bufferView":2,"componentType":5123,"count":3,"type":"SCALAR"}]}"#.to_vec();
    json.resize(json.len().next_multiple_of(4), b' ');
    let mut glb = b"glTF".to_vec();
    glb.extend_from_slice(&2_u32.to_le_bytes());
    glb.extend_from_slice(
        &u32::try_from(28 + json.len() + data.len())
            .unwrap()
            .to_le_bytes(),
    );
    glb.extend_from_slice(&u32::try_from(json.len()).unwrap().to_le_bytes());
    glb.extend_from_slice(&0x4e4f534a_u32.to_le_bytes());
    glb.extend_from_slice(&json);
    glb.extend_from_slice(&u32::try_from(data.len()).unwrap().to_le_bytes());
    glb.extend_from_slice(&0x004e4942_u32.to_le_bytes());
    glb.extend_from_slice(&data);
    glb
}

fn assert_meshes(glb: &[u8], expected: &[&str]) {
    let a = tria_assets::load_glb(glb).unwrap();
    assert!(a.animations.is_empty() && a.skins.is_empty() && a.images.is_empty());
    let nodes: Vec<_> = a.nodes.iter().filter(|n| n.mesh.is_some()).collect();
    assert_eq!(
        nodes.iter().map(|n| n.name.as_str()).collect::<Vec<_>>(),
        expected
    );
    for n in nodes {
        let (x, rgba) = if n.name == LEFT {
            (-0.625, [1.0, 0.0, 0.0, 1.0])
        } else {
            assert_eq!(n.name, RIGHT);
            (0.625, [0.0, 0.0, 1.0, 1.0])
        };
        assert_eq!(n.transform.translation(), Vec3::new(x, 0.0, 0.0));
        let mesh = &a.meshes[n.mesh.unwrap()];
        assert_eq!(mesh.primitives.len(), 1);
        let p = &mesh.primitives[0];
        assert!(p.morph_targets.is_empty() && p.influences.is_none());
        assert_eq!(p.mesh.topology(), Topology::TriangleList);
        assert_eq!(p.mesh.indices(), &[0, 1, 2]);
        assert_eq!(
            p.mesh
                .vertices()
                .iter()
                .map(|v| v.position)
                .collect::<Vec<_>>(),
            POSITIONS
        );
        assert!(p.mesh.vertices().iter().all(|v| v.normal == Vec3::Z));
        let mat = &a.materials[p.material.unwrap()];
        assert!(mat.unlit && mat.base_color_texture.is_none());
        assert_eq!(mat.base_color, rgba);
    }
}

fn snapshot(e: &mut Exhibit) -> (Vec<u8>, [String; 2]) {
    let (f, _) = e.frame_sized(96, 72, 0.0, 0.0, 0.0, 1.0, -0.28).unwrap();
    let hit = |x| {
        f.pick(Ray::new(Vec3::new(x, -0.1, 2.0), -Vec3::Z).unwrap())
            .map(|h| e.stage.scene.node(h.node).unwrap().name().to_owned())
            .unwrap_or_default()
    };
    let picked = [hit(-0.625), hit(0.625)];
    let mut fb = SoftwareFramebuffer::new(96, 72).unwrap();
    fb.render(&f).unwrap();
    let p = fb.rgba8();
    assert_eq!(p.len(), 96 * 72 * 4);
    assert!(p.as_chunks::<4>().0.iter().any(|v| v != &p[..4]));
    (p.to_vec(), picked)
}

fn save(out: &Option<std::path::PathBuf>, name: &str, b: &[u8]) {
    if let Some(dir) = out {
        let path = dir.join(name);
        assert!(!path.exists());
        std::fs::write(path, b).unwrap();
    }
}

#[test]
fn r74_native_visible_static_glb_writer_round_trip() {
    let out = std::env::var_os("TRIA_R74_STATIC_GLB_NATIVE_OUT").map(std::path::PathBuf::from);
    if let Some(dir) = &out {
        assert!(!dir.exists());
        std::fs::create_dir(dir).unwrap();
    }
    let source = fixture();
    assert_meshes(&source, &[LEFT, RIGHT]);
    save(&out, "r74-static-pair.glb", &source);
    let mut e = Exhibit::load(&source).unwrap();
    assert!(e.motion.clips().next().is_none());
    let initial_focus = e.focus;
    let initial_distance = e.distance;
    let mut full = Vec::new();
    let mut full_pixels = Vec::new();
    let mut rows = Vec::new();
    for (kind, names) in [
        ("full", &[LEFT, RIGHT][..]),
        ("hidden", &[LEFT][..]),
        ("restored", &[LEFT, RIGHT][..]),
    ] {
        if kind == "hidden" {
            let id = e
                .stage
                .scene
                .world_nodes()
                .unwrap()
                .iter()
                .find(|n| e.stage.scene.node(n.id).unwrap().name() == RIGHT)
                .unwrap()
                .id;
            assert_eq!(e.select_hierarchy_node_raw(id.get()), RIGHT);
            assert!(e.delete_selected().unwrap() && e.can_undo());
        } else if kind == "restored" {
            assert!(e.undo().unwrap() && e.can_redo());
        }
        let (pixels, picks) = snapshot(&mut e);
        assert_eq!(picks[0], LEFT);
        assert_eq!(picks[1], if kind == "hidden" { "" } else { RIGHT });
        let before = (
            e.scene_tree_json(),
            e.can_undo(),
            e.can_redo(),
            e.selected_name(),
        );
        let glb = tria::export::GlbExport::new(&e.stage).to_bytes().unwrap();
        assert_eq!(
            glb,
            tria::export::GlbExport::new(&e.stage).to_bytes().unwrap()
        );
        assert_eq!(
            before,
            (
                e.scene_tree_json(),
                e.can_undo(),
                e.can_redo(),
                e.selected_name()
            )
        );
        assert_meshes(&glb, names);
        let mut reopened = Exhibit::load(&glb).unwrap();
        // Hold the original comparison camera constant even when the hidden
        // snapshot has a smaller auto-framing bound. This is a scoped CPU test,
        // not a guarantee of source file or automatic camera round-trip.
        reopened.focus = initial_focus;
        reopened.distance = initial_distance;
        let (re_pixels, re_picks) = snapshot(&mut reopened);
        assert_eq!(re_picks, picks);
        assert_eq!(re_pixels, pixels, "{kind}");
        if kind == "full" {
            full = glb.clone();
            full_pixels = pixels.clone();
        } else if kind == "hidden" {
            assert_ne!(glb, full);
            assert_ne!(pixels, full_pixels);
        } else {
            assert_eq!(glb, full);
            assert_eq!(pixels, full_pixels);
        }
        save(&out, &format!("native-{kind}.glb"), &glb);
        save(&out, &format!("native-{kind}.rgba"), &pixels);
        save(&out, &format!("native-{kind}-reopened.rgba"), &re_pixels);
        let quoted = names
            .iter()
            .map(|n| format!("\"{n}\""))
            .collect::<Vec<_>>()
            .join(",");
        let row = format!(
            r#"{{"name":"{kind}","meshNames":[{quoted}],"glbBytes":{},"rgbaBytes":{},"leftHit":true,"rightHit":{},"fullReopenRgbaEqual":true}}"#,
            glb.len(),
            pixels.len(),
            kind != "hidden"
        );
        println!("R74_GLB_NATIVE {row}");
        rows.push(row);
    }
    // Actual existing local animated asset and built-in custom shader are not
    // admitted as a static snapshot by the future browser control.
    let animated = Exhibit::load(RIBBON).unwrap();
    assert!(animated.motion.clips().next().is_some());
    let shader = Exhibit::new(7).unwrap();
    assert!(shader.shader_graph.is_some());
    let oracle = format!(
        "{{\"schema\":\"tria-r74-native-static-glb-oracle-v1\",\"viewport\":[96,72],\"fixtureBytes\":{},\"animatedControl\":true,\"shaderControl\":true,\"rows\":[{}]}}\n",
        source.len(),
        rows.join(",")
    );
    save(&out, "oracle.json", oracle.as_bytes());
}
