//! WebGL2 with four samples, against the full tier with four and against itself with one.
use super::*;
use tria_geometry::MeshData;
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{
    CustomShaderSource, DebugLineBatch, Draw, Material, PackedSplats, ParticleBatch,
    ParticleInstance, ShadingModel, SplatBatch, SplatCloudBatch, SplatRecord, Stage, ToneMapMode,
};
use tria_scene::{Node, Scene};

const SIZE: u32 = 128;
const CUSTOM: &str =
    "@fragment fn fs_main() -> @location(0) vec4<f32> { return vec4<f32>(0.1, 0.5, 0.9, 1.0); }";

fn renderer(force_tier1: bool, smooth_edges: bool) -> Renderer {
    let mut gpu = pollster::block_on(Renderer::headless(Options {
        force_tier1,
        sample_count: SMOOTH_SAMPLES,
        ..Default::default()
    }))
    .unwrap();
    // The tests run on a processor, which does without on its own.
    assert!(!gpu.smooth_edges);
    gpu.smooth_edges = smooth_edges;
    assert_eq!(
        gpu.sample_count(),
        if force_tier1 && !smooth_edges { 1 } else { 4 }
    );
    gpu
}

fn look() -> Frame {
    let eye = Vec3::new(0.3, 0.8, 3.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(0.9, 1.0, 0.1, 16.0).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Reinhard;
    frame
}

fn add(frame: &mut Frame, x: f32, material: Material) {
    let id = Scene::new().add_root(Node::new("Box")).unwrap();
    let turn = Quat::from_axis_angle(Vec3::Y, 0.6).unwrap();
    let model = Mat4::from_translation(Vec3::new(x, 0.0, 0.0)) * Mat4::from_quat(turn).unwrap();
    let mesh = Arc::new(MeshData::cuboid(0.7, 0.7, 0.7).unwrap());
    frame
        .draws
        .push(Draw::new(id, mesh, Arc::new(material), model).unwrap());
}

fn boxes() -> Frame {
    let mut frame = look();
    let material = |base_color: [f32; 4], unlit| Material {
        base_color,
        unlit,
        blend: base_color[3] < 1.0,
        ..Default::default()
    };
    add(&mut frame, -0.8, material([0.9, 0.5, 0.2, 1.0], false));
    add(&mut frame, 0.0, material([0.9, 0.9, 0.9, 1.0], true));
    add(&mut frame, 0.6, material([0.2, 0.9, 0.3, 0.5], false));
    frame
}

fn splat(x: f32) -> SplatRecord {
    SplatRecord {
        position: [x, -0.7, 0.0],
        opacity: 0.9,
        scale_or_conic: [0.12, 0.08, 0.1],
        radius_px: 0.0,
        rotation: [0.0, 0.0, 0.0, 1.0],
        color: [1.0, 0.3, 0.1, 0.9],
    }
}

fn fades() -> Frame {
    let mut frame = look();
    frame.splat_batches.push(SplatBatch {
        splats: vec![splat(-0.4)].into(),
        projected: false,
        model: Mat4::IDENTITY,
    });
    for additive in [false, true] {
        frame.particle_batches.push(ParticleBatch {
            instances: vec![ParticleInstance {
                position_size: [0.4, 0.8, 0.0, 0.5],
                color: [0.2, 0.4, 0.9, 0.7],
            }]
            .into(),
            additive,
            texture: None,
        });
    }
    frame
}

fn cloud() -> Frame {
    let mut frame = look();
    frame.splat_clouds.push(SplatCloudBatch {
        splats: PackedSplats::pack(vec![splat(-0.4), splat(0.5)], None, 0).unwrap(),
        ..Default::default()
    });
    frame
}

/// Everything that has a pipeline of its own.
fn all(resident: bool) -> Frame {
    let mut frame = boxes();
    let ground = if resident { cloud() } else { fades() };
    frame.splat_batches = ground.splat_batches;
    frame.particle_batches = ground.particle_batches;
    frame.splat_clouds = ground.splat_clouds;
    let source = CustomShaderSource::new("Blue", CUSTOM);
    let handle = Stage::default().register_shader(source.clone());
    frame.custom_shaders.insert(handle, Arc::new(source));
    let shaded = Material {
        shading_model: ShadingModel::CustomShader(handle),
        ..Default::default()
    };
    add(&mut frame, 1.2, shaded);
    for depth_test in [false, true] {
        let mut lines = DebugLineBatch {
            vertices: Vec::new(),
            depth_test,
        };
        let y = if depth_test { 0.4 } else { -0.4 };
        let (from, to) = (Vec3::new(-1.0, y, 0.6), Vec3::new(1.0, y + 0.2, 0.6));
        lines.push_line(from, to, [1.0, 0.0, 1.0, 1.0]);
        frame.debug_lines.push(lines);
    }
    frame
}

fn draw(gpu: &mut Renderer, frame: &Frame) -> (u32, Vec<u8>) {
    let picture = gpu.render_to_rgba(frame, SIZE, SIZE).unwrap().rgba;
    (gpu.pool.as_ref().unwrap().plan.key.sample_count, picture)
}

/// How many pixels have a channel that is more than `by` apart.
fn apart(a: &[u8], b: &[u8], by: u8) -> usize {
    let (a, b) = (a.as_chunks::<4>().0, b.as_chunks::<4>().0);
    let far = |(a, b): &(&[u8; 4], &[u8; 4])| a.iter().zip(*b).any(|(a, b)| a.abs_diff(*b) > by);
    a.iter().zip(b).filter(far).count()
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn webgl2_smooths_the_edges_as_the_full_tier_does() {
    let mut full = renderer(false, false);
    let mut smooth = renderer(true, true);
    let mut plain = renderer(true, false);
    for frame in [boxes(), all(false), all(true)] {
        let (_, wanted) = draw(&mut full, &frame);
        let (samples, picture) = draw(&mut smooth, &frame);
        let (one, jagged) = draw(&mut plain, &frame);
        assert_eq!((samples, one), (4, 1));
        let near = apart(&wanted, &picture, 3);
        assert!(near <= 8, "{near} pixels differ from the full tier");
        assert!(apart(&wanted, &jagged, 8) > 200);
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn a_frame_whose_depth_is_read_has_one_sample_on_webgl2() {
    let mut smooth = renderer(true, true);
    let mut plain = renderer(true, false);
    let effects: [fn(&mut Frame); 4] = [
        |f| f.post_process.ssao_enabled = true,
        |f| f.post_process.dof_enabled = true,
        |f| f.post_process.motion_blur_enabled = true,
        |f| f.draws[0].selected = true,
    ];
    for resident in [false, true] {
        for effect in effects {
            let mut frame = all(resident);
            // There and back again, with the pipelines and the cloud that are already made.
            assert_eq!(draw(&mut smooth, &frame).0, 4);
            effect(&mut frame);
            let drawn = draw(&mut smooth, &frame);
            assert!(drawn == draw(&mut plain, &frame) && drawn.0 == 1);
        }
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn splats_alone_need_one_sample_on_webgl2() {
    for frame in [look(), fades(), cloud()] {
        let mut smooth = renderer(true, true);
        assert_eq!(draw(&mut smooth, &frame).0, 1);
        assert_eq!(draw(&mut smooth, &boxes()).0, 4);
        // The textures stay as they are when the last edge leaves the view.
        assert_eq!(draw(&mut smooth, &frame).0, 4);
    }
}
