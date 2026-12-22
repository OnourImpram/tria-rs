//! Adapter-required conformance tests. Run with cargo test --test readback -- --ignored.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, SoftwareFramebuffer, Texture};
use tria_scene::{Node, Scene};
use tria_wgpu::{GpuError, Options, Renderer};

fn renderer(samples: u32, shadows: u32) -> Renderer {
    let renderer = pollster::block_on(Renderer::headless(Options {
        sample_count: samples,
        shadow_size: shadows,
        ..Default::default()
    }))
    .unwrap();
    eprintln!("GPU test adapter {:?}", renderer.adapter_info());
    renderer
}

fn plane(mesh: &Arc<MeshData>, material: Material, z: f32) -> Draw {
    let id = Scene::new().add_root(Node::new("panel")).unwrap();
    Draw::new(
        id,
        mesh.clone(),
        Arc::new(material),
        Mat4::from_translation(Vec3::Z * z),
    )
    .unwrap()
}

fn flat(base_color: [f32; 4]) -> Material {
    Material {
        base_color,
        unlit: true,
        ..Default::default()
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn odd_rows_instancing_depth_blending_and_eviction() {
    let mut gpu = renderer(4, 256);
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * -2.0);
    frame.clear = [0., 1., 0., 1.];
    assert!(matches!(
        gpu.render_to_rgba(&frame, 0, 1),
        Err(GpuError::Size { .. })
    ));
    assert!(matches!(
        gpu.render_to_rgba(&frame, u32::MAX, 1),
        Err(GpuError::Size { .. })
    ));
    let mesh = Arc::new(MeshData::plane(1.2, 1.2).unwrap());
    frame.draws.push(plane(&mesh, flat([1., 0., 0., 1.]), 0.4));
    frame.draws.push(plane(&mesh, flat([0., 1., 0., 1.]), 0.8));
    frame.draws.push(plane(&mesh, flat([0., 0., 1., 0.5]), 0.2));
    let result = gpu.render_to_rgba(&frame, 65, 39).unwrap();
    assert_eq!(result.rgba.len(), 65 * 39 * 4);
    assert_eq!(&result.rgba[..4], &[0, 255, 0, 255]);
    let center = &result.rgba[4 * (19 * 65 + 32)..][..4];
    for (a, b) in center.iter().zip([188, 0, 188, 255]) {
        assert!(a.abs_diff(b) <= 2, "center pixel {center:?}");
    }
    assert_eq!(result.stats.instances, 3);
    assert_eq!(result.stats.triangles, 6);
    assert_eq!(result.stats.mesh_uploads, 1);
    assert_eq!(result.stats.color_draws, 2);
    assert_eq!(result.stats.shadow_draws, 1);
    let second = gpu.render_to_rgba(&frame, 65, 39).unwrap();
    assert_eq!(second.rgba, result.rgba);
    assert_eq!(second.stats.mesh_uploads, 0);
    drop(mesh);
    frame.draws.clear();
    let empty = gpu.render_to_rgba(&frame, 1, 7).unwrap();
    assert_eq!(empty.stats.resident_meshes, 0);
    assert_eq!(empty.rgba, [0, 255, 0, 255].repeat(7));
    frame.eye.x = f32::NAN;
    assert!(matches!(
        gpu.render_to_rgba(&frame, 1, 1),
        Err(GpuError::Frame(_))
    ));
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn textured_lighting_and_mask_agree_with_cpu() {
    let mut gpu = renderer(1, 0);
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.0);
    let mesh = Arc::new(MeshData::plane(2.0, 2.0).unwrap());
    let image = Texture::new(
        2,
        2,
        vec![
            255, 0, 0, 255, 0, 0, 255, 0, 0, 255, 0, 255, 80, 120, 190, 255,
        ],
    )
    .unwrap();
    let material = Material {
        metallic: 0.35,
        roughness: 0.45,
        texture: Some(Arc::new(image)),
        alpha_cutoff: Some(0.5),
        ..Default::default()
    };
    frame.draws.push(plane(&mesh, material, 0.4));
    let mut cpu = SoftwareFramebuffer::new(64, 64).unwrap();
    cpu.render(&frame).unwrap();
    let gpu_image = gpu.render_to_rgba(&frame, 64, 64).unwrap();
    assert_eq!(gpu_image.stats.texture_uploads, 1);
    assert_eq!(gpu_image.stats.shadow_draws, 0);
    for (x, y) in [
        (15, 15),
        (48, 16),
        (16, 48),
        (48, 48),
        (30, 32),
        (0, 0),
        (63, 63),
    ] {
        let index = y * 64 + x;
        let reference = cpu.pixels()[index];
        let actual = &gpu_image.rgba[4 * index..][..4];
        assert!(
            actual
                .iter()
                .zip(reference)
                .all(|(a, b)| a.abs_diff(b) <= 3),
            "pixel ({x},{y}) GPU {actual:?}, CPU {reference:?}"
        );
    }
    assert_eq!(
        gpu.render_to_rgba(&frame, 3, 9)
            .unwrap()
            .stats
            .texture_uploads,
        0
    );
    gpu.clear_cache();
    assert_eq!(
        gpu.render_to_rgba(&frame, 3, 9)
            .unwrap()
            .stats
            .texture_uploads,
        1
    );
    frame.draws.clear();
    assert_eq!(
        gpu.render_to_rgba(&frame, 3, 9)
            .unwrap()
            .stats
            .resident_textures,
        0
    );
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn shadow_follows_occluder_and_alpha_mask() {
    let mut gpu = renderer(1, 512);
    let mut frame = Frame::new(Mat4::IDENTITY, -Vec3::Z * 3.0);
    frame.sun.direction = Vec3::new(1., 0., -1.).try_normalize().unwrap();
    frame.sun.color = [5.; 3];
    frame.ambient = [0.06; 3];
    let receiver = Arc::new(MeshData::plane(2., 2.).unwrap());
    let caster = Arc::new(MeshData::plane(0.34, 0.34).unwrap());
    frame
        .draws
        .push(plane(&receiver, Material::default(), 0.75));
    frame.draws.push(plane(&caster, flat([1.; 4]), 0.25));
    let opaque = gpu.render_to_rgba(&frame, 128, 128).unwrap();
    // At z=.75 the 45-degree light projects the occluder onto x=-.5.
    let shade = 4 * (64 * 128 + 32);
    let lit = 4 * (64 * 128 + 96);
    assert!(
        opaque.rgba[lit] > opaque.rgba[shade].saturating_add(55),
        "expected a cast shadow, got {} and {}",
        opaque.rgba[shade],
        opaque.rgba[lit]
    );
    let hole = Material {
        texture: Some(Arc::new(
            Texture::new(1, 1, vec![255, 255, 255, 0]).unwrap(),
        )),
        alpha_cutoff: Some(0.5),
        ..Default::default()
    };
    frame.draws[1] = plane(&caster, hole, 0.25);
    let masked = gpu.render_to_rgba(&frame, 128, 128).unwrap();
    assert!(masked.rgba[shade].abs_diff(masked.rgba[lit]) <= 3);
    assert!(masked.rgba[shade] > opaque.rgba[shade].saturating_add(55));
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn sorted_alpha_and_invalid_target_are_deterministic() {
    let mut gpu = renderer(1, 0);
    let mut frame = Frame::new(Mat4::IDENTITY, -Vec3::Z * 3.0);
    frame.clear = [0., 0., 0., 1.];
    let mesh = Arc::new(MeshData::plane(2., 2.).unwrap());
    frame.draws.push(plane(&mesh, flat([1., 0., 0., 0.5]), 0.2));
    frame.draws.push(plane(&mesh, flat([0., 1., 0., 0.5]), 0.7));
    let near_first = gpu.render_to_rgba(&frame, 15, 11).unwrap();
    frame.draws.reverse();
    let far_first = gpu.render_to_rgba(&frame, 15, 11).unwrap();
    assert_eq!(near_first.rgba, far_first.rgba);
    assert!(near_first.rgba[0].abs_diff(188) <= 2);
    assert!(near_first.rgba[1].abs_diff(137) <= 2);
    let bad = gpu.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("Wrong format conformance check"),
        size: wgpu::Extent3d {
            width: 8,
            height: 8,
            depth_or_array_layers: 1,
        },
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format: wgpu::TextureFormat::Bgra8Unorm,
        usage: wgpu::TextureUsages::RENDER_ATTACHMENT,
        view_formats: &[],
    });
    assert!(matches!(
        gpu.render(&frame, &bad),
        Err(GpuError::InvalidTarget)
    ));
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn s_rgb_and_unorm_targets_preserve_blend_and_mask_coverage() {
    use wgpu::TextureFormat::*;
    let mut frame = Frame::new(Mat4::IDENTITY, -Vec3::Z * 3.0);
    frame.clear = [0.006, 0.013, 0.024, 1.0];
    let mesh = Arc::new(MeshData::plane(1.0, 1.0).unwrap());
    let material = Material {
        alpha_cutoff: Some(0.5),
        blend: true,
        ..flat([1., 0., 0., 0.6])
    };
    frame.draws.push(plane(&mesh, material, 0.5));
    frame
        .draws
        .push(plane(&mesh, flat([0., 0., 1., 0.25]), 0.25));
    for format in [Rgba8UnormSrgb, Bgra8UnormSrgb, Rgba8Unorm, Bgra8Unorm] {
        let mut renderer = pollster::block_on(Renderer::headless_with_format(
            Options {
                sample_count: 4,
                shadow_size: 128,
                ..Default::default()
            },
            format,
        ))
        .unwrap();
        let image = renderer.render_to_rgba(&frame, 80, 40).unwrap();
        assert_eq!(image.stats.shadow_draws, 1);
        let first = &image.rgba[..4];
        let center = &image.rgba[4 * (20 * 80 + 40)..][..4];
        for (pixel, expected) in [(first, [18, 30, 43, 255]), (center, [225, 0, 137, 255])] {
            assert!(
                pixel.iter().zip(expected).all(|(a, b)| a.abs_diff(b) <= 2),
                "format {format:?}, pixel {pixel:?}, expected {expected:?}"
            );
        }
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn texture_address_modes_wrap_independently() {
    use tria_render::AddressMode::{ClampToEdge, MirrorRepeat, Repeat};
    let mut gpu = renderer(1, 0);
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.);
    let panel = MeshData::plane(2., 2.).unwrap();
    let mut vertices = panel.vertices().to_vec();
    for v in &mut vertices {
        v.uv = [-0.75, 1.75];
    }
    let panel = Arc::new(MeshData::from_vertices(vertices, panel.indices().to_vec()).unwrap());
    for (u, v, expected) in [
        (Repeat, Repeat, [0, 0, 255, 255]),
        (MirrorRepeat, MirrorRepeat, [0, 255, 0, 255]),
        (ClampToEdge, MirrorRepeat, [255, 0, 0, 255]),
        (MirrorRepeat, ClampToEdge, [255, 255, 255, 255]),
    ] {
        let pixels = vec![
            255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 255, 255, 255, 255, 255,
        ];
        let texture = Texture::new(2, 2, pixels).unwrap().with_address_modes(u, v);
        let material = Material {
            unlit: true,
            texture: Some(Arc::new(texture)),
            ..Default::default()
        };
        frame.draws = vec![plane(&panel, material, 0.5)];
        let image = gpu.render_to_rgba(&frame, 3, 3).unwrap();
        assert_eq!(&image.rgba[16..20], &expected, "U={u:?}, V={v:?}");
    }
}

#[test]
#[ignore = "requires WebGPU adapter"]
fn tier0_vs_tier1_matched_1x_parity_with_csm_ibl_64_lights() {
    use tria::camera::PerspectiveCamera;
    use tria_math::Quat;
    use tria_render::{CsmSettings, Fog, IblData, PointLight, PostProcessConfig, ToneMapMode};
    use tria_wgpu::RenderTier;

    let mut tier0 = pollster::block_on(Renderer::headless(Options {
        sample_count: 1,
        shadow_size: 512,
        force_tier1: false,
        ..Default::default()
    }))
    .unwrap();
    let mut tier1 = pollster::block_on(Renderer::headless(Options {
        sample_count: 1,
        shadow_size: 512,
        force_tier1: true,
        ..Default::default()
    }))
    .unwrap();
    assert_eq!(tier1.tier(), RenderTier::WebGl2Downlevel);

    let eye = Vec3::new(0.0, 3.8, 9.5);
    let cam = PerspectiveCamera::new(
        eye,
        Vec3::new(0.0, 0.8, 0.0),
        Vec3::Y,
        std::f32::consts::FRAC_PI_4,
        16.0 / 9.0,
        0.1,
        100.0,
    )
    .unwrap();
    let mut frame = Frame::new(cam.view_projection_matrix().unwrap(), eye);
    frame.view = cam.view_matrix().unwrap();
    frame.projection = cam.projection_matrix().unwrap();
    frame.clear = [0.02, 0.03, 0.05, 1.0];
    frame.csm = Some(CsmSettings {
        cascade_count: 4,
        resolution: 512,
        ..Default::default()
    });
    frame.environment = Some(IblData::procedural_studio(0.75));
    frame.lights.fog = Fog::Exp2 {
        color: [0.03, 0.04, 0.07],
        density: 0.025,
    };
    frame.post_process = PostProcessConfig {
        exposure: 1.15,
        bloom_enabled: true,
        bloom_intensity: 0.35,
        ssao_enabled: false, // Matched 1x vs 1x parity (Tier 1 disables depth-load SSAO)
        tone_map: ToneMapMode::Aces,
        fxaa_enabled: true,
        vignette: 0.12,
        ..Default::default()
    };

    // 64 dynamic point lights (exceeds WebGL2 16 KiB UBO budget on naive designs)
    for i in 0..64u32 {
        let a = (i as f32 / 64.0) * std::f32::consts::TAU;
        let ring = 2.0 + (i % 4) as f32 * 1.1;
        frame.lights.points.push(PointLight {
            position: Vec3::new(a.cos() * ring, 0.8 + (i % 3) as f32 * 0.6, a.sin() * ring),
            color: [
                0.5 + 0.5 * (a * 2.0).sin(),
                0.5 + 0.5 * (a * 3.0 + 1.0).sin(),
                0.5 + 0.5 * (a * 5.0 + 2.0).sin(),
            ],
            intensity: 2.2,
            range: 5.5,
        });
    }

    // Multiple meshes & instanced batches (exercises non-zero first_instance byte-offset slicing!)
    let floor_mesh = Arc::new(MeshData::plane(16.0, 16.0).unwrap());
    let sphere_mesh = Arc::new(MeshData::uv_sphere(0.55, 24, 16).unwrap());
    let box_mesh = Arc::new(MeshData::cuboid(0.8, 0.8, 0.8).unwrap());
    let mut scene = Scene::new();

    let floor_id = scene.add_root(Node::new("floor")).unwrap();
    frame.draws.push(
        Draw::new(
            floor_id,
            floor_mesh,
            Arc::new(Material {
                base_color: [0.32, 0.34, 0.38, 1.0],
                roughness: 0.55,
                metallic: 0.1,
                ..Default::default()
            }),
            Mat4::from_quat(Quat::from_axis_angle(Vec3::X, -std::f32::consts::FRAC_PI_2).unwrap())
                .unwrap(),
        )
        .unwrap(),
    );
    for i in 0..8 {
        let id = scene.add_root(Node::new(format!("sphere_{i}"))).unwrap();
        let x = (i as f32 - 3.5) * 1.25;
        frame.draws.push(
            Draw::new(
                id,
                sphere_mesh.clone(),
                Arc::new(Material {
                    base_color: [0.85, 0.35 + 0.07 * i as f32, 0.25, 1.0],
                    metallic: (i as f32) / 7.0,
                    roughness: (0.12 + 0.1 * i as f32).min(0.95),
                    clearcoat: if i % 2 == 0 { 0.8 } else { 0.0 },
                    ..Default::default()
                }),
                Mat4::from_translation(Vec3::new(x, 0.65, -0.5)),
            )
            .unwrap(),
        );
    }
    for i in 0..4 {
        let id = scene.add_root(Node::new(format!("glass_{i}"))).unwrap();
        let x = (i as f32 - 1.5) * 1.6;
        frame.draws.push(
            Draw::new(
                id,
                box_mesh.clone(),
                Arc::new(Material {
                    base_color: [0.25, 0.72, 0.95, 0.55],
                    roughness: 0.15,
                    metallic: 0.0,
                    blend: true,
                    ..Default::default()
                }),
                Mat4::from_translation(Vec3::new(x, 0.6, 2.0)),
            )
            .unwrap(),
        );
    }

    let img0 = tier0.render_to_rgba(&frame, 320, 180).unwrap();
    let img1 = tier1.render_to_rgba(&frame, 320, 180).unwrap();
    assert_eq!(img0.rgba.len(), img1.rgba.len());

    let mut sum_abs = 0.0_f64;
    let mut sum_sq = 0.0_f64;
    let mut luma_sum = 0.0_f64;
    let mut luma_sq = 0.0_f64;
    for (a, b) in img0.rgba.iter().zip(img1.rgba.iter()) {
        let d = (*a as f64) - (*b as f64);
        sum_abs += d.abs();
        sum_sq += d * d;
    }
    let px_slice = img1.rgba.as_chunks::<4>().0;
    for px in px_slice {
        let l = 0.2126 * px[0] as f64 + 0.7152 * px[1] as f64 + 0.0722 * px[2] as f64;
        luma_sum += l;
        luma_sq += l * l;
    }
    let px_n = px_slice.len() as f64;
    let luma_mean = luma_sum / px_n;
    let luma_std = (luma_sq / px_n - luma_mean * luma_mean).max(0.0).sqrt();
    let n = img0.rgba.len() as f64;
    let mae = sum_abs / n;
    let mse = sum_sq / n;
    let psnr = if mse == 0.0 {
        99.0
    } else {
        10.0 * ((255.0_f64 * 255.0_f64) / mse).log10()
    };
    eprintln!(
        "[TIER0_VS_TIER1_PARITY] 320x180 64-lights CSM+IBL+Bloom+FXAA: mae={mae:.4}, psnr={psnr:.2} dB, luma_mean={luma_mean:.2}, luma_std={luma_std:.2}"
    );
    assert!(
        luma_std > 12.0,
        "Tier1 image lacks visible scene contrast (luma_std={luma_std:.2})"
    );
    assert!(
        mae <= 1.0 && psnr >= 40.0,
        "Tier0 vs Tier1 parity regression: mae={mae:.4}, psnr={psnr:.2} dB"
    );
}
