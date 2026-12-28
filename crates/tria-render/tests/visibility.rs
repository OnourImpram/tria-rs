//! Camera culling must never change the picture, only the work needed to draw it.
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{
    CsmSettings, DebugLineBatch, Draw, EnvironmentMap, Frame, IblData, Material, NodeShadows,
    PostProcessConfig, SkinPalette, SoftwareFramebuffer, SplatBatch, SplatRecord, Stage, Sun,
};
use tria_scene::{Node, NodeId};

struct Lens {
    view: Mat4,
    projection: Mat4,
    eye: Vec3,
}

impl Lens {
    fn new(eye: Vec3, target: Vec3, far: f32) -> Self {
        Self {
            view: Mat4::look_at_rh(eye, target, Vec3::Y).unwrap(),
            projection: Mat4::perspective_rh_zo(0.8, 1.0, 0.1, far).unwrap(),
            eye,
        }
    }

    fn frame(&self, stage: &Stage, cull: bool) -> Frame {
        stage
            .extract_with_camera(self.view, self.projection, self.eye, cull)
            .unwrap()
    }
}

fn add(stage: &mut Stage, name: &str, mesh: MeshData, at: Vec3) -> NodeId {
    let node = stage.scene.add_root(Node::new(name)).unwrap();
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(Material {
        base_color: [0.8, 0.8, 0.8, 1.0],
        roughness: 0.9,
        ..Default::default()
    });
    stage.attach(node, mesh, material).unwrap();
    stage
        .scene
        .node_mut(node)
        .unwrap()
        .transform_mut()
        .set_translation(at);
    node
}

fn pixels(frame: &Frame) -> Vec<[u8; 4]> {
    let mut target = SoftwareFramebuffer::new(96, 96).unwrap();
    target.render(frame).unwrap();
    target.pixels().to_vec()
}

fn shadowed_stage(sun: Vec3) -> Stage {
    let mut stage = Stage::default();
    stage.lights.sun = Some(Sun {
        direction: sun.try_normalize().unwrap(),
        color: [3.0; 3],
    });
    stage.csm = Some(CsmSettings {
        resolution: 256,
        ..Default::default()
    });
    add(
        &mut stage,
        "floor",
        MeshData::cuboid(20.0, 0.2, 20.0).unwrap(),
        Vec3::ZERO,
    );
    stage
}

#[test]
fn off_camera_caster_keeps_its_shadow_in_view() {
    let mut stage = shadowed_stage(Vec3::new(1.0, 1.0, 0.0));
    let caster = add(
        &mut stage,
        "caster",
        MeshData::cuboid(1.5, 1.5, 1.5).unwrap(),
        Vec3::new(4.0, 4.0, 0.0),
    );
    let lens = Lens::new(Vec3::new(0.0, 3.0, 3.0), Vec3::ZERO, 50.0);
    let culled = lens.frame(&stage, true);
    let full = lens.frame(&stage, false);
    assert!(culled.draws.iter().all(|d| d.node != caster));
    assert_eq!(pixels(&culled), pixels(&full));

    // Without the caster the picture must change, otherwise the test proves nothing.
    let none = NodeShadows {
        cast: false,
        ..Default::default()
    };
    stage.set_node_shadows(caster, none).unwrap();
    let silent = lens.frame(&stage, true);
    assert!(silent.shadow_casters.is_empty());
    stage.detach(caster);
    assert_ne!(pixels(&lens.frame(&stage, true)), pixels(&full));
    assert_eq!(pixels(&lens.frame(&stage, true)), pixels(&silent));
}

#[test]
fn casters_whose_shadow_cannot_reach_the_view_are_dropped() {
    let mut stage = shadowed_stage(Vec3::new(1.0, 1.0, 0.0));
    let cube = || MeshData::cuboid(1.0, 1.0, 1.0).unwrap();
    // Down-sun of the view: light travels away from the camera volume.
    add(&mut stage, "down-sun", cube(), Vec3::new(-15.0, 1.0, 0.0));
    // Behind the camera and beside the light path.
    add(&mut stage, "beside", cube(), Vec3::new(0.0, 1.0, 60.0));
    let lens = Lens::new(Vec3::new(0.0, 3.0, 3.0), Vec3::ZERO, 50.0);
    let frame = lens.frame(&stage, true);
    assert_eq!(frame.draws.len(), 1);
    assert!(frame.shadow_casters.is_empty());

    // Nothing casts when there is no sun, whatever its position.
    add(&mut stage, "up-sun", cube(), Vec3::new(4.0, 4.0, 0.0));
    assert_eq!(lens.frame(&stage, true).shadow_casters.len(), 1);
    stage.lights.sun = None;
    assert!(lens.frame(&stage, true).shadow_casters.is_empty());
}

#[test]
fn culling_is_pixel_exact_for_scattered_scenes() {
    // Small deterministic generator, so a failure is reproducible from its seed.
    let mut state = 0x9E37_79B9_u32;
    let mut unit = || {
        state ^= state << 13;
        state ^= state >> 17;
        state ^= state << 5;
        state as f32 / u32::MAX as f32
    };
    let (mut dropped, mut kept) = (0, 0);
    for scene in 0..24 {
        let sun = Vec3::new(unit() * 2.0 - 1.0, 0.25 + unit(), unit() * 2.0 - 1.0);
        let mut stage = shadowed_stage(sun);
        for i in 0..30 {
            let at = Vec3::new(unit() * 40.0 - 20.0, unit() * 9.0, unit() * 40.0 - 20.0);
            let size = 0.5 + unit() * 2.0;
            let mesh = if i % 2 == 0 {
                MeshData::cuboid(size, size, size).unwrap()
            } else {
                MeshData::uv_sphere(size, 10, 8).unwrap()
            };
            add(&mut stage, "object", mesh, at);
        }
        let angle = unit() * std::f32::consts::TAU;
        let eye = Vec3::new(angle.cos() * 9.0, 2.0 + unit() * 5.0, angle.sin() * 9.0);
        let lens = Lens::new(eye, Vec3::ZERO, 60.0);
        let culled = lens.frame(&stage, true);
        kept += culled.shadow_casters.len();
        dropped += 31 - culled.draws.len() - culled.shadow_casters.len();
        assert_eq!(
            pixels(&culled),
            pixels(&lens.frame(&stage, false)),
            "scene {scene} changed when off-camera objects were culled"
        );
    }
    assert!(kept > 20, "too few off-camera casters exercised: {kept}");
    assert!(
        dropped > 100,
        "caster test keeps nearly everything: {dropped}"
    );
}

#[test]
fn shadows_ignore_culling_for_every_camera_and_route() {
    let mut state = 0x2545_F491_u32;
    let mut unit = || {
        state ^= state << 13;
        state ^= state >> 17;
        state ^= state << 5;
        state as f32 / u32::MAX as f32
    };
    let mut culled_objects = 0;
    for scene in 0..60 {
        let sun = Vec3::new(unit() * 2.0 - 1.0, 0.25 + unit(), unit() * 2.0 - 1.0);
        let mut stage = shadowed_stage(sun);
        // Shorter than the scene, so that surfaces behind the last cascade are in view.
        let csm = stage.csm.as_mut().unwrap();
        csm.max_distance = 6.0;
        // A soft edge reaches further than a sharp one.
        stage.sun_softness = [0.0, 0.1, 0.4][scene % 3];
        for _ in 0..20 {
            let at = Vec3::new(unit() * 40.0 - 20.0, unit() * 9.0, unit() * 40.0 - 20.0);
            let size = 0.5 + unit() * 2.0;
            let mesh = MeshData::cuboid(size, size, size).unwrap();
            add(&mut stage, "object", mesh, at);
        }
        let angle = unit() * std::f32::consts::TAU;
        let eye = Vec3::new(angle.cos() * 9.0, 2.0 + unit() * 5.0, angle.sin() * 9.0);
        let mut lens = Lens::new(eye, Vec3::ZERO, 60.0);
        let ortho = Mat4::orthographic_rh_zo(-5.0, 5.0, -5.0, 5.0, 0.1, 60.0).unwrap();
        for (camera, projection) in [("perspective", lens.projection), ("orthographic", ortho)] {
            lens.projection = projection;
            let vp = projection.mul_mat4(lens.view);
            let full = lens.frame(&stage, false);
            culled_objects += full.draws.len() - lens.frame(&stage, true).draws.len();
            assert!(
                pixels(&lens.frame(&stage, true)) == pixels(&full),
                "scene {scene}, {camera}, extract_with_camera"
            );
            assert!(
                pixels(&stage.frame(vp, eye).unwrap())
                    == pixels(&stage.extract(vp, eye, false).unwrap()),
                "scene {scene}, {camera}, frame"
            );
        }
    }
    assert!(culled_objects > 400, "too little culled: {culled_objects}");
}

#[test]
fn posed_skin_is_culled_by_where_it_is_drawn() {
    let mut stage = Stage::default();
    let mesh = MeshData::cuboid(1.0, 1.0, 1.0).unwrap();
    let count = mesh.vertices().len();
    let mesh = mesh
        .with_skinning(vec![[0, 0, 0, 0]; count], vec![[1.0, 0.0, 0.0, 0.0]; count])
        .unwrap();
    let node = stage.scene.add_root(Node::new("walker")).unwrap();
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(Material::default());
    stage.attach_skinned(node, mesh, material, Some(0)).unwrap();
    let lens = Lens::new(Vec3::Z * 5.0, Vec3::ZERO, 50.0);

    // The rest pose is far outside the view while the joint carries the mesh into it.
    let far = Vec3::X * 100.0;
    stage
        .scene
        .node_mut(node)
        .unwrap()
        .transform_mut()
        .set_translation(far);
    stage.skin_palettes = vec![SkinPalette::new(vec![Mat4::from_translation(-far)])];
    assert_eq!(lens.frame(&stage, true).draws.len(), 1);

    // And the reverse: rest pose in view, drawn far away.
    stage
        .scene
        .node_mut(node)
        .unwrap()
        .transform_mut()
        .set_translation(Vec3::ZERO);
    stage.skin_palettes = vec![SkinPalette::new(vec![Mat4::from_translation(far)])];
    assert!(lens.frame(&stage, true).draws.is_empty());
}

#[test]
fn morphed_mesh_is_culled_by_where_it_is_drawn() {
    let mut stage = Stage::default();
    let mesh = MeshData::cuboid(1.0, 1.0, 1.0).unwrap();
    let count = mesh.vertices().len();
    let mesh = mesh
        .with_morph_targets(vec![MorphTarget {
            position_deltas: vec![[-10.0, 0.0, 0.0]; count],
            ..Default::default()
        }])
        .unwrap();
    let node = add(&mut stage, "stretch", mesh, Vec3::X * 10.0);
    let lens = Lens::new(Vec3::Z * 5.0, Vec3::ZERO, 50.0);
    assert!(lens.frame(&stage, true).draws.is_empty());
    stage.set_node_morph_weights(node, vec![1.0]);
    let culled = lens.frame(&stage, true);
    assert_eq!(culled.draws.len(), 1);
    assert_eq!(pixels(&culled), pixels(&lens.frame(&stage, false)));
}

#[test]
fn sort_is_stable_and_orders_opaque_then_transparent() {
    let mut stage = Stage::default();
    for (name, z, alpha) in [
        ("glass-near", 2.0, 0.5),
        ("solid-far", -3.0, 1.0),
        ("glass-far", -2.0, 0.5),
        ("solid-near", 1.0, 1.0),
        ("solid-near-2", 1.0, 1.0),
    ] {
        let node = add(
            &mut stage,
            name,
            MeshData::cuboid(0.1, 0.1, 0.1).unwrap(),
            Vec3::Z * z,
        );
        let binding = stage.node_bindings(node)[0];
        stage.materials.replace(
            binding.material,
            Material {
                base_color: [1.0, 1.0, 1.0, alpha],
                ..Default::default()
            },
        );
    }
    let lens = Lens::new(Vec3::Z * 5.0, Vec3::ZERO, 50.0);
    let names = |draws: &[Draw]| -> Vec<String> {
        draws
            .iter()
            .map(|d| stage.scene.node(d.node).unwrap().name().to_owned())
            .collect()
    };
    let expected = [
        "solid-near",
        "solid-near-2",
        "solid-far",
        "glass-far",
        "glass-near",
    ];
    let mut frame = lens.frame(&stage, true);
    assert_eq!(names(&frame.draws), expected);
    // Undo the order by node id, then sort through the public entry point.
    frame.draws.sort_by_key(|d| d.node);
    frame.sort();
    assert_eq!(names(&frame.draws), expected);
}

#[test]
fn frames_share_large_payloads_with_the_stage() {
    let mut stage = Stage::default();
    stage.environment =
        Some(IblData::from_equirectangular_hdr(8, 4, vec![0.5; 8 * 4 * 3], 1.0).unwrap());
    stage.splat_batches.push(SplatBatch {
        splats: vec![
            SplatRecord {
                position: [0.0; 3],
                opacity: 1.0,
                scale_or_conic: [0.1; 3],
                radius_px: 1.0,
                rotation: [0.0, 0.0, 0.0, 1.0],
                color: [1.0; 4],
            };
            3
        ]
        .into(),
        ..Default::default()
    });
    let lens = Lens::new(Vec3::Z * 5.0, Vec3::ZERO, 50.0);
    let frame = lens.frame(&stage, true);
    assert_eq!(
        frame.splat_batches[0].splats.as_ptr(),
        stage.splat_batches[0].splats.as_ptr()
    );
    let texels = |ibl: &Option<IblData>| match &ibl.as_ref().unwrap().map {
        EnvironmentMap::EquirectangularHdr { data, .. } => data.as_ptr(),
        EnvironmentMap::ProceduralSky { .. } => unreachable!(),
    };
    assert_eq!(texels(&frame.environment), texels(&stage.environment));

    // Later edits stay invisible to the frame and are validated again.
    stage.splat_batches[0].splats.to_mut()[0].opacity = f32::NAN;
    assert_eq!(frame.splat_batches[0].splats[0].opacity, 1.0);
    assert!(
        stage
            .extract_with_camera(lens.view, lens.projection, lens.eye, true)
            .is_err()
    );
}

#[test]
fn picture_does_not_depend_on_thread_count() {
    let mut stage = shadowed_stage(Vec3::new(0.4, 1.0, 0.3));
    for i in 0..40 {
        let at = Vec3::new((i % 8) as f32 - 4.0, 0.6, (i / 8) as f32 - 2.0);
        let node = add(
            &mut stage,
            "ball",
            MeshData::uv_sphere(0.45, 12, 8).unwrap(),
            at,
        );
        if i % 3 == 0 {
            let binding = stage.node_bindings(node)[0];
            stage.materials.replace(
                binding.material,
                Material {
                    base_color: [0.2, 0.5, 1.0, 0.4],
                    emissive: [2.0, 0.5, 0.1],
                    ..Default::default()
                },
            );
        }
    }
    stage.post_process = PostProcessConfig {
        chromatic_aberration: 0.5,
        ..PostProcessConfig::cinematic()
    };
    let mut lines = DebugLineBatch::default();
    lines.push_line(
        Vec3::new(-4.0, 1.0, 0.0),
        Vec3::new(4.0, 2.0, 1.0),
        [1.0; 4],
    );
    stage.debug_lines.push(lines);
    let lens = Lens::new(Vec3::new(0.0, 4.0, 7.0), Vec3::ZERO, 60.0);
    let frame = lens.frame(&stage, true);
    let render = |workers| {
        let mut target = SoftwareFramebuffer::new(151, 97).unwrap();
        target.render_with_workers(&frame, workers).unwrap();
        target
    };
    let serial = render(1);
    for workers in [2, 3, 8] {
        assert_eq!(render(workers), serial, "{workers} workers");
    }
}

#[test]
fn errors_name_the_input_and_the_fix() {
    let mut stage = Stage::default();
    let node = add(
        &mut stage,
        "gone",
        MeshData::cuboid(1.0, 1.0, 1.0).unwrap(),
        Vec3::ZERO,
    );
    let lens = Lens::new(Vec3::Z * 5.0, Vec3::ZERO, 50.0);
    let extract = |stage: &Stage| {
        stage
            .extract_with_camera(lens.view, lens.projection, lens.eye, true)
            .unwrap_err()
    };
    stage.csm = Some(CsmSettings {
        cascade_count: 9,
        ..Default::default()
    });
    let error = extract(&stage);
    assert_eq!(error.code(), "invalid_lighting");
    assert!(error.to_string().contains("`csm.cascade_count` is 9"));

    stage.csm = None;
    stage
        .materials
        .remove(stage.node_bindings(node)[0].material);
    let error = extract(&stage);
    assert_eq!((error.code(), error.node()), ("stale_resource", Some(node)));
    assert!(error.to_string().contains("Stage::detach"));
}
