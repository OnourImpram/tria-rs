//! Helper-only native control: one exact Arc used by an ordinary implicit-mip
//! material and an explicit baked LOD0 binding in the same frame.
#![cfg(not(target_arch = "wasm32"))]
use std::{path::{Path, PathBuf}, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CpuBakedLightmapUv, Draw, Frame, Material, NodeShadows, Sun, Texture, TextureFilter,
    TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_wgpu::{
    GpuBakedLightmap, GpuBakedLightmapFallback, GpuBakedLightmapStatus, Options, RenderTier,
    RenderedImage, Renderer, wgpu,
};

const SIZE: u32 = 96;
const SIDE: u32 = 64;

fn source() -> Arc<Texture> {
    let mut data = Vec::with_capacity((SIDE * SIDE * 4) as usize);
    for y in 0..SIDE {
        for x in 0..SIDE {
            let [r, g, b] = match (x % 2, y % 2) {
                (0, 0) => [255, 0, 0],
                (1, 0) => [0, 255, 0],
                (0, 1) => [0, 0, 255],
                _ => [255, 255, 0],
            };
            data.extend([r, g, b, (x + y) as u8]);
        }
    }
    let t = Texture::new(SIDE, SIDE, data)
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_filter(TextureFilter::Linear);
    assert_eq!(t.mip_levels(), 1);
    Arc::new(t)
}

fn frame() -> Frame {
    let vertices = [
        ([-0.25, -0.25], [0., 1.]),
        ([0.25, -0.25], [1., 1.]),
        ([0.25, 0.25], [1., 0.]),
        ([-0.25, 0.25], [0., 0.]),
    ]
    .into_iter()
    .map(|(p, uv)| Vertex {
        position: Vec3::new(p[0], p[1], 0.5),
        normal: Vec3::Z,
        uv,
    })
    .collect();
    let mesh = Arc::new(MeshData::from_vertices(vertices, vec![0, 1, 2, 0, 2, 3]).unwrap());
    let material = Arc::new(Material {
        base_color: [1., 0.5, 0.25, 1.],
        double_sided: true,
        ..Default::default()
    });
    let mut scene = Scene::new();
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.);
    f.clear = [0.; 4];
    f.ambient = [0.; 3];
    f.sun = Sun {
        direction: Vec3::Z,
        color: [0.; 3],
    };
    f.lights.sun = Some(f.sun);
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = None;
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    for x in [-0.5, 0.5] {
        f.draws.push(
            Draw::new(
                scene.add_root(Node::new("R70 shared mip source")).unwrap(),
                Arc::clone(&mesh),
                Arc::clone(&material),
                Mat4::from_translation(Vec3::new(x, 0., 0.)),
            )
            .unwrap()
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            }),
        );
    }
    f.validate().unwrap();
    f
}

fn emission(f: &mut Frame, i: usize, tex: &Arc<Texture>) {
    let m = Arc::make_mut(&mut f.draws[i].material);
    m.emissive = [0.5, 0.25, 0.125];
    m.emissive_texture = Some(Arc::clone(tex));
    f.validate().unwrap();
}

fn binding(tex: &Arc<Texture>) -> GpuBakedLightmap<'_> {
    GpuBakedLightmap {
        draw_index: 1,
        source: tex,
        uv: CpuBakedLightmapUv::Primary,
        transform: TextureTransform::default(),
        intensity: std::f32::consts::PI * 0.5,
    }
}

fn save(root: &Path, mode: &str, role: &str, image: &RenderedImage) {
    assert_eq!((image.width, image.height), (SIZE, SIZE));
    assert_eq!((image.stats.instances, image.stats.triangles), (2, 4));
    assert_eq!(image.stats.shadow_draws, 0);
    assert_eq!(&image.rgba[..4], &[0; 4]);
    for x in [24, 72] {
        assert_eq!(image.rgba[((48 * SIZE + x) * 4 + 3) as usize], 255);
    }
    let path = root.join(format!("{mode}-{role}.rgba"));
    assert!(!path.exists());
    std::fs::write(path, &image.rgba).unwrap();
    println!(
        "R70_SHARED_ROW mode={mode} role={role} mesh={} texture={} resident={} draws={}",
        image.stats.mesh_uploads, image.stats.texture_uploads,
        image.stats.resident_textures, image.stats.color_draws,
    );
}

#[test]
#[ignore = "requires genuine native software Vulkan"]
fn r70_baked_shared_arc_same_frame() {
    let phase = std::env::var("TRIA_R70_SHARED_PHASE").unwrap();
    assert!(matches!(phase.as_str(), "old" | "corrected"));
    let root = PathBuf::from(std::env::var_os("TRIA_R70_SHARED_EVIDENCE").unwrap());
    let tex = source();
    let lod = Arc::new(tex.as_ref().clone().with_linear_level_zero(true));
    let dark = frame();
    let mut seed_reference = dark.clone();
    emission(&mut seed_reference, 1, &lod);
    let mut mixed = dark.clone();
    emission(&mut mixed, 0, &tex);
    let mut mixed_reference = mixed.clone();
    emission(&mut mixed_reference, 1, &lod);
    assert!(Arc::ptr_eq(
        mixed.draws[0].material.emissive_texture.as_ref().unwrap(),
        binding(&tex).source,
    ));
    for (mode, tier1, samples, tier) in [
        ("full1", false, 1, RenderTier::WebGpuFull),
        ("full4", false, 4, RenderTier::WebGpuFull),
        ("tier1", true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1: tier1,
            sample_count: samples,
            shadow_size: 0,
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
        println!("R70_SHARED_ADAPTER mode={mode} tier={tier:?} samples={samples} {ad:?}");
        let dark_image = gpu.render_to_rgba(&dark, SIZE, SIZE).unwrap();
        save(&root, mode, "dark", &dark_image);
        let seed_ref = gpu.render_to_rgba(&seed_reference, SIZE, SIZE).unwrap();
        save(&root, mode, "seed-reference", &seed_ref);
        let mixed_ref = gpu.render_to_rgba(&mixed_reference, SIZE, SIZE).unwrap();
        save(&root, mode, "mixed-reference", &mixed_ref);
        let legacy = gpu.render_to_rgba(&mixed, SIZE, SIZE).unwrap();
        save(&root, mode, "mixed-legacy", &legacy);
        assert_ne!(dark_image.rgba, seed_ref.rgba);
        assert_ne!(legacy.rgba, mixed_ref.rgba);
        let status = if tier1 {
            GpuBakedLightmapStatus::LegacyFallback(GpuBakedLightmapFallback::UnsupportedTier)
        } else {
            GpuBakedLightmapStatus::Applied
        };
        let expected = if tier1 { &legacy.rgba } else { &mixed_ref.rgba };
        gpu.clear_cache();
        let (cold, cs) = gpu
            .render_to_rgba_with_baked_lightmaps(&mixed, SIZE, SIZE, &[binding(&tex)])
            .unwrap();
        save(&root, mode, "mixed-cold", &cold);
        assert_eq!((&cold.rgba, cs), (expected, status));
        assert_eq!((cold.stats.texture_uploads, cold.stats.resident_textures), (1, 1));
        let (warm, ws) = gpu
            .render_to_rgba_with_baked_lightmaps(&mixed, SIZE, SIZE, &[binding(&tex)])
            .unwrap();
        save(&root, mode, "mixed-warm", &warm);
        assert_eq!((&warm.rgba, ws), (expected, status));
        assert_eq!(warm.stats.mesh_uploads + warm.stats.texture_uploads, 0);
        gpu.clear_cache();
        let (seed, ss) = gpu
            .render_to_rgba_with_baked_lightmaps(&dark, SIZE, SIZE, &[binding(&tex)])
            .unwrap();
        save(&root, mode, "seed", &seed);
        assert_eq!(ss, status);
        assert_eq!(&seed.rgba, if tier1 { &dark_image.rgba } else { &seed_ref.rgba });
        assert_eq!(seed.stats.texture_uploads, u32::from(!tier1));
        let (after, ns) = gpu
            .render_to_rgba_with_baked_lightmaps(&mixed, SIZE, SIZE, &[binding(&tex)])
            .unwrap();
        save(&root, mode, "mixed-after-seed", &after);
        assert_eq!((&after.rgba, ns), (expected, status));
        assert_eq!(after.stats.texture_uploads, u32::from(tier1 || phase == "corrected"));
        assert_eq!(after.stats.resident_textures, 1);
        let (after_warm, nws) = gpu
            .render_to_rgba_with_baked_lightmaps(&mixed, SIZE, SIZE, &[binding(&tex)])
            .unwrap();
        save(&root, mode, "mixed-after-seed-warm", &after_warm);
        assert_eq!((&after_warm.rgba, nws), (expected, status));
        assert_eq!(after_warm.stats.mesh_uploads + after_warm.stats.texture_uploads, 0);
        gpu.check_errors().unwrap();
        println!("R70_SHARED_CASE mode={mode} phase={phase} same_arc=true complete=true");
    }
    println!("R70_SHARED_DONE phase={phase} modes=3 raw=27");
}
