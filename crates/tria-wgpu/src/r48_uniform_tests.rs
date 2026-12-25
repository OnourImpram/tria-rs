//! Native test-only witness: real queue writes immediately observed at call site.
//! Baseline all-five writes is expected to be red only after all actual controls pass.
use super::*;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    CustomShaderSource, DebugLineBatch, Draw, Material, ParticleBatch, ParticleInstance,
    ShadingModel, SplatBatch, SplatRecord, Stage, Texture, ToneMapMode,
};
use tria_scene::{Node, Scene};
const LABELS: [&str; 5] = [
    "custom",
    "splat",
    "plain_particle",
    "textured_particle",
    "ssao",
];
const LENGTHS: [usize; 5] = [112, 16, 96, 96, 160];
const ALL: u8 = 31;
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];
const CASES: [(&str, u8); 10] = [
    ("plain", 0),
    ("filtered", 0),
    ("custom_opaque", 1),
    ("custom_transparent", 1),
    ("debug_only", 1),
    ("projected_splat", 2),
    ("plain_particle", 4),
    ("textured_particle", 8),
    ("mixed_particles", 12),
    ("ssao", 16),
];
const CUSTOM: &str = r#"
struct FrameUniforms {
    view_proj: mat4x4<f32>, camera_pos: vec3<f32>, time: f32,
    sun_dir: vec3<f32>, _pad0: f32, sun_color: vec3<f32>, _pad1: f32,
};
@group(0) @binding(0) var<uniform> u_frame: FrameUniforms;
@fragment fn fs_main() -> @location(0) vec4<f32> {
    return vec4<f32>(0.0, 0.25 + 0.5 * u_frame.time, 1.0, 0.65);
}
"#;

fn size(second: bool) -> (u32, u32) {
    if second { (97, 73) } else { (81, 63) }
}
fn camera(second: bool) -> Frame {
    let (w, h) = size(second);
    let eye = if second {
        Vec3::new(0.27, -0.12, 3.0)
    } else {
        Vec3::new(-0.18, 0.13, 3.0)
    };
    let v = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let p = Mat4::perspective_rh_zo(1., w as f32 / h as f32, 0.1, 16.).unwrap();
    let mut f = Frame::new_with_camera(v, p, eye);
    f.clear = [0., 0., 0., 1.];
    f.time = if second { 0.75 } else { 0.25 };
    f.post_process.tone_map = ToneMapMode::Linear;
    f
}
fn add(f: &mut Frame, scene: &mut Scene, mesh: MeshData, m: Material, transform: Mat4) {
    let id = scene.add_root(Node::new("R48 witness")).unwrap();
    f.draws
        .push(Draw::new(id, Arc::new(mesh), Arc::new(m), transform).unwrap());
}
fn plain(f: &mut Frame, s: &mut Scene) {
    add(
        f,
        s,
        MeshData::plane(1.5, 1.5).unwrap(),
        Material {
            unlit: true,
            base_color: [1., 0., 0., 1.],
            ..Default::default()
        },
        Mat4::IDENTITY,
    );
}
fn splat(opacity: f32) -> SplatBatch {
    SplatBatch {
        splats: vec![SplatRecord {
            position: [0., 0., 2.5],
            opacity,
            scale_or_conic: [0.045, 0., 0.045],
            radius_px: 13.,
            rotation: [0., 0., 0., 1.],
            color: [1., 0., 0., 1.],
        }]
        .into(),
        projected: true,
        model: Mat4::IDENTITY,
    }
}
fn particle(texture: bool, x: f32) -> ParticleBatch {
    let color = if texture {
        [1., 1., 1., 0.9]
    } else {
        [1., 0., 0., 0.9]
    };
    let tex = texture.then(|| Arc::new(Texture::new(2, 2, [0, 255, 0, 255].repeat(4)).unwrap()));
    ParticleBatch {
        instances: vec![ParticleInstance {
            position_size: [x, 0., 0., 0.6],
            color,
        }]
        .into(),
        additive: false,
        texture: tex,
    }
}
fn fixture(name: &str, second: bool) -> Frame {
    let mut f = camera(second);
    let mut s = Scene::new();
    match name {
        "plain" => plain(&mut f, &mut s),
        "filtered" => {
            plain(&mut f, &mut s);
            f.splat_batches.push(splat(0.001));
            f.particle_batches.push(ParticleBatch {
                instances: vec![].into(),
                additive: false,
                texture: None,
            });
            f.debug_lines.push(DebugLineBatch {
                vertices: vec![],
                depth_test: false,
            });
        }
        "custom_opaque" | "custom_transparent" => {
            let source = CustomShaderSource::new("R48 time-visible custom", CUSTOM);
            let mut stage = Stage::default();
            let handle = stage.register_shader(source.clone());
            f.custom_shaders.insert(handle, Arc::new(source));
            add(
                &mut f,
                &mut s,
                MeshData::plane(1.5, 1.5).unwrap(),
                Material {
                    shading_model: ShadingModel::CustomShader(handle),
                    blend: name == "custom_transparent",
                    double_sided: true,
                    ..Default::default()
                },
                Mat4::IDENTITY,
            );
        }
        "debug_only" => {
            let mut q = DebugLineBatch {
                vertices: Vec::new(),
                depth_test: false,
            };
            q.push_line(
                Vec3::new(-0.6, -0.2, 0.),
                Vec3::new(0.6, 0.2, 0.),
                [1., 0., 1., 1.],
            );
            f.debug_lines.push(q);
        }
        "projected_splat" => f.splat_batches.push(splat(0.9)),
        "plain_particle" => f.particle_batches.push(particle(false, 0.)),
        "textured_particle" => f.particle_batches.push(particle(true, 0.)),
        "mixed_particles" => {
            f.particle_batches.push(particle(false, -0.55));
            f.particle_batches.push(particle(true, 0.55));
        }
        "ssao" => {
            f.post_process.ssao_enabled = true;
            f.post_process.ssao_radius = if second { 1.2 } else { 0.7 };
            f.post_process.ssao_bias = 0.01;
            f.post_process.ssao_intensity = 2.0;
            let m = Material {
                unlit: true,
                base_color: [0.75, 0.75, 0.75, 1.],
                ..Default::default()
            };
            add(
                &mut f,
                &mut s,
                MeshData::plane(2.3, 2.3).unwrap(),
                m.clone(),
                Mat4::IDENTITY,
            );
            add(
                &mut f,
                &mut s,
                MeshData::plane(0.9, 1.4).unwrap(),
                m,
                Mat4::from_translation(Vec3::new(-0.25, 0., 0.5)),
            );
        }
        _ => panic!("unknown R48 fixture"),
    }
    f.validate().unwrap();
    f
}
fn word(bytes: &[u8], offset: usize) -> f32 {
    f32::from_le_bytes(bytes[offset..offset + 4].try_into().unwrap())
}
fn visible(name: &str, rgba: &[u8]) {
    let pixels = rgba.as_chunks::<4>().0;
    let count = |p: fn(&[u8; 4]) -> bool| pixels.iter().filter(|x| p(x)).count();
    let red = count(|p| p[0] > 80 && p[1] < 32 && p[2] < 32);
    let green = count(|p| p[1] > 80 && p[0] < 32 && p[2] < 32);
    let blue = count(|p| p[2] > 80 && p[0] < 32);
    let magenta = count(|p| p[0] > 100 && p[2] > 100 && p[1] < 32);
    match name {
        "plain" | "filtered" | "projected_splat" | "plain_particle" => {
            assert!(red > 8, "{name} red={red}")
        }
        "custom_opaque" | "custom_transparent" => assert!(blue > 8, "{name} blue={blue}"),
        "debug_only" => assert!(magenta > 5, "debug pixels {magenta}"),
        "textured_particle" => assert!(green > 8, "textured green={green}"),
        "mixed_particles" => assert!(red > 8 && green > 8, "mixed red={red} green={green}"),
        "ssao" => assert!(count(|p| p[0] > 30 && p[1] > 30 && p[2] > 30) > 30),
        _ => unreachable!(),
    }
}
fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}
fn observed(
    gpu: &Renderer,
    frame: &Frame,
    w: u32,
    h: u32,
    expected: u8,
    forced: bool,
) -> (u8, Vec<Vec<u8>>) {
    let data = Prepared::new(
        frame,
        gpu.options.shadow_size,
        w,
        h,
        gpu.format().is_srgb(),
        gpu.tier() == RenderTier::WebGpuFull,
        gpu.hdr_format() == TextureFormat::Rgba8Unorm,
    )
    .unwrap();
    // Independent authored case matrix, not merely acceptance based on data's own mask.
    assert_eq!(
        !data.custom_draws.is_empty() || !data.debug_line_batches.is_empty(),
        expected & 1 != 0
    );
    assert_eq!(!data.splat_instances.is_empty(), expected & 2 != 0);
    assert_eq!(
        data.particle_batches.iter().any(|p| p.texture_key == 0),
        expected & 4 != 0
    );
    assert_eq!(
        data.particle_batches.iter().any(|p| p.texture_key != 0),
        expected & 8 != 0
    );
    assert_eq!(
        gpu.plan().ordered_names().any(|n| n == "ssao"),
        expected & 16 != 0
    );
    assert_eq!(
        gpu.pool
            .as_ref()
            .expect("actual renderer graph pool")
            .plan
            .pass_ssao
            .is_some(),
        expected & 16 != 0
    );
    let current = [
        bytemuck::bytes_of(&data.custom_frame),
        bytemuck::bytes_of(&data.splat_viewport),
        bytemuck::bytes_of(&data.particle_camera_plain),
        bytemuck::bytes_of(&data.particle_camera_textured),
        bytemuck::bytes_of(&data.ssao_uniform),
    ];
    let mut seen = 0u8;
    let mut payload = vec![Vec::new(); 5];
    for (kind, bytes) in &gpu.r48_optional_uniform_writes {
        let i = *kind as usize;
        assert!(i < 5);
        let bit = 1 << i;
        assert!(seen & bit == 0, "duplicate optional native write");
        assert_eq!(bytes.len(), LENGTHS[i]);
        assert_eq!(bytes.as_slice(), current[i]);
        seen |= bit;
        payload[i] = bytes.clone();
        // Check observable packed semantics independently of Prepared's comparison.
        match i {
            0 => assert_eq!(word(bytes, 76), frame.time),
            1 => {
                assert_eq!(word(bytes, 0), w as f32);
                assert_eq!(word(bytes, 4), h as f32);
            }
            2 | 3 => assert_eq!(
                u32::from_le_bytes(bytes[76..80].try_into().unwrap()),
                u32::from(i == 3)
            ),
            4 => {
                assert_eq!(word(bytes, 128), frame.post_process.ssao_radius);
                assert_eq!(word(bytes, 144), w as f32);
                assert_eq!(word(bytes, 148), h as f32);
            }
            _ => unreachable!(),
        }
    }
    assert_eq!(seen & expected, expected, "active draw missing upload");
    if forced {
        assert_eq!(seen, ALL, "explicit reference must upload all five");
    }
    (seen, payload)
}

#[test]
#[ignore = "actual software Vulkan adapter required; never claim physical GPU"]
fn r48_optional_uniform_uploads_follow_actual_active_passes() {
    let mut rows = 0;
    let mut red = 0;
    let mut extra = 0usize;
    for (tier1, samples, tier) in MODES {
        let mut gpu = pollster::block_on(Renderer::headless_with_format(
            Options {
                force_fallback_adapter: true,
                force_tier1: tier1,
                sample_count: samples,
                shadow_size: 0,
            },
            TextureFormat::Rgba8Unorm,
        ))
        .expect("actual Vulkan fallback");
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.effective_samples, samples);
        assert_eq!(gpu.adapter.backend, wgpu::Backend::Vulkan);
        assert_eq!(gpu.adapter.device_type, wgpu::DeviceType::Cpu);
        println!(
            "R48_OPTIONAL_ADAPTER {tier:?} samples={samples} {:?}",
            gpu.adapter
        );
        for (name, expected) in CASES {
            let mut previous = vec![Vec::new(); 5];
            for second in [false, true] {
                // Every reactivation follows an admitted no-effect frame.
                let (w, h) = size(second);
                let (ow, oh) = size(!second);
                let off = fixture("plain", !second);
                gpu.r48_force_all_optional_uniforms = false;
                let off_img = gpu.render_to_rgba(&off, ow, oh).unwrap();
                visible("plain", &off_img.rgba);
                let (off_mask, _) = observed(&gpu, &off, ow, oh, 0, false);
                let frame = fixture(name, second);
                let actual = gpu.render_to_rgba(&frame, w, h).unwrap();
                visible(name, &actual.rgba);
                let (seen, payload) = observed(&gpu, &frame, w, h, expected, false);
                let graph = gpu.plan().clone();
                // Explicit always-upload reference, untimed and same actual device.
                gpu.r48_force_all_optional_uniforms = true;
                let reference = gpu.render_to_rgba(&frame, w, h).unwrap();
                let (_, ref_payload) = observed(&gpu, &frame, w, h, expected, true);
                assert_eq!(actual.rgba, reference.rgba, "{name} full RGBA");
                assert_eq!(actual.stats.instances, reference.stats.instances);
                assert_eq!(actual.stats.triangles, reference.stats.triangles);
                assert_eq!(actual.stats.color_draws, reference.stats.color_draws);
                assert_eq!(actual.stats.shadow_draws, reference.stats.shadow_draws);
                assert_eq!(gpu.plan(), &graph);
                for (i, label) in LABELS.iter().enumerate() {
                    if expected & (1 << i) != 0 {
                        assert_eq!(payload[i], ref_payload[i]);
                        if second {
                            assert_ne!(
                                payload[i], previous[i],
                                "{name} {label} reactivation payload must change"
                            );
                        }
                    }
                }
                previous = payload.clone();
                gpu.check_errors().unwrap();
                if name == "ssao" {
                    let mut disabled = frame.clone();
                    disabled.post_process.ssao_enabled = false;
                    let no = gpu.render_to_rgba(&disabled, w, h).unwrap();
                    assert_ne!(
                        actual.rgba, no.rgba,
                        "SSAO control needs actual pixel sensitivity"
                    );
                }
                let extra_mask = seen & !expected;
                let count = extra_mask.count_ones() as usize + off_mask.count_ones() as usize;
                extra += count;
                red += usize::from(count != 0);
                rows += 1;
                println!(
                    "R48_OPTIONAL_ROW {tier:?} samples={samples} case={name} second={second} expected={expected} seen={seen} off={off_mask} extra={count} rgba_exact=true active_payload_exact=true"
                );
                for (i, bytes) in payload.iter().enumerate() {
                    if !bytes.is_empty() {
                        println!(
                            "R48_OPTIONAL_PAYLOAD {tier:?} {samples} {name} {second} {} {}",
                            LABELS[i],
                            hex(bytes)
                        );
                    }
                }
            }
        }
    }
    assert_eq!(rows, 60);
    println!("R48_OPTIONAL_SUMMARY rows={rows} mismatches={red} extra_writes={extra}");
    assert_eq!(
        extra, 0,
        "R48_OPTIONAL_RED: pass-private uniform uploads without native consumer"
    );
}
