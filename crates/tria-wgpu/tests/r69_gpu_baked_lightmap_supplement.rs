//! Optional profile sidecar ordering and typed admission controls. No old
//! oracle modification: independent constant emissive colors use the same
//! native backend and exact same geometry, with complete-buffer comparisons.
#![cfg(not(target_arch = "wasm32"))]
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CpuBakedLightmapError as Error, CpuBakedLightmapUv, Draw, Frame, Material,
    NodeShadows, Sun, Texture, TextureFilter, TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_wgpu::{
    GpuBakedLightmap, GpuBakedLightmapFallback as Fallback, GpuBakedLightmapStatus as Status,
    GpuError, Options, RenderTier, RenderedImage, Renderer, wgpu,
};

const SIZE: u32 = 96;

fn source(rgba: [u8; 4]) -> Arc<Texture> {
    Arc::new(
        Texture::new(1, 1, rgba.to_vec())
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest),
    )
}

fn frame(positions: &[(f32, u32)]) -> Frame {
    let vertices = [[-0.15, -0.25], [0.15, -0.25], [0.15, 0.25], [-0.15, 0.25]]
        .into_iter()
        .map(|[x, y]| Vertex {
            position: Vec3::new(x, y, 0.5),
            normal: Vec3::Z,
            uv: [0.5, 0.5],
        })
        .collect();
    let mesh = Arc::new(MeshData::from_vertices(vertices, vec![0, 1, 2, 0, 2, 3]).unwrap());
    let material = Arc::new(Material {
        double_sided: true,
        ..Default::default()
    });
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.0);
    f.clear = [0.0; 4];
    f.ambient = [0.0; 3];
    f.sun = Sun {
        direction: Vec3::Z,
        color: [0.0; 3],
    };
    f.lights.sun = Some(f.sun);
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = None;
    f.csm = None;
    f.layer_mask = 1;
    f.post_process.tone_map = ToneMapMode::Linear;
    let mut scene = Scene::new();
    for &(x, layer) in positions {
        f.draws.push(
            Draw::new(
                scene.add_root(Node::new("R69 ordered binding")).unwrap(),
                Arc::clone(&mesh),
                Arc::clone(&material),
                Mat4::from_translation(Vec3::new(x, 0.0, 0.0)),
            )
            .unwrap()
            .with_layer_mask(layer)
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            }),
        );
    }
    f.validate().unwrap();
    f
}

fn binding(draw_index: usize, source: &Arc<Texture>) -> GpuBakedLightmap<'_> {
    GpuBakedLightmap {
        draw_index,
        source,
        uv: CpuBakedLightmapUv::Primary,
        transform: TextureTransform::default(),
        intensity: std::f32::consts::PI * 0.5,
    }
}

fn authored(f: &Frame, colors: &[(usize, [f32; 3])]) -> Frame {
    let mut out = f.clone();
    for &(i, emissive) in colors {
        Arc::make_mut(&mut out.draws[i].material).emissive = emissive;
    }
    out
}

fn save(mode: &str, name: &str, image: &RenderedImage) {
    if let Some(root) = std::env::var_os("TRIA_R69_GPU_BAKED_LIGHTMAP_SUPPLEMENT") {
        let path = PathBuf::from(root).join(format!("{mode}-{name}.rgba"));
        assert!(!path.exists());
        std::fs::write(path, &image.rgba).unwrap();
    }
}

fn reject(gpu: &mut Renderer, frame: &Frame, requests: &[GpuBakedLightmap<'_>], expected: Error) {
    match gpu.render_to_rgba_with_baked_lightmaps(frame, SIZE, SIZE, requests) {
        Err(GpuError::BakedLightmap(actual)) => assert_eq!(actual, expected),
        other => panic!("unexpected authored admission {other:?}"),
    }
}

#[test]
#[ignore = "real native GPU software Vulkan lane"]
fn r69_gpu_baked_lightmap_order_and_admission() {
    let a = source([255, 0, 0, 17]);
    let b = source([0, 255, 0, 231]);
    let filtered = source([0, 0, 255, 0]);
    let srgb = Arc::new(a.as_ref().clone().with_color_space(ColorSpace::Srgb));
    let f = frame(&[
        (0.0, 2),
        (-0.75, 1),
        (-0.375, 1),
        (0.0, 1),
        (0.375, 1),
        (0.75, 1),
    ]);
    let mut requests = [
        binding(0, &filtered),
        binding(1, &a),
        binding(2, &a),
        binding(4, &b),
        binding(5, &b),
    ];
    let reference = authored(
        &f,
        &[
            (1, [0.5, 0.0, 0.0]),
            (2, [0.5, 0.0, 0.0]),
            (4, [0.0, 0.5, 0.0]),
            (5, [0.0, 0.5, 0.0]),
        ],
    );
    let tie = frame(&[(0.0, 1), (0.0, 1)]);
    let first_red = authored(&tie, &[(0, [0.5, 0.0, 0.0]), (1, [0.0, 0.5, 0.0])]);
    let first_green = authored(&tie, &[(0, [0.0, 0.5, 0.0]), (1, [0.5, 0.0, 0.0])]);
    for (mode, tier1, samples, tier) in [
        ("full1", false, 1, RenderTier::WebGpuFull),
        ("full4", false, 4, RenderTier::WebGpuFull),
        ("tier1", true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1: tier1,
            shadow_size: 0,
            sample_count: samples,
        }))
        .unwrap();
        let ad = gpu.adapter_info();
        assert_eq!(
            (gpu.tier(), gpu.sample_count(), gpu.hdr_format()),
            (tier, samples, wgpu::TextureFormat::Rgba16Float)
        );
        assert_eq!(
            (ad.backend, ad.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(ad.name.to_lowercase().contains("llvmpipe"));
        println!("R69_BAKED_SUPPLEMENT_ADAPTER mode={mode} {ad:?}");

        let ordinary = gpu.render_to_rgba(&f, SIZE, SIZE).unwrap();
        let expected = gpu.render_to_rgba(&reference, SIZE, SIZE).unwrap();
        assert_eq!(
            (
                ordinary.stats.instances,
                ordinary.stats.triangles,
                ordinary.stats.color_draws
            ),
            (5, 10, 1)
        );
        assert_eq!(
            (
                expected.stats.instances,
                expected.stats.triangles,
                expected.stats.color_draws
            ),
            (5, 10, 1)
        );
        assert_ne!(ordinary.rgba, expected.rgba);
        let center = |x: usize| ((SIZE as usize / 2) * SIZE as usize + x) * 4;
        for (x, channel) in [(12, 0), (30, 0), (66, 1), (84, 1)] {
            let i = center(x);
            assert!(expected.rgba[i + channel] > 100);
            assert_eq!(expected.rgba[i + (1 - channel)], 0);
            assert_eq!(expected.rgba[i + 3], 255);
        }
        assert_eq!(&expected.rgba[center(48)..center(48) + 4], &[0, 0, 0, 255]);
        let (active, status) = gpu
            .render_to_rgba_with_baked_lightmaps(&f, SIZE, SIZE, &requests)
            .unwrap();
        let intended = if tier1 {
            Status::LegacyFallback(Fallback::UnsupportedTier)
        } else {
            Status::Applied
        };
        assert_eq!(status, intended);
        assert_eq!(
            active.rgba.as_slice(),
            if tier1 {
                ordinary.rgba.as_slice()
            } else {
                expected.rgba.as_slice()
            }
        );
        assert_eq!(
            (
                active.stats.instances,
                active.stats.triangles,
                active.stats.color_draws,
                active.stats.shadow_draws
            ),
            (5, 10, if tier1 { 1 } else { 3 }, 0)
        );
        assert_eq!(
            (
                active.stats.mesh_uploads,
                active.stats.texture_uploads,
                active.stats.resident_textures
            ),
            (0, if tier1 { 0 } else { 2 }, if tier1 { 0 } else { 2 })
        );
        requests.reverse();
        let (warm, warm_status) = gpu
            .render_to_rgba_with_baked_lightmaps(&f, SIZE, SIZE, &requests)
            .unwrap();
        assert_eq!(warm_status, status);
        assert_eq!(warm.rgba, active.rgba);
        assert_eq!(warm.stats.mesh_uploads + warm.stats.texture_uploads, 0);
        let (hidden, no_active) = gpu
            .render_to_rgba_with_baked_lightmaps(&f, SIZE, SIZE, &[binding(0, &filtered)])
            .unwrap();
        assert_eq!(no_active, Status::NoActiveDraws);
        assert_eq!(hidden.rgba, ordinary.rgba);
        assert_eq!(hidden.stats.texture_uploads, 0);
        let (zero, no_active) = gpu
            .render_to_rgba_with_baked_lightmaps(
                &f,
                SIZE,
                SIZE,
                &[GpuBakedLightmap {
                    intensity: 0.0,
                    ..binding(1, &filtered)
                }],
            )
            .unwrap();
        assert_eq!(no_active, Status::NoActiveDraws);
        assert_eq!(zero.rgba, ordinary.rgba);
        assert_eq!(zero.stats.texture_uploads, 0);
        for (name, image) in [
            ("ordinary", &ordinary),
            ("reference", &expected),
            ("active", &active),
            ("warm", &warm),
            ("hidden", &hidden),
            ("zero", &zero),
        ] {
            save(mode, name, image);
        }

        reject(
            &mut gpu,
            &f,
            &[binding(6, &a)],
            Error::InvalidDraw { draw_index: 6 },
        );
        reject(
            &mut gpu,
            &f,
            &[
                binding(1, &a),
                GpuBakedLightmap {
                    intensity: 0.0,
                    ..binding(1, &b)
                },
            ],
            Error::DuplicateDraw { draw_index: 1 },
        );
        reject(
            &mut gpu,
            &f,
            &[GpuBakedLightmap {
                intensity: f32::NAN,
                ..binding(0, &a)
            }],
            Error::InvalidIntensity { draw_index: 0 },
        );
        reject(
            &mut gpu,
            &f,
            &[binding(1, &srgb)],
            Error::UnsupportedSource { draw_index: 1 },
        );
        reject(
            &mut gpu,
            &f,
            &[GpuBakedLightmap {
                uv: CpuBakedLightmapUv::Complementary,
                ..binding(1, &a)
            }],
            Error::MissingSecondaryUv { draw_index: 1 },
        );
        let (after, again) = gpu
            .render_to_rgba_with_baked_lightmaps(&f, SIZE, SIZE, &requests)
            .unwrap();
        assert_eq!(again, status);
        assert_eq!(after.rgba, active.rgba);
        assert_eq!(after.stats.texture_uploads, 0);
        save(mode, "after-invalid", &after);

        let cold = gpu.render_to_rgba(&tie, SIZE, SIZE).unwrap();
        let red = gpu.render_to_rgba(&first_red, SIZE, SIZE).unwrap();
        let green = gpu.render_to_rgba(&first_green, SIZE, SIZE).unwrap();
        let i = center(48);
        assert!(red.rgba[i] > 100 && red.rgba[i + 1] == 0);
        assert!(green.rgba[i + 1] > 100 && green.rgba[i] == 0);
        let (rt, rs) = gpu
            .render_to_rgba_with_baked_lightmaps(
                &tie,
                SIZE,
                SIZE,
                &[binding(1, &b), binding(0, &a)],
            )
            .unwrap();
        let (gt, gs) = gpu
            .render_to_rgba_with_baked_lightmaps(
                &tie,
                SIZE,
                SIZE,
                &[binding(0, &b), binding(1, &a)],
            )
            .unwrap();
        assert_eq!((rs, gs), (intended, intended));
        assert_eq!(
            rt.rgba.as_slice(),
            if tier1 {
                cold.rgba.as_slice()
            } else {
                red.rgba.as_slice()
            }
        );
        assert_eq!(
            gt.rgba.as_slice(),
            if tier1 {
                cold.rgba.as_slice()
            } else {
                green.rgba.as_slice()
            }
        );
        assert_eq!(
            (rt.stats.color_draws, gt.stats.color_draws),
            if tier1 { (1, 1) } else { (2, 2) }
        );
        for (name, image) in [
            ("tie-cold", &cold),
            ("tie-red-reference", &red),
            ("tie-green-reference", &green),
            ("tie-red", &rt),
            ("tie-green", &gt),
        ] {
            save(mode, name, image);
        }
        gpu.check_errors().unwrap();
        println!(
            "R69_BAKED_SUPPLEMENT mode={mode} order_exact=true hidden_zero_exact=true typed_errors=5 recovery_exact=true ties_exact=true draws={} uploads={} warm=0 raw=12",
            active.stats.color_draws, active.stats.texture_uploads
        );
    }
}
