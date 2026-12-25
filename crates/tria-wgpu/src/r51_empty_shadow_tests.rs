//! Real adapter evidence for an authored shadow graph with an empty submitted caster stream.
//! No timing assertion: observe actual native pass creation, texture allocation and readback.
use super::*;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    CsmSettings, Draw, LightShadow, Material, NodeShadows, PointLight, SpotLight, Sun, ToneMapMode,
};
use tria_scene::{Node, Scene};

const SIZE: u32 = 97;
const RES: u32 = 256;
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];
const ROWS: [&str; 10] = [
    "disabled",
    "empty",
    "filtered",
    "masked",
    "offscreen_disabled",
    "offscreen",
    "empty_after",
    "visible",
    "empty_again",
    "offscreen_again",
];

fn fixture() -> (Frame, Draw) {
    let eye = Vec3::new(0.0, 0.0, 4.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(1.0, 1.0, 0.1, 16.0).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.ambient = [0.05; 3];
    frame.sun = Sun {
        direction: Vec3::new(4.0, 0.0, 3.0).try_normalize().unwrap(),
        color: [0.6, 0.1, 0.1],
    };
    frame.lights.sun = Some(frame.sun);
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    // These illuminate the receiver center from the same direction as the sun.
    let light_position = Vec3::new(4.0, 0.0, 3.0);
    frame.lights.spots.push(SpotLight {
        position: light_position,
        direction: -light_position,
        color: [0.1, 0.9, 0.1],
        intensity: 20.0,
        range: 10.0,
        inner_angle: 0.35,
        outer_angle: 0.55,
    });
    frame.lights.points.push(PointLight {
        position: light_position,
        color: [0.1, 0.1, 0.9],
        intensity: 20.0,
        range: 10.0,
    });
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.layer_mask = 1;
    let mut scene = Scene::new();
    let material = Arc::new(Material {
        base_color: [0.6, 0.6, 0.6, 1.0],
        roughness: 0.7,
        ..Default::default()
    });
    frame.draws.push(
        Draw::new(
            scene
                .add_root(Node::new("R51 lit noncasting receiver"))
                .unwrap(),
            Arc::new(MeshData::plane(2.25, 2.25).unwrap()),
            material.clone(),
            Mat4::IDENTITY,
        )
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: true,
        })
        .with_layer_mask(1),
    );
    let offscreen = Draw::new(
        scene
            .add_root(Node::new("R51 caster beyond right camera edge"))
            .unwrap(),
        Arc::new(MeshData::plane(0.60, 0.60).unwrap()),
        material,
        Mat4::from_translation(Vec3::new(2.0, 0.0, 1.5)),
    )
    .unwrap()
    .with_layer_mask(1);
    // This plane is wholly beyond x=+1 in the visible camera but lies midway
    // from all three lights toward the lit receiver's center.
    for x in [1.7, 2.3] {
        for y in [-0.3, 0.3] {
            let q = frame
                .view_projection
                .transform_point(Vec3::new(x, y, 1.5))
                .unwrap();
            assert!(q.x > 1.0 && (0.0..=1.0).contains(&q.z));
        }
    }
    (frame, offscreen)
}

fn author_shadows(frame: &mut Frame) {
    frame.csm = Some(CsmSettings {
        resolution: RES,
        max_distance: 12.0,
        ..Default::default()
    });
    frame.lights.spot_shadows.push(LightShadow::default());
    frame.lights.point_shadows.push(LightShadow::default());
}

fn image(gpu: &mut Renderer, mode: usize, name: &str, frame: &Frame) -> (Vec<u8>, u32) {
    let result = gpu.render_to_rgba(frame, SIZE, SIZE).unwrap();
    gpu.check_errors().unwrap();
    let pool = gpu.pool.as_ref().unwrap();
    let plan = &pool.plan;
    let layers = plan.key.shadow_layers;
    assert_eq!(plan.key.shadows_enabled, layers > 0);
    assert_eq!(plan.pass_csm.is_some(), layers > 0);
    assert_eq!(gpu.r51_shadow_passes, layers);
    let allocation = plan.res_shadow_array.map_or(0, |res| {
        let slot = pool.slot(res);
        assert_eq!(slot.desc.format, TextureFormat::Depth32Float);
        assert_eq!(slot._texture.width(), plan.key.shadow_res);
        assert_eq!(slot._texture.height(), plan.key.shadow_res);
        assert_eq!(
            slot.desc.array_layers,
            slot._texture.depth_or_array_layers()
        );
        assert_eq!(slot._texture.sample_count(), 1);
        slot._texture.depth_or_array_layers()
    });
    assert_eq!(allocation > 0, layers > 0);
    assert_eq!(result.rgba.len(), (SIZE * SIZE * 4) as usize);
    let center = ((SIZE / 2 * SIZE + SIZE / 2) * 4) as usize;
    let pixel = &result.rgba[center..center + 4];
    let coverage = result
        .rgba
        .as_chunks::<4>()
        .0
        .iter()
        .filter(|p| p[0] > 0 || p[1] > 0 || p[2] > 0)
        .count();
    assert!(coverage > 1000 && pixel[3] == 255);
    assert_eq!(result.stats.instances, 1);
    assert_eq!(result.stats.triangles, 2);
    assert_eq!(result.stats.color_draws, 1);
    let expected_casters = matches!(name, "offscreen" | "offscreen_again" | "visible");
    assert_eq!(
        result.stats.shadow_draws,
        if expected_casters { 11 } else { 0 }
    );
    if expected_casters {
        assert_eq!((layers, allocation), (11, 11));
    }
    if matches!(name, "disabled" | "offscreen_disabled") {
        assert_eq!((layers, allocation), (0, 0));
    }
    if let Ok(path) = std::env::var("TRIA_R51_SHADOW_EVIDENCE") {
        std::fs::write(
            std::path::Path::new(&path).join(format!("{mode}-{name}.rgba")),
            &result.rgba,
        )
        .unwrap();
    }
    println!(
        "R51_SHADOW_ROW\t{mode}\t{name}\t{layers}\t{allocation}\t{}\t{}\t{}\t{coverage}\t{},{},{},{}",
        gpu.r51_shadow_passes,
        plan.key.shadow_res,
        result.stats.shadow_draws,
        pixel[0],
        pixel[1],
        pixel[2],
        pixel[3]
    );
    (result.rgba, layers)
}

#[test]
#[ignore = "requires real native GPU adapter"]
fn no_admitted_caster_needs_no_shadow_pass_or_array() {
    let mut redundant = 0;
    for (mode, (force_tier1, samples, tier)) in MODES.into_iter().enumerate() {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            sample_count: samples,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        println!(
            "R51_SHADOW_ADAPTER\t{mode}\t{tier:?}\t{samples}\t{:?}",
            gpu.adapter_info()
        );
        let (disabled, caster) = fixture();
        let mut empty = disabled.clone();
        author_shadows(&mut empty);
        let mut filtered = empty.clone();
        filtered
            .shadow_casters
            .push(caster.clone().with_layer_mask(2));
        let mut masked = empty.clone();
        let mut mask = caster.clone();
        mask.material = Arc::new(Material {
            base_color: [0.6, 0.6, 0.6, 0.0],
            alpha_cutoff: Some(2.0),
            ..Default::default()
        });
        masked.shadow_casters.push(mask);
        let mut offscreen_disabled = disabled.clone();
        offscreen_disabled.shadow_casters.push(caster.clone());
        let mut offscreen = empty.clone();
        offscreen.shadow_casters.push(caster);
        let mut visible = empty.clone();
        visible.draws[0].shadows.cast = true;
        let frames = [
            &disabled,
            &empty,
            &filtered,
            &masked,
            &offscreen_disabled,
            &offscreen,
            &empty,
            &visible,
            &empty,
            &offscreen,
        ];
        let mut previous_reference: Option<Vec<u8>> = None;
        let mut positive_reference: Option<Vec<u8>> = None;
        for (name, frame) in ROWS.into_iter().zip(frames) {
            let (rgba, layers) = image(&mut gpu, mode, name, frame);
            if name == "disabled" {
                previous_reference = Some(rgba.clone());
            }
            if matches!(
                name,
                "empty"
                    | "filtered"
                    | "masked"
                    | "offscreen_disabled"
                    | "empty_after"
                    | "empty_again"
            ) {
                assert_eq!(
                    rgba,
                    *previous_reference.as_ref().unwrap(),
                    "same actual device: empty shadow stream must not change pixels"
                );
            }
            if matches!(
                name,
                "empty" | "filtered" | "masked" | "empty_after" | "empty_again"
            ) {
                redundant += layers;
            }
            if name == "offscreen" {
                let reference = previous_reference.as_ref().unwrap();
                // Only the hidden caster's shadow is visible. All three lights
                // reach the receiver center in the disabled reference.
                let at = ((SIZE / 2 * SIZE + SIZE / 2) * 4) as usize;
                let darkened = reference
                    .as_chunks::<4>()
                    .0
                    .iter()
                    .zip(rgba.as_chunks::<4>().0.iter())
                    .filter(|(a, b)| (0..3).any(|k| a[k].saturating_sub(b[k]) >= 8))
                    .count();
                let center_delta: u32 = (0..3)
                    .map(|k| u32::from(reference[at + k].saturating_sub(rgba[at + k])))
                    .sum();
                println!("R51_SHADOW_POSITIVE\t{mode}\t{darkened}\t{center_delta}");
                assert!(
                    darkened > 100 && center_delta > 20,
                    "actual shadow sensitivity control"
                );
                positive_reference = Some(rgba);
            } else if name == "offscreen_again" {
                assert_eq!(rgba, *positive_reference.as_ref().unwrap());
            }
        }
        // Keep authored, portable validation and device extent rejection even
        // when the attempted draw list would not issue any shadow draws.
        let max = gpu.device().limits().max_texture_dimension_2d;
        assert!(max < 65_536);
        for mut frame in [empty, offscreen] {
            frame.csm.as_mut().unwrap().resolution = max + 1;
            frame.validate().unwrap();
            assert!(
                matches!(gpu.render_to_rgba(&frame,SIZE,SIZE),Err(GpuError::Size{width,height,max:limit}) if width==max+1 && height==max+1 && limit==max)
            );
            println!("R51_SHADOW_INVALID_EXTENT\t{mode}\t{}\t{max}", max + 1);
        }
    }
    println!("R51_SHADOW_FINISHED\t30\t{redundant}");
    assert_eq!(
        redundant, 0,
        "R51_EMPTY_CASTER_SHADOW_PASSES actual native pass has no admitted caster draws"
    );
}

#[test]
fn empty_shadow_mask_keeps_nonshadow_light_payloads_and_active_controls() {
    use tria_render::{DirectionalLight, RectAreaLight};
    let (mut frame, caster) = fixture();
    author_shadows(&mut frame);
    frame.lights.rects.push(RectAreaLight {
        position: Vec3::Z * 2.0,
        orientation: tria_math::Quat::from_axis_angle(Vec3::X, 0.4).unwrap(),
        width: 0.4,
        height: 0.4,
        color: [0.3, 0.4, 0.5],
        intensity: 1.0,
    });
    frame.lights.directionals.push(DirectionalLight {
        direction: Vec3::Z,
        color: [0.2, 0.3, 0.4],
        intensity: 1.0,
    });
    let prepare = |f: &Frame| Prepared::new(f, 0, SIZE, SIZE, true, true, false).unwrap();
    let mut empty = prepare(&frame);
    let mut expected = empty.lights.clone();
    assert_eq!(empty.shadow_layers(), 11);
    assert_eq!(empty.globals.light_counts[..3], [2, 1, 1]);
    assert!(
        expected[0].spot_angles[2] > 0.5
            && expected[1].spot_angles[2] > 0.5
            && expected[2].spot_angles[2] != 0.0
    );
    for light in &mut expected[..2] {
        light.spot_angles[2] = 0.0;
    }
    let mut expected_csm = empty.csm;
    expected_csm.bias_params[3] = 0.0;
    omit_empty_shadow_maps(&mut empty);
    assert_eq!(empty.shadow_layers(), 0);
    assert_eq!(empty.stats.shadow_draws, 0);
    assert_eq!(
        bytemuck::bytes_of(&empty.csm),
        bytemuck::bytes_of(&expected_csm)
    );
    assert_eq!(
        bytemuck::cast_slice::<_, u8>(&empty.lights),
        bytemuck::cast_slice::<_, u8>(&expected)
    );
    frame.shadow_casters.push(caster);
    let mut active = prepare(&frame);
    let expected = active.lights.clone();
    let csm = active.csm;
    omit_empty_shadow_maps(&mut active);
    assert_eq!(active.shadow_layers(), 11);
    assert_eq!(active.stats.shadow_draws, 11);
    assert_eq!(bytemuck::bytes_of(&active.csm), bytemuck::bytes_of(&csm));
    assert_eq!(
        bytemuck::cast_slice::<_, u8>(&active.lights),
        bytemuck::cast_slice::<_, u8>(&expected)
    );
}
