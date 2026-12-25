//! Authoring-scene GLB export uses the same native writer for both SDK entries.
use super::*;
use tria::assets::{
    GltfCameraProjection, GltfTextureFilter, Image, Limits, PunctualLightKind,
    load_gltf_with_sampler_filters,
};

const STILL: [f32; 10] = [0., 0., 0., 0., 0., 0., 1., 1., 1., 1.];

fn engine() -> TriaEngine {
    let mut e = TriaEngine::new(65, 65).unwrap();
    e.set_camera(0., 0., 4., 0., 0., 0., 0.9, 0.1, 100.)
        .unwrap();
    e.set_clear_color(0., 0., 0., 1.).unwrap();
    e
}

fn at(x: f32, y: f32, z: f32) -> [f32; 10] {
    let mut t = STILL;
    t[..3].copy_from_slice(&[x, y, z]);
    t
}

fn authored(e: &mut TriaEngine) -> u32 {
    let g = e
        .create_geometry(
            vec![
                -0.36, -0.36, 0., 0.36, -0.36, 0., 0.36, 0.36, 0., -0.36, 0.36, 0.,
            ],
            Some(vec![0, 1, 2, 0, 2, 3]),
            None,
            Some(vec![0., 1., 1., 1., 1., 0., 0., 0.]),
            None,
            None,
            None,
            None,
        )
        .unwrap();
    let tex = e
        .create_texture_with_filter(
            1,
            1,
            vec![255, 0, 0, 255],
            "srgb",
            "clamp",
            "clamp",
            "nearest",
        )
        .unwrap();
    let m = e
        .set_material(None, "unlit,texture", &[1., f64::from(tex)])
        .unwrap();
    let group = e.add_node("group", None, None, None, &STILL, true).unwrap();
    let left = e
        .add_node(
            "left",
            Some(group),
            Some(g),
            Some(m),
            &at(-0.65, 0., 0.),
            true,
        )
        .unwrap();
    e.add_node(
        "right",
        Some(group),
        Some(g),
        Some(m),
        &at(0.65, 0., 0.),
        true,
    )
    .unwrap();
    let hidden = e
        .add_node("hidden", None, None, None, &STILL, false)
        .unwrap();
    e.add_node("hidden mesh", Some(hidden), Some(g), Some(m), &STILL, true)
        .unwrap();
    left
}

#[test]
fn r53_glb_current_visible_scene_light_and_camera_without_draw() {
    let mut e = engine();
    let left = authored(&mut e);
    let lamp = e
        .add_node("lamp", None, None, None, &at(1., 1., 0.), true)
        .unwrap();
    let light = e
        .add_light("point", &[0., 0., 0., 1., 0.5, 0.25, 2., 6.])
        .unwrap();
    e.attach_light(light, Some(lamp)).unwrap();
    let pixels = e.render_cpu().unwrap();
    let red = (32 * 65 + 22) * 4;
    assert_eq!(&pixels[red..red + 4], &[255, 0, 0, 255]);
    assert_eq!(e.pick_pixel(22, 32).unwrap()[0], f64::from(left));
    let cached = e.light_values(light).unwrap();
    assert_eq!(&cached[..3], &[1., 1., 0.]);
    e.set_node_transform(lamp, 3., 1., 0., 0., 0., 0., 1., 1., 1., 1.)
        .unwrap();
    assert_eq!(&e.light_resolved_values(light).unwrap()[..3], &[3., 1., 0.]);
    let scene = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    let glb = e.export_scene_glb(true).unwrap();
    assert_eq!(&glb[..8], b"glTF\x02\0\0\0");
    assert_eq!(
        u32::from_le_bytes(glb[8..12].try_into().unwrap()) as usize,
        glb.len()
    );
    assert_eq!(e.export_scene_glb(true).unwrap(), glb);
    assert_eq!(e.export_scene_json().unwrap(), scene);
    assert_eq!(e.telemetry_json(), telemetry);
    assert_eq!(
        e.light_values(light).unwrap(),
        cached,
        "export must not advance the live rig"
    );
    let parsed = load_gltf_with_sampler_filters(&glb, Limits::default(), |_| {
        panic!("all resources must be embedded")
    })
    .unwrap();
    let asset = parsed.asset();
    let left = asset.nodes.iter().find(|n| n.name == "left").unwrap();
    let right = asset.nodes.iter().find(|n| n.name == "right").unwrap();
    assert_eq!(left.transform.translation(), Vec3::new(-0.65, 0., 0.));
    assert_eq!(right.transform.translation(), Vec3::new(0.65, 0., 0.));
    assert!(asset.nodes.iter().all(|n| !n.name.starts_with("hidden")));
    let material = |mesh: usize| asset.meshes[mesh].primitives[0].material.unwrap();
    assert_eq!(material(left.mesh.unwrap()), material(right.mesh.unwrap()));
    assert_eq!(asset.textures.len(), 1);
    assert_eq!(parsed.texture_filters(), &[GltfTextureFilter::Nearest]);
    assert!(
        matches!(asset.images.as_slice(), [Image::Encoded(bytes)] if bytes.starts_with(b"\x89PNG\r\n\x1a\n"))
    );
    let point = asset
        .nodes
        .iter()
        .find(|node| {
            node.light
                .is_some_and(|i| asset.lights[i].kind == PunctualLightKind::Point)
        })
        .unwrap();
    assert_eq!(point.transform.translation(), Vec3::new(3., 1., 0.));
    let point = &asset.lights[point.light.unwrap()];
    assert_eq!(point.color, [1., 0.5, 0.25]);
    assert_eq!(point.intensity, 2.);
    assert_eq!(point.range, Some(6.));
    assert_eq!(parsed.cameras().len(), 1);
    assert_eq!(parsed.camera_bindings().len(), 1);
    assert_eq!(
        parsed.cameras()[0].projection,
        GltfCameraProjection::Perspective {
            aspect_ratio: Some(1.),
            yfov: 0.9,
            znear: 0.1,
            zfar: Some(100.)
        }
    );
    let no_camera = e.export_scene_glb(false).unwrap();
    let parsed = load_gltf_with_sampler_filters(&no_camera, Limits::default(), |_| None).unwrap();
    assert!(parsed.cameras().is_empty());
    assert!(parsed.camera_bindings().is_empty());
    assert_eq!(e.telemetry_json(), telemetry);
    assert_eq!(e.export_scene_json().unwrap(), scene);
    assert_eq!(e.render_cpu().unwrap(), pixels);
    #[cfg(feature = "assets")]
    {
        // The actual asset loader can consume these bytes with no sidecar.
        let mut reimport = engine();
        let model = reimport.load_glb(&glb, "roundtrip", false).unwrap();
        let root = reimport.model_root(model).unwrap();
        let left = reimport
            .find_nodes(Some("left".into()), Some(root))
            .unwrap()[0];
        let right = reimport
            .find_nodes(Some("right".into()), Some(root))
            .unwrap()[0];
        assert_ne!(left, right);
        assert_eq!(reimport.render_cpu().unwrap(), pixels);
        assert_eq!(reimport.pick_pixel(22, 32).unwrap()[0], f64::from(left));
        assert_eq!(reimport.pick_pixel(43, 32).unwrap()[0], f64::from(right));
    }
}

#[test]
fn r53_glb_rejects_unrepresentable_spot_atomically() {
    let mut e = engine();
    authored(&mut e);
    let spot = e
        .add_light(
            "spot",
            &[0., 0., 3., 0., 0., -1., 1., 1., 1., 1., 8., 0.4, 2.],
        )
        .unwrap();
    let pixels = e.render_cpu().unwrap();
    let json = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    let failed = e.export_scene_glb(false).unwrap_err().0;
    assert!(
        failed.contains("lights.spots[0]") && failed.contains("outer_angle"),
        "{failed}"
    );
    assert_eq!(e.export_scene_json().unwrap(), json);
    assert_eq!(e.telemetry_json(), telemetry);
    assert_eq!(e.render_cpu().unwrap(), pixels);
    e.remove_light(spot).unwrap();
    assert!(e.export_scene_glb(false).unwrap().starts_with(b"glTF"));
}

#[cfg(feature = "assets")]
#[test]
fn r53_glb_retains_current_skin_morph_pose_and_omits_clips() {
    let mut e = engine();
    let ribbon = include_bytes!("../../tria-assets/fixtures/ribbon.glb");
    let model = e.load_glb(ribbon, "source ribbon", false).unwrap();
    let root = e.model_root(model).unwrap();
    let rest = e.world_bounds(Some(root)).unwrap();
    e.play_clip(model, 0, "once", 1., 1., 0.).unwrap();
    let posed = e.world_bounds(Some(root)).unwrap();
    assert!(posed[4] >= 1.5 && posed[4] > rest[4]);
    let before = e.telemetry_json();
    let glb = e.export_scene_glb(false).unwrap();
    assert_eq!(e.telemetry_json(), before);
    assert_eq!(e.model_clips(model).unwrap(), ["Lift and billow"]);
    let parsed =
        load_gltf_with_sampler_filters(&glb, Limits::default(), |_| panic!("no sidecar")).unwrap();
    let asset = parsed.asset();
    assert!(!asset.skins.is_empty());
    assert!(asset.animations.is_empty());
    assert!(asset.nodes.iter().any(|n| n.skin.is_some()));
    assert!(asset.nodes.iter().any(|n| {
        n.weights
            .as_ref()
            .is_some_and(|w| w.iter().any(|v| *v != 0.))
    }));
    let mut roundtrip = engine();
    let new_model = roundtrip.load_glb(&glb, "roundtrip", false).unwrap();
    let new_root = roundtrip.model_root(new_model).unwrap();
    let new_bounds = roundtrip.world_bounds(Some(new_root)).unwrap();
    for (old, new) in posed.iter().zip(&new_bounds) {
        assert!(
            (old - new).abs() < 1e-5,
            "posed bounds {posed:?} vs {new_bounds:?}"
        );
    }
    assert!(roundtrip.model_clips(new_model).unwrap().is_empty());
}

#[cfg(feature = "assets")]
#[test]
fn r53_glb_imported_sun_is_current_without_advancing_live_lights() {
    let mut e = engine();
    e.clear_sun();
    let json = r#"{"asset":{"version":"2.0"},"extensionsUsed":["KHR_lights_punctual"],
      "extensions":{"KHR_lights_punctual":{"lights":[{"type":"directional"}]}},
      "nodes":[{"extensions":{"KHR_lights_punctual":{"light":0}}}],"scenes":[{"nodes":[0]}]}"#;
    let model = e.gltf_from(json, "lamp", true, |_| None).unwrap();
    let root = e.model_root(model).unwrap();
    e.render_cpu().unwrap();
    let cached = e.stage.lights.sun.unwrap().direction;
    assert!((cached - Vec3::Z).length() < 1e-6);
    e.set_node_rotation(root, 0., 1., 0., 0.).unwrap();
    let scene = e.export_scene_json().unwrap();
    let telemetry = e.telemetry_json();
    let glb = e.export_scene_glb(false).unwrap();
    assert_eq!(e.stage.lights.sun.unwrap().direction, cached);
    assert_eq!(e.export_scene_json().unwrap(), scene);
    assert_eq!(e.telemetry_json(), telemetry);
    let parsed = load_gltf_with_sampler_filters(&glb, Limits::default(), |_| None).unwrap();
    let asset = parsed.asset();
    assert_eq!(asset.lights.len(), 1);
    assert_eq!(asset.lights[0].kind, PunctualLightKind::Directional);
    // glTF directional light shines along local -Z, while native sun.direction points
    // towards the light. Rotating the imported model by pi about Y reverses that direction.
    let node = asset.nodes.iter().find(|n| n.light == Some(0)).unwrap();
    let forward = node.transform.rotation().rotate_vec3(-Vec3::Z).unwrap();
    assert!((forward - Vec3::Z).length() < 1e-6);
}
